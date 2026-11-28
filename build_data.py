#!/usr/bin/env python3
"""Cockpit Cochin — génère les données du tableau de bord (web + ESP32).

Sources (lecture seule) :
  - Agenda RI   : my_planning_auto.json (mes vacations), cochin_gardes.json (senior de garde)
  - Espace Internes : internes_data.json (postes des internes, présentations, réunions),
                      internes_gardes.json (interne de garde)

AUCUNE donnée patient : on ne lit jamais personal_data.json, processed_*.json, ni le Google Sheet.
Seuls les plannings des médecins et les événements du service sont publiés.
"""
import json, re, unicodedata
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RI = Path("/Users/thomaslefevre/Documents/Agendainterventionnel")
INT = Path("/Users/thomaslefevre/Documents/planning-interne")
OUT = ROOT / "data"
WINDOW_BEFORE, WINDOW_AFTER = 7, 75

# Mots qui ne doivent jamais apparaître (garde-fou anonymisation)
FORBIDDEN = re.compile(r"\b(IPP|NIP|né le|née le|patient[e]? :)", re.I)


def load(p, default=None):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except Exception as e:  # source absente : le cockpit reste utilisable
        print(f"⚠️  {p} illisible ({e})")
        return default if default is not None else {}


def clean(s):
    s = re.sub(r"\s+", " ", str(s or "")).strip()
    if FORBIDDEN.search(s):
        raise SystemExit(f"⛔ Texte suspect (donnée patient ?) : {s!r}")
    return s


def title_name(n):
    n = clean(n)
    return n if not n.isupper() else n.title()


def main():
    today = date.today()
    start, end = today - timedelta(days=WINDOW_BEFORE), today + timedelta(days=WINDOW_AFTER)

    mine = load(RI / "my_planning_auto.json")
    gardes = load(RI / "cochin_gardes.json")
    idata = load(INT / "internes_data.json")
    igardes = load(INT / "internes_gardes.json")

    pres_by_day, meet_by_day = {}, {}
    for p in idata.get("presentations", []):
        if p.get("pasDeCours"):
            continue
        who = p.get("interneName") or p.get("chefIntervenant") or ""
        sujet = p.get("sujet") or p.get("coursChef") or ""
        label = {"cas_mardi": "Cas du mardi", "biblio_vendredi": "Biblio du vendredi",
                 "cours_internes": "Cours des internes"}.get(p.get("type"), p.get("typeLabel", "Présentation"))
        txt = clean(f"{label} — {who}" + (f" : {sujet}" if sujet else ""))
        pres_by_day.setdefault(p["date"], []).append({"kind": p.get("type", "pres"), "text": txt})
    for m in idata.get("meetings", []):
        txt = clean(f"{m.get('horaire', '')} · {m.get('title', '')}".strip(" ·"))
        meet_by_day.setdefault(m["date"], []).append(
            {"kind": "meeting", "text": txt, "where": clean(m.get("location", "")), "mandatory": bool(m.get("mandatory"))})

    days = {}
    d = start
    while d <= end:
        k = d.isoformat()
        me = mine.get(k, {})
        g = gardes.get(k, {})
        ig = igardes.get(k, {})
        sched = (idata.get("schedule") or {}).get(k, {}) or {}
        internes = {
            half: [{"poste": clean(x.get("poste")), "interne": clean(x.get("interne"))}
                   for x in (sched.get(half) or []) if x.get("interne")]
            for half in ("am", "pm")
        }
        days[k] = {
            "me": {"am": [clean(x) for x in me.get("am", [])], "pm": [clean(x) for x in me.get("pm", [])]},
            "garde": {
                "senior": ", ".join(title_name(n) for n in g.get("noms", [])),
                "seniorIsMe": bool(g.get("is_tl")),
                "nature": clean(g.get("nature", "")),
                "interne": clean(ig.get("fullName") or ig.get("interneName") or ""),
            },
            "holiday": clean(sched.get("holiday") or ""),
            "events": pres_by_day.get(k, []) + meet_by_day.get(k, []),
            "internes": internes,
        }
        d += timedelta(days=1)

    now = datetime.now(timezone.utc).astimezone().isoformat(timespec="minutes")
    data = {"version": 1, "generatedAt": now, "planningUntil": max(mine) if mine else None,
            "semester": clean((idata.get("semester") or {}).get("title", "")), "days": days}
    OUT.mkdir(exist_ok=True)
    (OUT / "cockpit.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    (OUT / "embedded_data.js").write_text(
        "window.COCKPIT_DATA = " + json.dumps(data, ensure_ascii=False) + ";\n", encoding="utf-8")

    # Flux compact pour le compagnon ESP32 (15 jours, Latin-1 pour les polices embarquées)
    def fold(s):
        # Les polices de l'écran (u8g2 *_tf) couvrent le Latin-1 : on garde les accents,
        # on remplace seulement les symboles hors Latin-1.
        s = s.replace("—", "-").replace("–", "-").replace("’", "'").replace("…", "...")
        return "".join(c if ord(c) < 256 else "" for c in unicodedata.normalize("NFC", s))
    esp = {"gen": now[:16], "days": []}
    for i in range(0, 15):
        k = (today + timedelta(days=i)).isoformat()
        x = days.get(k)
        if not x:
            continue
        esp["days"].append({
            "d": k,
            "am": fold(" + ".join(x["me"]["am"])),
            "pm": fold(" + ".join(x["me"]["pm"])),
            "gs": fold(x["garde"]["senior"]), "gme": x["garde"]["seniorIsMe"],
            "gi": fold(x["garde"]["interne"]),
            "ev": [fold(e["text"])[:80] for e in x["events"]][:3],
        })
    (OUT / "esp32.json").write_text(json.dumps(esp, ensure_ascii=True, separators=(",", ":")), encoding="utf-8")
    print(f"✅ {len(days)} jours ({start} → {end}) · planning perso jusqu'au {data['planningUntil']} · "
          f"esp32.json {len((OUT / 'esp32.json').read_bytes())} octets")


if __name__ == "__main__":
    main()
