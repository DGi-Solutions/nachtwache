#!/usr/bin/env python3
"""Nachtwache: nur lesend, nur 127.0.0.1. Holt status.json (per SSH oder lokal) alle 5 s."""
import json, os, re, secrets, sys, subprocess, threading, time, http.server, datetime, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import konfig, auftraege, verlauf, widget, kopplung, qr, tls
import ssl, ipaddress
import hashlib, hmac

HERE = os.path.dirname(os.path.abspath(__file__))
CMD = konfig.befehl("cat", konfig.STATUS_JSON)
PREISE = next((p for p in (os.path.join(konfig.BASE_DIR, "preise.json"), os.path.join(HERE, "preise.json")) if os.path.exists(p)), os.path.join(HERE, "preise.json"))
TAGE = os.path.join(konfig.DATEN, "tageswerte.json")
POLL_PAUSE = 5
state = {"daten": None, "geholt": 0, "fehler": "noch keine Daten"}
lock = threading.Lock()
KOPPLUNG = kopplung.Kopplung()
KOPPLUNG_PORTS = range(8790, 8800)   # hier sucht die Kopplung einen freien Port für den Widget-Anschluss, wenn keiner konfiguriert ist
_w_adr = None                        # (Adresse, Port) des laufenden Widget-Anschlusses
_w_srv = None
_w_lock = threading.Lock()
EIN_ZEITEN = []   # Zeitpunkte der letzten angenommenen neuen Aufträge (Rate-Limit)
EIN_STEUER = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")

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

def claude_anteil(v, heute_eur, monat_eur, kurs):
    """Anteil des lokalen Arbeiters an „lokal + Claude“, beides zu Listenpreisen. v: optionales Feld claude_verbrauch der Statusdatei."""
    try:
        h, m = float(v["usd_heute"]) * kurs, float(v["usd_monat"]) * kurs
        if not (0 <= h < 1e9 and 0 < m < 1e9): return None
        return {"heute_eur": round(h, 2), "monat_eur": round(m, 2), "umfang": str(v.get("umfang") or "")[:60],
                "heute_pct": round(100 * heute_eur / (heute_eur + h), 1) if heute_eur + h > 0 else None,
                "monat_pct": round(100 * monat_eur / (monat_eur + m), 1)}
    except (KeyError, TypeError, ValueError, AttributeError):
        return None

def ersparnis(d):
    """Gegenwert der lokal erzeugten Token zu Claude-API-Preisen. Spanne: unten Eingabe zum Cache-Lesepreis, oben zum vollen Preis.
    Oben steht die Vorauswahl aus preise.json, unter „vergleiche“ dieselbe Rechnung für jedes eingetragene Modell."""
    try:
        c = json.load(open(PREISE)); kurs = float(c["usd_eur"]); std = c["modell"]; c["modelle"][std]
        tage = tage_laden(); heute = datum_ok(d.get("stand")) or datetime.date.today().isoformat(); monat = heute[:7]
        h = tage.get(heute, {"ein": 0, "aus": 0})
        mon = [v for k, v in tage.items() if k.startswith(monat)]
        ein_m, aus_m = sum(v["ein"] for v in mon), sum(v["aus"] for v in mon)
        erste = min((k for k in tage if k.startswith(monat)), default=heute)
        def rechnen(kennung, m):
            def teile(ein, aus):
                return {"aus": round(aus / 1e6 * m["aus"] * kurs, 2), "ein_cache": round(ein / 1e6 * m["cache"] * kurs, 2),
                        "ein_voll": round(ein / 1e6 * m["ein"] * kurs, 2)}
            th, tm = teile(h["ein"], h["aus"]), teile(ein_m, aus_m)
            hn, ho = th["aus"] + th["ein_cache"], th["aus"] + th["ein_voll"]
            mn, mo = tm["aus"] + tm["ein_cache"], tm["aus"] + tm["ein_voll"]
            return {"id": kennung, "modell": m["name"],
                    "heute": [round(hn, 2), round(ho, 2)], "monat": [round(mn, 2), round(mo, 2)], "teile_heute": th, "teile_monat": tm}
        alle = []
        for kennung, m in c["modelle"].items():
            try:
                alle.append(rechnen(kennung, m))
            except (KeyError, TypeError, ValueError):
                if kennung == std: raise
        wahl = next(x for x in alle if x["id"] == std)
        # Anteile immer mit der Vorauswahl rechnen: Wie viel der lokale Arbeiter übernimmt, hängt nicht vom gewählten Vergleichsmodell ab
        anteil = claude_anteil(d.get("claude_verbrauch"), wahl["heute"][0], wahl["monat"][0], kurs)
        if anteil:
            anteil.update(basis=wahl["modell"], lokal_eur=wahl["monat"][0])
        for x in alle:
            x.update(claude=anteil, basis_modell=wahl["modell"], basis_monat=wahl["monat"])
        return dict(wahl, plan_eur=c["plan_eur_pro_monat"], kurs=kurs, monat_seit=erste, tage=len(mon), vergleiche=alle)
    except Exception as e:
        return {"fehler": str(e)[:100]}

