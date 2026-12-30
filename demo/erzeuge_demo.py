#!/usr/bin/env python3
"""Erzeugt Testdaten für das Dashboard (Demo-Modus, keine echten Daten).

Schreibt in demo/daten/:  status.json (wird alle 5 s aktualisiert)  und  queue/{laeuft,neu,fertig}/*.json
Aufruf:  python3 demo/erzeuge_demo.py            # läuft dauerhaft, Strg+C beendet
         python3 demo/erzeuge_demo.py --einmal   # schreibt nur einmal
"""
import datetime, glob, json, math, os, random, sys, time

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


def _rausch(t, k):
    """Gleichmäßiges, wiederholbares Pseudo-Rauschen zwischen -1 und 1 (keine Zufallszahlen: gleiche Zeit, gleicher Wert)."""
    return math.sin(t * 0.37 + k * 12.9898) * math.cos(t * 0.11 + k * 78.233)


def messpunkt(t):
    """Langsame Wellen (Perioden von 20 bis 60 Minuten) mit etwas Rauschen, damit die Diagramme natürlich aussehen."""
    a = math.sin(t / 1900.0) + 0.5 * math.sin(t / 650.0 + 1.0)       # Auslastung der Arbeit
    return {"t": int(t), "ein_tok_s": round(max(0.5, 4 + 2 * a + 0.8 * _rausch(t, 1)), 1),
            "aus_tok_s": round(44 + 4 * a + 1.5 * _rausch(t, 2), 1),
            "gpu_c": int(67 + 3 * a + _rausch(t, 3)), "gpu_pct": int(max(40, min(100, 85 + 8 * a + 3 * _rausch(t, 4)))),
            "gpu_luefter": int(max(20, min(100, 66 + 9 * a + 2 * _rausch(t, 5)))),
            "last": round(max(0.2, 1.7 + 0.5 * a + 0.15 * _rausch(t, 6)), 2), "cpu_druck": round(max(0, 1.0 + 0.4 * a + 0.1 * _rausch(t, 7)), 2)}


SCHRITTE = [(0, "Aufgabe gelesen, Plan erstellt"), (25, "Material gesammelt"), (50, "Entwurf geschrieben"), (75, "Entwurf wird geprüft"), (90, "Letzte Korrekturen")]


def melde_fortschritt(t0):
    """Demo: der laufende Auftrag meldet seinen Fortschritt selbst (so macht es auch ein echter Arbeiter)."""
    zyklus = 300.0
    pos = ((time.time() - t0) % zyklus) / zyklus
    pct = int(6 + 88 * pos)
    schritt = [s for p, s in SCHRITTE if pct >= p][-1]
    for f in glob.glob(os.path.join(QUEUE, "laeuft", "*.json")):
        j = json.load(open(f))
        j["fortschritt"] = {"pct": pct, "schritt": schritt, "rest_s": int((1 - pos) * zyklus), "stand": iso(datetime.datetime.now().astimezone())}
        tmp = f + ".tmp"; json.dump(j, open(tmp, "w")); os.replace(tmp, f)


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
        "gpu": {"name": "Beispiel-Grafikkarte", "treiber": "580.0", "leistung_max_w": 300, "takt_max_mhz": 2700,
                "speichertakt_max_mhz": 10000, "pcie_gen": 4, "pcie_breite": 16, "temp_c": v["gpu_c"], "auslastung_pct": v["gpu_pct"], "vram_mib": 21000, "vram_gesamt_mib": 24576,
                "leistung_w": 240.0, "takt_mhz": 2400, "speichertakt_mhz": 9500, "luefter_pct": v["gpu_luefter"]},
        "system": {"cpu_modell": "Beispiel-Prozessor", "cpu_w": 45, "nas_w": 410, "nas_w_quelle": "USV (Beispielwert)", "cpu_pct": round(min(100, v["last"] / 8 * 100)), "last": [v["last"], 1.5, 1.4], "kerne": 8, "cpu_druck_pct": v["cpu_druck"], "ram_frei_gib": 12.5,
                   "ram_gesamt_gib": 32.0, "swap_belegt_gib": 0.0},
        "nas_luefter": {"stufe": "ruhig", "sys_rpm": 1200, "cpu_rpm": 1480, "sys_max_rpm": 2000, "cpu_max_rpm": 1800, "cpu_c": 46, "grund": "Demo", "system_c": 40, "nvme_c": 45, "hdd_c": 38, "stand": iso(jetzt)},
        "warteschlange": {"pausiert": False, "laeuft": laeuft_liste, "wartend": len(neu),
                          "wartend_liste": [kurz(j) for j in neu if j["fenster"] != "nacht"],
                          "heute_fertig": sum(1 for j in heute if j["rc"] == 0), "heute_fehler": sum(1 for j in heute if j["rc"] not in (0, 5)),
                          "heute_zurueckgestellt": sum(1 for j in heute if j["rc"] == 5),
                          "letzte": [kurz(j) for j in sorted(fertig, key=lambda j: j["fertig"] or "")[-10:]], "projekte": proj},
        "nacht": "\n".join(f"{p}: Vorrat 5 offen; heute Nacht zugeteilt 0" for p in PROJEKTE),
        "openhack": demo_openhack(jetzt),
        "verlauf": verlauf[-600:],
    }


