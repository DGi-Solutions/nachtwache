#!/usr/bin/env python3
"""Erzeugt Testdaten für das Dashboard (Demo-Modus, keine echten Daten).

Schreibt in demo/daten/:  status.json (wird alle 5 s aktualisiert)  und  queue/{laeuft,neu,fertig}/*.json
Aufruf:  python3 demo/erzeuge_demo.py            # läuft dauerhaft, Strg+C beendet
         python3 demo/erzeuge_demo.py --einmal   # schreibt nur einmal
"""
import datetime, json, math, os, random, sys, time

HIER = os.path.dirname(os.path.abspath(__file__))
ZIEL = os.path.join(HIER, "daten")
QUEUE = os.path.join(ZIEL, "queue")
PROJEKTE = ["projekt-a", "projekt-b"]
AUFGABEN = [
    "Rechtschreibung in der Dokumentation prüfen", "Unit-Tests für den Parser ergänzen", "Changelog aus Commits entwerfen",
    "Veraltete Abhängigkeiten auflisten", "Fehlermeldungen vereinheitlichen", "Kommentare in der Konfiguration übersetzen",
    "Lint-Warnungen im Modul auswerten", "Beispiele im README prüfen", "Logausgaben auf Datenschutz durchsehen",
    "Testabdeckung je Modul zusammenfassen", "Toten Code im Ordner suchen", "Release-Notizen gegenlesen",
]
random.seed(7)


def iso(t):
    return t.astimezone().isoformat(timespec="seconds")


def job(i, status, jetzt, rc=None, fenster=None, antwort=""):
    t = jetzt - datetime.timedelta(minutes=random.randint(5, 600))
    pid = f"w{t:%Y%m%d-%H%M%S}-{random.randrange(16**6):06x}"
    ziel = f"{random.choice(AUFGABEN)} ({i})"
    d = {"id": pid, "prio": "nacht" if fenster else "tag", "fenster": fenster, "von": f"Tag/{random.choice(PROJEKTE)}",
         "modus": "text", "repo": "beispiel/repo", "frist": 1200, "erstellt": iso(t - datetime.timedelta(minutes=30)),
         "text": f"Ziel: {ziel}\n\nBitte erledigen und kurz berichten.", "antwort": antwort, "versuch": 1,
         "gestartet": None, "fertig": None, "rc": None, "dauer_s": None}
    if status != "neu":
        d["gestartet"] = iso(t)
    if status == "fertig":
        dauer = random.randint(40, 900)
        d.update(fertig=iso(t + datetime.timedelta(seconds=dauer)), rc=rc, dauer_s=dauer)
    return d, ziel


