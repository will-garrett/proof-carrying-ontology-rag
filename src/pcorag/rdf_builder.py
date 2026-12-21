"""Convert ExtractionBundle-like dicts into RDF graphs."""

from __future__ import annotations

from typing import Any
from urllib.parse import quote

from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import RDF, RDFS, XSD

PCORAG = Namespace("https://w3id.org/pcorag/policy/")


def _iri(value: str) -> URIRef:
    if value.startswith("http://") or value.startswith("https://"):
        return URIRef(value)
    # Accept curie-like "role:analyst" or bare tokens.
    if ":" in value and not value.startswith("urn:"):
        prefix, local = value.split(":", 1)
        return PCORAG[f"{prefix}/{quote(local, safe='_-.')}"]
    return PCORAG[quote(value, safe="/_-.")]


def _add_named(g: Graph, node: URIRef, type_name: str, obj: dict[str, Any]) -> None:
    g.add((node, RDF.type, PCORAG[type_name]))
    name = obj.get("name") or obj.get("id") or str(node)
    g.add((node, RDFS.label, Literal(name)))
    g.add((node, PCORAG.name, Literal(name)))
    if obj.get("description"):
        g.add((node, PCORAG.description, Literal(obj["description"])))
        g.add((node, RDFS.comment, Literal(obj["description"])))


_DATE_SLOTS = {"effective_date", "expires_on"}
_INT_SLOTS = {
    "clearance_level",
    "required_clearance",
    "retention_days",
    "max_retention_days",
}
_REF_SLOTS = {
    "subject_role",
    "target_resource",
    "granted_to",
    "on_resource",
    "member_of",
    "owner_org",
    "requester",
    "requested_resource",
    "obligated_control",
    "applies_to_rule",
    "banned_for_role",
    "exception_for_rule",
    "approved_by",
    "has_role",
    "contains_rule",
    "governs_resource",
}


def _maybe_ref(g: Graph, subject: URIRef, slot: str, value: Any, type_hint: str | None = None) -> None:
    if value is None:
        return
    if isinstance(value, dict):
        ref = _iri(str(value.get("id") or value.get("name")))
        if type_hint:
            _add_named(g, ref, type_hint, value)
        g.add((subject, PCORAG[slot], ref))
        return
    if isinstance(value, bool):
        g.add((subject, PCORAG[slot], Literal(value, datatype=XSD.boolean)))
        return
    if isinstance(value, int) or slot in _INT_SLOTS:
        g.add((subject, PCORAG[slot], Literal(int(value), datatype=XSD.integer)))
        return
    if isinstance(value, float):
        g.add((subject, PCORAG[slot], Literal(value, datatype=XSD.double)))
        return
    text = str(value)
    if slot in _DATE_SLOTS:
        g.add((subject, PCORAG[slot], Literal(text, datatype=XSD.date)))
        return
    if slot in _REF_SLOTS or (":" in text and not text.startswith("http") and " " not in text):
        # Curies / compact ids → IRIs; plain enums stay literals.
        if slot in _REF_SLOTS or text.split(":", 1)[0] in {
            "doc",
            "rule",
            "role",
            "res",
            "org",
            "actor",
            "perm",
            "control",
            "ret",
            "proh",
            "obl",
            "exc",
        }:
            g.add((subject, PCORAG[slot], _iri(text)))
            return
    g.add((subject, PCORAG[slot], Literal(text)))


def bundle_to_graph(bundle: dict[str, Any]) -> Graph:
    """Materialise an extraction bundle dict as an RDF graph."""
    g = Graph()
    g.bind("pcorag", PCORAG)

    type_map = {
        "organizations": "Organization",
        "controls": "ComplianceControl",
        "roles": "Role",
        "resources": "Resource",
        "actors": "Actor",
        "rules": "PolicyRule",
        "permissions": "Permission",
        "obligations": "Obligation",
        "prohibitions": "Prohibition",
        "retention_rules": "RetentionRule",
        "documents": "PolicyDocument",
    }

    for key, type_name in type_map.items():
        for obj in bundle.get(key) or []:
            node = _iri(str(obj["id"]))
            _add_named(g, node, type_name, obj)
            for slot, value in obj.items():
                if slot in {"id", "name", "description"}:
                    continue
                if isinstance(value, list):
                    for item in value:
                        _maybe_ref(g, node, slot, item)
                else:
                    _maybe_ref(g, node, slot, value)

    return g


def graph_to_turtle(g: Graph) -> str:
    return g.serialize(format="turtle")
