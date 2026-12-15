#!/usr/bin/env python3
"""Nachtwache: nur lesend, nur 127.0.0.1. Holt status.json (per SSH oder lokal) alle 5 s."""
import json, os, re, secrets, sys, subprocess, threading, time, http.server, datetime, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import konfig, auftraege, verlauf

HERE = os.path.dirname(os.path.abspath(__file__))
CMD = konfig.befehl("cat", konfig.STATUS_JSON)
PREISE = next((p for p in (os.path.join(konfig.BASE_DIR, "preise.json"), os.path.join(HERE, "preise.json")) if os.path.exists(p)), os.path.join(HERE, "preise.json"))
TAGE = os.path.join(konfig.DATEN, "tageswerte.json")
POLL_PAUSE = 5
state = {"daten": None, "geholt": 0, "fehler": "noch keine Daten"}
lock = threading.Lock()

def poll():
    while True:
        try:
            r = subprocess.run(CMD, capture_output=True, timeout=15)
            if r.returncode == 0:
                d = json.loads(r.stdout.decode("utf-8"))
                with lock:
                    state.update(daten=d, geholt=time.time(), fehler=None)
                tage_merken(d)
                try: verlauf.merke(d.get("verlauf"))
                except Exception: pass
            else:
                with lock:
                    state["fehler"] = "SSH: " + r.stderr.decode("utf-8", "replace").strip()[:120]
        except Exception as e:
            with lock:
                state["fehler"] = f"{type(e).__name__}: {e}"[:140]
        time.sleep(POLL_PAUSE)

