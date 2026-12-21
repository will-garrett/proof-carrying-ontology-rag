from __future__ import annotations

from pathlib import Path

import yaml
from linkml_runtime.utils.schemaview import SchemaView
from rdflib import Graph

from pcorag.paths import DOMAIN_YAML, GOLD_EXTRACTIONS, SAMPLE_DOCS
from pcorag.rdf_builder import bundle_to_graph


def test_domain_schema_loads_and_has_core_classes():
    view = SchemaView(str(DOMAIN_YAML))
    names = set(view.all_classes())
    for required in {
        "PolicyDocument",
        "PolicyRule",
        "Role",
        "Permission",
        "Resource",
        "ExtractionBundle",
    }:
        assert required in names


def test_sample_docs_and_gold_align():
    docs = sorted(SAMPLE_DOCS.glob("*.md"))
    assert len(docs) >= 10
    for doc in docs:
        gold = GOLD_EXTRACTIONS / f"{doc.stem}.yaml"
        assert gold.exists(), f"missing gold for {doc.name}"
        data = yaml.safe_load(gold.read_text(encoding="utf-8"))
        assert isinstance(data, dict)


def test_bundle_to_graph_emits_triples():
    data = yaml.safe_load((GOLD_EXTRACTIONS / "01_access_control_baseline.yaml").read_text())
    g = bundle_to_graph(data)
    assert len(g) > 10
    ttl = g.serialize(format="turtle")
    assert "pcorag" in ttl
    Graph().parse(data=ttl, format="turtle")
