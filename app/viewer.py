#!/usr/bin/env python3
"""Minimal HTML/CLI viewer for demo artifacts."""

from __future__ import annotations

import json
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from pcorag.paths import DEMO_DIR, ROOT

TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8"/>
  <title>Proof-Carrying Ontology RAG Workbench</title>
  <style>
    :root {{
      --bg: #0f1419;
      --panel: #1a2332;
      --ink: #e7ecf3;
      --muted: #9aa8bc;
      --accent: #3d9a7a;
      --warn: #d97757;
      --line: #2a3548;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0; font-family: "IBM Plex Sans", "Segoe UI", sans-serif;
      background: radial-gradient(1200px 600px at 10% -10%, #1d3a33 0%, transparent 55%),
                  radial-gradient(900px 500px at 100% 0%, #243044 0%, transparent 50%),
                  var(--bg);
      color: var(--ink); line-height: 1.5;
    }}
    header {{
      padding: 2rem 2.5rem 1rem; border-bottom: 1px solid var(--line);
    }}
    header h1 {{
      font-family: "IBM Plex Serif", Georgia, serif;
      font-weight: 600; font-size: 1.8rem; margin: 0 0 .4rem;
      letter-spacing: -0.02em;
    }}
    header p {{ margin: 0; color: var(--muted); max-width: 52rem; }}
    main {{
      display: grid; gap: 1rem; padding: 1.25rem 2.5rem 3rem;
      grid-template-columns: 1fr 1fr;
    }}
    @media (max-width: 960px) {{ main {{ grid-template-columns: 1fr; padding: 1rem; }} }}
    section {{
      background: color-mix(in srgb, var(--panel) 92%, black);
      border: 1px solid var(--line); border-radius: 10px; padding: 1rem 1.1rem;
    }}
    section.wide {{ grid-column: 1 / -1; }}
    h2 {{ margin: 0 0 .75rem; font-size: 0.95rem; text-transform: uppercase;
         letter-spacing: 0.08em; color: var(--accent); }}
    pre {{
      white-space: pre-wrap; word-break: break-word; font-size: 0.82rem;
      background: #0c1118; border-radius: 8px; padding: .85rem; overflow: auto;
      max-height: 28rem; border: 1px solid var(--line);
    }}
    .badge {{
      display: inline-block; padding: .15rem .55rem; border-radius: 999px;
      font-size: .75rem; border: 1px solid var(--line); color: var(--muted);
    }}
    .badge.bad {{ color: var(--warn); border-color: color-mix(in srgb, var(--warn) 50%, var(--line)); }}
    .badge.ok {{ color: var(--accent); }}
  </style>
</head>
<body>
  <header>
    <h1>Proof-Carrying Ontology RAG</h1>
    <p>Answer, ontology slice, SHACL status, blast-radius report, and Lean 4 certificate — side by side with naive vector RAG.</p>
  </header>
  <main>
    <section>
      <h2>Question</h2>
      <p>{question}</p>
      <p><span class="badge ok">SHACL @ ingest: {shacl_status}</span></p>
    </section>
    <section>
      <h2>Ontology-RAG answer</h2>
      <p>{onto_answer}</p>
      <p class="badge">slice triples: {slice_triples}</p>
    </section>
    <section>
      <h2>Naive vector-RAG</h2>
      <p>{vector_answer}</p>
    </section>
    <section>
      <h2>SHACL violation fixture</h2>
      <p><span class="badge {reject_class}">rejected={rejected}</span></p>
      <pre>{violation_json}</pre>
    </section>
    <section class="wide">
      <h2>Ontology slice (Turtle)</h2>
      <pre>{slice_ttl}</pre>
    </section>
    <section class="wide">
      <h2>Lean 4 derivation certificate</h2>
      <pre>{lean}</pre>
    </section>
    <section class="wide">
      <h2>Blast-radius report</h2>
      <pre>{blast}</pre>
    </section>
  </main>
</body>
</html>
"""


def build_html() -> str:
    query = {}
    violation = {}
    qpath = DEMO_DIR / "query_result.json"
    vpath = DEMO_DIR / "violation_report.json"
    if qpath.exists():
        query = json.loads(qpath.read_text(encoding="utf-8"))
    if vpath.exists():
        violation = json.loads(vpath.read_text(encoding="utf-8"))

    slice_ttl = ""
    slice_path = (query.get("ontology_rag") or {}).get("slice_path")
    if slice_path and Path(slice_path).exists():
        slice_ttl = Path(slice_path).read_text(encoding="utf-8")[:12000]

    rejected = violation.get("rejected")
    return TEMPLATE.format(
        question=query.get("question", "(run make demo)"),
        shacl_status=query.get("shacl_status", "n/a"),
        onto_answer=(query.get("ontology_rag") or {}).get("answer", ""),
        slice_triples=(query.get("ontology_rag") or {}).get("slice_triples", 0),
        vector_answer=(query.get("vector_rag") or {}).get("answer", "")[:2000],
        rejected=rejected,
        reject_class="bad" if rejected else "ok",
        violation_json=json.dumps(violation.get("shacl", {}), indent=2),
        slice_ttl=slice_ttl or "(no slice yet)",
        lean=(query.get("lean_certificate") or {}).get("lean_source", "(no certificate yet)"),
        blast=json.dumps(violation.get("blast_radius", {}), indent=2),
    )


def write_static() -> Path:
    DEMO_DIR.mkdir(parents=True, exist_ok=True)
    out = DEMO_DIR / "index.html"
    out.write_text(build_html(), encoding="utf-8")
    return out


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802
        html = build_html().encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(html)))
        self.end_headers()
        self.wfile.write(html)

    def log_message(self, fmt, *args):  # noqa: ANN001
        return


def main() -> None:
    out = write_static()
    print(f"Wrote {out}")
    server = ThreadingHTTPServer(("127.0.0.1", 8765), Handler)
    print("Viewer at http://127.0.0.1:8765  (Ctrl+C to stop)")
    try:
        webbrowser.open("http://127.0.0.1:8765")
    except Exception:
        pass
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
