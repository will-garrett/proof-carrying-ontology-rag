PYTHON ?= python3
PIP ?= $(PYTHON) -m pip
VENV ?= .venv
BIN := $(VENV)/bin
OO_BIN := tools/bin/open-ontologies
OO_URL := https://github.com/fabio-rovai/open-ontologies/releases/latest/download/open-ontologies-x86_64-unknown-linux-gnu
SCHEMA := schema/domain.yaml
GEN := schema/generated

.PHONY: help setup install-oo schema ingest query reject demo eval test viewer clean phoenix

help:
	@echo "Targets:"
	@echo "  setup       Create venv and install Python deps"
	@echo "  install-oo  Download Open Ontologies Linux x86_64 binary"
	@echo "  schema      Emit OWL, SHACL, and Pydantic from schema/domain.yaml"
	@echo "  ingest      Extract + SHACL-gate sample docs"
	@echo "  query       Ontology-RAG + vector-RAG + Lean certificate"
	@echo "  reject      Run deliberate SHACL violation + blast radius"
	@echo "  demo        End-to-end vertical slice (no paid API keys required)"
	@echo "  eval        15-question ontology vs vector comparison -> Phoenix"
	@echo "  test        pytest"
	@echo "  viewer      Serve HTML viewer on :8765"
	@echo "  phoenix     Start Arize Phoenix UI on :6006"

setup: $(BIN)/python install-oo schema

$(BIN)/python:
	$(PYTHON) -m venv $(VENV)
	$(BIN)/pip install -U pip setuptools wheel
	$(BIN)/pip install -e ".[dev]"

install-oo:
	mkdir -p tools/bin
	@if [ ! -x "$(OO_BIN)" ]; then \
	  echo "Downloading Open Ontologies binary..."; \
	  curl -fsSL -o $(OO_BIN) $(OO_URL); \
	  chmod +x $(OO_BIN); \
	fi
	@$(OO_BIN) --help >/dev/null && echo "open-ontologies ready: $(OO_BIN)"

schema: $(BIN)/python
	mkdir -p $(GEN)
	$(BIN)/gen-owl $(SCHEMA) > $(GEN)/domain.owl.ttl 2>/dev/null
	$(BIN)/gen-shacl $(SCHEMA) > $(GEN)/domain.shacl.ttl 2>/dev/null
	$(BIN)/gen-pydantic $(SCHEMA) > $(GEN)/domain_pydantic.py 2>/dev/null
	@echo "Generated: $(GEN)/domain.owl.ttl $(GEN)/domain.shacl.ttl $(GEN)/domain_pydantic.py"

ingest: $(BIN)/python schema
	PCORAG_EXTRACT_MODE=$${PCORAG_EXTRACT_MODE:-deterministic} \
	  $(BIN)/python -m pcorag.ingest --limit $${LIMIT:-10}

query: $(BIN)/python
	PCORAG_EXTRACT_MODE=$${PCORAG_EXTRACT_MODE:-deterministic} \
	  $(BIN)/python -m pcorag.query

reject: $(BIN)/python
	PCORAG_EXTRACT_MODE=$${PCORAG_EXTRACT_MODE:-deterministic} \
	  $(BIN)/pcorag reject

demo: setup
	@echo "==> Proof-Carrying Ontology RAG demo (deterministic extraction; no API key required)"
	PATH="$(CURDIR)/$(BIN):$$PATH" \
	PCORAG_EXTRACT_MODE=$${PCORAG_EXTRACT_MODE:-deterministic} \
	  $(BIN)/pcorag demo --limit $${LIMIT:-3}
	$(BIN)/python -c "from app.viewer import write_static; print(write_static())"
	@echo "Artifacts under artifacts/demo/ ; Phoenix at http://localhost:6006 ; HTML at artifacts/demo/index.html"

eval: $(BIN)/python schema
	PCORAG_EXTRACT_MODE=$${PCORAG_EXTRACT_MODE:-deterministic} \
	  $(BIN)/python evals/run_eval.py

test: $(BIN)/python schema
	PCORAG_EXTRACT_MODE=deterministic $(BIN)/pytest -q

viewer: $(BIN)/python
	$(BIN)/python app/viewer.py

phoenix: $(BIN)/python
	$(BIN)/phoenix serve

clean:
	rm -rf artifacts/schema/generated/domain_pydantic.py $(VENV)
	rm -f $(OO_BIN)
