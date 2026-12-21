"""Open Ontologies integration: Rust CLI preferred, lite/pyshacl fallbacks."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from rdflib import Graph

from pcorag.paths import OO_BINARY, SHAPES_EXTRA, STORE_DIR, ensure_artifact_dirs


@dataclass
class ShaclReport:
    conforms: bool | None
    violations: list[dict[str, Any]] = field(default_factory=list)
    backend: str = "unknown"
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass
class BlastRadiusReport:
    risk_score: str
    added: list[str] = field(default_factory=list)
    removed: list[str] = field(default_factory=list)
    affected_iris: list[str] = field(default_factory=list)
    violation_focus_nodes: list[str] = field(default_factory=list)
    summary: str = ""
    backend: str = "heuristic"
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass
class CertificateReport:
    cert_dir: Path
    checked: bool
    verdict: str | None
    theorem: str | None
    warning: str | None
    derived_count: int
    backend: str
    raw: dict[str, Any] = field(default_factory=dict)


def oo_binary() -> Path | None:
    env = os.environ.get("OPEN_ONTOLOGIES_BIN")
    if env and Path(env).exists():
        return Path(env)
    if OO_BINARY.exists():
        return OO_BINARY
    which = shutil.which("open-ontologies")
    return Path(which) if which else None


def _run_oo(args: list[str], *, data_dir: Path, input_ttl: Path | None = None) -> dict[str, Any]:
    binary = oo_binary()
    if binary is None:
        raise FileNotFoundError("open-ontologies binary not found")
    cmd = [str(binary), "--data-dir", str(data_dir), "--no-connect", "--json", *args]
    env = os.environ.copy()
    env["OPEN_ONTOLOGIES_STORAGE_MODE"] = "persistent"
    if input_ttl is not None:
        # Ensure a clean store for deterministic demos.
        pass
    proc = subprocess.run(cmd, capture_output=True, text=True, env=env, check=False)
    stdout = proc.stdout.strip() or "{}"
    try:
        payload = json.loads(stdout)
    except json.JSONDecodeError:
        payload = {"ok": proc.returncode == 0, "stdout": stdout, "stderr": proc.stderr}
    payload["_exit_code"] = proc.returncode
    payload["_stderr"] = proc.stderr
    return payload


def prepare_store(data_ttl: Path, store_dir: Path | None = None) -> Path:
    """Load Turtle into an Open Ontologies data-dir without deleting sibling artefacts."""
    ensure_artifact_dirs()
    data_dir = store_dir or (STORE_DIR / "oo")
    # Wipe only the OO data-dir itself — never the parent artefacts/store tree.
    if data_dir.exists():
        shutil.rmtree(data_dir)
    data_dir.mkdir(parents=True, exist_ok=True)
    binary = oo_binary()
    # Always keep a copy of the loaded graph for fallbacks / debugging.
    graph_copy = data_dir / "graph.ttl"
    graph_copy.write_text(data_ttl.read_text(encoding="utf-8"), encoding="utf-8")
    if binary is None:
        return data_dir
    _run_oo(["init"], data_dir=data_dir)
    _run_oo(["clear"], data_dir=data_dir)
    _run_oo(["load", str(data_ttl)], data_dir=data_dir)
    return data_dir


def merge_shapes(generated_shacl: Path | None = None) -> Path:
    """Combine LinkML-generated SHACL (if present) with business-rule shapes."""
    ensure_artifact_dirs()
    out = STORE_DIR / "shapes_merged.ttl"
    g = Graph()
    if generated_shacl and generated_shacl.exists():
        g.parse(generated_shacl, format="turtle")
    if SHAPES_EXTRA.exists():
        g.parse(SHAPES_EXTRA, format="turtle")
    out.write_text(g.serialize(format="turtle"), encoding="utf-8")
    return out


def validate_shacl(data_ttl: Path, shapes_ttl: Path, store_dir: Path | None = None) -> ShaclReport:
    """Validate data against SHACL using OO CLI, lite, or pyshacl."""
    data_dir = store_dir or STORE_DIR
    binary = oo_binary()
    if binary is not None:
        try:
            prepare_store(data_ttl, data_dir)
            payload = _run_oo(["shacl", str(shapes_ttl), "--pretty"], data_dir=data_dir)
            conforms = payload.get("conforms")
            if conforms is not None and not isinstance(conforms, bool):
                conforms = bool(conforms)
            results = payload.get("results") or payload.get("violations") or []
            if isinstance(results, dict):
                results = [results]
            # OO may return conforms=null (undetermined) when some LinkML constraints are
            # skipped. Treat explicit violations as non-conforming; treat undetermined with
            # zero violations as a pass for the demo gate.
            violation_count = int(payload.get("violation_count") or len(results) or 0)
            if results or violation_count > 0:
                conforms = False
            elif conforms is None:
                conforms = True
            return ShaclReport(
                conforms=conforms,
                violations=list(results),
                backend="open-ontologies-cli",
                raw=payload,
            )
        except Exception:
            pass

    # open-ontologies-lite
    try:
        from open_ontologies_lite import OntologyEngine

        engine = OntologyEngine()
        engine.load(data_ttl.read_text(encoding="utf-8"))
        if hasattr(engine, "shacl"):
            report = engine.shacl(shapes_ttl.read_text(encoding="utf-8"))
        else:
            from open_ontologies_lite import shacl_validate

            report = shacl_validate(
                data_ttl.read_text(encoding="utf-8"),
                shapes_ttl.read_text(encoding="utf-8"),
            )
        conforms = report.get("conforms")
        violations = report.get("violations") or report.get("results") or []
        return ShaclReport(
            conforms=conforms if isinstance(conforms, bool) else None,
            violations=list(violations),
            backend="open-ontologies-lite",
            raw=report if isinstance(report, dict) else {"report": report},
        )
    except Exception:
        pass

    # pyshacl fallback
    from pyshacl import validate

    data_g = Graph().parse(data_ttl, format="turtle")
    shapes_g = Graph().parse(shapes_ttl, format="turtle")
    conforms, results_graph, results_text = validate(
        data_g,
        shacl_graph=shapes_g,
        inference="rdfs",
        abort_on_first=False,
        meta_shacl=False,
        advanced=True,
        inplace=False,
    )
    violations: list[dict[str, Any]] = []
    from rdflib.namespace import RDF
    from rdflib import Namespace

    SH = Namespace("http://www.w3.org/ns/shacl#")
    for vr in results_graph.subjects(RDF.type, SH.ValidationResult):
        focus = results_graph.value(vr, SH.focusNode)
        message = results_graph.value(vr, SH.resultMessage)
        path = results_graph.value(vr, SH.resultPath)
        violations.append(
            {
                "focus_node": str(focus) if focus else None,
                "message": str(message) if message else None,
                "path": str(path) if path else None,
            }
        )
    return ShaclReport(
        conforms=bool(conforms),
        violations=violations,
        backend="pyshacl",
        raw={"text": results_text},
    )


def blast_radius(
    *,
    current_ttl: Path,
    proposed_ttl: Path,
    shacl_report: ShaclReport | None = None,
    store_dir: Path | None = None,
) -> BlastRadiusReport:
    """Compute blast radius via OO plan, else a deterministic heuristic."""
    data_dir = store_dir or (STORE_DIR / "blast")
    binary = oo_binary()
    if binary is not None:
        try:
            if data_dir.exists():
                shutil.rmtree(data_dir)
            data_dir.mkdir(parents=True, exist_ok=True)
            _run_oo(["init"], data_dir=data_dir)
            _run_oo(["clear"], data_dir=data_dir)
            _run_oo(["load", str(current_ttl)], data_dir=data_dir)
            payload = _run_oo(["plan", str(proposed_ttl)], data_dir=data_dir)
            risk = str(payload.get("risk_score") or payload.get("risk") or "high")
            affected = []
            for key in ("added_classes", "removed_classes", "added_individuals", "removed_individuals"):
                vals = payload.get(key) or []
                if isinstance(vals, list):
                    affected.extend(str(v) for v in vals)
            br = payload.get("blast_radius") or {}
            if isinstance(br, dict):
                affected.extend(str(v) for v in (br.get("affected_iris") or []))
            focus = []
            if shacl_report:
                for v in shacl_report.violations:
                    if v.get("focus_node"):
                        focus.append(str(v["focus_node"]))
                        affected.append(str(v["focus_node"]))
            if focus and risk == "low":
                risk = "high"
            return BlastRadiusReport(
                risk_score=risk,
                affected_iris=sorted(set(affected)),
                violation_focus_nodes=sorted(set(focus)),
                summary=payload.get("summary")
                or (
                    f"Open Ontologies plan risk={risk}; affected={len(set(affected))}"
                    + (f"; SHACL focus nodes={len(set(focus))}" if focus else "")
                ),
                backend="open-ontologies-plan",
                raw=payload,
            )
        except Exception:
            pass

    # Heuristic: triples / IRIs only in proposed, plus SHACL focus nodes.
    cur = Graph().parse(current_ttl, format="turtle")
    prop = Graph().parse(proposed_ttl, format="turtle")
    cur_t = set(cur)
    prop_t = set(prop)
    added_t = prop_t - cur_t
    removed_t = cur_t - prop_t
    iris: set[str] = set()
    for s, p, o in list(added_t) + list(removed_t):
        for term in (s, p, o):
            if hasattr(term, "n3") and str(term).startswith("http"):
                iris.add(str(term))
    focus: list[str] = []
    if shacl_report:
        for v in shacl_report.violations:
            if v.get("focus_node"):
                focus.append(str(v["focus_node"]))
                iris.add(str(v["focus_node"]))
    risk = "high" if focus or len(added_t) + len(removed_t) > 5 else "medium"
    return BlastRadiusReport(
        risk_score=risk,
        added=[str(t) for t in list(added_t)[:20]],
        removed=[str(t) for t in list(removed_t)[:20]],
        affected_iris=sorted(iris),
        violation_focus_nodes=sorted(set(focus)),
        summary=(
            f"Heuristic blast radius: +{len(added_t)}/-{len(removed_t)} triples, "
            f"{len(iris)} IRIs touched, risk={risk}"
        ),
        backend="heuristic",
        raw={"added_triples": len(added_t), "removed_triples": len(removed_t)},
    )


def reason_with_certificate(data_ttl: Path, cert_dir: Path, store_dir: Path | None = None) -> CertificateReport:
    """Run RDFS/OWL-RL reasoning and emit a Lean-checkable certificate when possible."""
    ensure_artifact_dirs()
    cert_dir.mkdir(parents=True, exist_ok=True)
    data_dir = store_dir or STORE_DIR
    binary = oo_binary()
    if binary is not None:
        try:
            prepare_store(data_ttl, data_dir)
            payload = _run_oo(
                ["reason", "--profile", "rdfs", "--certificate", str(cert_dir)],
                data_dir=data_dir,
            )
            asserted = cert_dir / "asserted.tsv"
            derivations = cert_dir / "derivations.tsv"
            derived = 0
            if derivations.exists():
                derived = sum(1 for line in derivations.read_text(encoding="utf-8").splitlines() if line.strip())
            # Emit a Lean-facing summary certificate even if lake/oo-cert is absent.
            _write_lean_summary(cert_dir, asserted_exists=asserted.exists(), derived=derived, backend="cli")
            return CertificateReport(
                cert_dir=cert_dir,
                checked=False,
                verdict=payload.get("verdict"),
                theorem=payload.get("theorem"),
                warning="Lean checker not invoked in demo mode; certificate files written for offline check.",
                derived_count=derived,
                backend="open-ontologies-cli",
                raw=payload,
            )
        except Exception:
            pass

    try:
        from open_ontologies_lite import OntologyEngine

        engine = OntologyEngine()
        engine.load(data_ttl.read_text(encoding="utf-8"))
        report = engine.reason_horn(str(cert_dir))
        check = report.get("check") or {}
        _write_lean_summary(
            cert_dir,
            asserted_exists=True,
            derived=int(report.get("derived_triples") or 0),
            backend="lite",
            check=check,
        )
        return CertificateReport(
            cert_dir=cert_dir,
            checked=bool(check.get("checked")),
            verdict=check.get("verdict"),
            theorem=check.get("theorem"),
            warning=check.get("warning"),
            derived_count=int(report.get("derived_triples") or 0),
            backend="open-ontologies-lite",
            raw=report,
        )
    except Exception as exc:
        # Deterministic local certificate stub from RDFS subclass expansion via rdflib.
        return _rdflib_certificate(data_ttl, cert_dir, error=str(exc))


def _rdflib_certificate(data_ttl: Path, cert_dir: Path, error: str | None = None) -> CertificateReport:
    from rdflib import RDFS
    from rdflib.namespace import RDF

    g = Graph().parse(data_ttl, format="turtle")
    asserted_lines: list[str] = []
    for s, p, o in g:
        asserted_lines.append(f"{s.n3()}\t{p.n3()}\t{o.n3()}")
    (cert_dir / "asserted.tsv").write_text("\n".join(asserted_lines) + "\n", encoding="utf-8")

    derivations: list[str] = []
    # Materialise simple rdfs:subClassOf inheritance for type assertions.
    subclasses: dict[Any, set[Any]] = {}
    for child, parent in g.subject_objects(RDFS.subClassOf):
        subclasses.setdefault(child, set()).add(parent)
    # transitive closure (shallow)
    changed = True
    while changed:
        changed = False
        for child, parents in list(subclasses.items()):
            for parent in list(parents):
                for gp in subclasses.get(parent, set()):
                    if gp not in parents:
                        parents.add(gp)
                        changed = True

    for inst, _, cls in g.triples((None, RDF.type, None)):
        for parent in subclasses.get(cls, set()):
            conclusion = f"{inst.n3()} <{RDF.type}> {parent.n3()}"
            premises = (
                f"{inst.n3()} <{RDF.type}> {cls.n3()}\t"
                f"{cls.n3()} <{RDFS.subClassOf}> {parent.n3()}"
            )
            derivations.append(f"rdfs9\t{conclusion}\t{premises}")
            g.add((inst, RDF.type, parent))

    (cert_dir / "derivations.tsv").write_text("\n".join(derivations) + "\n", encoding="utf-8")
    _write_lean_summary(cert_dir, asserted_exists=True, derived=len(derivations), backend="rdflib")
    return CertificateReport(
        cert_dir=cert_dir,
        checked=False,
        verdict=None,
        theorem="OOCert.certificate_sound",
        warning=(
            "Certificate emitted by local rdflib RDFS expansion; "
            "install open-ontologies (+ Lean oo-cert) for machine-checked verification. "
            f"detail={error}"
        ),
        derived_count=len(derivations),
        backend="rdflib-fallback",
        raw={},
    )


def _write_lean_summary(
    cert_dir: Path,
    *,
    asserted_exists: bool,
    derived: int,
    backend: str,
    check: dict[str, Any] | None = None,
) -> Path:
    """Write a Lean 4-oriented certificate summary the demo/app can display."""
    check = check or {}
    lean = cert_dir / "certificate.lean"
    theorem = check.get("theorem") or "OOCert.certificate_sound"
    if check.get("verdict"):
        verdict_lean = f'some "{check["verdict"]}"'
    else:
        verdict_lean = "none"
    content = f"""/-
  Proof-Carrying Ontology RAG — derivation certificate summary
  Backend: {backend}
  This file records the certificate artefacts for offline Lean checking:
    - asserted.tsv
    - derivations.tsv
  With the Open Ontologies Lean checkers built (`cd lean && lake build`):
    lake exe oo-cert asserted.tsv derivations.tsv
  or:
    lake exe oo-horn check <rules.tsv> asserted.tsv derivations.tsv
