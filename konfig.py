"""Konfiguration des Dashboards (config.json) und Aufbau der Abruf-Befehle.

Das Dashboard liest zwei Dinge, nur lesend:
  1. die Status-Datei (status.json) des Sammlers und
  2. die Auftragsordner der Warteschlange (laeuft/, neu/, fertig/).
Beides liegt entweder auf einem anderen Rechner (Quelle "ssh") oder lokal (Quelle "lokal", z. B. Demo).
"""
import json, os, secrets, shlex, threading

HERE = os.path.dirname(os.path.abspath(__file__))
STANDARD = {
    "port": 8787,
    "quelle": "ssh",
    "ssh": {"host": "", "key": "", "known_hosts": "~/.ssh/known_hosts"},
    "pfade": {"status_json": "/pfad/zur/status.json", "warteschlange": "/pfad/zur/warteschlange"},
    "projekte": [],
    "arbeiter": "Arbeiter",
    "datenordner": "~/.local/share/nachtwache",
    "erlaubte_hosts": [],
    "prioritaet": {"ausgang": ""},   # leer = Schreibweg „Vorziehen“ aus
    "eingabe": {"ausgang": ""},      # leer = Eingabezeile „Neuer Auftrag / Frage“ aus
    "luefter_max": {"system": 0, "prozessor": 0},  # Höchstdrehzahl in U/min; 0 = unbekannt, dann kein Füllkreis
    "widget": {"token_sha256": "", "lauschen": ""},   # leer = Widget-Endpunkt aus (siehe docs/widget.md)
}


def _lade():
    pfad = os.environ.get("NACHTWACHE_CONFIG") or os.environ.get("CLAWBOT_DASHBOARD_CONFIG") or os.path.join(HERE, "config.json")
    cfg = json.loads(json.dumps(STANDARD))
    try:
        with open(pfad, encoding="utf-8") as f:
            eigene = json.load(f)
    except FileNotFoundError:
        raise SystemExit(f"Konfiguration fehlt: {pfad}\nKopieren Sie config.example.json nach config.json und passen Sie sie an.")
    for k, v in eigene.items():
        if isinstance(v, dict) and isinstance(cfg.get(k), dict):
            cfg[k].update(v)
        elif not k.startswith("_"):
            cfg[k] = v
    return cfg, pfad


CFG, CFG_PFAD = _lade()
BASE_DIR = os.path.dirname(CFG_PFAD)


def _pfad(p):
    p = os.path.expanduser(str(p))
    return p if os.path.isabs(p) else os.path.join(BASE_DIR, p)


DATEN = _pfad(CFG["datenordner"])
os.makedirs(DATEN, mode=0o700, exist_ok=True)
try:
    os.chmod(DATEN, 0o700)
except OSError:
    pass
PORT = int(CFG["port"])
QUELLE = CFG["quelle"]
STATUS_JSON = _pfad(CFG["pfade"]["status_json"]) if QUELLE == "lokal" else CFG["pfade"]["status_json"]
WARTESCHLANGE = _pfad(CFG["pfade"]["warteschlange"]) if QUELLE == "lokal" else CFG["pfade"]["warteschlange"]
PROJEKTE = [{"key": str(p["key"]).lower(), "name": str(p.get("name") or p["key"])} for p in CFG["projekte"]]
ERLAUBTE_HOSTS = {h.lower() for h in [f"127.0.0.1:{PORT}", f"localhost:{PORT}", f"[::1]:{PORT}"] + [str(x) for x in CFG["erlaubte_hosts"]]}
PROJEKT_KEYS = tuple(p["key"] for p in PROJEKTE)


def befehl(*args):
    """Vollständiger Befehl: lokal direkt, per SSH über eine wiederverwendete Verbindung (ControlMaster)."""
    if QUELLE == "lokal":
        return list(args)
    s = CFG["ssh"]
    if not s["host"]:
        raise SystemExit("config.json: ssh.host fehlt (oder quelle auf \"lokal\" stellen).")
    cmd = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=8", "-o", "ServerAliveInterval=10",
           "-o", "ServerAliveCountMax=2", "-o", "ControlMaster=auto",
           "-o", "ControlPath=" + os.path.join(DATEN, "ssh-ctl"), "-o", "ControlPersist=120",
           "-o", "UserKnownHostsFile=" + os.path.expanduser(s["known_hosts"]), "-o", "StrictHostKeyChecking=yes"]
    if s["key"]:
        cmd += ["-i", os.path.expanduser(s["key"]), "-o", "IdentitiesOnly=yes"]
    if s["host"].startswith("-"):
        raise SystemExit("config.json: ssh.host darf nicht mit \"-\" beginnen.")
    return cmd + ["--", s["host"], " ".join(shlex.quote(a) for a in args)]


# Optionaler, einziger Schreibweg: „Vorziehen“ legt eine kleine Anfragedatei in diesen Ordner. Die Warteschlange selbst
# wird nie angefasst; ein Skript oder der Arbeiter liest den Ordner. Leer lassen = ausgeschaltet.
_PA = str((CFG.get("prioritaet") or {}).get("ausgang") or "").strip()
PRIO_AUSGANG = _pfad(_PA) if _PA else None
if PRIO_AUSGANG:
    os.makedirs(PRIO_AUSGANG, mode=0o700, exist_ok=True)
    os.chmod(PRIO_AUSGANG, 0o700)