def mit_luefter_max(d):
    """Trägt die Höchstdrehzahlen aus der Konfiguration ein; damit füllt die Seite die Lüfterkreise."""
    nl = d.get("nas_luefter") if isinstance(d, dict) else None
    grenzen = konfig.CFG.get("luefter_max")
    if not isinstance(nl, dict) or not isinstance(grenzen, dict):
        return d
    zusatz = {feld: grenzen[name] for feld, name in (("sys_max_rpm", "system"), ("cpu_max_rpm", "prozessor"))
              if isinstance(grenzen.get(name), (int, float)) and grenzen[name] > 0}
    return dict(d, nas_luefter=dict(nl, **zusatz)) if zusatz else d

def antwort_fuer(pfad, voller_pfad):
    """Die Daten hinter /status, /api/auftraege, /api/verlauf und /api/auftrag; Seite und App (über /api/app/…) bekommen dasselbe."""
    params = urllib.parse.parse_qs(urllib.parse.urlsplit(voller_pfad).query)
    if pfad == "/status":
        with lock:
            st = dict(state)
        if st["daten"]:
            st["daten"] = mit_luefter_max(verlauf.bereinigt(st["daten"]))
            st["ersparnis"] = ersparnis(st["daten"])
        st["auftraege_heute"] = auftraege.zaehler_heute()
        tg = tage_laden()
        st["gesamt"] = {"ein": sum(v["ein"] for v in tg.values()), "aus": sum(v["aus"] for v in tg.values()),
                        "anfragen": sum(v["anfragen"] for v in tg.values()), "seit": min(tg) if tg else None, "tage": len(tg)}
        return {**st, "jetzt": time.time(), "seite": int(os.path.getmtime(os.path.join(HERE, "index.html")))}
    if pfad == "/api/auftraege":
        with lock:
            d = state["daten"]
        pos = [a["id"] for a in ((d or {}).get("warteschlange", {}).get("wartend_liste") or [])]
        antwort = auftraege.liste(pos, params)
        antwort["prio_angefragt"] = prio_angefragt()
        return antwort
    if pfad == "/api/verlauf":
        return verlauf.abfrage((params.get("bereich") or ["2h"])[0])
    return auftraege.detail((params.get("id") or [""])[0])   # /api/auftrag


APP_WEGE = {"/api/app/status": "/status", "/api/app/auftraege": "/api/auftraege", "/api/app/verlauf": "/api/verlauf", "/api/app/auftrag": "/api/auftrag"}


def seite_html(nonce, koppeln=False):
    """Seite mit eingebetteter Konfiguration; jedes <script> trägt die Nonce dieser Antwort (Content-Security-Policy).
    koppeln=True nur, wenn die Seite lokal (nicht über Tunnel) geöffnet wurde: dann zeigt sie „iPhone koppeln“ und kennt das Seiten-Token dafür."""
    h = open(os.path.join(HERE, "index.html"), encoding="utf-8").read()
    d = konfig.seiten_konfig()
    if koppeln: d["koppeln"] = True; d["token"] = konfig.TOKEN
    cfg = "<script>window.CFG=" + json.dumps(d, ensure_ascii=False).replace("<", "\\u003c") + ";</script>"
    return h.replace("<!--CFG-->", cfg).replace("<script>", f'<script nonce="{nonce}">').encode("utf-8")


CSP_DATEN = "default-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"


def csp_seite(nonce):
    # Skripte nur mit Nonce (keine Inline-Handler, kein eval). style-src 'unsafe-inline' ist nötig, weil die Seite
    # style-Attribute setzt; ohne externe Ziele (img nur data:, connect nur eigene Adresse) bleibt CSS-Einschleusung folgenlos.
    return (f"default-src 'none'; script-src 'nonce-{nonce}'; style-src 'unsafe-inline'; img-src data:; connect-src 'self'; "
            "base-uri 'none'; form-action 'none'; frame-ancestors 'none'")


