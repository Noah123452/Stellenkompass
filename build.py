"""Holt die Stellen und baut die fertige Webseite in _site/.  Läuft auf GitHub (siehe .github/workflows)."""
from __future__ import annotations

import html
import json
import os
import re
import shutil
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

from stellenkompass import scoring
from stellenkompass.aufbereiten import _model, _salary_text, abschnitte, company_for, dedupe
from stellenkompass.core import SourceError
from stellenkompass.sources import arbeitnow, ba

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "_site"
NAMES = {"ba": ba.NAME, "arbeitnow": arbeitnow.NAME}

_KONTAKT = re.compile(r"@|https?://|www\.|(?:\+49|\b0\d{2,5})[\s/()\-]*\d{3,}|ansprechpartner|telefon|\btel\b", re.I)


def auszug(body: str, limit: int = 420) -> str:
    """Kurzer Auszug (bevorzugt Aufgaben), ohne Kontaktdaten."""
    kinds = abschnitte(body)
    lines = []
    for raw, kind in zip(body.split("\n"), kinds):
        line = re.sub(r"\*\*|__|^#+\s*", "", raw.strip()).strip(" \t•-–*·")
        if len(line) > 25 and not _KONTAKT.search(line):
            lines.append((kind, line))
    pick = [t for k, t in lines if k == "task"] or [t for k, t in lines if k in ("neutral", "must")]
    text = ""
    for t in pick:
        if len(text) + len(t) > limit:
            if not text:
                text = t[:limit].rsplit(" ", 1)[0] + " …"
            break
        text += ("\n" if text else "") + t
    return text


def volltext(body: str) -> str:
    """Ganze Anzeige für die App: Links nur als Text, Zeilen mit Kontaktdaten weggelassen."""
    body = re.sub(r"<br\s*/?>|</(?:p|li|div|h\d)>", "\n", html.unescape(body), flags=re.I)
    body = re.sub(r"</?[a-z][^>\n]*>", "", body, flags=re.I)
    body = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", body)
    zeilen = [z.rstrip() for z in body.split("\n") if not _KONTAKT.search(z)]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(zeilen)).strip()


def text_von(j: dict) -> str:
    return j.get("beschreibung") or ""


def passt(j: dict, regeln: dict) -> bool:
    """Vorauswahl nur am Titel: keine ausgeschlossenen und keine fachfremden Stellen."""
    r = scoring.bewerte(j["title"], "", regeln)
    return r["status"] != "ausgeschlossen" and r["teilpunkte"]["titel"] > 0


def bewertung(j: dict, regeln: dict) -> dict | None:
    """Ergebnis für die App. Ohne Anzeigentext gibt es keine Wertung."""
    if len(text_von(j)) < 80:
        return None
    ort = j["city"] + (" fully remote" if j.get("remote") else "")
    r = scoring.bewerte(j["title"], text_von(j), regeln, ort=ort)
    return {"score": r["score"], "status": r["status"], "teile": r["teilpunkte"], "hits": r["staerken"][:5],
            "miss": r["luecken"][:3], "warn": r["hinweise"]}


def karte(j: dict) -> str:
    """Suchtext für Google Maps: genaue Adresse, sonst Firma und Ort."""
    ort = " ".join(x for x in (j.get("plz"), j["city"]) if x)
    return ", ".join(x for x in (j.get("strasse") or j["company"], ort) if x)


def ausgabe(j: dict, view: str, companies: list[dict], regeln: dict) -> dict:
    comp = company_for(j["company"], companies)
    return {
        "id": f"{j['source']}:{j['sourceId']}", "view": view, "title": j["title"], "company": j["company"],
        "companyId": comp["id"] if comp else None,
        "place": " · ".join(p for p in [j["city"], j.get("district") or ""] if p),
        "geo": [round(j["lat"], 3), round(j["lon"], 3)] if j.get("lat") and j.get("lon") else None,
        "karte": karte(j), "remote": bool(j.get("remote")), "salary": _salary_text(j), "posted": j.get("posted"), "model": _model({**j, "text": text_von(j)}),
        "source": NAMES[j["source"]], "url": j["url"], "applyUrl": j.get("applyUrl") or "",
        "careerUrl": comp["careerUrl"] if comp else "", "text": auszug(text_von(j)),
        "r": bewertung(j, regeln),
    }


