"""Schlanke Zustandsmeldung für Widgets (iPhone-Sperrbildschirm, Uhr, Küchenanzeige).

Bewusst nur Zahlen und ein Zustandswort: keine Auftragstexte, Projektnamen, Pfade oder Hostnamen. Wer den Endpunkt
einschaltet, gibt also nur preis, ob der Arbeiter arbeitet und wie viel ansteht.
"""
import time

VERSION = 1


def _zahl(v, lo=0, hi=10**12):
    try:
        v = float(v)
    except (TypeError, ValueError):
        return None
    if v != v or v in (float("inf"), float("-inf")):
        return None
    return max(lo, min(hi, v))


def _ganz(v):
    z = _zahl(v)
    return None if z is None else int(z)


def zustand(daten, fehler, alter_s):
    """Ein Wort: keine_daten | gestoert | notfall | pausiert | arbeitet | steht | bereit.

    steht = nichts läuft, aber es wartet etwas (kann kurz normal sein, bei Dauer ist der Arbeiter hängen geblieben).
    gestoert = die Quelle liefert seit über 90 s nichts Neues (Abruf schlägt fehl oder Sammler steht).
    """
    if not isinstance(daten, dict):
        return "keine_daten"
    if (fehler and alter_s > 90) or alter_s > 300:
        return "gestoert"
    ki = daten.get("ki") if isinstance(daten.get("ki"), dict) else {}
    w = daten.get("warteschlange") if isinstance(daten.get("warteschlange"), dict) else {}
    laeuft = len(w.get("laeuft") or []) if isinstance(w.get("laeuft"), list) else 0
    wartend = _ganz(w.get("wartend")) or 0
    if ki.get("emergency") is True:
        return "notfall"
    if w.get("pausiert") is True:
        return "pausiert"
    if laeuft > 0 or (_ganz(ki.get("active_generations")) or 0) > 0:
        return "arbeitet"
    return "steht" if wartend > 0 else "bereit"


def bauen(st, heute, arbeiter, jetzt=None):
    """st: {daten, geholt, fehler} (Kopie des Server-Zustands), heute: Zähler der Auftragsliste oder None."""
    jetzt = time.time() if jetzt is None else jetzt
    daten = st.get("daten")
    geholt = _zahl(st.get("geholt")) or 0
    alter = (jetzt - geholt) if geholt else 10**9
    d = daten if isinstance(daten, dict) else {}
    w = d.get("warteschlange") if isinstance(d.get("warteschlange"), dict) else {}
    ki = d.get("ki") if isinstance(d.get("ki"), dict) else {}
    tok = d.get("tokens") if isinstance(d.get("tokens"), dict) else {}
    gpu = d.get("gpu") if isinstance(d.get("gpu"), dict) else {}
    lauf = [a for a in (w.get("laeuft") or []) if isinstance(a, dict)] if isinstance(w.get("laeuft"), list) else []
    h = heute if isinstance(heute, dict) else {}
    return {
        "v": VERSION,
        "arbeiter": str(arbeiter or "Arbeiter")[:40],
        "zustand": zustand(daten, st.get("fehler"), alter),
        "laeuft": len(lauf),
        "laeuft_min": int(max((_zahl(a.get("laeuft_s")) or 0) for a in lauf) // 60) if lauf else 0,
        "wartend": _ganz(w.get("wartend")) or 0,
        "heute": {"fertig": _ganz(h.get("fertig")) or 0, "fehler": _ganz(h.get("fehler")) or 0,
                  "zurueckgestellt": _ganz(h.get("eingereiht")) or 0},
        "tok_s": _zahl(tok.get("live_aus_tok_s"), 0, 100000),
        "aktiv": _ganz(ki.get("active_generations")) or 0,
        "gpu_pct": _ganz(gpu.get("auslastung_pct")),
        "gpu_c": _ganz(gpu.get("temp_c")),
        "alter_s": int(min(alter, 10**9)) if geholt else None,
        "jetzt": int(jetzt),
    }