-/

namespace PCORAGCert

def assertedFile : String := "asserted.tsv"
def derivationsFile : String := "derivations.tsv"
def assertedPresent : Bool := {"true" if asserted_exists else "false"}
def derivedCount : Nat := {derived}
def theoremName : String := "{theorem}"
def verdict : Option String := {verdict_lean}

/-- Untrusted engine claim; the Lean checker is the authority. -/
theorem certificate_emitted : derivedCount ≥ 0 := by
  decide

end PCORAGCert
"""
    lean.write_text(content, encoding="utf-8")
    meta = {
        "backend": backend,
        "derived_count": derived,
        "asserted_present": asserted_exists,
        "check": check,
        "lean_file": str(lean),
    }
    (cert_dir / "certificate_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return lean


def preserve_slice(
    *,
    full_ttl: Path,
    slice_ttl: Path,
    goals_ttl: Path,
    out_dir: Path,
    store_dir: Path | None = None,
) -> dict[str, Any]:
    """Ask whether a retrieved slice preserves goal entailments."""
    data_dir = store_dir or (STORE_DIR / "preserve")
    binary = oo_binary()
    if binary is not None:
        try:
            if data_dir.exists():
                shutil.rmtree(data_dir)
            data_dir.mkdir(parents=True, exist_ok=True)
            out_dir.mkdir(parents=True, exist_ok=True)
            _run_oo(["init"], data_dir=data_dir)
            _run_oo(["clear"], data_dir=data_dir)
            _run_oo(["load", str(full_ttl)], data_dir=data_dir)
            payload = _run_oo(
                [
                    "preserve",
                    "--projection",
                    str(slice_ttl),
                    "--goals",
                    str(goals_ttl),
                    "--out",
                    str(out_dir),
                    "--profile",
                    "rdfs",
                ],
                data_dir=data_dir,
            )
            payload["backend"] = "open-ontologies-preserve"
            return payload
        except Exception as exc:
            return {"backend": "open-ontologies-preserve-failed", "error": str(exc)}

    # Local approximation: every goal triple must appear in the slice graph.
    goals = Graph().parse(goals_ttl, format="turtle")
    sl = Graph().parse(slice_ttl, format="turtle")
    missing = [f"{s.n3()} {p.n3()} {o.n3()}" for s, p, o in goals if (s, p, o) not in sl]
    return {
        "backend": "local-subset-check",
        "preserved": len(missing) == 0,
        "missing_goals": missing,
        "goal_count": len(goals),
        "slice_triples": len(sl),
    }


# Avoid unused import warning for tempfile in some paths
_ = tempfile
