"""Sicherheitstests: Host-Prüfung (DNS-Rebinding), Antwort-Header, Escaping der Eingabe.

Aufruf:  python3 -m unittest discover -s tests -v
Startet das Dashboard mit der Demo-Konfiguration auf einem freien Port; es werden keine echten Daten gelesen.
"""
import http.client, http.server, json, os, sys, threading, unittest

HIER = os.path.dirname(os.path.abspath(__file__))
WURZEL = os.path.dirname(HIER)
os.environ["NACHTWACHE_CONFIG"] = os.path.join(WURZEL, "demo", "config.demo.json")
sys.path.insert(0, WURZEL)
import auftraege, konfig, server  # noqa: E402


class Sicherheit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), server.H)
        cls.port = cls.srv.server_address[1]
        konfig.ERLAUBTE_HOSTS.add(f"127.0.0.1:{cls.port}")
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()

    def hole(self, pfad, host=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        c.putrequest("GET", pfad, skip_host=True)
        c.putheader("Host", host if host is not None else f"127.0.0.1:{self.port}")
        c.endheaders()
        r = c.getresponse()
        return r.status, dict(r.getheaders()), r.read()

    def test_fremder_host_wird_abgelehnt(self):
        for pfad in ("/", "/status", "/api/auftraege", "/api/auftrag?id=x", "/api/verlauf"):
            for host in ("evil.example", "evil.example:80", "127.0.0.1.evil.example", ""):
                self.assertEqual(self.hole(pfad, host)[0], 421, (pfad, host))

    def test_eigener_host_geht(self):
        self.assertEqual(self.hole("/status")[0], 200)

    def test_header(self):
        _, h, _ = self.hole("/")
        self.assertEqual(h.get("X-Content-Type-Options"), "nosniff")
        self.assertEqual(h.get("X-Frame-Options"), "DENY")
        self.assertIn("default-src 'none'", h.get("Content-Security-Policy", ""))
        self.assertIn("frame-ancestors 'none'", h.get("Content-Security-Policy", ""))

    def test_csp_mit_nonce_ohne_unsafe_inline_fuer_skripte(self):
        import re
        _, h1, b1 = self.hole("/"); _, h2, b2 = self.hole("/")
        n1 = re.search(r"script-src 'nonce-([^']+)'", h1["Content-Security-Policy"]).group(1)
        n2 = re.search(r"script-src 'nonce-([^']+)'", h2["Content-Security-Policy"]).group(1)
        self.assertNotEqual(n1, n2)                                   # je Antwort neu
        self.assertNotIn("'unsafe-inline'", h1["Content-Security-Policy"].split("style-src")[0])
        self.assertEqual(b1.decode().count("<script"), b1.decode().count(f'<script nonce="{n1}"'))   # jedes Skript trägt die Nonce
        _, hj, _ = self.hole("/status")
        self.assertNotIn("script-src", hj["Content-Security-Policy"])  # Datenantworten: gar keine Skripte erlaubt

    def test_querseiten_anfragen_werden_abgelehnt(self):
        def mit(pfad, site):
            c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
            c.putrequest("GET", pfad, skip_host=True); c.putheader("Host", f"127.0.0.1:{self.port}")
            if site: c.putheader("Sec-Fetch-Site", site)
            c.endheaders(); return c.getresponse().status
        for pfad in ("/status", "/api/auftraege", "/api/auftrag?id=w20260101-000000-aaaaaa", "/api/verlauf"):
            for site in ("cross-site", "same-site"):
                self.assertEqual(mit(pfad, site), 403, (pfad, site))
            for site in ("same-origin", "none", None):
                self.assertEqual(mit(pfad, site), 200, (pfad, site))
        self.assertEqual(mit("/", "cross-site"), 200)   # Seite selbst öffnen (Link von anderswo) bleibt möglich

    def test_stand_wird_geprueft(self):
        import datetime, json, os, tempfile
        for boese in ("!<b>XSS</b>", "2026-13-45", "1999-01-01", "9999-12-31", "", None, 5, "2026-12-15 <x>"):
            self.assertIsNone(server.datum_ok(boese), boese)
        heute = datetime.date.today().isoformat()
        self.assertEqual(server.datum_ok(heute + "T10:00:00+01:00"), heute)
        alt = server.TAGE
        server.TAGE = os.path.join(tempfile.mkdtemp(), "t.json")
        try:
            server.tage_merken({"stand": "!<b>XSS</b>", "tokens": {"heute_ein": 5, "heute_aus": 5, "heute_anfragen": 1}})
            self.assertFalse(os.path.exists(server.TAGE))
            server.tage_merken({"stand": heute, "tokens": {"heute_ein": -5, "heute_aus": 7, "heute_anfragen": 1}})
            self.assertEqual(json.load(open(server.TAGE))[heute], {"ein": 0, "aus": 7, "anfragen": 1})
        finally:
            server.TAGE = alt

    def test_schlechte_auftragsdateien_brechen_die_liste_nicht(self):
        import subprocess, tempfile, json, os
        q = tempfile.mkdtemp()
        for st in ("laeuft", "neu", "fertig"): os.makedirs(os.path.join(q, st))
        gut = {"id": "w20260101-000000-aaaaaa", "text": "Ziel: Gut", "von": "Tag/x", "rc": 0, "fertig": "2026-01-01T00:00:00"}
        boese = {"id": "w20260101-000000-bbbbbb", "text": 5, "antwort": ["x"], "von": 7, "fertig": 1, "erstellt": {"a": 1}, "rc": "x"}
        falsche_id = dict(gut, id="../../etc/passwd")
        for name, j in (("a", gut), ("b", boese), ("c", falsche_id), ("d", [1, 2])):
            json.dump(j, open(os.path.join(q, "fertig", name + ".json"), "w"))
        open(os.path.join(q, "fertig", "e.json"), "w").write("{kaputt")
        gross = os.path.join(q, "fertig", "g.json"); open(gross, "w").write('{"id": "w20260101-000000-cccccc", "text": "' + "x" * 2_100_000 + '"}')
        skript = auftraege.REMOTE_LISTE.replace(json.dumps(konfig.WARTESCHLANGE), json.dumps(q))
        out = json.loads(subprocess.run(["python3", "-"], input=skript.encode(), capture_output=True, timeout=30).stdout)
        self.assertEqual(sorted(j["id"] for j in out), ["w20260101-000000-aaaaaa", "w20260101-000000-bbbbbb"])
        for j in out:
            for k in ("von", "fertig", "erstellt", "prio", "modus", "repo", "fenster", "gestartet"):
                self.assertTrue(j[k] is None or isinstance(j[k], str), (k, j[k]))

    def test_fortschritt_wird_normalisiert(self):
        import subprocess, tempfile, json, os
        q = tempfile.mkdtemp()
        for st in ("laeuft", "neu", "fertig"): os.makedirs(os.path.join(q, st))
        faelle = {
            "w20260101-000000-000001": {"pct": 35, "schritt": "Entwurf", "rest_s": 900, "stand": "2026-01-01T10:00:00+01:00"},
            "w20260101-000000-000002": {"pct": 250, "schritt": "x" * 500, "rest_s": -5, "stand": 7},      # Grenzen/Typen
            "w20260101-000000-000003": {"pct": "50", "schritt": "x"},                                       # pct kein Zahlentyp
            "w20260101-000000-000004": {"pct": True},                                                       # bool ist keine Zahl
            "w20260101-000000-000005": "viel",                                                              # kein Objekt
            "w20260101-000000-000006": {"pct": float("nan")},                                               # NaN
            "w20260101-000000-000007": {"pct": -20, "rest_s": 1e12},                                        # negativ / absurd
            "w20260101-000000-000009": {"pct": None, "schritt": "Liest Dateien"},                           # nur der Schritt
        }
        for i, f in faelle.items():
            json.dump({"id": i, "text": "Ziel: T", "fortschritt": f}, open(os.path.join(q, "laeuft", i + ".json"), "w"))
        json.dump({"id": "w20260101-000000-000008", "text": "Ziel: T", "fortschritt": {"pct": 10}}, open(os.path.join(q, "fertig", "a.json"), "w"))
        skript = auftraege.REMOTE_LISTE.replace(json.dumps(konfig.WARTESCHLANGE), json.dumps(q))
        out = {j["id"]: j for j in json.loads(subprocess.run(["python3", "-"], input=skript.encode(), capture_output=True, timeout=30).stdout)}
        f = {k: v["fortschritt"] for k, v in out.items()}
        self.assertEqual(f["w20260101-000000-000001"], {"pct": 35, "schritt": "Entwurf", "rest_s": 900, "stand": "2026-01-01T10:00:00+01:00"})
        z = f["w20260101-000000-000002"]
        self.assertEqual((z["pct"], len(z["schritt"]), z["rest_s"], z["stand"]), (100, 120, None, None))
        for i in ("3", "4", "5", "6"): self.assertIsNone(f["w20260101-000000-00000" + i], i)
        z = f["w20260101-000000-000007"]; self.assertEqual((z["pct"], z["rest_s"]), (0, None))
        self.assertEqual((f["w20260101-000000-000009"]["pct"], f["w20260101-000000-000009"]["schritt"]), (None, "Liest Dateien"))
        self.assertIsNone(f["w20260101-000000-000008"])     # nur laufende Aufträge tragen den Fortschritt

    def test_altlasten_in_tageswerten_werden_gefiltert(self):
        """R3: Schlüssel aus früheren Ständen (kein Datum) oder negative Zähler dürfen nicht in Summen einfließen."""
        import json, os, tempfile
        alt = server.TAGE; server.TAGE = os.path.join(tempfile.mkdtemp(), "t.json")
        try:
            json.dump({"2026-12-15": {"ein": 5, "aus": 7, "anfragen": 1}, "!<b>XSS</b>": {"ein": 9, "aus": 9, "anfragen": 9},
                       "2026-12-14": {"ein": -5, "aus": "x", "anfragen": 2}, "2026-12-13": "kein-objekt", "1999-1-1": {"ein": 1}},
                      open(server.TAGE, "w"))
            self.assertEqual(server.tage_lokal(), {"2026-12-15": {"ein": 5, "aus": 7, "anfragen": 1}})
            open(server.TAGE, "w").write("[1, 2]"); self.assertEqual(server.tage_lokal(), {})
        finally:
            server.TAGE = alt

    def test_ssh_host_darf_nicht_mit_minus_beginnen(self):
        alt = dict(konfig.CFG["ssh"]), konfig.QUELLE
        konfig.QUELLE = "ssh"; konfig.CFG["ssh"].update(host="-oProxyCommand=x", key="", known_hosts="~/.ssh/known_hosts")
        try:
            with self.assertRaises(SystemExit): konfig.befehl("cat", "x")
            konfig.CFG["ssh"]["host"] = "ok-host"
            cmd = konfig.befehl("cat", "x"); self.assertEqual(cmd[-3:-1], ["--", "ok-host"])
        finally:
            konfig.CFG["ssh"].update(alt[0]); konfig.QUELLE = alt[1]

    def test_auftrags_id_wird_geprueft(self):
        for boese in ("../../etc/passwd", "x; rm -rf ~", "w20260101-000000-zzzzzz", "$(id)", ""):
            _, _, body = self.hole("/api/auftrag?id=" + __import__("urllib.parse").parse.quote(boese))
            self.assertIn("fehler", json.loads(body))

    def test_unbekannter_pfad(self):
        self.assertEqual(self.hole("/.git/config")[0], 404)

    def test_seite_maskiert_konfiguration(self):
        konfig.PROJEKTE.append({"key": "x", "name": "</script><script>alert(1)</script>"})
        try:
            body = self.hole("/")[2].decode()
        finally:
            konfig.PROJEKTE.pop()
        self.assertNotIn("</script><script>alert(1)", body)

    def test_datenordner_privat(self):
        self.assertEqual(os.stat(konfig.DATEN).st_mode & 0o077, 0)


if __name__ == "__main__":
    unittest.main()
