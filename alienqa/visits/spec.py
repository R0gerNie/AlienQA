"""Explicit study inputs. No target knowledge, scripts or model settings in personas."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from urllib.parse import urlsplit

FIELDS = ("name", "role", "context", "knowledge", "unknowns", "intent",
          "preferences", "trust", "readiness", "stop_when", "language", "terms")
DEFAULTS = {"browser": "chrome", "max_actions": 12, "max_seconds": 600, "max_calls": 32}
LIMITS = {"max_actions": (1, 80), "max_seconds": (10, 7200), "max_calls": (1, 500),
          "width": (320, 2048), "height": (320, 1600)}


def digest(data) -> str:
    if not isinstance(data, bytes):
        data = json.dumps(data, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()
    return hashlib.sha256(data).hexdigest()


def _text(value, field, limit=1200, required=False):
    if not isinstance(value, str) or len(value) > limit or "\0" in value or (required and not value.strip()):
        raise ValueError(f"Invalid {field} (max {limit})")
    return value.strip()


def _number(data, key, default):
    value = data.get(key, default)
    low, high = LIMITS[key]
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f"{key}: {low}–{high}")
    return value


def persona(data):
    if not isinstance(data, dict) or set(data) - set(FIELDS) - {"width", "height"}:
        raise ValueError("Invalid persona fields")
    out = {key: _text(data.get(key, ""), key, 80 if key in {"name", "language"} else 1200,
                      required=key == "name") for key in FIELDS}
    if not any(out[k] for k in ("role", "context", "intent")):
        raise ValueError("Add a role, context or intent")
    if len(out["terms"].splitlines()) > 12 or any(len(t) > 100 for t in out["terms"].splitlines()):
        raise ValueError("Use at most 12 sample search terms of up to 100 characters each")
    return dict(out, width=_number(data, "width", 1366), height=_number(data, "height", 900))


def study(data):
    if (not isinstance(data, dict) or set(data) - set(DEFAULTS) -
            {"schema_version", "title", "target", "fragment", "personas"} or
            type(data.get("schema_version")) is not int or data["schema_version"] != 1):
        raise ValueError("Expected a version 1 study")
    rows = data.get("personas")
    if not isinstance(rows, list) or not 1 <= len(rows) <= 12:
        raise ValueError("Choose 1–12 personas")
    profiles = [persona(row) for row in rows]
    if len({p["name"].casefold() for p in profiles}) != len(profiles):
        raise ValueError("Use a distinct name for each persona")
    target = _text(data.get("target"), "target", 2048, True)
    # Imported configurations cannot authorize protocols or extra data sources.
    if not Path(target).is_absolute():
        parsed = urlsplit(target)
        if (parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.username is not None
                or parsed.password is not None or parsed.fragment or "\\" in target or
                any(c.isspace() for c in target)):
            raise ValueError("Use an absolute HTML path or an HTTP(S) test URL without credentials or fragment")
        _ = parsed.port
    elif Path(target).suffix.lower() not in (".htm", ".html"):
        raise ValueError("Choose a standalone HTML file")
    fragment = _text(data.get("fragment", ""), "fragment", 500).lstrip("#")
    if any(c in fragment for c in "\r\n"):
        raise ValueError("Invalid start fragment")
    browser = data.get("browser", "chrome")
    if browser not in ("chrome", "chromium"):
        raise ValueError("Invalid browser")
    return dict(schema_version=1, title=_text(data.get("title"), "title", 100, True),
                target=target, fragment=fragment, personas=profiles, browser=browser,
                **{k: _number(data, k, DEFAULTS[k]) for k in ("max_actions", "max_seconds", "max_calls")})


def read_document(target):
    """Read exactly one self-contained document, once for the entire batch."""
    path = Path(target)
    if not path.is_absolute():
        return None
    if not path.is_file() or path.stat().st_size > 32 * 1024 * 1024:
        raise ValueError("Choose an existing HTML file of up to 32 MiB")
    with path.open("rb") as handle:
        data = handle.read(32 * 1024 * 1024 + 1)
    if not data or len(data) > 32 * 1024 * 1024:
        raise ValueError("Empty or oversized HTML file")
    return data
