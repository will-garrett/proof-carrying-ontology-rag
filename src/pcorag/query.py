"""Ontology-slice Q&A + naive vector RAG baseline with Phoenix tracing."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import click
from rdflib import Graph
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from pcorag.adapters.open_ontologies import preserve_slice, reason_with_certificate
from pcorag.adapters.phoenix_tracing import ensure_phoenix, force_flush, get_tracer, register_tracer
from pcorag.ingest import list_sample_docs
from pcorag.paths import CERT_DIR, DEMO_DIR, STORE_DIR, ensure_artifact_dirs
from pcorag.rag.ontology_rag import answer_from_slice, extract_ontology_slice
from pcorag.rag.vector_rag import NaiveVectorRAG

console = Console()

DEFAULT_QUESTION = (
    "Who is permitted to read restricted HR records, and what clearance is required?"
)


def run_query(
    question: str,
    *,
    knowledge_ttl: Path | None = None,
    enable_phoenix: bool = True,
) -> dict[str, Any]:
    ensure_artifact_dirs()
    ttl = knowledge_ttl or (STORE_DIR / "knowledge.ttl")
    if not ttl.exists():
        raise FileNotFoundError(f"Knowledge graph not found at {ttl}. Run ingest first.")

    if enable_phoenix:
        ensure_phoenix()
        register_tracer("pcorag-demo")
        tracer = get_tracer("pcorag.query")
    else:
        tracer = None

    g = Graph().parse(ttl, format="turtle")
    docs = list_sample_docs()
    vector = NaiveVectorRAG(docs)

    def _run() -> dict[str, Any]:
        slice_g = extract_ontology_slice(g, question)
        onto = answer_from_slice(question, g, slice_g)
        vec = vector.query(question)

        slice_path = DEMO_DIR / "ontology_slice.ttl"
        goals_path = DEMO_DIR / "goals.ttl"
        slice_path.write_text(onto.slice_turtle, encoding="utf-8")
        goals_path.write_text(onto.goals_turtle or onto.slice_turtle, encoding="utf-8")

        preservation = preserve_slice(
            full_ttl=ttl,
            slice_ttl=slice_path,
            goals_ttl=goals_path,
            out_dir=DEMO_DIR / "preserve",
            store_dir=STORE_DIR / "preserve",
        )
        onto.preservation = preservation

        cert = reason_with_certificate(ttl, CERT_DIR / "query", store_dir=STORE_DIR / "reason")
        lean_path = cert.cert_dir / "certificate.lean"

        result = {
            "question": question,
            "ontology_rag": {
                "answer": onto.answer,
                "slice_triples": onto.slice_triples,
                "supporting_facts": onto.supporting_facts,
                "slice_path": str(slice_path),
                "preservation": preservation,
                "method": onto.method,
            },
            "vector_rag": {
                "answer": vec.answer,
                "retrieved_chunks": vec.retrieved_chunks,
                "scores": vec.scores,
                "method": vec.method,
            },
            "lean_certificate": {
                "path": str(lean_path),
                "cert_dir": str(cert.cert_dir),
                "backend": cert.backend,
                "checked": cert.checked,
                "verdict": cert.verdict,
                "theorem": cert.theorem,
                "warning": cert.warning,
                "derived_count": cert.derived_count,
                "lean_source": lean_path.read_text(encoding="utf-8") if lean_path.exists() else "",
            },
            "shacl_status": "passed_at_ingest",
        }
        (DEMO_DIR / "query_result.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
        return result

    if tracer is None:
        return _run()

    with tracer.start_as_current_span("pcorag.compare_rag") as root:
        root.set_attribute("openinference.span.kind", "CHAIN")
        root.set_attribute("input.value", question)
        with tracer.start_as_current_span("ontology_rag") as onto_span:
            onto_span.set_attribute("openinference.span.kind", "RETRIEVER")
            result = _run()
            onto_span.set_attribute("output.value", result["ontology_rag"]["answer"])
            onto_span.set_attribute("slice_triples", result["ontology_rag"]["slice_triples"])
        with tracer.start_as_current_span("vector_rag") as vec_span:
            vec_span.set_attribute("openinference.span.kind", "RETRIEVER")
            vec_span.set_attribute("output.value", result["vector_rag"]["answer"])
            vec_span.set_attribute("retrieved_k", len(result["vector_rag"]["retrieved_chunks"]))
        with tracer.start_as_current_span("lean_certificate") as cert_span:
            cert_span.set_attribute("openinference.span.kind", "TOOL")
            cert_span.set_attribute("output.value", result["lean_certificate"]["path"])
            cert_span.set_attribute("derived_count", result["lean_certificate"]["derived_count"])
        root.set_attribute("output.value", result["ontology_rag"]["answer"])
    force_flush()
    return result


def print_comparison(result: dict[str, Any]) -> None:
    table = Table(title="Ontology-RAG vs Naive Vector-RAG")
    table.add_column("Channel")
    table.add_column("Answer / Artifact")
    table.add_row("Question", result["question"])
    table.add_row("Ontology-RAG", result["ontology_rag"]["answer"])
    table.add_row("Vector-RAG", result["vector_rag"]["answer"][:500])
    lean = result["lean_certificate"]
    table.add_row(
        "Lean certificate",
        f"{lean['path']} (backend={lean['backend']}, derived={lean['derived_count']})",
    )
    console.print(table)


@click.command()
@click.option("--question", "-q", default=DEFAULT_QUESTION, show_default=True)
@click.option("--no-phoenix", is_flag=True, help="Skip Phoenix tracing.")
def main(question: str, no_phoenix: bool) -> None:
    console.print(Panel.fit("Running dual-channel query", title="pcorag query"))
    result = run_query(question, enable_phoenix=not no_phoenix)
    print_comparison(result)
    console.print(f"[cyan]Wrote[/cyan] {DEMO_DIR / 'query_result.json'}")


if __name__ == "__main__":
    main()
