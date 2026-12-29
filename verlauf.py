"""Lokaler Langzeit-Verlauf für die Diagramme (SQLite, nur auf diesem Rechner).

Der Poller übergibt bei jedem Abruf die 'verlauf'-Liste aus status.json; neue Messpunkte werden
gespeichert (7 Tage + 1 Tag Puffer). Abfrage nach Zeitbereich mit Mittelung in ~700 Schritte.
"""
import os, sqlite3, threading, time

import konfig
DB = os.path.join(konfig.DATEN, "verlauf.db")
FELDER = ("ein_tok_s", "aus_tok_s", "gpu_c", "gpu_pct", "gpu_luefter", "last", "cpu_druck")
BEREICHE = {"30m": 1800, "1h": 3600, "2h": 7200, "6h": 21600, "12h": 43200, "24h": 86400, "7d": 604800}
_lock = threading.Lock()
_letzter_prune = 0


# Manche Engines melden ihr Tempo erst am Ende einer Antwort. Eine 0 bei rechnender Grafikkarte heißt dann
# "noch unbekannt", nicht "steht": solche Werte werden ausgelassen.
GPU_RECHNET = 50


def _spalte(f):
    """Gespeichert bleibt der Rohwert; ausgelassen wird erst bei der Abfrage (gilt so auch für ältere Messpunkte)."""
    return f"CASE WHEN {f} = 0 AND gpu_pct >= {GPU_RECHNET} THEN NULL ELSE {f} END" if f == "aus_tok_s" else f


def bereinigt(daten):
    """Kopie der Statusdaten für die Anzeige: unbekanntes Tempo ist None statt 0."""
    if not isinstance(daten, dict):
        return daten
    d = dict(daten)
    ki, tok = d.get("ki"), d.get("tokens")
    aktiv = ki.get("active_generations") if isinstance(ki, dict) else 0
    if isinstance(tok, dict) and isinstance(aktiv, int) and aktiv > 0 and tok.get("live_aus_tok_s") == 0:
        d["tokens"] = dict(tok, live_aus_tok_s=None)
    if isinstance(d.get("verlauf"), list):
        d["verlauf"] = [dict(p, aus_tok_s=None) if isinstance(p, dict) and p.get("aus_tok_s") == 0
                        and isinstance(p.get("gpu_pct"), (int, float)) and p["gpu_pct"] >= GPU_RECHNET else p
                        for p in d["verlauf"]]
    return d


def _verbinde():
    c = sqlite3.connect(DB, timeout=10)
    c.execute("CREATE TABLE IF NOT EXISTS p (t INTEGER PRIMARY KEY, " + ", ".join(f"{f} REAL" for f in FELDER) + ")")
    return c


def merke(liste):
    """Neue Messpunkte speichern (Dopplungen über den Zeitstempel ausgeschlossen)."""
    global _letzter_prune
    if not liste: return
    with _lock:
        c = _verbinde()
        try:
            c.executemany("INSERT OR IGNORE INTO p VALUES (?," + ",".join("?" * len(FELDER)) + ")",
                          [(int(p["t"]),) + tuple(p.get(f) for f in FELDER) for p in liste if p.get("t")])
            if time.time() - _letzter_prune > 3600:
                c.execute("DELETE FROM p WHERE t < ?", (int(time.time()) - 8 * 86400,)); _letzter_prune = time.time()
            c.commit()
        finally:
            c.close()


def abfrage(bereich):
    sek = BEREICHE.get(bereich, 7200)
    bis = int(time.time()); von = bis - sek
    schritt = max(12, round(sek / 700))
    with _lock:
        c = _verbinde()
        try:
            if schritt <= 12:
                zeilen = c.execute("SELECT t," + ",".join(map(_spalte, FELDER)) + " FROM p WHERE t >= ? ORDER BY t", (von,)).fetchall()
            else:
                zeilen = c.execute("SELECT (t/?)*? AS bt," + ",".join(f"AVG({_spalte(f)})" for f in FELDER) +
                                   " FROM p WHERE t >= ? GROUP BY bt ORDER BY bt", (schritt, schritt, von)).fetchall()
            n, aelteste = c.execute("SELECT COUNT(*), MIN(t) FROM p").fetchone()
        finally:
            c.close()
    pts = [{"t": z[0], **{f: (round(v, 2) if v is not None else None) for f, v in zip(FELDER, z[1:])}} for z in zeilen]
    return {"bereich": bereich if bereich in BEREICHE else "2h", "von": von, "bis": bis, "schritt": schritt,
            "punkte": pts, "gespeichert": n, "aelteste": aelteste}
