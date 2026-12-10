#!/usr/bin/env python3
"""Holt die Prediger der Gottesdienste aus ChurchTools und schreibt prediger.json.

Braucht einen Lese-Zugang (Login-Token) im GitHub-Secret CT_TOKEN.
Ohne Token oder bei Fehlern bleibt prediger.json unveraendert.
Es werden nur Datum und Name des Predigers uebernommen.
"""
import json, os, re, sys, urllib.request
from datetime import date

CT_BASE = "https://edstreet.church.tools"
PREDIGER_SERVICE_ID = 1
END = "2027-12-31"
OUT = "prediger.json"

def name_of(s):
    n = s.get("name")
    if isinstance(n, str) and n.strip():
        return re.sub(r"[\x00-\x1F\x7F]", "", n).strip()[:80]
    p = s.get("person")
    if isinstance(p, dict):
        da = p.get("domainAttributes") or {}
        full = ((da.get("firstName") or "") + " " + (da.get("lastName") or "")).strip()
        return (full or p.get("title") or "")[:80]
    return ""

def main():
    token = os.environ.get("CT_TOKEN", "").strip()
    if not token:
        print("Kein CT_TOKEN gesetzt - prediger.json bleibt unveraendert"); return 0
    url = "%s/api/events?from=%s&to=%s&include=eventServices" % (CT_BASE, date.today().isoformat(), END)
    req = urllib.request.Request(url, headers={"Accept": "application/json", "Authorization": "Login " + token,
                                               "User-Agent": "cg-luedenscheid-prediger"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            raw = json.load(r)
    except Exception as ex:
        print("ChurchTools nicht erreichbar:", ex); return 0
    data = raw.get("data") if isinstance(raw, dict) else None
    if not isinstance(data, list) or not data:
        print("Antwort unbrauchbar - bleibt unveraendert"); return 0
    out = {}
    for e in data:
        if not str(e.get("name", "")).lower().startswith("gottesdienst"):
            continue
        for s in e.get("eventServices") or []:
            if s.get("serviceId") == PREDIGER_SERVICE_ID:
                n = name_of(s)
                if n:
                    out[str(e.get("startDate", ""))[:10]] = n
                break
    try:
        old = json.load(open(OUT, encoding="utf-8"))
    except Exception:
        old = {}
    if not out and old:
        print("Keine Prediger erhalten (Rechte?) - bleibt unveraendert"); return 0
    # Vergangene Eintraege der alten Datei behalten
    today = date.today().isoformat()
    merged = {k: v for k, v in old.items() if k < today}
    merged.update(out)
    if merged == old:
        print("Keine Aenderung"); return 0
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        json.dump(dict(sorted(merged.items())), f, ensure_ascii=False, indent=1)
    print("prediger.json geschrieben:", len(out), "Prediger")
    return 0

if __name__ == "__main__":
    sys.exit(main())