def prio_angefragt():
    """IDs, für die „Vorziehen“ schon angefragt wurde (Ausgang und dessen Unterordner erledigt/)."""
    if not konfig.PRIO_AUSGANG: return []
    ids = set()
    for ordner in (konfig.PRIO_AUSGANG, os.path.join(konfig.PRIO_AUSGANG, "erledigt")):
        try:
            for n in os.listdir(ordner):
                if n.endswith(".json") and auftraege.ID_RE.match(n[:-5]): ids.add(n[:-5])
        except OSError:
            pass
    return sorted(ids)[:500]


class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def _json(self, code, obj):
        body = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8"); self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff"); self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer"); self.send_header("Content-Security-Policy", CSP_DATEN)
        self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)

    def do_POST(self):
        """Zwei ausschaltbare Schreibwege (nur wenn konfiguriert): „Vorziehen“ und „Neuer Auftrag“. Beide legen nur eine kleine Anfragedatei ab."""
        host = (self.headers.get("Host") or "").strip().lower()
        if host not in konfig.ERLAUBTE_HOSTS:
            self.send_error(421, "Misdirected Request"); return
        pfad = self.path.split("?")[0]
        if pfad == "/api/koppeln/start":
            self._koppeln_start(); return
        if pfad == "/api/koppeln/seite":
            self._koppeln_seite(); return
        ausgang = {"/api/prioritaet": konfig.PRIO_AUSGANG, "/api/neu": konfig.EIN_AUSGANG}.get(pfad)
        if not ausgang:
            self.send_error(404); return
        # Fremde Seiten: weder Sec-Fetch-Site noch Origin dürfen von außen kommen; zusätzlich ein Token, das nur die eigene Seite kennt
        if (self.headers.get("Sec-Fetch-Site") or "same-origin") != "same-origin":
            self.send_error(403, "Forbidden"); return
        ursprung = self.headers.get("Origin")
        if ursprung is not None and ursprung.strip().lower() != "http://" + host:
            self.send_error(403, "Forbidden"); return
        if not secrets.compare_digest(self.headers.get("X-Nachtwache-Token") or "", konfig.TOKEN):
            self.send_error(403, "Forbidden"); return
        if (self.headers.get("Content-Type") or "").split(";")[0].strip().lower() != "application/json":
            self.send_error(415, "Unsupported Media Type"); return
        try:
            laenge = int(self.headers.get("Content-Length") or "0")
        except ValueError:
            laenge = -1
        if not 0 < laenge <= (512 if pfad == "/api/prioritaet" else 20000):
            self.send_error(413, "Payload Too Large"); return
        try:
            nutzlast = json.loads(self.rfile.read(laenge).decode("utf-8"))
            if not isinstance(nutzlast, dict): raise ValueError
        except Exception:
            self.send_error(400, "Bad Request"); return
        if pfad == "/api/prioritaet":
            auftrag = nutzlast.get("id")
            if not isinstance(auftrag, str) or not auftraege.ID_RE.match(auftrag):
                self.send_error(400, "Bad Request"); return
            with lock:
                d = state["daten"]
            wartend = [a.get("id") for a in ((d or {}).get("warteschlange", {}).get("wartend_liste") or [])]
            if auftrag not in wartend:
                self._json(404, {"ok": False, "fehler": "nicht mehr in der Warteschlange"}); return
            self._anfrage_ablegen(ausgang, auftrag, {"id": auftrag, "aktion": "vorziehen"}); return
        # Neuer Auftrag / Frage: Projekt aus der Konfiguration, Art, Text (begrenzt, ohne Steuerzeichen), höchstens 10 pro Stunde
        projekt, art, text = nutzlast.get("projekt"), nutzlast.get("typ"), nutzlast.get("text")
        if projekt not in konfig.PROJEKT_KEYS or art not in ("frage", "aufgabe") or not isinstance(text, str):
            self.send_error(400, "Bad Request"); return
        text = text.replace("\r\n", "\n").strip()
        if not 1 <= len(text) <= 4000 or EIN_STEUER.search(text):
            self.send_error(400, "Bad Request"); return
        jetzt = time.time()
        with lock:
            EIN_ZEITEN[:] = [t for t in EIN_ZEITEN if jetzt - t < 3600]
            if len(EIN_ZEITEN) >= 10:
                self._json(429, {"ok": False, "fehler": "zu viele Aufträge in der letzten Stunde"}); return
            EIN_ZEITEN.append(jetzt)
        i = "e" + time.strftime("%Y%m%d-%H%M%S") + "-" + secrets.token_hex(3)
        self._anfrage_ablegen(ausgang, i, {"id": i, "aktion": "neu", "projekt": projekt, "typ": art, "text": text})

    def _anfrage_ablegen(self, ausgang, name, inhalt):
        try:
            if len([n for n in os.listdir(ausgang) if n.endswith(".json")]) >= 100:
                self._json(429, {"ok": False, "fehler": "zu viele offene Anfragen"}); return
            ziel = os.path.join(ausgang, name + ".json")
            tmp = ziel + ".tmp"
            fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            inhalt = dict(inhalt, gewuenscht=datetime.datetime.now().astimezone().isoformat(timespec="seconds"))
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(inhalt, f, ensure_ascii=False)
            os.replace(tmp, ziel)
        except OSError:
            self._json(500, {"ok": False, "fehler": "Ausgang nicht beschreibbar"}); return
        self._json(200, {"ok": True, "id": name})
    def _nur_lokal(self):
        """True nur bei einer Anfrage von diesem Rechner selbst: Gegenstelle Loopback, Host exakt die lokale Adresse (kein Tunnel-Hostname),
        keine Proxy-Kopfzeilen."""
        host = (self.headers.get("Host") or "").strip().lower()
        lokal = self.client_address[0] in ("127.0.0.1", "::1") and host in (f"127.0.0.1:{konfig.PORT}", f"localhost:{konfig.PORT}", f"[::1]:{konfig.PORT}")
        weiter = any(k.lower().startswith(("cf-", "x-forwarded", "forwarded", "x-real-ip", "true-client-ip", "via")) for k in self.headers.keys())
        return lokal and not weiter

    def _koppeln_seite(self):
        """Für die Seite selbst („iPhone koppeln“ im Browser): wie der Start für die Menüleiste, aber nur mit dem Seiten-Token und nur von der
        eigenen Seite (Origin und Sec-Fetch-Site müssen passen). Liefert die QR-Matrix, nie den Code oder Schlüssel im Klartext."""
        host = (self.headers.get("Host") or "").strip().lower()
        origin, site = self.headers.get("Origin"), self.headers.get("Sec-Fetch-Site")
        if (not self._nur_lokal() or (origin is not None and origin.lower() != "http://" + host)
                or (site is not None and site.lower() != "same-origin")
                or not secrets.compare_digest(self.headers.get("X-Nachtwache-Token") or "", konfig.TOKEN)):
            self.send_error(403, "Forbidden"); return
        try:
            adr = widget_listener_sicherstellen()
        except OSError as e:
            self._json(503, {"ok": False, "fehler": "Kopplung nicht möglich: " + str(e)[:80]}); return
        try:
            n = int(self.headers.get("Content-Length") or "0")
            voll = bool(json.loads(self.rfile.read(n).decode("utf-8")).get("voll")) if 0 < n <= 200 else True
        except (ValueError, AttributeError, UnicodeDecodeError):
            voll = True
        code = KOPPLUNG.starten(voll=voll)
        try:
            zeilen = qr.zeilen(qr.erzeuge(kopplung.link(adr[0], adr[1], code, _w_fp)))
        except ValueError:
            self._json(500, {"ok": False, "fehler": "Link zu lang für den QR-Code"}); return
        self._json(200, {"ok": True, "zeilen": zeilen, "gueltig_s": kopplung.GUELTIG_S, "adresse": ("https://" if _w_fp else "http://") + kopplung.adresse_text(*adr)})

    def _koppeln_start(self):
        """Nur für die Menüleisten-App auf diesem Rechner: neuer Einmalcode und Link für den QR-Code. Nie über Tunnel oder aus dem Browser."""
        if not self._nur_lokal() or self.headers.get("Origin") is not None or self.headers.get("Sec-Fetch-Site") is not None:
            self.send_error(403, "Forbidden"); return
        try:
            adr = widget_listener_sicherstellen()
        except OSError as e:
            self._json(503, {"ok": False, "fehler": "Kopplung nicht möglich: " + str(e)[:80]}); return
        code = KOPPLUNG.starten(voll=True)   # Menüleiste: Vollansicht gehört dazu (abschaltbar mit widget.voll=false in der config.json)
        self._json(200, {"ok": True, "url": kopplung.link(adr[0], adr[1], code, _w_fp), "gueltig_s": kopplung.GUELTIG_S, "adresse": ("https://" if _w_fp else "http://") + kopplung.adresse_text(*adr)})

    def _koppeln_einloesen(self):
        """Am Widget-Anschluss: löst den Einmalcode ein, erzeugt den Zugriffsschlüssel, speichert nur dessen Hash und gibt ihn einmal zurück."""
        if (self.headers.get("Content-Type") or "").split(";")[0].strip().lower() != "application/json":
            self.send_error(415, "Unsupported Media Type"); return
        try:
            laenge = int(self.headers.get("Content-Length") or "0")
        except ValueError:
            laenge = -1
        if not 0 < laenge <= 512:
            self.send_error(413, "Payload Too Large"); return
        try:
            nutzlast = json.loads(self.rfile.read(laenge).decode("utf-8"))
            code = nutzlast.get("code") if isinstance(nutzlast, dict) else None
        except Exception:
            self.send_error(400, "Bad Request"); return
        if _w_adr is None or not KOPPLUNG.einloesen(code):
            time.sleep(0.5)   # bremst Raten; der Code hat 128 Bit und verfällt nach 5 Fehlversuchen
            self._json(403, {"ok": False, "fehler": "Kopplungscode ungültig oder abgelaufen"}); return
        schluessel = secrets.token_urlsafe(32)
        try:
            konfig.widget_speichern(hashlib.sha256(schluessel.encode()).hexdigest(), kopplung.adresse_text(*_w_adr), voll=KOPPLUNG.voll)
        except (OSError, ValueError):
            self._json(500, {"ok": False, "fehler": "Konfiguration nicht beschreibbar"}); return
        self._json(200, {"ok": True, "schluessel": schluessel, "name": str(konfig.CFG.get("arbeiter") or "Arbeiter")[:40], "voll": bool(konfig.WIDGET_VOLL)})

    def _schluessel_ok(self):
        """True bei richtigem Zugriffsschlüssel (Authorization: Bearer ...); sonst ist die Antwort (404 aus, 401 falsch) schon gesendet."""
        if not konfig.WIDGET_AKTIV:
            self.send_error(404); return False
        kopf = (self.headers.get("Authorization") or "").strip()
        rohschluessel = kopf[7:].strip() if kopf[:7].lower() == "bearer " else ""
        gesehen = hashlib.sha256(rohschluessel.encode("utf-8", "replace")).hexdigest()
        if not rohschluessel or len(rohschluessel) > 200 or not hmac.compare_digest(gesehen, konfig.WIDGET_TOKEN_SHA256):
            time.sleep(0.5)   # bremst Raten; der Schlüssel hat 256 Bit
            self._json(401, {"ok": False, "fehler": "Zugriffsschlüssel fehlt oder falsch"}); return False
        return True

    def _widget(self):
        """Lese-Endpunkt für Widgets: nur mit Zugriffsschlüssel, sonst 404 (aus) oder 401. Zahlen und ein Zustandswort;
        nur mit freigegebener Vollansicht (widget.voll) zusätzlich der laufende Auftrag."""
        if not self._schluessel_ok(): return
        with lock:
            st = dict(state)
        antwort = widget.bauen(st, auftraege.zaehler_heute(), konfig.CFG.get("arbeiter"))
        antwort["voll"] = bool(konfig.WIDGET_VOLL)
        if konfig.WIDGET_VOLL:
            antwort["lauf"] = widget.lauf(st.get("daten"), auftraege.fortschritt_laufend())
        self._json(200, antwort)

    def _app(self, pfad):
        """Vollansicht für die App: dieselben Daten wie die Seite (Status, Aufträge, Verlauf, Auftragsdetail). Nur mit Zugriffsschlüssel
        und nur, wenn widget.voll an ist (bei der Kopplung gewählt); sonst 404."""
        if not konfig.WIDGET_VOLL:
            self.send_error(404); return
        if not self._schluessel_ok(): return
        self._json(200, antwort_fuer(APP_WEGE[pfad], self.path))

    def do_GET(self):
        # Schutz vor DNS-Rebinding: nur die eigenen Adressen als Host zulassen
        if (self.headers.get("Host") or "").strip().lower() not in konfig.ERLAUBTE_HOSTS:
            self.send_error(421, "Misdirected Request"); return
        pfad = self.path.split("?")[0]
        # Fremde Seiten dürfen die Schnittstellen nicht anstoßen (Sec-Fetch-Site: cross-site/same-site); Seitenaufruf bleibt frei
        if pfad not in ("/", "/index.html") and (self.headers.get("Sec-Fetch-Site") or "same-origin") not in ("same-origin", "none"):
            self.send_error(403, "Forbidden"); return
        nonce = None
        if pfad == "/api/widget":
            self._widget(); return
        if pfad in ("/status", "/api/auftraege", "/api/verlauf", "/api/auftrag"):
            body = json.dumps(antwort_fuer(pfad, self.path), ensure_ascii=False).encode()
            ctype = "application/json; charset=utf-8"
        elif self.path.split("?")[0] in ("/", "/index.html"):
            nonce = secrets.token_urlsafe(16); body = seite_html(nonce, self._nur_lokal()); ctype = "text/html; charset=utf-8"
        else:
            self.send_error(404); return
        self.send_response(200)
        self.send_header("Content-Type", ctype); self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff"); self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", csp_seite(nonce) if nonce else CSP_DATEN)
        self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)

