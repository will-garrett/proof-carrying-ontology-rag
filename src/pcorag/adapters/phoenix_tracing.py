"""Arize Phoenix OpenTelemetry setup and helpers."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import httpx

_TRACER_PROVIDER = None
_PHOENIX_PROC: subprocess.Popen | None = None


def phoenix_endpoint() -> str:
    return os.environ.get("PHOENIX_COLLECTOR_ENDPOINT", "http://localhost:6006")


def ensure_phoenix(wait_seconds: float = 30.0) -> dict[str, Any]:
    """Start a local Phoenix server if one is not already reachable."""
    global _PHOENIX_PROC
    base = phoenix_endpoint().rstrip("/")
    try:
        r = httpx.get(base, timeout=2.0)
        if r.status_code < 500:
            return {"status": "already_running", "url": base}
    except Exception:
        pass

    env = os.environ.copy()
    env.setdefault("PHOENIX_PORT", "6006")
    # Prefer the phoenix CLI next to the active interpreter (venv), then PATH.
    candidate = Path(sys.executable).resolve().parent / "phoenix"
    phoenix_bin = str(candidate) if candidate.exists() else shutil.which("phoenix")
    if phoenix_bin is None:
        cmd = [sys.executable, "-m", "phoenix.server.main", "serve"]
    else:
        cmd = [phoenix_bin, "serve"]
    # Leave Phoenix running after the demo so traces remain inspectable at :6006.
    _PHOENIX_PROC = subprocess.Popen(
        cmd,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        env=env,
        start_new_session=True,
    )

    deadline = time.time() + wait_seconds
    while time.time() < deadline:
        try:
            r = httpx.get(base, timeout=1.0)
            if r.status_code < 500:
                return {"status": "started", "url": base, "pid": _PHOENIX_PROC.pid}
        except Exception:
            time.sleep(0.5)
    return {"status": "timeout", "url": base, "pid": _PHOENIX_PROC.pid if _PHOENIX_PROC else None}


def register_tracer(project_name: str = "pcorag-demo"):
    """Register Phoenix OTEL tracer provider."""
    global _TRACER_PROVIDER
    os.environ.setdefault("PHOENIX_COLLECTOR_ENDPOINT", phoenix_endpoint())
    os.environ.setdefault("PHOENIX_PROJECT", project_name)
    from phoenix.otel import register

    endpoint = phoenix_endpoint().rstrip("/") + "/v1/traces"
    _TRACER_PROVIDER = register(
        project_name=project_name,
        endpoint=endpoint,
        protocol="http/protobuf",
        batch=False,
        verbose=False,
    )
    return _TRACER_PROVIDER


def get_tracer(name: str = "pcorag"):
    if _TRACER_PROVIDER is None:
        register_tracer()
    assert _TRACER_PROVIDER is not None
    return _TRACER_PROVIDER.get_tracer(name)


def force_flush(timeout_millis: int = 5000) -> None:
    if _TRACER_PROVIDER is not None:
        _TRACER_PROVIDER.force_flush(timeout_millis)
