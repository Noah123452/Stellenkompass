"""Bewertet eine Stellenanzeige nach den Regeln in scoring.json (0 bis 100 Punkte)."""
import json
import re
from pathlib import Path


def lade_profil(pfad=None):
    pfad = Path(pfad) if pfad else Path(__file__).resolve().parent.parent / "scoring.json"
    return json.loads(pfad.read_text(encoding="utf-8"))


def normalisiere(text):
    t = text.lower().replace("\u00a0", " ").replace("\u00ad", "")
    t = re.sub(r"[\u2010-\u2015]", "-", t)
    t = re.sub(r"\((?:[mwfdxi]|div|all genders)(?:\s*[/|,]\s*(?:[mwfdxi]|div))*\)", " ", t)
    t = re.sub(r"(?<=\w)(?:[:*_]|/-?)in(?:nen)?\b", "", t)
    t = re.sub(r"(?<=\w)\(in(?:nen)?\)", "", t)
    return re.sub(r"[ \t]+", " ", t)


ZAHLWORT = {"zwei": 2, "drei": 3, "vier": 4, "fünf": 5, "sechs": 6, "sieben": 7, "acht": 8, "zehn": 10,
            "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "ten": 10}


def trifft(begriff, text):
    b = begriff.lower()
    if b.startswith("*"):
        return b[1:] in text
    ende = r"(?!\w)" if len(b) <= 4 or b.endswith((" i", "intern", "spark")) else ""
    return re.search(r"(?<!\w)" + re.escape(b) + ende, text) is not None


def eins_von(begriffe, text):
    return next((b.lstrip("*") for b in begriffe if trifft(b, text)), None)


def _zeilen(text):
    return [z for z in re.split(r"\n|(?<=[.;!?])\s+(?=\w)", text) if z.strip()]


def _titel(titel, p):
    gruppe = max((g for g in p["titel"] if eins_von(g["begriffe"], titel)),
                 key=lambda g: (g.get("vorrang", False), g["punkte"]), default=None)
    punkte = gruppe["punkte"] if gruppe else 0
    for a in p["titel_anpassung"]:
        if eins_von(a["begriffe"], titel):
            punkte += a["punkte"]
    return max(0, min(p["gewichtung"]["titel_max"], punkte)), gruppe or {}


def _erfahrung(text, p):
    e = p["erfahrungslevel"]
    jahre = []
    for z in _zeilen(text):
        if not re.search(r"erfahrung|experience", z):
            continue
        z = re.sub(r"\b(" + "|".join(ZAHLWORT) + r")(?=\s+(?:jahr|year))", lambda m: str(ZAHLWORT[m.group(1)]), z)
        for m in re.finditer(r"(\d{1,2})\s*(?:\+|-\s*\d{1,2}|bis\s+\d{1,2})?\s*\+?\s*(?:jahr|year)", z):
            jahre.append(int(m.group(1)))
    werte = []
    if eins_von(e["einstieg"]["begriffe"], text):
        werte.append(e["einstieg"]["punkte"])
    if jahre:
        werte.append(next(s["punkte"] for s in e["nach_mindestjahren"] if min(jahre) <= s["bis_jahre"]))
    werte = [sum(werte) / len(werte)] if werte else []
    if eins_von(e["mehrjaehrig"]["begriffe"], text):
        werte.append(e["mehrjaehrig"]["punkte"])
    return min(werte) if werte else e["keine_angabe_punkte"]


def _luecken(text, p):
    l, zeilen, gefunden = p["luecken"], _zeilen(text), []
    for eintrag in l["liste"]:
        faktoren = []
        for z in zeilen:
            if eins_von(eintrag["begriffe"], z):
                if eins_von(l["faktor_optional"]["begriffe"], z):
                    faktoren.append(l["faktor_optional"]["faktor"])
                elif eins_von(l["faktor_streng"]["begriffe"], z):
                    faktoren.append(l["faktor_streng"]["faktor"])
                else:
                    faktoren.append(1)
        if faktoren:
            gefunden.append({"name": eintrag["name"], "abzug": eintrag["abzug"] * max(faktoren)})
    return sorted(gefunden, key=lambda x: -x["abzug"])


def bewerte(titel, text, p, ort=None):
    """ort: Arbeitsort aus der Jobbörse. Ohne Angabe wird der Ort im Anzeigentext gesucht."""
    g = p["gewichtung"]
    t, voll = normalisiere(titel), normalisiere(titel + "\n" + text)
    for marke in p["text_abschneiden_ab"]:
        voll = voll.split(marke)[0]
    ort_text = normalisiere(ort) if ort else voll

    grund = eins_von(p["ausschluss_im_titel"], t)
    if grund:
        return {"score": 0, "status": "ausgeschlossen", "grund": f"'{grund}' im Titel"}

    titel_pkt, gruppe = _titel(t, p)
    treffer = [f for f in p["faehigkeiten"] if eins_von(f["begriffe"], voll)]
    kern = gruppe.get("kernfaehigkeiten", [])
    roh = sum(f["punkte"] * f["faktor"] * (g["kernfaehigkeiten_faktor"] if f["name"] in kern else 1)
              for f in treffer)
    faehig_pkt = g["faehigkeiten_max"] * min(1, roh / g["faehigkeiten_punkte_fuer_volle_wertung"])
    faehig_pkt = max(faehig_pkt, gruppe.get("faehigkeiten_mindestens", 0))
    erf_pkt = _erfahrung(voll, p)
    ort_pkt = max((o["punkte"] for o in p["ort"] if eins_von(o["begriffe"], ort_text)), default=p["ort_sonst_punkte"])
    br_pkt = max((b["punkte"] for b in p["branche"] if eins_von(b["begriffe"], voll)), default=p["branche_sonst_punkte"])
    luecken = _luecken(voll, p)
    abzug = min(g["luecken_abzug_max"], sum(x["abzug"] for x in luecken))
    rahmen = [r for r in p["rahmenbedingungen"] if eins_von(r["begriffe"], voll)]
    rahmen_pkt = sum(r["punkte"] for r in rahmen)

    score = round(max(0, min(100, titel_pkt + faehig_pkt + erf_pkt + ort_pkt + br_pkt - abzug + rahmen_pkt)))
    return {
        "score": score,
        "status": next(a["status"] for a in p["ampel"] if score >= a["ab"]),
        "titelgruppe": gruppe.get("gruppe"),
        "teilpunkte": {"titel": titel_pkt, "faehigkeiten": round(faehig_pkt, 1), "erfahrungslevel": round(erf_pkt, 1),
                       "ort": ort_pkt, "branche": br_pkt, "luecken": -abzug, "rahmen": rahmen_pkt},
        "staerken": [f["name"] for f in sorted(treffer, key=lambda f: -f["punkte"])],
        "luecken": [x["name"] for x in luecken],
        "hinweise": [f"{r['name']}: {r['hinweis']}" for r in rahmen],
    }