class W(H):
    """Zweiter Anschluss (widget.lauschen): liefert ausschließlich /api/widget, nichts sonst."""
    def do_GET(self):
        pfad = self.path.split("?")[0]
        if pfad == "/api/widget":
            self._widget()
        elif pfad in APP_WEGE:
            self._app(pfad)
        else:
            self.send_error(404)
    def do_POST(self):
        if self.path.split("?")[0] != "/api/koppeln":
            self.send_error(405); return
        self._koppeln_einloesen()


TLS_IMMER = False   # nur für Tests: auch auf Loopback verschlüsseln
_w_fp = None        # Fingerabdruck des Zertifikats des Widget-Anschlusses (None = Anschluss nur auf diesem Rechner, unverschlüsselt)


def tls_noetig(host):
    """Verschlüsselt wird jeder Anschluss, der nicht nur auf diesem Rechner lauscht (Loopback: z. B. für einen Tunnel auf demselben Rechner)."""
    if TLS_IMMER:
        return True
    try:
        return not ipaddress.ip_address(host).is_loopback
    except ValueError:
        return host.lower() != "localhost"


class TlsServer(http.server.ThreadingHTTPServer):
    """Handshake erst im Verbindungs-Thread (ein stockender Client hält nicht den Annahmekreis auf), mit Zeitlimit."""
    ctx = None

    def get_request(self):
        s, a = self.socket.accept()
        s.settimeout(15)
        return self.ctx.wrap_socket(s, server_side=True, do_handshake_on_connect=False), a

    def handle_error(self, request, client_address):
        pass   # abgebrochene oder unverschlüsselte Verbindungen sind keine Meldung wert


