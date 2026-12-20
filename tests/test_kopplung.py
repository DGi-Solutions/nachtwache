"""Tests der Kopplung: Einmalcode, Speichern nur des Hashs, Start nur lokal, Einlösen am Widget-Anschluss.

Aufruf:  python3 -I -m unittest discover -s tests -v   (Demo-Konfiguration, temporäre Kopie der config.json, keine echten Daten)
"""
import hashlib, http.client, http.server, json, os, shutil, stat, sys, tempfile, threading, unittest, urllib.parse

HIER = os.path.dirname(os.path.abspath(__file__))
WURZEL = os.path.dirname(HIER)
os.environ["NACHTWACHE_CONFIG"] = os.path.join(WURZEL, "demo", "config.demo.json")
sys.path.insert(0, WURZEL)
import konfig, kopplung, server  # noqa: E402


class Uhr:
    def __init__(self): self.t = 1000.0
    def __call__(self): return self.t


class Einmalcode(unittest.TestCase):
    def setUp(self):
        self.uhr = Uhr(); self.k = kopplung.Kopplung(self.uhr)

    def test_einmal_gueltig(self):
        c = self.k.starten()
        self.assertGreaterEqual(len(c), 20)
        self.assertTrue(self.k.einloesen(c))
        self.assertFalse(self.k.einloesen(c))

    def test_ohne_start_nie(self):
        for c in ("", "abc", None, 5, "x" * 500): self.assertFalse(self.k.einloesen(c))

    def test_laeuft_ab(self):
        c = self.k.starten(); self.uhr.t += kopplung.GUELTIG_S - 1
        self.assertTrue(self.k.einloesen(c))
        c = self.k.starten(); self.uhr.t += kopplung.GUELTIG_S + 1
        self.assertFalse(self.k.einloesen(c))

    def test_fehlversuche_sperren_den_code(self):
        c = self.k.starten()
        for _ in range(kopplung.MAX_FEHLVERSUCHE): self.assertFalse(self.k.einloesen("falsch"))
        self.assertFalse(self.k.einloesen(c))

    def test_neuer_start_ersetzt_den_alten(self):
        alt = self.k.starten(); neu = self.k.starten()
        self.assertFalse(self.k.einloesen(alt)); self.assertTrue(self.k.einloesen(neu))

    def test_link(self):
        l = kopplung.link("192.168.1.20", 8790, "abc_-123")
        u = urllib.parse.urlsplit(l); q = urllib.parse.parse_qs(u.query)
        self.assertEqual((u.scheme, u.netloc), ("nachtwache", "koppeln"))
        self.assertEqual((q["a"], q["c"]), (["http://192.168.1.20:8790"], ["abc_-123"]))
        self.assertIn("[::1]:8790", kopplung.adresse_text("::1", 8790))


