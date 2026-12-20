import hashlib, http.client, os, shutil, socket, ssl, stat, sys, tempfile, threading, unittest, urllib.parse

WURZEL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
os.environ["NACHTWACHE_CONFIG"] = os.path.join(WURZEL, "demo", "config.demo.json")   # Demo-Konfiguration, keine echten Daten
sys.path.insert(0, WURZEL)
import konfig, kopplung, server, tls  # noqa: E402


def freier_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p


class Zertifikat(unittest.TestCase):
    def setUp(self): self.tmp = tempfile.mkdtemp(); self.ordner = os.path.join(self.tmp, "tls")
    def tearDown(self): shutil.rmtree(self.tmp)

    def test_rechte_fingerabdruck_und_wiederverwendung(self):
        cert, key = tls.sichern(self.ordner)
        self.assertEqual(stat.S_IMODE(os.stat(key).st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(os.stat(self.ordner).st_mode), 0o700)
        fp = tls.fingerabdruck(cert)
        self.assertRegex(fp, r"^[0-9a-f]{64}$")
        self.assertEqual(tls.fingerabdruck(tls.sichern(self.ordner)[0]), fp, "ein vorhandenes, gültiges Zertifikat bleibt")
        self.assertEqual(sorted(os.listdir(self.ordner)), ["cert.pem", "key.pem"], "keine Reste")

    def test_kaputtes_zertifikat_wird_ersetzt(self):
        cert, key = tls.sichern(self.ordner); alt = tls.fingerabdruck(cert)
        with open(cert, "w") as f: f.write("kaputt")
        cert, key = tls.sichern(self.ordner)
        self.assertNotEqual(tls.fingerabdruck(cert), alt)
        tls.kontext(cert, key)   # passt zusammen


class Anschluss(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.alt = (konfig.CFG_PFAD, server.TLS_IMMER, server._w_adr, server._w_srv, server._w_fp)
        konfig.CFG_PFAD = os.path.join(self.tmp, "config.json")
        server._w_adr = server._w_srv = server._w_fp = None
    def tearDown(self):
        if server._w_srv: server._w_srv.shutdown(); server._w_srv.server_close()
        konfig.CFG_PFAD, server.TLS_IMMER, server._w_adr, server._w_srv, server._w_fp = self.alt
        shutil.rmtree(self.tmp)

    def test_tls_noetig(self):
        server.TLS_IMMER = False
        for h, erwartet in (("192.168.1.20", True), ("10.0.0.5", True), ("example.com", True), ("127.0.0.1", False), ("::1", False), ("localhost", False)):
            self.assertEqual(server.tls_noetig(h), erwartet, h)
        server.TLS_IMMER = True; self.assertTrue(server.tls_noetig("127.0.0.1"))

    def test_verschluesselt_nur_mit_dem_festen_zertifikat_und_nie_im_klartext(self):
        server.TLS_IMMER = True; port = freier_port()
        server.widget_listener_starten(("127.0.0.1", port))
        self.assertRegex(server._w_fp, r"^[0-9a-f]{64}$")
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT); ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE
        with socket.create_connection(("127.0.0.1", port), timeout=5) as roh, ctx.wrap_socket(roh) as s:
            self.assertEqual(hashlib.sha256(s.getpeercert(binary_form=True)).hexdigest(), server._w_fp)
            self.assertIn(s.version(), ("TLSv1.2", "TLSv1.3"))
            s.sendall(b"GET /api/widget HTTP/1.0\r\nHost: x\r\n\r\n"); antwort = s.recv(200)
        self.assertTrue(antwort.startswith(b"HTTP/1.0 404") or antwort.startswith(b"HTTP/1.0 401"), antwort[:40])
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)   # Klartext auf dem verschlüsselten Anschluss: keine Antwort
        with self.assertRaises((http.client.HTTPException, OSError)):
            c.request("GET", "/api/widget"); c.getresponse().read()

    def test_zu_altes_tls_wird_abgelehnt(self):
        server.TLS_IMMER = True; port = freier_port(); server.widget_listener_starten(("127.0.0.1", port))
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT); ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE
        try:
            ctx.maximum_version = ssl.TLSVersion.TLSv1_1
        except (ValueError, ssl.SSLError):
            self.skipTest("Dieses OpenSSL spricht kein TLS 1.1 mehr")
        with self.assertRaises((ssl.SSLError, OSError)):
            with socket.create_connection(("127.0.0.1", port), timeout=5) as roh, ctx.wrap_socket(roh): pass

    def test_loopback_bleibt_ohne_tls(self):
        server.TLS_IMMER = False; port = freier_port()
        server.widget_listener_starten(("127.0.0.1", port))
        self.assertIsNone(server._w_fp)
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=5); c.request("GET", "/api/widget")
        self.assertIn(c.getresponse().status, (401, 404))

    def test_link_traegt_fingerabdruck_und_https(self):
        fp = "ab" * 32
        q = urllib.parse.parse_qs(urllib.parse.urlsplit(kopplung.link("192.168.1.20", 8790, "code_1", fp)).query)
        self.assertEqual((q["a"], q["c"], q["f"]), (["https://192.168.1.20:8790"], ["code_1"], [fp]))
        q = urllib.parse.parse_qs(urllib.parse.urlsplit(kopplung.link("127.0.0.1", 8790, "code_1")).query)
        self.assertEqual((q["a"], "f" in q), (["http://127.0.0.1:8790"], False))


if __name__ == "__main__":
    unittest.main()
