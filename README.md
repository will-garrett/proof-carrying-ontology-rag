# Proof-Carrying Ontology RAG Workbench

Minimal MVP that turns rule-heavy policy/RFC Markdown into a SHACL-gated
knowledge graph, answers questions from an entailment-oriented ontology slice,
rejects invalid facts with a blast-radius report, emits a Lean 4 derivation
certificate, and traces ontology-RAG vs naive vector-RAG in Arize Phoenix.

## 60-second demo

```bash
make demo
```

No paid LLM API key is required. By default the demo uses **deterministic
gold extractions** aligned to the sample corpus (OntoGPT SPIRES runs when
`OPENAI_API_KEY` / another LiteLLM key is set, or `PCORAG_EXTRACT_MODE=ontogpt`).

`make demo` will:

1. Generate OWL / SHACL / Pydantic from `schema/domain.yaml`
2. Ingest 3 sample policy/RFC docs (of 10 scaffolded) through the SHACL gate
3. Answer a passing question with ontology-slice RAG **and** naive TF-IDF RAG
4. Emit a Lean 4 certificate summary under `artifacts/certificates/`
5. Reject the deliberate SHACL-violating fixture and print a blast-radius report
6. Log dual-channel traces to a local Arize Phoenix instance (`http://localhost:6006`)
7. Write an HTML viewer to `artifacts/demo/index.html`

## Architecture

```text
Markdown policies ──► OntoGPT SPIRES (or deterministic gold)
                           │
                           ▼
                    LinkML instances ──► RDF / Turtle
                           │
                           ▼
              Open Ontologies SHACL gate ──► accept | reject + blast radius
                           │
                           ▼
              reason --certificate ──► asserted.tsv + derivations.tsv + certificate.lean
                           │
           ┌───────────────┴────────────────┐
           ▼                                ▼
   ontology-slice RAG                 naive TF-IDF vector RAG
           │                                │
           └──────── Phoenix OTEL ──────────┘
```

| Concern | Integration |
| --- | --- |
| Schema source of truth | [LinkML](https://github.com/linkml/linkml) `schema/domain.yaml` → OWL, SHACL, Pydantic |
| Extraction | [OntoGPT](https://github.com/monarch-initiative/ontogpt) SPIRES (`ontogpt extract` / `SPIRESEngine`) when an API key is present; otherwise gold YAML under `data/gold_extractions/` |
| Validation / blast radius / certificates | [Open Ontologies](https://github.com/fabio-rovai/open-ontologies) CLI (`validate`, `shacl`, `plan`, `reason --certificate`, `preserve`) with `open-ontologies-lite` / `pyshacl` / rdflib fallbacks |
| Tracing & eval | [Arize Phoenix](https://github.com/Arize-ai/phoenix) via `phoenix serve` + `phoenix.otel.register` |

## Repository layout

```text
schema/domain.yaml          # 15 LinkML classes + constraints
schema/shapes_extra.ttl     # business SHACL (restricted ⇒ clearance ≥ 4)
schema/Makefile             # gen-owl / gen-shacl / gen-pydantic
data/sample_docs/           # 10 synthetic policy/RFC Markdown docs
data/fixtures/              # deliberate SHACL-violating fixture
data/gold_extractions/      # deterministic SPIRES-shaped bundles
src/pcorag/ingest.py        # extract → load → SHACL gate
src/pcorag/query.py         # ontology slice + vector baseline + Lean cert
src/pcorag/adapters/        # OntoGPT, Open Ontologies, Phoenix
evals/run_eval.py           # 15 Q&A pairs, accuracy + groundedness
app/viewer.py               # HTML/CLI viewer
Makefile                    # setup, schema, demo, eval, test
```

## Upstream version pins & interfaces

Documented after inspecting the live upstream repos/PyPI (2026-03 / current):

| Package / tool | Pin | Interface used |
| --- | --- | --- |
| `linkml` | `>=1.8,<2` (tested 1.12.x) | `gen-owl`, `gen-shacl`, `gen-pydantic` CLI |
| `ontogpt` | optional `>=1.0,<2` (1.2.x) | `SPIRESEngine` + `get_template_details(.yaml)`; CLI `ontogpt extract -t schema.yaml` |
| `open-ontologies-lite` | `>=0.5,<0.6` | `OntologyEngine`, `shacl` / `reason_horn` |
| Open Ontologies binary | latest GitHub release (`x86_64-unknown-linux-gnu`) | CLI: `shacl`, `plan` (blast radius), `reason --certificate`, `preserve`; MCP: `open-ontologies serve` |
| `arize-phoenix` | `>=10,<24` | `phoenix serve` (UI+OTLP on `:6006`) |
| `arize-phoenix-otel` | `>=0.10,<1` | `phoenix.otel.register(endpoint=.../v1/traces, protocol="http/protobuf")` |
| `pyshacl` | `>=0.26,<1` | SHACL fallback when OO CLI/lite unavailable |

**Open Ontologies notes**

- Storage defaults to in-memory; this workbench sets `OPEN_ONTOLOGIES_STORAGE_MODE=persistent` and passes `--data-dir`.
- Lean checkers live in the upstream `lean/` tree (`lake exe oo-cert`, `oo-horn`). The demo always writes `certificate.lean` + TSV artefacts; machine-checked verification is optional if Lean/`OO_HORN` is installed.
- Blast radius comes from `open-ontologies plan` when the binary is present; otherwise a deterministic triple/IRI heuristic is used (still reported as such).

**OntoGPT notes**

- Requires a LiteLLM-compatible model endpoint for live extraction.
- Custom templates: `-t /path/to/schema.yaml` (must end in `.yaml`).
- This MVP sets `PCORAG_EXTRACT_MODE=deterministic` for `make demo` so clones work offline.

## Setup

```bash
# Python 3.10+
make setup          # venv + deps + OO binary + schema codegen
make test
make demo
```

Optional live OntoGPT extraction:

```bash
pip install -e ".[ontogpt]"
export OPENAI_API_KEY=...
export PCORAG_EXTRACT_MODE=ontogpt
export PCORAG_LLM_MODEL=openai/gpt-4o-mini
make demo
```

## Useful commands

```bash
make schema     # regenerate OWL / SHACL / Pydantic
make ingest     # all 10 sample docs
make query      # dual-channel Q&A + certificate
make reject     # violating fixture + blast radius
make eval       # 15-question comparison logged to Phoenix
make viewer     # http://127.0.0.1:8765
make phoenix    # http://localhost:6006
```

## License

MIT
