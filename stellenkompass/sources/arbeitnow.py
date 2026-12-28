"""Arbeitnow – freie öffentliche Job-Board-API (ohne Schlüssel).

https://www.arbeitnow.com/blog/job-board-api – liefert die neuesten Stellen
(je Seite 300), ohne serverseitige Suche; gefiltert wird hier lokal.
"""
from __future__ import annotations

import datetime as dt
import html
import re

from ..core import fetch_json

NAME = "Arbeitnow"
KEY = "arbeitnow"
URL = "https://www.arbeitnow.com/api/job-board-api"
_BLOCK = re.compile(r"</(?:p|li|h\d|div|ul|ol)>|<br\s*/?>", re.I)
_TAG = re.compile(r"<[^>]+>")


def _all(pages: int = 3) -> list[dict]:
    out: list[dict] = []
    for p in range(1, pages + 1):
        data = fetch_json(f"{URL}?page={p}", ttl=3600)
        out.extend(data.get("data") or [])
        if not (data.get("links") or {}).get("next"):
            break
    return out


def normalize(j: dict) -> dict:
    created = j.get("created_at")
    posted = dt.datetime.fromtimestamp(created, dt.UTC).date().isoformat() if isinstance(created, (int, float)) else None
    desc = _TAG.sub(" ", _BLOCK.sub("\n", html.unescape(j.get("description") or "")))
    return {
        "source": KEY,
        "sourceId": j.get("slug") or "",
        "title": j.get("title") or "",
        "company": j.get("company_name") or "",
        "city": j.get("location") or "",
        "district": "",
        "plz": "",
        "lat": None,
        "lon": None,
        "distanceKm": None,
        "salaryMin": None,
        "salaryMax": None,
        "posted": posted,
        "url": j.get("url") or "",
        "applyUrl": j.get("url") or "",
        "remote": bool(j.get("remote")),
        "beschreibung": desc,
        "text": " ".join([" ".join(j.get("tags") or []), " ".join(j.get("job_types") or []), desc]),
    }


def search(was: str = "", wo: str = "Berlin", **_: object) -> list[dict]:
    words = [w.lower() for w in re.split(r"\s+", was.strip()) if w]
    place = wo.strip().lower()
    out = []
    for raw in _all():
        j = normalize(raw)
        if place and place not in j["city"].lower() and not j["remote"]:
            continue
        title = j["title"].lower()
        if words and not (all(w in title for w in words) or " ".join(words) in j["text"].lower()):
            continue
        out.append(j)
    return out
