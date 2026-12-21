"""OntoGPT SPIRES extraction with deterministic gold fallback."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml

from pcorag.paths import DOMAIN_YAML, GOLD_EXTRACTIONS


def _has_llm_key() -> bool:
    keys = (
        "OPENAI_API_KEY",
        "ANTHROPIC_API_KEY",
        "GROQ_API_KEY",
        "MISTRAL_API_KEY",
        "AZURE_API_KEY",
        "OPENROUTER_API_KEY",
    )
    return any(os.environ.get(k) for k in keys) or os.environ.get("PCORAG_FORCE_ONTOGPT") == "1"


def gold_path_for(doc_path: Path) -> Path:
    return GOLD_EXTRACTIONS / f"{doc_path.stem}.yaml"


def load_gold(doc_path: Path) -> dict[str, Any]:
    path = gold_path_for(doc_path)
    if not path.exists():
        raise FileNotFoundError(f"No gold extraction for {doc_path.name}: expected {path}")
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"Gold extraction must be a mapping: {path}")
    return data


def extract_with_ontogpt(doc_path: Path, model: str | None = None) -> dict[str, Any]:
    """Run OntoGPT SPIRES against the domain schema when an API key is configured."""
    try:
        from ontogpt.engines.spires_engine import SPIRESEngine
        from ontogpt.io.template_loader import get_template_details
    except ImportError as exc:  # pragma: no cover - optional extra
        raise RuntimeError(
            "ontogpt is not installed. Install with: pip install '.[ontogpt]'"
        ) from exc

    template_details = get_template_details(str(DOMAIN_YAML))
    engine = SPIRESEngine(
        template_details=template_details,
        model=model or os.environ.get("PCORAG_LLM_MODEL", "openai/gpt-4o-mini"),
        recurse=True,
        validate_terms=False,
    )
    text = doc_path.read_text(encoding="utf-8")
    result = engine.extract_from_text(text)
    obj = result.extracted_object
    if obj is None:
        raise RuntimeError(f"OntoGPT returned no extracted_object for {doc_path}")
    if hasattr(obj, "model_dump"):
        return obj.model_dump(exclude_none=True)
    if hasattr(obj, "dict"):
        return obj.dict(exclude_none=True)
    return dict(obj)


def extract_document(doc_path: Path, *, force_mode: str | None = None) -> tuple[dict[str, Any], str]:
    """
    Extract structured facts from a Markdown policy/RFC.

    Returns (bundle_dict, mode) where mode is 'ontogpt' or 'deterministic'.
    """
    mode = force_mode or os.environ.get("PCORAG_EXTRACT_MODE")
    if mode == "deterministic":
        return load_gold(doc_path), "deterministic"
    if mode == "ontogpt" or (mode is None and _has_llm_key()):
        try:
            return extract_with_ontogpt(doc_path), "ontogpt"
        except Exception:
            if mode == "ontogpt":
                raise
            # Fall back cleanly when a key is present but the call fails.
            return load_gold(doc_path), "deterministic"
    return load_gold(doc_path), "deterministic"


def merge_bundles(bundles: list[dict[str, Any]]) -> dict[str, Any]:
    """Merge multiple extraction bundles, de-duplicating by id within each collection."""
    keys = [
        "documents",
        "rules",
        "roles",
        "permissions",
        "resources",
        "organizations",
        "actors",
        "obligations",
        "prohibitions",
        "controls",
        "retention_rules",
    ]
    merged: dict[str, list[dict[str, Any]]] = {k: [] for k in keys}
    seen: dict[str, set[str]] = {k: set() for k in keys}
    for bundle in bundles:
        for key in keys:
            for item in bundle.get(key) or []:
                item_id = str(item.get("id"))
                if item_id in seen[key]:
                    continue
                seen[key].add(item_id)
                merged[key].append(item)
    return merged
