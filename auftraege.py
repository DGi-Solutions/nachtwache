"""Vollständige Auftragsliste der Warteschlange des Arbeiters (nur lesend, per SSH oder lokal).

Liest die drei Ordner laeuft/neu/fertig der konfigurierten Warteschlange und liefert eine
kompakte Liste. Die Einzelansicht (Antwort, Auftragstext) wird erst auf Anfrage geholt.
Es wird nichts geschrieben, weder auf dem Quellrechner noch hier außer im Arbeitsspeicher.
"""
import json, os, re, subprocess, threading, time, datetime
import konfig

BASE = konfig.befehl("python3", "-")
ID_RE = re.compile(r"^w\d{8}-\d{6}-[0-9a-f]{6}$")

REMOTE_LISTE = r'''
import json, glob, re, os
B = @@BASIS@@
ID = re.compile(r"^w\d{8}-\d{6}-[0-9a-f]{6}$")
def zahl(x):
    try: return int(float(x))
    except Exception: return None
def txt(x, n=300):
    return x[:n] if isinstance(x, str) else None
def fortschritt(f):
    """Selbst gemeldeter Fortschritt des Arbeiters: {pct 0-100, schritt, rest_s, stand}; alles andere wird verworfen."""
    if not isinstance(f, dict): return None
    p = f.get("pct")
    if p is None:                                   # ohne Prozentwert nur, wenn wenigstens ein Schritt genannt ist
        if not (isinstance(f.get("schritt"), str) and f["schritt"].strip()): return None
    elif isinstance(p, bool) or not isinstance(p, (int, float)) or p != p: return None
    r = f.get("rest_s")
    r = int(r) if isinstance(r, (int, float)) and not isinstance(r, bool) and r == r and 0 <= r <= 10 * 86400 else None
    aus = {"pct": None if p is None else max(0, min(100, int(p))), "schritt": txt(f.get("schritt"), 120), "rest_s": r, "stand": txt(f.get("stand"), 40)}
    if isinstance(f.get("schritt_seit"), str): aus["schritt_seit"] = f["schritt_seit"][:40]   # seit wann der Schritt unverändert ist
    return aus
out = []
for st in ("laeuft", "neu", "fertig"):
    for f in glob.glob(B + "/" + st + "/*.json"):
        try:
            if os.path.getsize(f) > 2000000: continue
            j = json.load(open(f))
            if not isinstance(j, dict) or not ID.match(str(j.get("id"))): continue
            t = j["text"] if isinstance(j.get("text"), str) else ""
            m = re.search(r"^Ziel:[ \t]*(.+)$", t, re.M)
            if m: ziel = m.group(1).strip()
            else: ziel = (t.strip().split("\n")[0] if t.strip() else str(j.get("id")))
            kurz = ""
            for z in (j["antwort"] if isinstance(j.get("antwort"), str) else "").splitlines():
                z = z.strip().strip("*#- ").strip()
                if z: kurz = z[:200]; break
            out.append({"id": j["id"], "status": st, "prio": txt(j.get("prio"), 40), "fenster": txt(j.get("fenster"), 40),
                        "von": txt(j.get("von"), 120), "modus": txt(j.get("modus"), 40), "repo": txt(j.get("repo"), 200), "ziel": ziel[:300],
                        "frist_s": zahl(j.get("frist")), "erstellt": txt(j.get("erstellt"), 40), "gestartet": txt(j.get("gestartet"), 40),
                        "fertig": txt(j.get("fertig"), 40), "rc": zahl(j.get("rc")), "dauer_s": zahl(j.get("dauer_s")),
                        "versuch": zahl(j.get("versuch")), "wiederholt": bool(j.get("wiederholt")), "kurz": kurz,
                        "fortschritt": fortschritt(j.get("fortschritt")) if st == "laeuft" else None})
        except Exception:
            continue
print(json.dumps(out, ensure_ascii=False))
'''