def vorherige(datei: str = "jobs.json") -> dict:
    """Zuletzt veröffentlichter Stand – Ersatz, falls eine Quelle gerade ausfällt."""
    url = os.environ.get("SEITE", "").rstrip("/")
    if not url:
        return {}
    try:
        with urllib.request.urlopen(url + "/" + datei, timeout=20) as r:
            return json.load(r)
    except Exception:  # noqa: BLE001 – beim ersten Lauf gibt es noch nichts
        return {}


def main() -> None:
    cfg = json.loads((ROOT / "konfig.json").read_text(encoding="utf-8"))
    regeln = scoring.lade_profil()
    ort, km, firmen = cfg["ort"], int(cfg["umkreis"]), cfg["konzerne"]
    fehler: list[str] = []
    wunsch: list[dict] = []
    alt_firmen: set[str] = set()

    def firma(c: dict):
        try:
            res = ba.search(was=c["query"], wo=ort, umkreis=c.get("umkreis", km), pages=5)
            return c, [j for j in res if company_for(j["company"], [c])], None
        except SourceError as e:
            return c, [], e

    with ThreadPoolExecutor(max_workers=4) as ex:
        for c, mine, e in ex.map(firma, firmen):
            wunsch += mine
            if e:
                fehler.append(f"{c['name']}: {e}")
                alt_firmen.add(c["id"])
            else:
                print(f"{c['name']}: {len(mine)}, davon passende Titel: {sum(passt(j, regeln) for j in mine)}")

    entdecken: list[dict] = []
    alt_entdecken = False
    ent = cfg.get("entdecken") or {}

    def suche(quelle, was: str):
        try:
            return quelle, was, quelle.search(was=was, wo=ort, umkreis=km, pages=2, tage=ent.get("tage") or None), None
        except SourceError as e:
            return quelle, was, [], e

    begriffe = ent.get("suchbegriffe", [])
    with ThreadPoolExecutor(max_workers=4) as ex:
        ergebnisse = list(ex.map(lambda w: suche(ba, w), begriffe))
    ergebnisse += [suche(arbeitnow, w) for w in begriffe]  # lädt nur einmal, danach aus dem Zwischenspeicher
    for quelle, was, res, e in ergebnisse:
        entdecken += res
        if e:
            fehler.append(f"{quelle.NAME} („{was}“): {e}")
            alt_entdecken = True
        else:
            print(f"Entdecken „{was}“ / {quelle.NAME}: {len(res)}")

    wunsch = [j for j in dedupe(wunsch) if passt(j, regeln)]
    ids = {j["sourceId"] for j in wunsch}
    entdecken = [j for j in dedupe(entdecken) if j["sourceId"] not in ids and passt(j, regeln)]
    ba.enrich(wunsch, limit=600, workers=4)
    ba.enrich(entdecken, limit=1500, workers=4)

    jobs = [ausgabe(j, "wunsch", firmen, regeln) for j in wunsch] + [ausgabe(j, "entdecken", firmen, regeln) for j in entdecken]
    texte = {f"{j['source']}:{j['sourceId']}": volltext(text_von(j)) for j in wunsch + entdecken}
    if fehler:
        alte_texte = vorherige("texte.json")
        neu = {j["id"] for j in jobs}
        for j in vorherige().get("jobs", []):
            if j["id"] not in neu and passt(j, regeln) and (j["companyId"] in alt_firmen if j["view"] == "wunsch" else alt_entdecken):
                jobs.append(j)
                texte[j["id"]] = alte_texte.get(j["id"], "")
    for f in fehler:
        print("::warning::" + f)
    if not jobs:
        sys.exit("Keine einzige Stelle erhalten – die bisherige Seite bleibt online.")

    jobs.sort(key=lambda j: j["posted"] or "", reverse=True)
    data = {"stand": datetime.now(timezone.utc).isoformat(timespec="seconds"), "ort": ort, "orte": cfg["orte"], "fehler": fehler,
            "konzerne": [{"id": c["id"], "name": c["name"], "url": c["careerUrl"]} for c in firmen],
            "jobs": jobs}
    shutil.copytree(ROOT / "web", OUT, dirs_exist_ok=True)
    (OUT / "jobs.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    (OUT / "texte.json").write_text(json.dumps(texte, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{len(jobs)} Stellen → {OUT}")


if __name__ == "__main__":
    main()
