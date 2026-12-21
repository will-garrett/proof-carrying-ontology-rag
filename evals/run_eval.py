#!/usr/bin/env python3
"""Compare ontology-RAG vs naive vector-RAG on a fixed Q&A set; log to Phoenix."""

from __future__ import annotations

import json
import re
from pathlib import Path

import click
from rdflib import Graph
from rich.console import Console
from rich.table import Table

from pcorag.adapters.phoenix_tracing import ensure_phoenix, force_flush, get_tracer, register_tracer
from pcorag.ingest import ingest_documents, list_sample_docs
from pcorag.paths import ARTIFACTS, EVALS_DIR, ROOT, STORE_DIR, ensure_artifact_dirs
from pcorag.rag.ontology_rag import answer_from_slice, extract_ontology_slice
from pcorag.rag.vector_rag import NaiveVectorRAG

console = Console()


def keyword_score(answer: str, keywords: list[str]) -> float:
    text = answer.lower()
    hits = sum(1 for k in keywords if k.lower() in text)
    return hits / max(len(keywords), 1)


def groundedness(answer: str, chunks_or_facts: list[str]) -> float:
    """Fraction of answer tokens that appear in retrieved evidence (crude lexical groundedness)."""
    tokens = {t for t in re.findall(r"[a-z0-9_]+", answer.lower()) if len(t) > 3}
    if not tokens:
        return 0.0
    evidence = " ".join(chunks_or_facts).lower()
    hits = sum(1 for t in tokens if t in evidence)
    return hits / len(tokens)


@click.command()
@click.option("--pairs", type=click.Path(path_type=Path), default=EVALS_DIR / "qa_pairs.json")
@click.option("--limit-docs", default=10, show_default=True)
@click.option("--no-phoenix", is_flag=True)
def main(pairs: Path, limit_docs: int, no_phoenix: bool) -> None:
    ensure_artifact_dirs()
    docs = list_sample_docs(limit=limit_docs)
    ingest_documents(docs)
    ttl = STORE_DIR / "knowledge.ttl"
    g = Graph().parse(ttl, format="turtle")
    vector = NaiveVectorRAG(docs)
    items = json.loads(pairs.read_text(encoding="utf-8"))

    if not no_phoenix:
        ensure_phoenix()
        register_tracer("pcorag-eval")
        tracer = get_tracer("pcorag.eval")
    else:
        tracer = None

    rows = []
    for item in items:
        q = item["question"]
        expected = item["expected_keywords"]

        def evaluate() -> dict:
            slice_g = extract_ontology_slice(g, q)
            onto = answer_from_slice(q, g, slice_g)
            vec = vector.query(q)
            onto_acc = keyword_score(onto.answer, expected)
            vec_acc = keyword_score(vec.answer, expected)
            onto_ground = groundedness(onto.answer, onto.supporting_facts or [onto.slice_turtle])
            vec_ground = groundedness(vec.answer, vec.retrieved_chunks)
            return {
                "id": item["id"],
                "question": q,
                "ontology_accuracy": onto_acc,
                "vector_accuracy": vec_acc,
                "ontology_groundedness": onto_ground,
                "vector_groundedness": vec_ground,
                "ontology_answer": onto.answer,
                "vector_answer": vec.answer,
            }

        if tracer is None:
            row = evaluate()
        else:
            with tracer.start_as_current_span(f"eval.{item['id']}") as span:
                span.set_attribute("openinference.span.kind", "CHAIN")
                span.set_attribute("input.value", q)
                row = evaluate()
                span.set_attribute("eval.ontology_accuracy", row["ontology_accuracy"])
                span.set_attribute("eval.vector_accuracy", row["vector_accuracy"])
                span.set_attribute("eval.ontology_groundedness", row["ontology_groundedness"])
                span.set_attribute("eval.vector_groundedness", row["vector_groundedness"])
                span.set_attribute("output.value", row["ontology_answer"])
        rows.append(row)

    if tracer is not None:
        force_flush()

    n = max(len(rows), 1)
    summary = {
        "n": len(rows),
        "ontology_accuracy_mean": sum(r["ontology_accuracy"] for r in rows) / n,
        "vector_accuracy_mean": sum(r["vector_accuracy"] for r in rows) / n,
        "ontology_groundedness_mean": sum(r["ontology_groundedness"] for r in rows) / n,
        "vector_groundedness_mean": sum(r["vector_groundedness"] for r in rows) / n,
        "rows": rows,
    }
    out = ARTIFACTS / "eval_report.json"
    out.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    table = Table(title="Ontology-RAG vs Vector-RAG eval")
    table.add_column("Metric")
    table.add_column("Ontology")
    table.add_column("Vector")
    table.add_row("accuracy (keyword)", f"{summary['ontology_accuracy_mean']:.2f}", f"{summary['vector_accuracy_mean']:.2f}")
    table.add_row(
        "groundedness",
        f"{summary['ontology_groundedness_mean']:.2f}",
        f"{summary['vector_groundedness_mean']:.2f}",
    )
    console.print(table)
    console.print(f"Wrote {out}")


if __name__ == "__main__":
    main()
