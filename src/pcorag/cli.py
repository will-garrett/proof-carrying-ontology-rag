"""Unified CLI for the proof-carrying ontology RAG workbench."""

from __future__ import annotations

import json

import click
from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.syntax import Syntax

from pcorag.ingest import ingest_documents, ingest_violation_fixture, list_sample_docs
from pcorag.paths import DEMO_DIR, ensure_artifact_dirs
from pcorag.query import DEFAULT_QUESTION, print_comparison, run_query

console = Console()


@click.group()
def main() -> None:
    """Proof-Carrying Ontology RAG Workbench."""


@main.command("ingest")
@click.option("--limit", default=10, show_default=True)
def ingest_cmd(limit: int) -> None:
    docs = list_sample_docs(limit=limit)
    result = ingest_documents(docs)
    console.print_json(data=result)


@main.command("reject")
def reject_cmd() -> None:
    result = ingest_violation_fixture()
    console.print(Panel.fit("SHACL rejection + blast radius", title="rejected fact"))
    console.print_json(data=result)


@main.command("query")
@click.option("-q", "--question", default=DEFAULT_QUESTION, show_default=True)
@click.option("--no-phoenix", is_flag=True)
def query_cmd(question: str, no_phoenix: bool) -> None:
    result = run_query(question, enable_phoenix=not no_phoenix)
    print_comparison(result)


def render_viewer() -> None:
    """Render the latest demo artifacts in the terminal viewer."""
    ensure_artifact_dirs()
    query_path = DEMO_DIR / "query_result.json"
    violation_path = DEMO_DIR / "violation_report.json"
    if query_path.exists():
        result = json.loads(query_path.read_text(encoding="utf-8"))
        console.print(Panel(result["ontology_rag"]["answer"], title="Ontology-RAG answer"))
        console.print(Panel(result["vector_rag"]["answer"][:800], title="Vector-RAG answer"))
        lean = result["lean_certificate"].get("lean_source") or ""
        if lean:
            console.print(Syntax(lean, "lean", theme="monokai", line_numbers=False))
        slice_path = result["ontology_rag"].get("slice_path")
        if slice_path:
            from pathlib import Path

            turtle = Path(slice_path).read_text(encoding="utf-8")
            console.print(Panel(Syntax(turtle[:2000], "turtle"), title="Ontology slice (truncated)"))
    if violation_path.exists():
        v = json.loads(violation_path.read_text(encoding="utf-8"))
        console.print(Panel.fit(json.dumps(v["shacl"], indent=2), title="SHACL status (fixture)"))
        console.print(Panel.fit(json.dumps(v["blast_radius"], indent=2), title="Blast radius"))
    if not query_path.exists() and not violation_path.exists():
        console.print(Markdown("No demo artifacts yet. Run `make demo` first."))


@main.command("show")
def show_cmd() -> None:
    render_viewer()


@main.command("demo")
@click.option("--limit", default=3, show_default=True, help="Docs to ingest for the vertical slice.")
def demo_cmd(limit: int) -> None:
    """End-to-end vertical slice used by `make demo`."""
    ensure_artifact_dirs()
    console.rule("[bold]1/4 Ingest sample docs[/bold]")
    ingest_result = ingest_documents(list_sample_docs(limit=limit))
    console.print_json(data={k: ingest_result[k] for k in ("documents", "triple_count", "shacl", "accepted")})

    console.rule("[bold]2/4 Passing query + Lean certificate[/bold]")
    query_result = run_query(DEFAULT_QUESTION, enable_phoenix=True)
    print_comparison(query_result)

    console.rule("[bold]3/4 Reject SHACL-violating fixture[/bold]")
    violation = ingest_violation_fixture()
    console.print_json(
        data={
            "rejected": violation["rejected"],
            "shacl": violation["shacl"],
            "blast_radius": violation["blast_radius"],
        }
    )

    console.rule("[bold]4/4 Viewer summary[/bold]")
    render_viewer()
    console.print("[green]Demo complete.[/green] Phoenix UI: http://localhost:6006")


if __name__ == "__main__":
    main()
