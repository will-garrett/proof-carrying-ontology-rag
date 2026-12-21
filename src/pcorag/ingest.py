"""Ingest Markdown policies via OntoGPT/deterministic extraction + SHACL gate."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import click
import yaml
from rich.console import Console
from rich.panel import Panel

from pcorag.adapters.extract import extract_document, merge_bundles
from pcorag.adapters.open_ontologies import (
    blast_radius,
    merge_shapes,
    prepare_store,
    validate_shacl,
)
from pcorag.paths import (
    ARTIFACTS,
    DEMO_DIR,
    FIXTURES,
    GENERATED_DIR,
    SAMPLE_DOCS,
    SCHEMA_DIR,
    STORE_DIR,
    ensure_artifact_dirs,
)
from pcorag.rdf_builder import bundle_to_graph, graph_to_turtle

console = Console()


def list_sample_docs(limit: int | None = None) -> list[Path]:
    docs = sorted(SAMPLE_DOCS.glob("*.md"))
    if limit is not None:
        return docs[:limit]
    return docs


def ingest_documents(
    docs: list[Path],
    *,
    reject_on_fail: bool = True,
) -> dict[str, Any]:
    ensure_artifact_dirs()
    bundles = []
    modes = []
    for doc in docs:
        bundle, mode = extract_document(doc)
        bundles.append(bundle)
        modes.append({"doc": doc.name, "mode": mode})
        out = ARTIFACTS / "extractions" / f"{doc.stem}.yaml"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(yaml.safe_dump(bundle, sort_keys=False), encoding="utf-8")

    merged = merge_bundles(bundles)
    graph = bundle_to_graph(merged)
    tbox = SCHEMA_DIR / "tbox.ttl"
    if tbox.exists():
        from rdflib import Graph as _G

        graph += _G().parse(tbox, format="turtle")
    ttl_path = STORE_DIR / "knowledge.ttl"
    ttl_path.parent.mkdir(parents=True, exist_ok=True)
    ttl_path.write_text(graph_to_turtle(graph), encoding="utf-8")

    shapes = merge_shapes(GENERATED_DIR / "domain.shacl.ttl")
    report = validate_shacl(ttl_path, shapes, store_dir=STORE_DIR / "validate_ok")
    prepare_store(ttl_path, STORE_DIR / "oo")

    result = {
        "documents": [d.name for d in docs],
        "extraction_modes": modes,
        "triple_count": len(graph),
        "turtle": str(ttl_path),
        "shacl": {
            "conforms": report.conforms,
            "backend": report.backend,
            "violations": report.violations,
        },
        "accepted": bool(report.conforms),
    }
    if reject_on_fail and report.conforms is False:
        result["accepted"] = False
    (ARTIFACTS / "ingest_report.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


def ingest_violation_fixture() -> dict[str, Any]:
    """Ingest the deliberate SHACL-violating fixture and emit a blast-radius report."""
    ensure_artifact_dirs()
    fixture_md = FIXTURES / "violating_clearance.md"
    # Baseline knowledge graph from first 3 docs (accepted corpus).
    baseline_docs = list_sample_docs(limit=3)
    baseline = ingest_documents(baseline_docs, reject_on_fail=False)
    baseline_ttl = Path(baseline["turtle"])

    bundle, mode = extract_document(fixture_md)
    proposed_graph = bundle_to_graph(bundle)
    # Merge baseline + violating facts so plan/blast sees a real change.
    from rdflib import Graph

    current = Graph().parse(baseline_ttl, format="turtle")
    proposed = Graph()
    for triple in current:
        proposed.add(triple)
    for triple in proposed_graph:
        proposed.add(triple)

    proposed_ttl = DEMO_DIR / "proposed_violation.ttl"
    proposed_ttl.write_text(proposed.serialize(format="turtle"), encoding="utf-8")
    fixture_only = DEMO_DIR / "fixture_only.ttl"
    fixture_only.write_text(proposed_graph.serialize(format="turtle"), encoding="utf-8")

    shapes = merge_shapes(GENERATED_DIR / "domain.shacl.ttl")
    shacl = validate_shacl(fixture_only, shapes, store_dir=STORE_DIR / "validate_bad")
    br = blast_radius(
        current_ttl=baseline_ttl,
        proposed_ttl=proposed_ttl,
        shacl_report=shacl,
        store_dir=STORE_DIR / "blast",
    )

    result = {
        "fixture": fixture_md.name,
        "extraction_mode": mode,
        "shacl": {
            "conforms": shacl.conforms,
            "backend": shacl.backend,
            "violations": shacl.violations,
        },
        "blast_radius": {
            "risk_score": br.risk_score,
            "summary": br.summary,
            "backend": br.backend,
            "affected_iris": br.affected_iris,
            "violation_focus_nodes": br.violation_focus_nodes,
        },
        "rejected": shacl.conforms is False or bool(shacl.violations),
        "proposed_turtle": str(proposed_ttl),
    }
    (DEMO_DIR / "violation_report.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


@click.command()
@click.option("--limit", default=10, show_default=True, help="Number of sample docs to ingest.")
@click.option("--violation/--no-violation", default=False, help="Also run the violating fixture.")
def main(limit: int, violation: bool) -> None:
    """CLI entry for ingestion."""
    docs = list_sample_docs(limit=limit)
    console.print(Panel.fit(f"Ingesting {len(docs)} documents", title="pcorag ingest"))
    result = ingest_documents(docs)
    console.print_json(data=result)
    if result.get("accepted"):
        console.print("[green]SHACL gate passed — facts accepted.[/green]")
    else:
        console.print("[yellow]SHACL reported non-conformance on corpus.[/yellow]")
    if violation:
        v = ingest_violation_fixture()
        console.print(Panel.fit("Violation fixture", title="rejected"))
        console.print_json(data=v)


if __name__ == "__main__":
    main()
