"""Repository path helpers."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCHEMA_DIR = ROOT / "schema"
GENERATED_DIR = SCHEMA_DIR / "generated"
DOMAIN_YAML = SCHEMA_DIR / "domain.yaml"
SHAPES_EXTRA = SCHEMA_DIR / "shapes_extra.ttl"
TBOX_TTL = SCHEMA_DIR / "tbox.ttl"
SAMPLE_DOCS = ROOT / "data" / "sample_docs"
FIXTURES = ROOT / "data" / "fixtures"
ARTIFACTS = ROOT / "artifacts"
STORE_DIR = ARTIFACTS / "store"
CERT_DIR = ARTIFACTS / "certificates"
DEMO_DIR = ARTIFACTS / "demo"
TOOLS_BIN = ROOT / "tools" / "bin"
OO_BINARY = TOOLS_BIN / "open-ontologies"
GOLD_EXTRACTIONS = ROOT / "data" / "gold_extractions"
EVALS_DIR = ROOT / "evals"


def ensure_artifact_dirs() -> None:
    for path in (ARTIFACTS, STORE_DIR, CERT_DIR, DEMO_DIR, GENERATED_DIR, TOOLS_BIN):
        path.mkdir(parents=True, exist_ok=True)