def lege_queue(jetzt):
    for st in ("laeuft", "neu", "fertig"):
        os.makedirs(os.path.join(QUEUE, st), exist_ok=True)
        for f in os.listdir(os.path.join(QUEUE, st)):
            os.remove(os.path.join(QUEUE, st, f))
    plan = [("laeuft", None, None, "")] + [("neu", None, "nacht" if k < 3 else None, "") for k in range(12)]
    plan += [("fertig", 0, None, "Erledigt: Änderungen vorgeschlagen, Details in der Datei.")] * 18
    plan += [("fertig", 1, None, "Abgebrochen: Test schlug fehl, siehe Protokoll.")] * 3
    plan += [("fertig", 5, None, "(nicht gestartet: Nacht zu kurz; zurück in den Vorrat)")] * 4
    plan += [("fertig", -15, None, "Abgebrochen: Frist überschritten.")]
    for i, (st, rc, fen, ant) in enumerate(plan):
        d, _ = job(i, st, jetzt, rc, fen, ant)
        with open(os.path.join(QUEUE, st, d["id"] + ".json"), "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False)


def lies(st):
    out = []
    for f in sorted(os.listdir(os.path.join(QUEUE, st))):
        try: out.append(json.load(open(os.path.join(QUEUE, st, f), encoding="utf-8")))
        except Exception: pass
    return out


def ziel_of(j):
    return j["text"].split("\n")[0].replace("Ziel:", "").strip()


def kurz(j):
    return {"id": j["id"], "von": j["von"], "projekt": j["von"].split("/")[-1], "modus": j["modus"], "ziel": ziel_of(j),
            "frist_s": j["frist"], "gestartet": j["gestartet"], "fertig": j["fertig"], "rc": j["rc"], "dauer_s": j["dauer_s"]}


def messpunkt(t):
    x = t / 90.0
    return {"t": int(t), "ein_tok_s": round(3 + 2 * math.sin(x * 1.7) ** 2, 1), "aus_tok_s": round(42 + 6 * math.sin(x), 1),
            "gpu_c": int(66 + 5 * math.sin(x / 2)), "gpu_pct": int(88 + 8 * math.sin(x * 1.3)), "gpu_luefter": int(70 + 12 * math.sin(x / 3)),
            "last": round(1.6 + 0.4 * math.sin(x * 0.8), 2), "cpu_druck": round(0.8 + 0.3 * math.sin(x * 0.5), 2)}


def status(verlauf, zaehler):
    jetzt = datetime.datetime.now().astimezone()
    laeuft, neu, fertig = lies("laeuft"), lies("neu"), lies("fertig")
    heute = [j for j in fertig if (j["fertig"] or "")[:10] == jetzt.date().isoformat()]
    v = verlauf[-1]
    proj = {}
    for p in PROJEKTE:
        mine = [j for j in heute if j["von"].endswith("/" + p)]
        proj[p] = {"wartend": sum(1 for j in neu if j["von"].endswith("/" + p)), "laeuft": sum(1 for j in laeuft if j["von"].endswith("/" + p)),
                   "heute_fertig": sum(1 for j in mine if j["rc"] == 0), "heute_fehler": sum(1 for j in mine if j["rc"] not in (0, 5)),
                   "heute_zurueckgestellt": sum(1 for j in mine if j["rc"] == 5)}
    laeuft_liste = [dict(kurz(j), laeuft_s=360) for j in laeuft]
    return {
        "stand": iso(jetzt),
        "ki": {"active_generations": 1, "queued_generations": 0, "emergency": False,
               "modell": [{"name": "demo-modell:35b", "kontext": 65536}], "ollama": "active", "proxy": "active", "worker": "active"},
        "tokens": {"live_aus_tok_s": v["aus_tok_s"], "kontext_token": 21000,
                   "letzte_ein": {"token": 18000, "tok_s": 900.0, "zeit": jetzt.strftime("%H:%M:%S")},
                   "letzte_aus": {"token": 420, "tok_s": v["aus_tok_s"], "zeit": jetzt.strftime("%H:%M:%S")},
                   "heute_ein": zaehler["ein"], "heute_aus": zaehler["aus"], "heute_anfragen": zaehler["n"]},
        "gpu": {"temp_c": v["gpu_c"], "auslastung_pct": v["gpu_pct"], "vram_mib": 21000, "vram_gesamt_mib": 24576,
                "leistung_w": 240.0, "takt_mhz": 2400, "luefter_pct": v["gpu_luefter"]},
        "system": {"last": [v["last"], 1.5, 1.4], "kerne": 8, "cpu_druck_pct": v["cpu_druck"], "ram_frei_gib": 12.5,
                   "ram_gesamt_gib": 32.0, "swap_belegt_gib": 0.0},
        "nas_luefter": {"stufe": "ruhig", "rpm": 1200, "grund": "Demo", "system_c": 40, "nvme_c": 45, "hdd_c": 38, "stand": iso(jetzt)},
        "warteschlange": {"pausiert": False, "laeuft": laeuft_liste, "wartend": len(neu),
                          "wartend_liste": [kurz(j) for j in neu if j["fenster"] != "nacht"],
                          "heute_fertig": sum(1 for j in heute if j["rc"] == 0), "heute_fehler": sum(1 for j in heute if j["rc"] not in (0, 5)),
                          "heute_zurueckgestellt": sum(1 for j in heute if j["rc"] == 5),
                          "letzte": [kurz(j) for j in sorted(fertig, key=lambda j: j["fertig"] or "")[-10:]], "projekte": proj},
        "nacht": "\n".join(f"{p}: Vorrat 5 offen; heute Nacht zugeteilt 0" for p in PROJEKTE),
        "verlauf": verlauf[-600:],
    }


def schreibe(d):
    tmp = os.path.join(ZIEL, "status.json.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False)
    os.replace(tmp, os.path.join(ZIEL, "status.json"))


if __name__ == "__main__":
    os.makedirs(ZIEL, exist_ok=True)
    jetzt = datetime.datetime.now().astimezone()
    lege_queue(jetzt)
    t0 = time.time()
    verlauf = [messpunkt(t0 - 7200 + 12 * k) for k in range(600)]
    zaehler = {"ein": 2_400_000, "aus": 310_000, "n": 140}
    while True:
        verlauf.append(messpunkt(time.time()))
        zaehler["ein"] += 9000; zaehler["aus"] += 450; zaehler["n"] += 1
        schreibe(status(verlauf, zaehler))
        if "--einmal" in sys.argv:
            break
        time.sleep(5)
