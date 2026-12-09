#!/usr/bin/env python3
"""Holt die öffentlichen Termine des Gemeindekalenders aus ChurchTools und schreibt termine.json.

Datenschutz: Es werden nur Datum, Zeit, Titel, Untertitel und Ort übernommen.
Interne Termine (isInternal) und alle anderen Felder bleiben draußen.
"""
import json, re, sys, urllib.request, urllib.parse
from datetime import datetime, date, timedelta, timezone
from zoneinfo import ZoneInfo

CT_BASE = "https://edstreet.church.tools"
CALENDAR_IDS = [7]                 # 7 = Gemeindekalender
RANGE_END_FIXED = date(2027, 11, 30)
FALLBACK_MONTHS_DAYS = 183
HEARTBEAT_DAYS = 6                 # Stand mindestens so oft erneuern (hält den Zeitplan aktiv)
TZ = ZoneInfo("Europe/Berlin")
OUT = "termine.json"

def clean(v, n=200):
    if not isinstance(v, str):
        return ""
    v = re.sub(r"[\x00-\x08\x0B\x0C\x0E-\x1F\x7F]", "", v).strip()
    return v[:n]

def place(addr):
    if not isinstance(addr, dict):
        return ""
    name = clean(addr.get("name"), 120)
    street = clean(addr.get("street"), 120)
    add = clean(addr.get("addition"), 80)
    if street and add:
        street += ", " + add
    if name.lower().startswith("christliche gemeinde"):
        name = ""
    if name and street:
        return name + ", " + street
    return name or street

def parse(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(TZ) if s.endswith("Z") or "+" in s[10:] \
        else datetime.fromisoformat(s).replace(tzinfo=timezone.utc).astimezone(TZ)

def transform(raw):
    items, seen = [], set()
    for e in raw.get("data", []):
        if not isinstance(e, dict):
            continue
        base = e.get("base") or (e.get("appointment") or {}).get("base")
        calc = e.get("calculated") or (e.get("appointment") or {}).get("calculated")
        if not isinstance(base, dict) or not isinstance(calc, dict):
            continue
        if base.get("isInternal"):
            continue
        if int((base.get("calendar") or {}).get("id") or 0) not in CALENDAR_IDS:
            continue
        title = clean(base.get("title"), 120)
        if not title or not calc.get("startDate"):
            continue
        try:
            start = parse(calc["startDate"])
            end = parse(calc["endDate"]) if calc.get("endDate") else start
        except ValueError:
            continue
        allday = bool(base.get("allDay"))
        it = {
            "datum": start.strftime("%Y-%m-%d"),
            "zeit": "" if allday else start.strftime("%H:%M"),
            "ende": "" if allday else end.strftime("%H:%M"),
            "ganztags": allday,
            "titel": title,
            "untertitel": clean(base.get("subtitle"), 200),
            "ort": place(base.get("address")),
        }
        key = (it["datum"], it["zeit"], it["titel"])
        if key in seen:
            continue
        seen.add(key)
        items.append(it)
    items.sort(key=lambda a: a["datum"] + " " + a["zeit"])
    return items

def main():
    now = datetime.now(TZ)
    today = now.date()
    end = RANGE_END_FIXED if RANGE_END_FIXED >= today else today + timedelta(days=FALLBACK_MONTHS_DAYS)
    q = "".join("calendar_ids[]=%d&" % i for i in CALENDAR_IDS)
    url = "%s/api/calendars/appointments?%sfrom=%s&to=%s" % (CT_BASE, q, today.isoformat(), end.isoformat())
    req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "cg-luedenscheid-termine"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            raw = json.load(r)
    except Exception as ex:
        print("ChurchTools nicht erreichbar:", ex); return 1
    if not isinstance(raw, dict) or not isinstance(raw.get("data"), list):
        print("Antwort unbrauchbar"); return 1
    items = transform(raw)
    if not items:
        print("Keine Termine erhalten - bestehende Datei bleibt unverändert"); return 1

    try:
        old = json.load(open(OUT, encoding="utf-8"))
    except Exception:
        old = {}
    if old.get("termine") == items:
        try:
            age = now - datetime.fromisoformat(old.get("stand", "2000-01-01T00:00:00+01:00"))
        except ValueError:
            age = timedelta(days=99)
        if age < timedelta(days=HEARTBEAT_DAYS):
            print("Keine Änderung"); return 0
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        json.dump({"stand": now.isoformat(timespec="seconds"), "termine": items}, f, ensure_ascii=False, separators=(",", ":"))
    print("termine.json geschrieben:", len(items), "Termine")
    return 0

if __name__ == "__main__":
    sys.exit(main())
