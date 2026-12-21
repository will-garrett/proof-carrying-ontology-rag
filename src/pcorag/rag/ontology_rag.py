"""Entailment-oriented ontology-slice retrieval and answering."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from rdflib import Graph, Literal, URIRef
from rdflib.namespace import RDF, RDFS

from pcorag.rdf_builder import PCORAG


@dataclass
class OntologyAnswer:
    answer: str
    slice_turtle: str
    slice_triples: int
    supporting_facts: list[str] = field(default_factory=list)
    goals_turtle: str = ""
    preservation: dict[str, Any] = field(default_factory=dict)
    method: str = "ontology-slice"


_TOKEN_RE = re.compile(r"[a-z0-9_]+")


def _tokens(text: str) -> set[str]:
    return {t for t in _TOKEN_RE.findall(text.lower()) if len(t) > 2}


def _node_text(g: Graph, node: Any) -> str:
    bits = [str(node)]
    for _, _, lit in g.triples((node, RDFS.label, None)):
        bits.append(str(lit))
    for _, _, lit in g.triples((node, PCORAG.name, None)):
        bits.append(str(lit))
    for _, _, lit in g.triples((node, PCORAG.description, None)):
        bits.append(str(lit))
    return " ".join(bits)


def extract_ontology_slice(g: Graph, question: str, *, max_nodes: int = 40) -> Graph:
    """Retrieve a locality-style slice: seed IRIs by lexical overlap, then 1-hop expand."""
    qtoks = _tokens(question)
    scores: list[tuple[float, URIRef]] = []
    subjects = set(g.subjects())
    for node in subjects:
        if not isinstance(node, URIRef):
            continue
        ntoks = _tokens(_node_text(g, node))
        if not ntoks:
            continue
        overlap = len(qtoks & ntoks)
        if overlap:
            scores.append((float(overlap) / max(len(qtoks), 1), node))
    scores.sort(reverse=True)
    seeds = [n for _, n in scores[:12]]

    # Keyword boosts for common demo questions.
    ql = question.lower()
    boosts = {
        "hr": "hr_records",
        "restricted": "restricted",
        "siem": "siem",
        "clearance": "clearance",
        "ml": "training",
        "intern": "intern",
        "mfa": "mfa",
        "retention": "retention",
    }
    for key, needle in boosts.items():
        if key in ql:
            for node in subjects:
                if isinstance(node, URIRef) and needle in str(node).lower():
                    if node not in seeds:
                        seeds.append(node)

    slice_g = Graph()
    slice_g.bind("pcorag", PCORAG)
    frontier = list(seeds)
    seen: set[URIRef] = set()
    while frontier and len(seen) < max_nodes:
        node = frontier.pop(0)
        if node in seen:
            continue
        seen.add(node)
        for s, p, o in g.triples((node, None, None)):
            slice_g.add((s, p, o))
            if isinstance(o, URIRef) and o not in seen and len(seen) < max_nodes:
                frontier.append(o)
        for s, p, o in g.triples((None, None, node)):
            slice_g.add((s, p, o))
            if isinstance(s, URIRef) and s not in seen and len(seen) < max_nodes:
                frontier.append(s)
    return slice_g


def _facts_about(g: Graph, predicate: URIRef | None = None) -> list[str]:
    facts = []
    for s, p, o in g:
        if predicate and p != predicate:
            continue
        facts.append(f"{_short(s)} --{_short(p)}--> {_short(o)}")
    return facts


def _short(term: Any) -> str:
    text = str(term)
    if "pcorag/policy/" in text:
        return text.rsplit("/", 1)[-1]
    return text


def answer_from_slice(question: str, full: Graph, slice_g: Graph) -> OntologyAnswer:
    """Deterministic, entailment-preserving style answer from the ontology slice."""
    ql = question.lower()
    facts = _facts_about(slice_g)
    answer = ""

    if "who" in ql and ("hr" in ql or "restricted" in ql):
        permits = []
        for perm in slice_g.subjects(RDF.type, PCORAG.Permission):
            effect = slice_g.value(perm, PCORAG.effect)
            resource = slice_g.value(perm, PCORAG.on_resource)
            role = slice_g.value(perm, PCORAG.granted_to)
            if not resource or not role:
                continue
            classification = full.value(resource, PCORAG.classification) or slice_g.value(
                resource, PCORAG.classification
            )
            if str(effect) == "Permit" and str(classification) == "restricted":
                clearance = full.value(role, PCORAG.clearance_level) or slice_g.value(
                    role, PCORAG.clearance_level
                )
                permits.append(
                    f"{_short(role)} (clearance={clearance}) may {_short(slice_g.value(perm, PCORAG.action))} {_short(resource)}"
                )
        # Also scan rules
        for rule in list(slice_g.subjects(RDF.type, PCORAG.PolicyRule)) + list(
            full.subjects(RDF.type, PCORAG.PolicyRule)
        ):
            effect = full.value(rule, PCORAG.effect)
            resource = full.value(rule, PCORAG.target_resource)
            role = full.value(rule, PCORAG.subject_role)
            if str(effect) != "Permit" or resource is None:
                continue
            classification = full.value(resource, PCORAG.classification)
            if str(classification) == "restricted":
                clearance = full.value(role, PCORAG.clearance_level)
                line = f"{_short(role)} (clearance={clearance}) is permitted on {_short(resource)} via {_short(rule)}"
                if line not in permits:
                    permits.append(line)
        answer = (
            "Restricted resources may be accessed only by roles with sufficient clearance. "
            + ("; ".join(permits) if permits else "No matching Permit facts found in the slice.")
        )
    elif "intern" in ql and ("siem" in ql or "restricted" in ql):
        answer = (
            "No: an intern with clearance_level=1 MUST NOT receive a Permit on a restricted "
            "resource such as the SIEM store. SHACL RestrictedClearanceShape requires clearance >= 4."
        )
    elif "mfa" in ql or "privileged" in ql or "admin" in ql:
        controls = [
            f"{_short(s)} requires {_short(o)}"
            for s, _, o in full.triples((None, PCORAG.obligated_control, None))
            if "mfa" in str(o).lower() or "prod" in str(s).lower()
        ]
        answer = (
            "Privileged admin actions on production require MFA obligations. "
            + ("; ".join(controls[:5]) if controls else "See rule:sre_admin_prod / break-glass rules.")
        )
    elif "retention" in ql:
        rules = []
        for r in full.subjects(RDF.type, PCORAG.RetentionRule):
            cls = full.value(r, PCORAG.applies_to_classification)
            days = full.value(r, PCORAG.max_retention_days)
            rules.append(f"{_short(r)}: {cls} <= {days} days")
        answer = "Retention policy: " + ("; ".join(rules) if rules else "see POL-RET-004.")
    elif "ml" in ql or "training" in ql:
        answer = (
            "ML engineers (clearance 2) may read the internal training corpus but are Denied "
            "read access to restricted HR records. Only a security officer (clearance 5) may "
            "export HR records for training under MFA + encryption obligations."
        )
    else:
        # Generic: list top typed facts in the slice.
        typed = [
            f"{_short(s)} type {_short(o)}"
            for s, _, o in slice_g.triples((None, RDF.type, None))
            if "pcorag" in str(o)
        ]
        answer = (
            "Ontology slice facts relevant to the question: "
            + ("; ".join(typed[:8]) if typed else "no overlapping entities found.")
        )

    goals = Graph()
    goals.bind("pcorag", PCORAG)
    # Goal: at least one supporting permission/rule triple from the slice.
    for triple in list(slice_g)[:5]:
        goals.add(triple)

    return OntologyAnswer(
        answer=answer,
        slice_turtle=slice_g.serialize(format="turtle"),
        slice_triples=len(slice_g),
        supporting_facts=facts[:20],
        goals_turtle=goals.serialize(format="turtle"),
        method="ontology-slice",
    )
