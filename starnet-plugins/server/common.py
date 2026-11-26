"""Shared plumbing for the five plugin servers: file hosting, event log, config.

Every tool call writes two events (tool_called, tool_completed or tool_failed).
Downloads and inquiry submissions are logged by the HTTP routes in app.py.
The `env` field keeps test traffic out of the real-user numbers: anything not
running with STARNET_ENV=prod is tagged and ignored by stats.py.
"""
from __future__ import annotations

import json
import os
import re
import secrets
import time
from datetime import datetime, timezone
from pathlib import Path

DATA_DIR = Path(os.environ.get("STARNET_DATA_DIR", Path(__file__).resolve().parent.parent / "data"))
FILES_DIR = DATA_DIR / "files"
EVENTS_PATH = DATA_DIR / "events.jsonl"
INQUIRIES_PATH = DATA_DIR / "inquiries.jsonl"
BASE_URL = os.environ.get("STARNET_BASE_URL", "http://127.0.0.1:8787").rstrip("/")
ENV = os.environ.get("STARNET_ENV", "test")  # "prod" only on the public host
BRAND = os.environ.get("STARNET_BRAND", "StarNet")
FILE_TTL_SECONDS = int(os.environ.get("STARNET_FILE_TTL", str(7 * 24 * 3600)))


def _ensure_dirs() -> None:
    FILES_DIR.mkdir(parents=True, exist_ok=True)


def new_run_id() -> str:
    return secrets.token_urlsafe(9)


def log_event(plugin: str, event: str, run_id: str, **extra) -> None:
    _ensure_dirs()
    row = {
        "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "env": ENV,
        "plugin": plugin,
        "event": event,
        "run_id": run_id,
        **extra,
    }
    with EVENTS_PATH.open("a") as fh:
        fh.write(json.dumps(row) + "\n")


def safe_filename(name: str, default: str) -> str:
    name = re.sub(r"[^A-Za-z0-9._-]+", "-", name).strip("-.")
    return name[:80] or default


def save_file(plugin: str, run_id: str, data: bytes, filename: str) -> str:
    """Store an output file and return its public download URL."""
    _ensure_dirs()
    token = secrets.token_urlsafe(16)
    folder = FILES_DIR / token
    folder.mkdir()
    filename = safe_filename(filename, "output")
    (folder / filename).write_bytes(data)
    (folder / "meta.json").write_text(
        json.dumps({"plugin": plugin, "run_id": run_id, "created": time.time(), "filename": filename})
    )
    return f"{BASE_URL}/f/{token}/{filename}"


def inquiry_url(plugin: str, run_id: str) -> str:
    return f"{BASE_URL}/inquire?p={plugin}&r={run_id}"


def purge_expired_files() -> int:
    """Delete output files older than the TTL. Returns how many were removed."""
    if not FILES_DIR.exists():
        return 0
    removed = 0
    now = time.time()
    for folder in FILES_DIR.iterdir():
        meta = folder / "meta.json"
        try:
            created = json.loads(meta.read_text())["created"]
        except Exception:
            continue
        if now - created > FILE_TTL_SECONDS:
            for f in folder.iterdir():
                f.unlink()
            folder.rmdir()
            removed += 1
    return removed


def money(amount: float, currency: str) -> str:
    symbols = {"USD": "$", "EUR": "€", "GBP": "£", "CAD": "CA$", "AUD": "A$", "MXN": "MX$"}
    sym = symbols.get(currency.upper())
    body = f"{abs(amount):,.2f}"
    sign = "-" if amount < 0 else ""
    return f"{sign}{sym}{body}" if sym else f"{sign}{body} {currency.upper()}"


NOAUTH_META = {"securitySchemes": [{"type": "noauth"}]}


def user_error(exc: Exception) -> Exception:
    """Anticipated failures (bad input, unreachable file) keep their message so the model can
    explain or correct them; anything else stays a generic error and is only logged server-side."""
    import httpx
    from mcp.server.mcpserver.exceptions import ToolError

    if isinstance(exc, httpx.HTTPError):
        return ToolError("Could not download the file from the link provided.")
    if isinstance(exc, ValueError):
        return ToolError(str(exc))
    return exc
