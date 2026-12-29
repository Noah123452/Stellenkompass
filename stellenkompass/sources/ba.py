"""Bundesagentur für Arbeit – Jobsuche-API (öffentlich, frei nutzbar).

Doku: https://jobsuche.api.bund.dev/  – Liste unter /pc/v6/jobs, Details unter /pc/v4/jobdetails.
"""
from __future__ import annotations

import base64
import urllib.parse
from concurrent.futures import ThreadPoolExecutor

from ..core import fetch_json, read_json, write_json, SourceError

NAME = "Bundesagentur für Arbeit"
KEY = "ba"
BASE = "https://rest.arbeitsagentur.de/jobboerse/jobsuche-service"
HEADERS = {"X-API-Key": "jobboerse-jobsuche"}
PAGE_SIZE = 100


def _salary(j: dict) -> tuple[float | None, float | None]:
    lo, hi = j.get("gehaltsspanneVon"), j.get("gehaltsspanneBis")
    if j.get("verguetungsangabe") not in (None, "JAHRESGEHALT"):
        # Monats-/Stundenlöhne nicht als Jahresgehalt ausgeben
        return None, None
    return lo, hi


def normalize(j: dict) -> dict:
    loc = (j.get("stellenlokationen") or [{}])[0]
    adr = loc.get("adresse") or {}
    ref = j.get("referenznummer") or j.get("refnr") or ""
    lo, hi = _salary(j)
    berufe = j.get("alleBerufe") or []
    return {
        "source": KEY,
        "sourceId": ref,
        "title": j.get("stellenangebotsTitel") or j.get("titel") or "",
        "company": j.get("firma") or j.get("arbeitgeber") or "",
        "city": adr.get("ort") or "",
        "district": adr.get("ortsteil") or "",
        "plz": adr.get("plz") or "",
        "lat": loc.get("breite"),
        "lon": loc.get("laenge"),
        "distanceKm": j.get("entfernung"),
        "salaryMin": lo,
        "salaryMax": hi,
        "posted": j.get("datumErsteVeroeffentlichung") or (j.get("veroeffentlichungszeitraum") or {}).get("von"),
        "url": f"https://www.arbeitsagentur.de/jobsuche/jobdetail/{urllib.parse.quote(ref)}" if ref else "",
        "applyUrl": "",
        "remote": None,
        "text": " ".join([j.get("hauptberuf") or "", *berufe]),
    }


# Stellenarten der BA: 1 = Arbeit, 34 = Praktikum/Trainee/Werkstudent (Praktika fallen später über den Titel raus)


def _search_art(art: int, was: str, wo: str, umkreis: int, pages: int, tage: int | None) -> list[dict]:
    out: list[dict] = []
    for page in range(1, pages + 1):
        params = {"angebotsart": art, "size": PAGE_SIZE, "page": page}
        if was:
            params["was"] = was
        if wo:
            params["wo"] = wo
            params["umkreis"] = umkreis
        if tage:
            params["veroeffentlichtseit"] = tage
        data = fetch_json(f"{BASE}/pc/v6/jobs?" + urllib.parse.urlencode(params), headers=HEADERS)
        items = data.get("ergebnisliste") or data.get("stellenangebote") or []
        for j in items:
            out.append(normalize(j))
        total = data.get("maxErgebnisse") or 0
        if len(items) < PAGE_SIZE or page * PAGE_SIZE >= int(total):
            break
    return out


def search(was: str = "", wo: str = "Berlin", umkreis: int = 25, pages: int = 1,
           tage: int | None = None, arten: tuple[int, ...] = (1, 34)) -> list[dict]:
    """Fragt alle gewünschten Stellenarten ab (Trainee und Praktikum höchstens 1 Seite)."""
    out: list[dict] = []
    for art in arten:
        out.extend(_search_art(art, was, wo, umkreis, pages if art == 1 else 1, tage))
    return out


# --------------------------------------------------------------------------- Details (mit Festplatten-Cache)
_DETAILS_FILE = "ba_details_cache.json"
_details_mem: dict[str, dict] | None = None


def _details_store() -> dict[str, dict]:
    global _details_mem
    if _details_mem is None:
        _details_mem = read_json(_DETAILS_FILE, {})
    return _details_mem


def details(ref: str) -> dict:
    store = _details_store()
    if ref in store and "address" in store[ref]:
        return store[ref]
    enc = base64.b64encode(ref.encode()).decode()
    d = fetch_json(f"{BASE}/pc/v4/jobdetails/{enc}", headers=HEADERS, ttl=86400)
    ext = d.get("externeUrl") or ""
    # allianzpartnerUrl zeigt meist nur auf die Startseite einer Partnerbörse – nicht verwenden
    if ext and not ext.lower().startswith(("http://", "https://")):
        ext = "https://" + ext
    if ext:
        parts = urllib.parse.urlsplit(ext)
        segs = [x for x in parts.path.split("/") if x]
        if len(segs) <= 1 and not parts.query:
            ext = ""  # nur Startseite/Jobbörse, keine konkrete Stelle
    loc = ((d.get("stellenlokationen") or [{}])[0].get("adresse")) or {}
    info = {
        "description": d.get("stellenangebotsBeschreibung") or "",
        "externalUrl": ext,
        "address": {"strasse": loc.get("strasse") or "", "plz": loc.get("plz") or "", "ort": loc.get("ort") or ""},
    }
    store[ref] = info
    return info


def save_details_cache() -> None:
    if _details_mem is not None:
        # nur die letzten 3000 behalten
        items = list(_details_mem.items())[-3000:]
        write_json(_DETAILS_FILE, dict(items))


def enrich(jobs: list[dict], limit: int = 150, workers: int = 6) -> None:
    """Lädt Stellenbeschreibungen nach (für Skill-Abgleich) – mit Cache."""
    todo = [j for j in jobs if j["source"] == KEY][:limit]

    def one(j: dict) -> None:
        try:
            info = details(j["sourceId"])
        except SourceError:
            return
        j["beschreibung"] = info["description"]
        j["strasse"] = info["address"]["strasse"]
        j["plz"] = j.get("plz") or info["address"]["plz"]
        if info["externalUrl"]:
            j["applyUrl"] = info["externalUrl"]

    with ThreadPoolExecutor(max_workers=workers) as ex:
        list(ex.map(one, todo))
    save_details_cache()