def tage_lokal():
    """Gespeicherte Tageswerte; nur Schlüssel JJJJ-MM-TT mit Zählern >= 0 werden übernommen (Altlasten und Fremdes fallen weg)."""
    try: d = json.load(open(TAGE))
    except Exception: return {}
    if not isinstance(d, dict): return {}
    out = {}
    for k, v in d.items():
        if not (isinstance(k, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", k) and isinstance(v, dict)): continue
        try: out[k] = {f: max(0, int(v.get(f, 0) or 0)) for f in ("ein", "aus", "anfragen")}
        except (TypeError, ValueError, OverflowError): continue
    return out

def tage_laden():
    return tage_lokal()

def datum_ok(stand):
    """Nur ein echtes Datum (JJJJ-MM-TT) innerhalb von +-2 Tagen um heute gilt; alles andere wird ignoriert."""
    try:
        m = re.fullmatch(r"(\d{4}-\d{2}-\d{2})(?:[T ]\d{2}:\d{2}[0-9:.,+\-Zz]*)?", str(stand))
        if not m:
            return None
        tag = m.group(1)
        if abs((datetime.date.fromisoformat(tag) - datetime.date.today()).days) > 2:
            return None
        return tag
    except Exception:
        return None


def tage_merken(d):
    """Tageswerte (heute_ein/aus/anfragen) je Datum, monoton wachsend, damit die Monatssumme stimmt."""
    try:
        t = d["tokens"]; tag = datum_ok(d.get("stand"))
        if not tag:
            return
        tage = tage_lokal(); alt = tage.get(tag, {})
        neu = {k: max(0, int(t.get(f"heute_{k}", 0) or 0), int(alt.get(k, 0))) for k in ("ein", "aus", "anfragen")}
        if neu != alt:
            tage[tag] = neu
            tmp = TAGE + ".tmp"; json.dump(tage, open(tmp, "w")); os.replace(tmp, TAGE)
    except Exception:
        pass

def ersparnis(d):
    """Gegenwert der lokal erzeugten Token zu Claude-API-Preisen. Spanne: unten Eingabe zum Cache-Lesepreis, oben zum vollen Preis."""
    try:
        c = json.load(open(PREISE)); m = c["modelle"][c["modell"]]; kurs = float(c["usd_eur"])
        tage = tage_laden(); heute = datum_ok(d.get("stand")) or datetime.date.today().isoformat(); monat = heute[:7]
        def teile(ein, aus):
            return {"aus": round(aus / 1e6 * m["aus"] * kurs, 2), "ein_cache": round(ein / 1e6 * m["cache"] * kurs, 2),
                    "ein_voll": round(ein / 1e6 * m["ein"] * kurs, 2)}
        h = tage.get(heute, {"ein": 0, "aus": 0}); th = teile(h["ein"], h["aus"])
        mon = [v for k, v in tage.items() if k.startswith(monat)]
        tm = teile(sum(v["ein"] for v in mon), sum(v["aus"] for v in mon))
        hn, ho = th["aus"] + th["ein_cache"], th["aus"] + th["ein_voll"]
        mn, mo = tm["aus"] + tm["ein_cache"], tm["aus"] + tm["ein_voll"]
        erste = min((k for k in tage if k.startswith(monat)), default=heute)
        return {"modell": m["name"], "plan_eur": c["plan_eur_pro_monat"], "kurs": kurs,
                "heute": [round(hn, 2), round(ho, 2)], "monat": [round(mn, 2), round(mo, 2)],
                "monat_seit": erste, "tage": len(mon), "teile_heute": th, "teile_monat": tm}
    except Exception as e:
        return {"fehler": str(e)[:100]}

def seite_html(nonce):
    """Seite mit eingebetteter Konfiguration; jedes <script> trägt die Nonce dieser Antwort (Content-Security-Policy)."""
    h = open(os.path.join(HERE, "index.html"), encoding="utf-8").read()
    cfg = "<script>window.CFG=" + json.dumps(konfig.seiten_konfig(), ensure_ascii=False).replace("<", "\\u003c") + ";</script>"
    return h.replace("<!--CFG-->", cfg).replace("<script>", f'<script nonce="{nonce}">').encode("utf-8")


CSP_DATEN = "default-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"


def csp_seite(nonce):
    # Skripte nur mit Nonce (keine Inline-Handler, kein eval). style-src 'unsafe-inline' ist nötig, weil die Seite
    # style-Attribute setzt; ohne externe Ziele (img nur data:, connect nur eigene Adresse) bleibt CSS-Einschleusung folgenlos.
    return (f"default-src 'none'; script-src 'nonce-{nonce}'; style-src 'unsafe-inline'; img-src data:; connect-src 'self'; "
            "base-uri 'none'; form-action 'none'; frame-ancestors 'none'")


class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        # Schutz vor DNS-Rebinding: nur die eigenen Adressen als Host zulassen
        if (self.headers.get("Host") or "").strip().lower() not in konfig.ERLAUBTE_HOSTS:
            self.send_error(421, "Misdirected Request"); return
        pfad = self.path.split("?")[0]
        # Fremde Seiten dürfen die Schnittstellen nicht anstoßen (Sec-Fetch-Site: cross-site/same-site); Seitenaufruf bleibt frei
        if pfad not in ("/", "/index.html") and (self.headers.get("Sec-Fetch-Site") or "same-origin") not in ("same-origin", "none"):
            self.send_error(403, "Forbidden"); return
        nonce = None
        if self.path.split("?")[0] == "/status":
            with lock:
                st = dict(state)
            if st["daten"]: st["ersparnis"] = ersparnis(st["daten"])
            st["auftraege_heute"] = auftraege.zaehler_heute()
            tg = tage_laden()
            st["gesamt"] = {"ein": sum(v["ein"] for v in tg.values()), "aus": sum(v["aus"] for v in tg.values()),
                            "anfragen": sum(v["anfragen"] for v in tg.values()), "seit": min(tg) if tg else None, "tage": len(tg)}
            body = json.dumps({**st, "jetzt": time.time(), "seite": int(os.path.getmtime(os.path.join(HERE, "index.html")))}, ensure_ascii=False).encode()
            ctype = "application/json; charset=utf-8"
        elif self.path.split("?")[0] == "/api/auftraege":
            with lock:
                d = state["daten"]
            pos = [a["id"] for a in ((d or {}).get("warteschlange", {}).get("wartend_liste") or [])]
            params = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
            body = json.dumps(auftraege.liste(pos, params), ensure_ascii=False).encode()
            ctype = "application/json; charset=utf-8"
        elif self.path.split("?")[0] == "/api/verlauf":
            params = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
            body = json.dumps(verlauf.abfrage((params.get("bereich") or ["2h"])[0]), ensure_ascii=False).encode()
            ctype = "application/json; charset=utf-8"
        elif self.path.split("?")[0] == "/api/auftrag":
            params = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
            body = json.dumps(auftraege.detail((params.get("id") or [""])[0]), ensure_ascii=False).encode()
            ctype = "application/json; charset=utf-8"
        elif self.path.split("?")[0] in ("/", "/index.html"):
            nonce = secrets.token_urlsafe(16); body = seite_html(nonce); ctype = "text/html; charset=utf-8"
        else:
            self.send_error(404); return
        self.send_response(200)
        self.send_header("Content-Type", ctype); self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff"); self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", csp_seite(nonce) if nonce else CSP_DATEN)
        self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)

if __name__ == "__main__":
    threading.Thread(target=poll, daemon=True).start()
    auftraege.start()
    http.server.ThreadingHTTPServer(("127.0.0.1", konfig.PORT), H).serve_forever()