REMOTE_DETAIL = r'''
import json, glob, sys, os
B = @@BASIS@@
i = sys.argv[1]
for st in ("laeuft", "neu", "fertig"):
    for f in glob.glob(B + "/" + st + "/" + i + ".json"):
        if os.path.getsize(f) > 2000000:
            print(json.dumps({"fehler": "Datei zu groß (über 2 MB)"})); sys.exit(0)
        j = json.load(open(f))
        if not isinstance(j, dict):
            print(json.dumps({"fehler": "ungültiges Format"})); sys.exit(0)
        for k in ("text", "antwort"):
            if isinstance(j.get(k), str) and len(j[k]) > 6000:
                j[k] = j[k][:6000] + "\n[… gekürzt]"
        j["status"] = st
        print(json.dumps(j, ensure_ascii=False)); sys.exit(0)
print(json.dumps({"fehler": "nicht gefunden"}))
'''

REMOTE_LISTE = REMOTE_LISTE.replace("@@BASIS@@", json.dumps(konfig.WARTESCHLANGE))
REMOTE_DETAIL = REMOTE_DETAIL.replace("@@BASIS@@", json.dumps(konfig.WARTESCHLANGE))

LISTE_PAUSE = 10
_DETAIL = threading.BoundedSemaphore(2)   # höchstens zwei gleichzeitige Einzelabrufe (je einer startet einen Fernbefehl)
cache = {"jobs": [], "geholt": 0, "fehler": "noch keine Daten"}
lock = threading.Lock()


def projekt(von):
    """Projekt aus dem Feld 'von' (z. B. Tag/projekt-a); alles andere ist 'sonstige'."""
    p = str(von or "").split("/")[-1].lower()
    return p if p in konfig.PROJEKT_KEYS else "sonstige"


def kategorie(j):
    if j["status"] == "laeuft": return "laeuft"
    if j["status"] == "neu": return "nacht" if j.get("fenster") == "nacht" else "wartend"
    return "fertig" if j.get("rc") == 0 else "fehler"


def _norm(t):
    """Vergleichstitel: ohne 'neu eingereicht'/'einreichen', Klein, Leerraum vereinheitlicht."""
    t = re.sub(r"[,]?\s*\b(neu eingereicht|einreichen)\b", "", str(t or "").lower())
    return re.sub(r"\s+", " ", t).strip(" ,.")


def _bereinige(jobs):
    """Fehlgeschlagene Aufträge, die wieder eingereiht wurden, sind keine Fehler mehr.

    1) rc 5 'zurück in den Vorrat' (Nacht zu kurz): nie gestartet, liegt wieder im Vorrat.
    2) Fehlschlag, zu dem es einen wartenden/laufenden Auftrag mit gleichem Ziel gibt, einen
       späteren erfolgreichen Lauf desselben Ziels oder das Kennzeichen 'wiederholt'.
    Sie landen in 'eingereiht' (Reiter 'Zurückgestellt'), mit 'grund' und ggf. 'ersetzt_durch'.
    """
    nach = {}
    for j in jobs: nach.setdefault(_norm(j["ziel"]), []).append(j)
    for j in jobs:
        if j["kategorie"] != "fehler": continue
        if j.get("rc") == 5 and "zurück in den vorrat" in (j.get("kurz") or "").lower():
            j["kategorie"] = "eingereiht"; j["grund"] = "Zurück im Vorrat (Nacht war zu kurz, nicht gestartet)"; continue
        for b in nach.get(_norm(j["ziel"]), []):
            if b is j: continue
            if b["kategorie"] in ("laeuft", "wartend", "nacht"):
                st = {"laeuft": "läuft jetzt", "wartend": "wartet", "nacht": "für die Nacht vorgemerkt"}[b["kategorie"]]
                j["kategorie"] = "eingereiht"; j["ersetzt_durch"] = b["id"]; j["grund"] = f"Wieder eingereiht ({st})"; break
            if b["kategorie"] == "fertig" and (b.get("fertig") or "") > (j.get("fertig") or ""):
                j["kategorie"] = "eingereiht"; j["ersetzt_durch"] = b["id"]; j["grund"] = "Später erfolgreich erledigt"; break
        else:
            if j.get("wiederholt"):
                j["kategorie"] = "eingereiht"; j["grund"] = "Als wiederholt gekennzeichnet (neu eingereicht)"
    return jobs


def _hole():
    r = subprocess.run(BASE, input=REMOTE_LISTE.encode(), capture_output=True, timeout=30)
    if r.returncode != 0:
        raise RuntimeError("SSH: " + r.stderr.decode("utf-8", "replace").strip()[:120])
    jobs = json.loads(r.stdout.decode("utf-8"))
    for j in jobs:
        j["projekt"] = projekt(j["von"]); j["kategorie"] = kategorie(j)
        j["tag"] = (j.get("fertig") or j.get("erstellt") or "")[:10]
    return _bereinige(jobs)


