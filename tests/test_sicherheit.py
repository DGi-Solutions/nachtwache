"""Sicherheitstests: Host-Prüfung (DNS-Rebinding), Antwort-Header, Escaping der Eingabe.

Aufruf:  python3 -m unittest discover -s tests -v
Startet das Dashboard mit der Demo-Konfiguration auf einem freien Port; es werden keine echten Daten gelesen.
"""
import http.client, http.server, json, os, sys, threading, unittest

HIER = os.path.dirname(os.path.abspath(__file__))
WURZEL = os.path.dirname(HIER)
os.environ["CLAWBOT_DASHBOARD_CONFIG"] = os.path.join(WURZEL, "demo", "config.demo.json")
sys.path.insert(0, WURZEL)
import konfig, server  # noqa: E402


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
