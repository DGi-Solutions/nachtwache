"""Konfiguration des Dashboards (config.json) und Aufbau der Abruf-Befehle.

Das Dashboard liest zwei Dinge, nur lesend:
  1. die Status-Datei (status.json) des Sammlers und
  2. die Auftragsordner der Warteschlange (laeuft/, neu/, fertig/).
Beides liegt entweder auf einem anderen Rechner (Quelle "ssh") oder lokal (Quelle "lokal", z. B. Demo).
"""
import json, os, secrets, shlex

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
