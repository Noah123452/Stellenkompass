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
    return [z for z in re.split(r"\n|(?<=[.;!?])\s+(?=\w)|(?<=[.;!?])-\s", text) if z.strip()]


def _titel(titel, p):
    gruppe = max((g for g in p["titel"] if eins_von(g["begriffe"], titel)),
                 key=lambda g: (g.get("vorrang", False), g["punkte"]), default=None)
    punkte = gruppe["punkte"] if gruppe else 0
    for a in p["titel_anpassung"]:
        if eins_von(a["begriffe"], titel):
            punkte += a["punkte"]
    return max(0, min(p["gewichtung"]["titel_max"], punkte)), gruppe or {}


_ERSTE = re.compile(r"\berste[nrs]?\s+(?:[\w-]+,?\s+){0,3}?[\w-]*erfahrung|\b(?:initial|first)\s+(?:[\w-]+\s+){0,3}?experience")
_PRAKTIKA = re.compile(r"praktik(?:um|a)|werkstud|internship|working student|abschlussarbeit")
_WUNSCH_DAVOR = re.compile(r"(?:idealerweise|ideally|gerne|wünschenswert|optional|im idealfall|bestenfalls)[^,;:]{0,45}$")
_WUNSCH_DANACH = re.compile(r"^[^,;]*?(?:von vorteil|wünschenswert|ein plus|a plus|nice to have|preferred|kein muss|not required)")
_ERSTE_DAVOR = re.compile(r"\b(?:erste[nrs]?|initial|first)\s+(?:[\w-]+,?\s+){0,3}\(?$")
# Eindeutig nur ein Ersatz für das Studium, z. B. "alternativ mehrjährige Erfahrung"
_ALTERNATIV = re.compile(r"alternativ|(?:akademische|abschluss)[^.;]*kann durch|basierend auf|(?:oder|bzw\.?|beziehungsweise)\s+(?!(?:eine[rn]?\s+)?(?:vergleichbar|gleichwertig|ähnlich))(?:[\w-]+,?\s+){0,4}(?:ausbildung|techniker\w*|meister\w*)\s+(?:mit|und)\b[^,;]{0,25}$|(?:beziehungsweise|bzw\.)\s*$")
# Mehrdeutig, z. B. "Studium oder vergleichbare Qualifikation mit relevanter Erfahrung"
_VERGLEICHBAR = re.compile(r"(?:vergleichbare|gleichwertige|ähnliche)[nr]?\s+(?:[\w-]+\s+)?(?:qualifikation|ausbildung|abschluss)")
_GEHALT = re.compile(r"(?:abhängig von|je nach|depending on|based on)[^,;]{0,30}$")
_EIGENWERBUNG = re.compile(r"\b(?:unser(?:e[nrsm]?)?|our)\s+(?:(?!team)[\w-]+\s+){0,3}$|\b(?:seit|wir haben|wir verfügen|wir blicken|wir bieten|we have|we offer|blickt)\b[^.;]{0,40}$")
_JAHRE = re.compile(r"(\d{1,2})\s*(?:\+|(?:-|bis|to)\s*\d{1,2})?\s*\+?\s*(?:jahr|year)")