def demo_openhack(jetzt):
    """Erfundene OpenHack-Scans im Format von openhack.py (ein laufender, zwei fertige)."""
    t = jetzt.timestamp()
    lauf_s = int(t) % 1800 + 120
    befund = lambda titel, schwere, cwe, datei, zeile, pruefung: {"titel": titel, "schwere": schwere, "cwe": cwe, "datei": datei,
                                                                  "zeile": zeile, "pruefung": pruefung}
    return {"stand": iso(jetzt), "laufend": [{
        "id": "demo-laeuft", "projekt": "shop", "modell": "demo-modell:35b", "zustand": "laeuft", "phase": "Reviewing findings",
        "start": iso(jetzt - datetime.timedelta(seconds=lauf_s)), "ende": None, "laufzeit_s": lauf_s,
        "anfragen": 4 + lauf_s // 120, "token_ein": 9000 + lauf_s * 40, "token_aus": 4000 + lauf_s * 25, "dateien": 12,
        "befunde": {"critical": 0, "high": 0, "medium": 1, "low": 0, "info": 0}, "bestaetigt": 0,
        "liste": [befund("Eingabe im Suchfeld wird ungeprüft in die Seite geschrieben", "medium", "CWE-79", "src/suche.php", 41, "pending")],
        "letztes_ereignis": {"zeit": iso(jetzt - datetime.timedelta(seconds=20)), "text": "advocate: Prüfe Befund 1 von 1"}}],
        "letzte": [{
            "id": "demo-gestern", "projekt": "shop", "modell": "demo-modell:35b", "zustand": "complete", "phase": "Scan finished",
            "start": iso(jetzt - datetime.timedelta(hours=20)), "ende": iso(jetzt - datetime.timedelta(hours=19, minutes=22)),
            "laufzeit_s": 2280, "anfragen": 21, "token_ein": 106000, "token_aus": 86000, "dateien": 12,
            "befunde": {"critical": 0, "high": 1, "medium": 0, "low": 2, "info": 0}, "bestaetigt": 1,
            "liste": [befund("Passwort-Zurücksetzen ohne Ablaufzeit des Links", "high", "CWE-640", "src/konto.php", 118, "confirmed"),
                      befund("Fehlermeldung verrät, ob ein Konto existiert", "low", "CWE-204", "src/login.php", 57, "uncertain"),
                      befund("Sitzungs-Cookie ohne SameSite", "low", "CWE-1275", "src/sitzung.php", 9, "uncertain"),
                      befund("Vermutete SQL-Einschleusung", "medium", "CWE-89", "src/suche.php", 63, "rejected")]},
            {"id": "demo-vorgestern", "projekt": "blog", "modell": "demo-modell:35b", "zustand": "partial",
             "phase": "Review finished · some agents failed", "start": iso(jetzt - datetime.timedelta(days=2)),
             "ende": iso(jetzt - datetime.timedelta(days=2) + datetime.timedelta(minutes=25)), "laufzeit_s": 1500,
             "anfragen": 16, "token_ein": 88000, "token_aus": 53000, "dateien": 3,
             "befunde": {"critical": 0, "high": 0, "medium": 0, "low": 0, "info": 0}, "bestaetigt": 0, "liste": [],
             "fehler": "Modell-Anfrage nach 3 Versuchen abgebrochen (Zeitüberschreitung)"}]}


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
        melde_fortschritt(t0)
        schreibe(status(verlauf, zaehler))
        if "--einmal" in sys.argv:
            break
        time.sleep(5)