def _schleife():
    while True:
        try:
            jobs = _hole()
            with lock:
                cache.update(jobs=jobs, geholt=time.time(), fehler=None)
        except Exception as e:
            with lock:
                cache["fehler"] = f"{type(e).__name__}: {e}"[:140]
        time.sleep(LISTE_PAUSE)


def start():
    threading.Thread(target=_schleife, daemon=True).start()


def detail(i):
    if not ID_RE.match(i or ""):
        return {"fehler": "ungültige Kennung"}
    if not _DETAIL.acquire(timeout=5):
        return {"fehler": "ausgelastet, bitte gleich noch einmal versuchen"}
    try:
        r = subprocess.run(BASE + [i], input=REMOTE_DETAIL.encode(), capture_output=True, timeout=30)
    finally:
        _DETAIL.release()
    if r.returncode != 0:
        return {"fehler": "SSH: " + r.stderr.decode("utf-8", "replace").strip()[:120]}
    j = json.loads(r.stdout.decode("utf-8"))
    j["projekt"] = projekt(j.get("von")); j["kategorie"] = kategorie(j) if "status" in j else None
    with lock:
        c = next((x for x in cache["jobs"] if x["id"] == j.get("id")), None)
    if c:
        j["kategorie"] = c["kategorie"]
        for k in ("grund", "ersetzt_durch"):
            if c.get(k): j[k] = c[k]
    return j


def liste(pos_ids, params):
    """Alle Aufträge; 'pos_ids' ist die Reihenfolge der wartenden aus status.json. Filter wie in der Anzeige."""
    with lock:
        jobs = [dict(j) for j in cache["jobs"]]; geholt = cache["geholt"]; fehler = cache["fehler"]
    rang = {i: n for n, i in enumerate(pos_ids)}
    wart = sorted((j for j in jobs if j["kategorie"] == "wartend"), key=lambda j: (j["id"] not in rang, rang.get(j["id"], 0), j["erstellt"] or ""))
    for n, j in enumerate(wart, 1): j["pos"] = n
    heute = datetime.date.today().isoformat()
    def g(k, d=""): return (params.get(k) or [d])[0]
    kat, pr, q, tag = g("status", "alle"), g("projekt", "alle"), g("q").lower(), g("tag", "alle")
    out = []
    for j in jobs:
        if kat != "alle" and j["kategorie"] != kat: continue
        if pr != "alle" and j["projekt"] != pr: continue
        if tag != "alle" and j["kategorie"] in ("fertig", "fehler", "eingereiht"):
            if (tag == "heute" and j["tag"] != heute) or (tag not in ("heute", "alle") and j["tag"] != tag): continue
        if q and q not in " ".join(str(j.get(k) or "") for k in ("ziel", "id", "von", "modus", "kurz", "repo")).lower(): continue
        out.append(j)
    teil = lambda *k: [j for j in out if j["kategorie"] in k]
    out = (teil("laeuft") + sorted(teil("wartend"), key=lambda j: j["pos"]) +
           sorted(teil("nacht"), key=lambda j: j["erstellt"] or "") +
           sorted(teil("fertig", "fehler", "eingereiht"), key=lambda j: j.get("fertig") or "", reverse=True))
    return {"stand": geholt, "fehler": fehler, "heute": heute, "anzahl": len(out), "auftraege": out}



def fortschritt_laufend():
    """{Kennung: Fortschritt} der laufenden Aufträge, soweit der Arbeiter einen meldet."""
    with lock:
        return {j["id"]: j["fortschritt"] for j in cache["jobs"] if j.get("status") == "laeuft" and j.get("fortschritt")}


def zaehler_heute():
    """Zähler für Menüleiste/Kopfzeile: echte Fehler und Zurückgestelltes von heute (None ohne Daten)."""
    with lock:
        jobs = cache["jobs"]; ok = cache["geholt"] > 0
    if not ok: return None
    heute = datetime.date.today().isoformat()
    z = lambda k: sum(1 for j in jobs if j["kategorie"] == k and j["tag"] == heute)
    return {"fertig": z("fertig"), "fehler": z("fehler"), "eingereiht": z("eingereiht")}
