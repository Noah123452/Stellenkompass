"""Aufbereitung der Stellen (aus stellenkompass/jobs.py der PC-Version übernommen)."""
from __future__ import annotations

import re
import unicodedata

SOURCE_ORDER = ["ba", "arbeitnow"]


def company_for(firma: str, companies: list[dict]) -> dict | None:
    f = firma.lower()
    for c in companies:
        if any(t in f for t in c["include"]) and not any(t in f for t in c.get("exclude", [])):
            return c
    return None


# =========================================================================== Duplikate
_NOISE = re.compile(r"\((?:m|w|d|f|x|div|all genders?)(?:\s*[/|,]\s*(?:m|w|d|f|x|div))*\)|\*|:in\b|/in\b", re.I)
_LEGAL = re.compile(r"\b(gmbh|ag|se|kg|co|ug|mbh|ohg|e\.?v|kgaa|aör|plc|inc|ltd|holding|deutschland|germany|berlin)\b\.?", re.I)


def _norm(text: str) -> str:
    t = unicodedata.normalize("NFKD", text.lower()).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def dedupe_key(j: dict) -> str:
    title = _norm(_NOISE.sub(" ", j["title"]))
    comp = _norm(_LEGAL.sub(" ", j["company"]))
    comp = " ".join(comp.split()[:2])
    city = _norm(j["city"]).split(" ")[0] if j["city"] else ""
    return f"{title}|{comp}|{city}"


def dedupe(jobs: list[dict]) -> list[dict]:
    order = {k: i for i, k in enumerate(SOURCE_ORDER)}
    jobs = sorted(jobs, key=lambda j: order.get(j["source"], 9))
    seen: dict[str, dict] = {}
    for j in jobs:
        k = dedupe_key(j)
        if k in seen:
            first = seen[k]
            if j["source"] != first["source"] and all(a["source"] != j["source"] for a in first.get("also", [])):
                first.setdefault("also", []).append({"source": j["source"], "url": j["url"]})
                first["text"] = (first.get("text") or "") + " " + (j.get("text") or "")
                if not first.get("applyUrl") and j.get("applyUrl"):
                    first["applyUrl"] = j["applyUrl"]
                if first.get("remote") is None and j.get("remote") is not None:
                    first["remote"] = j["remote"]
            continue
        seen[k] = j
    return list(seen.values())


def _salary_text(j: dict) -> str:
    if j.get("salaryText"):
        return j["salaryText"]
    lo, hi = j.get("salaryMin"), j.get("salaryMax")
    f = lambda v: f"{round(v / 1000):d}"
    if lo and hi and round(lo) != round(hi):
        return f"{f(lo)}–{f(hi)} Tsd. €"
    if lo or hi:
        return f"{f(lo or hi)} Tsd. €"
    return ""


def _model(j: dict) -> str:
    text = (j["title"] + " " + (j.get("text") or "")).lower()
    if j.get("remote") or re.search(r"\b(100 ?% remote|fully remote|full remote|vollständig remote)\b", text):
        return "Remote"
    if re.search(r"\b(hybrid|homeoffice|home-office|home office|mobiles arbeiten|mobile arbeit|remote)\b", text):
        return "Hybrid"
    return ""


# =========================================================================== Anzeige zerlegen
_HEAD_BENEFIT = re.compile(r"wir bieten|das bieten wir|was wir bieten|unser angebot|benefits|deine vorteile|ihre vorteile|"
                           r"what we offer|why (join|us)|warum (wir|du|sie)|über uns|wer wir sind|about us|das erwartet dich bei uns|"
                           r"perks|wir freuen uns|kontakt|bewerbung|so geht es weiter", re.I)
_HEAD_TASK = re.compile(r"aufgaben|tätigkeit|das erwartet dich|was dich erwartet|deine rolle|ihre rolle|your role|"
                        r"responsibilit|what you.?ll do|das machst du|dein job|your tasks|stellenbeschreibung", re.I)
_HEAD_MUST = re.compile(r"profil|anforderung|qualifikation|voraussetzung|das bringst du|das bringen sie|was du mitbringst|"
                        r"was sie mitbringen|du bringst|sie bringen|you bring|requirements|qualifications|what you (need|have)|"
                        r"must have|dein background|ihr background|darauf freuen wir uns|was wir erwarten", re.I)


def abschnitte(body: str) -> list[str]:
    """Abschnitt je Zeile der Anzeige: neutral | benefit | task | must."""
    out, section = [], "neutral"
    for line in body.split("\n"):
        s = line.strip(" \t•-–*:·")
        if s and len(s) <= 70 and not s.endswith("."):
            if _HEAD_BENEFIT.search(s):
                section = "benefit"
            elif _HEAD_TASK.search(s):
                section = "task"
            elif _HEAD_MUST.search(s):
                section = "must"
        out.append(section)
    return out
