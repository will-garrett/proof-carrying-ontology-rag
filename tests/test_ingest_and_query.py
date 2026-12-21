from __future__ import annotations

from pcorag.ingest import ingest_documents, ingest_violation_fixture, list_sample_docs
from pcorag.paths import CERT_DIR, DEMO_DIR, STORE_DIR
from pcorag.query import DEFAULT_QUESTION, run_query


def test_ingest_three_docs_passes_shacl(tmp_path, monkeypatch):
    result = ingest_documents(list_sample_docs(limit=3), reject_on_fail=False)
    assert result["triple_count"] > 0
    assert (STORE_DIR / "knowledge.ttl").exists()
    # Corpus itself should conform (no intern/restricted grant).
    assert result["shacl"]["conforms"] is True
    assert result["accepted"] is True


def test_violation_fixture_rejected_with_blast_radius():
    # Ensure baseline exists.
    ingest_documents(list_sample_docs(limit=3), reject_on_fail=False)
    result = ingest_violation_fixture()
    assert result["rejected"] is True
    assert result["shacl"]["conforms"] is False
    assert result["blast_radius"]["risk_score"]
    assert (DEMO_DIR / "violation_report.json").exists()


def test_query_emits_lean_certificate_and_both_channels():
    ingest_documents(list_sample_docs(limit=3), reject_on_fail=False)
    result = run_query(DEFAULT_QUESTION, enable_phoenix=False)
    assert "clearance" in result["ontology_rag"]["answer"].lower() or "hr" in result["ontology_rag"]["answer"].lower()
    assert result["vector_rag"]["answer"]
    lean = result["lean_certificate"]
    assert lean["derived_count"] >= 0
    assert (CERT_DIR / "query" / "certificate.lean").exists()
    assert "PCORAGCert" in lean["lean_source"]
