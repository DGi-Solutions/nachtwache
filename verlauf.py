"""Lokaler Langzeit-Verlauf für die Clawbot-Diagramme (SQLite, nur auf diesem Rechner).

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
                zeilen = c.execute("SELECT t," + ",".join(FELDER) + " FROM p WHERE t >= ? ORDER BY t", (von,)).fetchall()
            else:
                zeilen = c.execute("SELECT (t/?)*? AS bt," + ",".join(f"AVG({f})" for f in FELDER) +
                                   " FROM p WHERE t >= ? GROUP BY bt ORDER BY bt", (schritt, schritt, von)).fetchall()
            n, aelteste = c.execute("SELECT COUNT(*), MIN(t) FROM p").fetchone()
        finally:
            c.close()
    pts = [{"t": z[0], **{f: (round(v, 2) if v is not None else None) for f, v in zip(FELDER, z[1:])}} for z in zeilen]
    return {"bereich": bereich if bereich in BEREICHE else "2h", "von": von, "bis": bis, "schritt": schritt,
            "punkte": pts, "gespeichert": n, "aelteste": aelteste}