def widget_listener_starten(adr):
    global _w_adr, _w_srv, _w_fp
    fp = None
    if tls_noetig(adr[0]):
        cert, key = tls.sichern(os.path.join(os.path.dirname(os.path.abspath(konfig.CFG_PFAD)), "tls"))
        fp = tls.fingerabdruck(cert)
        srv = TlsServer(adr, W)
        srv.ctx = tls.kontext(cert, key)
    else:
        srv = http.server.ThreadingHTTPServer(adr, W)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    _w_adr, _w_srv, _w_fp = (adr[0], adr[1]), srv, fp
    return srv


def widget_listener_sicherstellen():
    """(Adresse, Port) des Widget-Anschlusses: der laufende oder konfigurierte, sonst ein neuer auf der Adresse dieses Rechners im
    lokalen Netz. Konfiguriert wird er erst, wenn die Kopplung gelingt (ohne Schlüssel wäre eine Konfiguration ungültig)."""
    with _w_lock:
        if _w_adr:
            return _w_adr
        ip = kopplung.lan_adresse()
        for port in KOPPLUNG_PORTS:
            if port == konfig.PORT:
                continue
            try:
                widget_listener_starten((ip, port))
                return _w_adr
            except OSError:
                continue
        raise OSError("kein freier Port für den Widget-Anschluss")


if __name__ == "__main__":
    threading.Thread(target=poll, daemon=True).start()
    auftraege.start()
    if konfig.WIDGET_LAUSCHEN:
        widget_listener_starten(konfig.WIDGET_LAUSCHEN)
    http.server.ThreadingHTTPServer(("127.0.0.1", konfig.PORT), H).serve_forever()