class Speichern(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.pfad = os.path.join(self.tmp, "config.json")
        shutil.copy(konfig.CFG_PFAD, self.pfad)
        self.alt = (konfig.CFG_PFAD, konfig.WIDGET_AKTIV, konfig.WIDGET_TOKEN_SHA256, konfig.WIDGET_LAUSCHEN)
        konfig.CFG_PFAD = self.pfad

    def tearDown(self):
        konfig.CFG_PFAD, konfig.WIDGET_AKTIV, konfig.WIDGET_TOKEN_SHA256, konfig.WIDGET_LAUSCHEN = self.alt
        shutil.rmtree(self.tmp)

    def test_speichert_hash_und_adresse_atomar(self):
        vorher = json.load(open(self.pfad)); h = hashlib.sha256(b"x").hexdigest()
        konfig.widget_speichern(h, "127.0.0.1:18790")
        d = json.load(open(self.pfad))
        self.assertEqual(d["widget"], {"token_sha256": h, "lauschen": "127.0.0.1:18790"})
        for k, v in vorher.items():
            if k != "widget": self.assertEqual(d[k], v, k)
        self.assertEqual(stat.S_IMODE(os.stat(self.pfad).st_mode), 0o600)
        self.assertFalse(os.path.exists(self.pfad + ".neu"))
        self.assertEqual((konfig.WIDGET_AKTIV, konfig.WIDGET_TOKEN_SHA256, konfig.WIDGET_LAUSCHEN), (True, h, ("127.0.0.1", 18790)))

    def test_ungueltiges_aendert_nichts(self):
        roh = open(self.pfad, "rb").read()
        for h, l in (("kurz", None), ("g" * 64, None), (hashlib.sha256(b"x").hexdigest(), "0.0.0.0:8790"),
                     (hashlib.sha256(b"x").hexdigest(), "127.0.0.1:%d" % konfig.PORT), (hashlib.sha256(b"x").hexdigest(), "127.0.0.1:80")):
            with self.assertRaises(ValueError): konfig.widget_speichern(h, l)
        self.assertEqual(open(self.pfad, "rb").read(), roh)


class Ablauf(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(); cls.pfad = os.path.join(cls.tmp, "config.json")
        shutil.copy(konfig.CFG_PFAD, cls.pfad)
        cls.alt = (konfig.CFG_PFAD, konfig.WIDGET_AKTIV, konfig.WIDGET_TOKEN_SHA256, konfig.WIDGET_LAUSCHEN, kopplung.lan_adresse, server.KOPPLUNG_PORTS, server._w_adr, server._w_srv)
        konfig.CFG_PFAD = cls.pfad
        konfig.WIDGET_AKTIV, konfig.WIDGET_TOKEN_SHA256, konfig.WIDGET_LAUSCHEN = False, "", None
        kopplung.lan_adresse = lambda: "127.0.0.1"
        server.KOPPLUNG_PORTS = range(18790, 18800); server._w_adr = None; server._w_srv = None
        server.state.update(daten=None, geholt=0, fehler="test")
        cls.haupt = http.server.ThreadingHTTPServer(("127.0.0.1", 0), server.H)
        cls.p1 = cls.haupt.server_address[1]
        konfig.ERLAUBTE_HOSTS.add(f"127.0.0.1:{cls.p1}")
        threading.Thread(target=cls.haupt.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.haupt.shutdown()
        if server._w_srv: server._w_srv.shutdown()
        (konfig.CFG_PFAD, konfig.WIDGET_AKTIV, konfig.WIDGET_TOKEN_SHA256, konfig.WIDGET_LAUSCHEN, kopplung.lan_adresse,
         server.KOPPLUNG_PORTS, server._w_adr, server._w_srv) = cls.alt
        shutil.rmtree(cls.tmp)

    def anfrage(self, port, methode, pfad, host=None, koepfe=None, body=None, typ="application/json"):
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        c.putrequest(methode, pfad, skip_host=True); c.putheader("Host", host or f"127.0.0.1:{port}")
        for k, v in (koepfe or {}).items(): c.putheader(k, v)
        if body is not None:
            roh = body if isinstance(body, bytes) else json.dumps(body).encode()
            if typ: c.putheader("Content-Type", typ)
            c.putheader("Content-Length", str(len(roh))); c.endheaders(); c.send(roh)
        else:
            c.putheader("Content-Length", "0"); c.endheaders()
        r = c.getresponse(); return r.status, r.read()

    def start(self, **kw):
        kw.setdefault("host", f"127.0.0.1:{konfig.PORT}")
        return self.anfrage(self.p1, "POST", "/api/koppeln/start", **kw)

    def neu(self):
        st, body = self.start(); self.assertEqual(st, 200, body)
        j = json.loads(body); q = urllib.parse.parse_qs(urllib.parse.urlsplit(j["url"]).query)
        a = urllib.parse.urlsplit(q["a"][0]); return a.hostname, a.port, q["c"][0], j

    def test_01_start_nur_lokal_und_nicht_aus_dem_browser(self):
        h = f"127.0.0.1:{konfig.PORT}"
        for kw in ({"koepfe": {"Origin": "http://evil.example"}}, {"koepfe": {"Sec-Fetch-Site": "same-origin"}}, {"koepfe": {"Sec-Fetch-Site": "none"}},
                   {"koepfe": {"Cf-Connecting-Ip": "203.0.113.5"}}, {"koepfe": {"X-Forwarded-For": "203.0.113.5"}}, {"koepfe": {"Forwarded": "for=1.2.3.4"}}):
            self.assertEqual(self.start(host=h, **kw)[0], 403, kw)
        self.assertEqual(self.start(host="evil.example")[0], 421)
        konfig.ERLAUBTE_HOSTS.add("tunnel.example")   # ein Tunnel-Hostname darf den Start nicht freischalten
        try: self.assertEqual(self.start(host="tunnel.example")[0], 403)
        finally: konfig.ERLAUBTE_HOSTS.discard("tunnel.example")
        self.assertIsNone(server._w_adr, "ohne gültigen Start darf kein Anschluss entstehen")

    def test_02_einloesen_erzeugt_schluessel_und_speichert_nur_den_hash(self):
        host, port, code, j = self.neu()
        self.assertEqual((host, j["gueltig_s"]), ("127.0.0.1", kopplung.GUELTIG_S)); self.assertIn(port, server.KOPPLUNG_PORTS)
        self.assertEqual(self.anfrage(port, "GET", "/api/widget", koepfe={"Authorization": "Bearer x"})[0], 404, "vor der Kopplung aus")
        st, body = self.anfrage(port, "POST", "/api/koppeln", body={"code": code}); self.assertEqual(st, 200, body)
        e = json.loads(body); schluessel = e["schluessel"]
        self.assertGreaterEqual(len(schluessel), 40); self.assertEqual(e["name"], str(konfig.CFG.get("arbeiter") or "Arbeiter")[:40])
        roh = open(self.pfad, encoding="utf-8").read()
        self.assertNotIn(schluessel, roh); self.assertIn(hashlib.sha256(schluessel.encode()).hexdigest(), roh)
        self.assertEqual(json.load(open(self.pfad))["widget"]["lauschen"], f"127.0.0.1:{port}")
        self.assertEqual(self.anfrage(port, "GET", "/api/widget", koepfe={"Authorization": "Bearer " + schluessel})[0], 200)
        self.assertEqual(self.anfrage(port, "GET", "/api/widget", koepfe={"Authorization": "Bearer falsch"})[0], 401)
        self.assertEqual(self.anfrage(port, "POST", "/api/koppeln", body={"code": code})[0], 403, "Code nur einmal")
        self.schluessel1 = schluessel

    def test_03_neue_kopplung_ersetzt_den_schluessel(self):
        host, port, code, _ = self.neu()
        alt_hash = konfig.WIDGET_TOKEN_SHA256
        st, body = self.anfrage(port, "POST", "/api/koppeln", body={"code": code}); self.assertEqual(st, 200)
        neu = json.loads(body)["schluessel"]
        self.assertNotEqual(konfig.WIDGET_TOKEN_SHA256, alt_hash)
        self.assertEqual(self.anfrage(port, "GET", "/api/widget", koepfe={"Authorization": "Bearer " + neu})[0], 200)

    def test_04_falsche_und_kaputte_anfragen(self):
        host, port, code, _ = self.neu(); h0 = konfig.WIDGET_TOKEN_SHA256
        self.assertEqual(self.anfrage(port, "POST", "/api/koppeln", body={"code": "falsch"})[0], 403)
        self.assertEqual(self.anfrage(port, "POST", "/api/koppeln", body={"code": 5})[0], 403)
        self.assertEqual(self.anfrage(port, "POST", "/api/koppeln", body=b"kein json")[0], 400)
        self.assertEqual(self.anfrage(port, "POST", "/api/koppeln", body={"code": code}, typ="text/plain")[0], 415)
        self.assertEqual(self.anfrage(port, "POST", "/api/koppeln", body={"code": "x" * 600})[0], 413)
        self.assertEqual(self.anfrage(port, "POST", "/api/anderes", body={"code": code})[0], 405)
        self.assertEqual(konfig.WIDGET_TOKEN_SHA256, h0, "nichts davon darf den Schlüssel ändern")
        self.assertEqual(self.anfrage(port, "POST", "/api/koppeln", body={"code": code})[0], 200, "der richtige Code gilt noch")

    def test_05_fuenf_fehlversuche_sperren(self):
        host, port, code, _ = self.neu()
        for _ in range(kopplung.MAX_FEHLVERSUCHE): self.assertEqual(self.anfrage(port, "POST", "/api/koppeln", body={"code": "falsch"})[0], 403)
        self.assertEqual(self.anfrage(port, "POST", "/api/koppeln", body={"code": code})[0], 403)

    def test_06_ohne_gestarteten_code_nichts(self):
        host, port, code, _ = self.neu(); self.anfrage(port, "POST", "/api/koppeln", body={"code": code})
        self.assertEqual(self.anfrage(port, "POST", "/api/koppeln", body={"code": code})[0], 403)
        self.assertEqual(self.anfrage(port, "POST", "/api/koppeln", body={})[0], 403)

    # ---- Kopplung aus der Webseite (lokal geöffnete Seite, Seiten-Token) ----
    def seite(self, **kw):
        kw.setdefault("host", f"127.0.0.1:{konfig.PORT}")
        koepfe = kw.pop("koepfe", {})
        koepfe.setdefault("X-Nachtwache-Token", konfig.TOKEN)
        return self.anfrage(self.p1, "POST", "/api/koppeln/seite", koepfe=koepfe, **kw)

    def test_07_seite_nur_mit_token_und_von_der_eigenen_seite(self):
        h = f"127.0.0.1:{konfig.PORT}"
        for kw in ({"koepfe": {"X-Nachtwache-Token": "falsch"}}, {"koepfe": {"X-Nachtwache-Token": ""}},
                   {"koepfe": {"Origin": "http://evil.example"}}, {"koepfe": {"Sec-Fetch-Site": "cross-site"}}, {"koepfe": {"Sec-Fetch-Site": "same-site"}},
                   {"koepfe": {"Sec-Fetch-Site": "none"}}, {"koepfe": {"Cf-Connecting-Ip": "203.0.113.5"}}, {"koepfe": {"X-Forwarded-For": "203.0.113.5"}}):
            self.assertEqual(self.seite(host=h, **kw)[0], 403, kw)
        konfig.ERLAUBTE_HOSTS.add("tunnel.example")
        try: self.assertEqual(self.seite(host="tunnel.example")[0], 403)   # auch mit richtigem Token nicht über einen Tunnel-Hostnamen
        finally: konfig.ERLAUBTE_HOSTS.discard("tunnel.example")
        ohne = self.anfrage(self.p1, "POST", "/api/koppeln/seite", host=h)   # gar kein Token
        self.assertEqual(ohne[0], 403)

    def test_08_seite_liefert_nur_die_qr_matrix_und_der_code_loest_ein(self):
        gesehen = []
        echt = server.qr.erzeuge
        server.qr.erzeuge = lambda t: (gesehen.append(t), echt(t))[1]
        try:
            st, body = self.seite(koepfe={"Origin": f"http://127.0.0.1:{konfig.PORT}", "Sec-Fetch-Site": "same-origin"})
        finally:
            server.qr.erzeuge = echt
        self.assertEqual(st, 200, body)
        j = json.loads(body)
        self.assertEqual(set(j), {"ok", "zeilen", "gueltig_s", "adresse"}, "weder Code noch Link noch Schlüssel in der Antwort")
        n = len(j["zeilen"]); self.assertIn(n, range(21, 58, 4))
        self.assertTrue(all(len(z) == n and set(z) <= {"0", "1"} for z in j["zeilen"]))
        self.assertEqual(j["zeilen"][0][:7], "1111111")   # Suchmuster oben links
        self.assertEqual(len(gesehen), 1)
        q = urllib.parse.parse_qs(urllib.parse.urlsplit(gesehen[0]).query); a = urllib.parse.urlsplit(q["a"][0])
        st2, b2 = self.anfrage(a.port, "POST", "/api/koppeln", body={"code": q["c"][0]})
        self.assertEqual(st2, 200, b2); self.assertTrue(json.loads(b2)["schluessel"])
        self.assertEqual(self.anfrage(a.port, "POST", "/api/koppeln", body={"code": q["c"][0]})[0], 403)   # nur einmal

    def test_09_knopf_und_token_nur_auf_lokal_geoeffneter_seite(self):
        konfig.ERLAUBTE_HOSTS.add("tunnel.example")
        try:
            lokal = self.anfrage(self.p1, "GET", "/", host=f"127.0.0.1:{konfig.PORT}")
            tunnel = self.anfrage(self.p1, "GET", "/", host="tunnel.example")
        finally: konfig.ERLAUBTE_HOSTS.discard("tunnel.example")
        self.assertEqual((lokal[0], tunnel[0]), (200, 200))
        self.assertIn(b'"koppeln": true', lokal[1]); self.assertIn(konfig.TOKEN.encode(), lokal[1])
        self.assertNotIn(b'"koppeln"', tunnel[1]); self.assertNotIn(konfig.TOKEN.encode(), tunnel[1])
        self.assertNotIn(b'"koppeln"', server.seite_html("n").replace(b"kplB", b""))   # ohne ausdrücklichen Aufruf aus

    # ---- Vollansicht für die App (/api/app/*) ----
    def gekoppelt(self):
        host, port, code, _ = self.neu()
        st, b = self.anfrage(port, "POST", "/api/koppeln", body={"code": code}); self.assertEqual(st, 200, b)
        return port, json.loads(b)

    def lese(self, port, pfad, schluessel=None):
        return self.anfrage(port, "GET", pfad, koepfe={"Authorization": "Bearer " + schluessel} if schluessel else None)

    def test_10_vollansicht_nur_mit_schluessel_und_nur_wenn_gewaehlt(self):
        port, r = self.gekoppelt(); k = r["schluessel"]
        self.assertTrue(r["voll"] and konfig.WIDGET_VOLL, "die Kopplung aus der Menüleiste schaltet die Vollansicht frei")
        self.assertTrue(json.loads(self.lese(port, "/api/widget", k)[1])["voll"])
        for pfad in ("/api/app/status", "/api/app/auftraege?tag=alle", "/api/app/verlauf?bereich=2h", "/api/app/auftrag?id=x"):
            self.assertEqual(self.lese(port, pfad)[0], 401, pfad)
            self.assertEqual(self.lese(port, pfad, "falsch")[0], 401, pfad)
            st, body = self.lese(port, pfad, k); self.assertEqual(st, 200, (pfad, body)); self.assertIsInstance(json.loads(body), dict)
        self.assertIn("jetzt", json.loads(self.lese(port, "/api/app/status", k)[1]))
        self.assertEqual(self.lese(port, "/api/app/gibtesnicht", k)[0], 404)
        self.assertEqual(self.anfrage(port, "POST", "/api/app/status", body={})[0], 405)
        konfig.WIDGET_VOLL = False   # ausgeschaltet: wie nicht vorhanden, auch mit richtigem Schlüssel
        try:
            for pfad in ("/api/app/status", "/api/app/auftraege"): self.assertEqual(self.lese(port, pfad, k)[0], 404, pfad)
            self.assertFalse(json.loads(self.lese(port, "/api/widget", k)[1])["voll"])
        finally: konfig.WIDGET_VOLL = True

    def test_11_seite_waehlt_die_vollansicht(self):
        gesehen = []
        for voll in (False, True):
            st, _ = self.seite(koepfe={"Origin": f"http://127.0.0.1:{konfig.PORT}", "Sec-Fetch-Site": "same-origin"}, body={"voll": voll})
            self.assertEqual(st, 200); gesehen.append(server.KOPPLUNG.voll)
        self.assertEqual(gesehen, [False, True])


if __name__ == "__main__":
    unittest.main()