def _erfahrung(text, p):
    """Punkte für das Erfahrungslevel und, falls verlangt, die Textstelle mit mehrjähriger Erfahrung."""
    e = p["erfahrungslevel"]
    m = e["mehrjaehrig"]
    wort = "|".join(re.escape(w) for w in sorted(m["woerter"], key=len, reverse=True))
    fest = "|".join(re.escape(w) for w in m["feste_begriffe"])
    fordern = re.compile(rf"\b(?:{wort})[a-z]*\W+(?:(?!kenntnis|wissen|knowledge)[\w/.-]+,?\s+){{0,5}}?[\w-]*(?:erfahrung|experience|berufspraxis)|\b(?:{fest})")
    jahre, stelle = [], None
    erste = bool(_ERSTE.search(text))
    text_glatt = re.sub(r"\*\*|__", "", text)
    # Manche Anzeigen brechen mitten im Satz um: "Mehrjährige<Umbruch>Berufserfahrung"
    text_glatt = re.sub(rf"(\b(?:{wort}|jahre?|years?)[a-z]*)\s*\n\s*(?=\w)", r"\1 ", text_glatt)
    for z in _zeilen(text_glatt):
        z = re.sub(r"\b(" + "|".join(ZAHLWORT) + r")(?=\s+(?:jahr|year))", lambda t: str(ZAHLWORT[t.group(1)]), z)
        funde = [(t, None) for t in fordern.finditer(z)]
        if re.search(r"erfahrung|experience|berufspraxis", z):
            funde += [(t, int(t.group(1))) for t in _JAHRE.finditer(z)]
        for t, zahl in funde:
            davor, danach = z[:t.start()], z[t.end():]
            if any(r.search(davor) for r in (_EIGENWERBUNG, _WUNSCH_DAVOR, _ERSTE_DAVOR, _ALTERNATIV, _GEHALT)):
                continue
            if _WUNSCH_DANACH.search(danach) or (erste and _VERGLEICHBAR.search(davor)):
                continue
            if zahl is not None:
                jahre.append(zahl)
                if zahl < m["ab_jahren"]:
                    continue
            elif _PRAKTIKA.search(z):
                continue
            stelle = stelle or z.strip(" \t•-–*·")
    nach_jahren = next(s["punkte"] for s in e["nach_mindestjahren"] if min(jahre) <= s["bis_jahre"]) if jahre else None
    if stelle:
        return min(m["punkte"], m["punkte"] if nach_jahren is None else nach_jahren), stelle
    werte = [nach_jahren] if jahre else []
    if erste or eins_von(e["einstieg"]["begriffe"], text):
        werte.append(e["einstieg"]["punkte"])
    return (sum(werte) / len(werte) if werte else e["keine_angabe_punkte"]), None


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
    erf_pkt, viel_erfahrung = _erfahrung(voll, p)
    ort_pkt = max((o["punkte"] for o in p["ort"] if eins_von(o["begriffe"], ort_text)), default=p["ort_sonst_punkte"])
    br_pkt = max((b["punkte"] for b in p["branche"] if eins_von(b["begriffe"], voll)), default=p["branche_sonst_punkte"])
    luecken = _luecken(voll, p)
    abzug = min(g["luecken_abzug_max"], sum(x["abzug"] for x in luecken))
    rahmen = [r for r in p["rahmenbedingungen"] if eins_von(r["begriffe"], voll)]
    rahmen_pkt = sum(r["punkte"] for r in rahmen)

    score = round(max(0, min(100, titel_pkt + faehig_pkt + erf_pkt + ort_pkt + br_pkt - abzug + rahmen_pkt)))
    hinweise = [f"{r['name']}: {r['hinweis']}" for r in rahmen]
    if viel_erfahrung:
        score = min(score, p["erfahrungslevel"]["mehrjaehrig"]["hoechstwertung"])
        hinweise.insert(0, "Verlangt viel Berufserfahrung")
    return {
        "score": score,
        "status": next(a["status"] for a in p["ampel"] if score >= a["ab"]),
        "titelgruppe": gruppe.get("gruppe"),
        "teilpunkte": {"titel": titel_pkt, "faehigkeiten": round(faehig_pkt, 1), "erfahrungslevel": round(erf_pkt, 1),
                       "ort": ort_pkt, "branche": br_pkt, "luecken": -abzug, "rahmen": rahmen_pkt},
        "staerken": [f["name"] for f in sorted(treffer, key=lambda f: -f["punkte"])],
        "luecken": [x["name"] for x in luecken],
        "hinweise": hinweise,
        "viel_erfahrung": viel_erfahrung,
    }