_EA = str((CFG.get("eingabe") or {}).get("ausgang") or "").strip()
EIN_AUSGANG = _pfad(_EA) if _EA else None
if EIN_AUSGANG:
    os.makedirs(EIN_AUSGANG, mode=0o700, exist_ok=True)
    os.chmod(EIN_AUSGANG, 0o700)
TOKEN = secrets.token_urlsafe(24)   # pro Start neu; steht nur in der ausgelieferten Seite (Schutz vor Fremdseiten)


def seiten_konfig():
    """Das, was die Seite wissen darf (keine Zugangsdaten, keine Hostnamen)."""
    d = {"projekte": PROJEKTE, "warteschlange": WARTESCHLANGE, "arbeiter": str(CFG.get("arbeiter") or "Arbeiter")[:40], "prio": bool(PRIO_AUSGANG), "eingabe": bool(EIN_AUSGANG)}
    if PRIO_AUSGANG or EIN_AUSGANG: d["token"] = TOKEN
    return d


# Optionaler Lese-Endpunkt /api/widget für Widgets. Nur mit Zugriffsschlüssel: in der Konfiguration steht nur dessen
# SHA-256 (hex, 64 Zeichen), den Schlüssel selbst erzeugt `python3 widget_token.py`. „lauschen“ (Adresse:Port, nie 0.0.0.0)
# öffnet zusätzlich einen Anschluss NUR für diesen Endpunkt, z. B. im Heimnetz; für unterwegs genügt ein eigener Tunnel
# auf den Hauptanschluss (dann den Hostnamen unter erlaubte_hosts eintragen).
_W = CFG.get("widget") or {}
WIDGET_TOKEN_SHA256 = str(_W.get("token_sha256") or "").strip().lower()
if WIDGET_TOKEN_SHA256 and not (len(WIDGET_TOKEN_SHA256) == 64 and all(c in "0123456789abcdef" for c in WIDGET_TOKEN_SHA256)):
    raise SystemExit("config.json: widget.token_sha256 muss 64 Hexzeichen haben (python3 widget_token.py erzeugt es).")
WIDGET_AKTIV = bool(WIDGET_TOKEN_SHA256)
# widget.voll: schaltet zusätzlich /api/app/* frei (Status, Aufträge, Diagramme für die Vollansicht der App); nur mit Zugriffsschlüssel
WIDGET_VOLL = bool(_W.get("voll")) and WIDGET_AKTIV


def lauschen_pruefen(text, aktiv):
    """Prüft widget.lauschen: gibt (Adresse, Port) zurück, bei leerem Text None; sonst ValueError mit Klartext."""
    t = str(text or "").strip()
    if not t:
        return None
    if not aktiv:
        raise ValueError("config.json: widget.lauschen braucht widget.token_sha256.")
    h, _, p = t.rpartition(":")
    if not h or h in ("0.0.0.0", "::", "[::]", "*") or not p.isdigit() or not 1024 <= int(p) <= 65535 or int(p) == PORT:
        raise ValueError("config.json: widget.lauschen muss \"Adresse:Port\" sein (konkrete Adresse, Port 1024-65535, nicht der Hauptport).")
    return (h.strip("[]"), int(p))


try:
    WIDGET_LAUSCHEN = lauschen_pruefen(_W.get("lauschen"), WIDGET_AKTIV)
except ValueError as _e:
    raise SystemExit(str(_e))

_SCHREIBEN = threading.Lock()


def widget_speichern(token_sha256, lauschen=None, voll=None):
    """Schreibt widget.token_sha256 (und, wenn angegeben, widget.lauschen) atomar in die config.json (Rechte 0600)
    und übernimmt beides sofort im laufenden Dienst. Es wird nur der Hash gespeichert, nie der Schlüssel."""
    global WIDGET_TOKEN_SHA256, WIDGET_AKTIV, WIDGET_LAUSCHEN, WIDGET_VOLL
    h = str(token_sha256 or "").strip().lower()
    if not (len(h) == 64 and all(c in "0123456789abcdef" for c in h)):
        raise ValueError("token_sha256 muss 64 Hexzeichen haben")
    neu = lauschen_pruefen(lauschen, True) if lauschen is not None else WIDGET_LAUSCHEN
    with _SCHREIBEN:
        with open(CFG_PFAD, encoding="utf-8") as f:
            roh = json.load(f)
        w = roh.get("widget") if isinstance(roh.get("widget"), dict) else {}
        w["token_sha256"] = h
        if lauschen is not None:
            w["lauschen"] = str(lauschen).strip()
        if voll is not None:
            w["voll"] = bool(voll)
        roh["widget"] = w
        tmp = CFG_PFAD + ".neu"
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(json.dumps(roh, indent=2, ensure_ascii=False) + "\n")
        os.replace(tmp, CFG_PFAD)
        WIDGET_TOKEN_SHA256, WIDGET_AKTIV, WIDGET_LAUSCHEN = h, True, neu
        if voll is not None: WIDGET_VOLL = bool(voll)
