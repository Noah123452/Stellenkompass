"""Gemeinsame Helfer: Konfiguration (.env), HTTP mit Cache, JSON-Ablage."""
from __future__ import annotations

import json
import os
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
DATA.mkdir(exist_ok=True)

USER_AGENT = "Stellenkompass/0.1 (lokaler persoenlicher Job-Tracker)"


# --------------------------------------------------------------------------- .env
def load_env() -> dict[str, str]:
    env: dict[str, str] = {}
    path = ROOT / ".env"
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            env[k.strip()] = v.strip().strip('"').strip("'")
    # echte Umgebungsvariablen haben Vorrang
    for k in list(env) + ["ADZUNA_APP_ID", "ADZUNA_APP_KEY", "JOOBLE_API_KEY", "PORT"]:
        if os.environ.get(k):
            env[k] = os.environ[k]
    return env


ENV = load_env()


# --------------------------------------------------------------------------- HTTP
_cache: dict[str, tuple[float, Any]] = {}
_cache_lock = threading.Lock()


class SourceError(Exception):
    pass


def fetch_json(url: str, *, headers: dict | None = None, body: dict | None = None,
               ttl: int = 900, timeout: int = 25) -> Any:
    """Holt JSON, mit In-Memory-Cache (ttl Sekunden)."""
    key = url + (json.dumps(body, sort_keys=True) if body is not None else "")
    now = time.time()
    with _cache_lock:
        hit = _cache.get(key)
        if hit and now - hit[0] < ttl:
            return hit[1]
    h = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    h.update(headers or {})
    data = None
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        h["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            payload = json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise SourceError(f"HTTP {e.code}") from e
    except (urllib.error.URLError, TimeoutError) as e:
        raise SourceError(f"nicht erreichbar ({getattr(e, 'reason', e)})") from e
    except json.JSONDecodeError as e:
        raise SourceError("ungültige Antwort") from e
    with _cache_lock:
        _cache[key] = (now, payload)
    return payload


def clear_cache() -> None:
    with _cache_lock:
        _cache.clear()


# --------------------------------------------------------------------------- JSON-Ablage
_file_lock = threading.Lock()


def read_json(name: str, default: Any) -> Any:
    path = DATA / name
    with _file_lock:
        if not path.exists():
            return default
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return default


def write_json(name: str, value: Any) -> None:
    path = DATA / name
    tmp = path.with_suffix(path.suffix + ".tmp")
    with _file_lock:
        tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(path)
