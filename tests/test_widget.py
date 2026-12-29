"""Tests des Widget-Endpunkts: aus ohne Schlüssel, 401 ohne/mit falschem Schlüssel, nur Zahlen, kein Auftragstext.

Aufruf:  python3 -I -m unittest discover -s tests -v   (nutzt die Demo-Konfiguration, keine echten Daten)
"""
import hashlib, http.client, http.server, json, os, sys, threading, time, unittest

HIER = os.path.dirname(os.path.abspath(__file__))
WURZEL = os.path.dirname(HIER)
os.environ["NACHTWACHE_CONFIG"] = os.path.join(WURZEL, "demo", "config.demo.json")
sys.path.insert(0, WURZEL)
import konfig, server, widget  # noqa: E402

SCHLUESSEL = "test-schluessel-nur-fuer-tests-0123456789"


def daten(**kw):
    d = {"ki": {"active_generations": 0, "queued_generations": 0, "emergency": False},
         "tokens": {"live_aus_tok_s": 12.5},
         "gpu": {"temp_c": 61, "auslastung_pct": 80},
         "warteschlange": {"pausiert": False, "laeuft": [], "wartend": 0}}
    for k, v in kw.items():
        if k in d["warteschlange"]: d["warteschlange"][k] = v
        elif k in d["ki"]: d["ki"][k] = v
    return d


class Zustand(unittest.TestCase):
    def z(self, d, fehler=None, alter=5):
        return widget.zustand(d, fehler, alter)

    def test_zustaende(self):
        self.assertEqual(self.z(None), "keine_daten")
        self.assertEqual(self.z(daten()), "bereit")
        self.assertEqual(self.z(daten(wartend=3)), "steht")
        self.assertEqual(self.z(daten(wartend=3, laeuft=[{"laeuft_s": 60}])), "arbeitet")
        self.assertEqual(self.z(daten(active_generations=1)), "arbeitet")
        self.assertEqual(self.z(daten(pausiert=True, laeuft=[{}])), "pausiert")
        self.assertEqual(self.z(daten(emergency=True, laeuft=[{}])), "notfall")

    def test_veraltet_ist_gestoert(self):
        self.assertEqual(self.z(daten(laeuft=[{}]), fehler="SSH: weg", alter=120), "gestoert")
        self.assertEqual(self.z(daten(laeuft=[{}]), fehler="SSH: weg", alter=30), "arbeitet")   # kurzer Aussetzer
        self.assertEqual(self.z(daten(laeuft=[{}]), alter=400), "gestoert")                      # Sammler steht, kein Fehler gemeldet

    def test_laufender_auftrag(self):
        d = daten(laeuft=[{"id": "w1", "ziel": "Bericht  prüfen " + "x" * 300, "von": "Tag/projekt-a", "laeuft_s": 125.7, "frist_s": 1800}])
        l = widget.lauf(d, {"w1": {"pct": 40, "schritt": "Liest Dateien", "rest_s": None}})
        self.assertEqual((l["projekt"], l["laeuft_s"], l["frist_s"], l["pct"], l["schritt"], l["rest_s"]), ("projekt-a", 125, 1800, 40, "Liest Dateien", None))
        self.assertEqual(len(l["ziel"]), 160)
        ohne = widget.lauf(d, {})
        self.assertEqual((ohne["pct"], ohne["schritt"]), (None, None))
        nur_schritt = widget.lauf(d, {"w1": {"pct": None, "schritt": "Liest Dateien"}})
        self.assertEqual((nur_schritt["pct"], nur_schritt["schritt"]), (None, "Liest Dateien"))
        self.assertIsNone(widget.lauf(daten(), {}))
        self.assertIsNone(widget.lauf(None))

    def test_nur_zahlen_und_zustandswort(self):
        st = {"daten": daten(laeuft=[{"id": "w1", "ziel": "GEHEIMER TEXT", "projekt": "projekt-a", "laeuft_s": 125}], wartend=2),
              "geholt": time.time(), "fehler": None}
        a = widget.bauen(st, {"fertig": 3, "fehler": 1, "eingereiht": 9}, "Clawbot")
        s = json.dumps(a)
        self.assertNotIn("GEHEIMER", s); self.assertNotIn("projekt-a", s); self.assertNotIn('"w1"', s)
        self.assertEqual((a["laeuft"], a["laeuft_min"], a["wartend"]), (1, 2, 2))
        self.assertEqual(a["heute"], {"fertig": 3, "fehler": 1, "zurueckgestellt": 9})
        self.assertEqual(a["arbeiter"], "Clawbot")

    def test_kaputte_werte_werfen_nichts(self):
        for d in ({"warteschlange": {"wartend": "x", "laeuft": "kaputt"}}, {"gpu": [1], "ki": None}, {}, []):
            a = widget.bauen({"daten": d, "geholt": time.time(), "fehler": None}, None, None)
            self.assertIn(a["zustand"], ("bereit", "steht", "keine_daten", "arbeitet"))
        a = widget.bauen({"daten": None, "geholt": 0, "fehler": "noch keine Daten"}, None, "x" * 100)
        self.assertEqual((a["zustand"], a["alter_s"]), ("keine_daten", None)); self.assertEqual(len(a["arbeiter"]), 40)


class Endpunkt(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.alt = (konfig.WIDGET_AKTIV, konfig.WIDGET_TOKEN_SHA256)
        konfig.WIDGET_AKTIV, konfig.WIDGET_TOKEN_SHA256 = True, hashlib.sha256(SCHLUESSEL.encode()).hexdigest()
        with server.lock:
            server.state.update(daten=daten(wartend=1), geholt=time.time(), fehler=None)
        cls.haupt = http.server.ThreadingHTTPServer(("127.0.0.1", 0), server.H)
        cls.lan = http.server.ThreadingHTTPServer(("127.0.0.1", 0), server.W)
        cls.p1, cls.p2 = cls.haupt.server_address[1], cls.lan.server_address[1]
        konfig.ERLAUBTE_HOSTS.add(f"127.0.0.1:{cls.p1}")
        for s in (cls.haupt, cls.lan): threading.Thread(target=s.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.haupt.shutdown(); cls.lan.shutdown()
        konfig.WIDGET_AKTIV, konfig.WIDGET_TOKEN_SHA256 = cls.alt

    def hole(self, port, pfad, auth=None, host=None, site=None):
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        c.putrequest("GET", pfad, skip_host=True); c.putheader("Host", host or f"127.0.0.1:{port}")
        if auth is not None: c.putheader("Authorization", auth)
        if site: c.putheader("Sec-Fetch-Site", site)
        c.endheaders(); r = c.getresponse(); return r.status, r.read()

    def test_ohne_oder_falscher_schluessel_401(self):
        for port in (self.p1, self.p2):
            for auth in (None, "", "Bearer ", "Bearer falsch", "Basic " + SCHLUESSEL, SCHLUESSEL, "Bearer " + SCHLUESSEL + "x", "Bearer " + "a" * 5000):
                self.assertEqual(self.hole(port, "/api/widget", auth)[0], 401, (port, auth and auth[:20]))

    def test_richtiger_schluessel(self):
        for port in (self.p1, self.p2):
            code, body = self.hole(port, "/api/widget", "Bearer " + SCHLUESSEL)
            self.assertEqual(code, 200); j = json.loads(body)
            self.assertEqual((j["v"], j["zustand"], j["wartend"]), (1, "steht", 1))
        self.assertEqual(self.hole(self.p2, "/api/widget", "bearer " + SCHLUESSEL)[0], 200)   # Schema ohne Groß-/Kleinschreibung

    def test_laufender_auftrag_nur_mit_vollansicht(self):
        alt = konfig.WIDGET_VOLL
        with server.lock: server.state.update(daten=daten(laeuft=[{"id": "w1", "ziel": "GEHEIMER TEXT", "laeuft_s": 5}]))
        try:
            konfig.WIDGET_VOLL = False
            body = self.hole(self.p2, "/api/widget", "Bearer " + SCHLUESSEL)[1]
            self.assertNotIn(b"GEHEIMER", body); self.assertNotIn("lauf", json.loads(body))
            konfig.WIDGET_VOLL = True
            self.assertEqual(json.loads(self.hole(self.p2, "/api/widget", "Bearer " + SCHLUESSEL)[1])["lauf"]["ziel"], "GEHEIMER TEXT")
        finally:
            konfig.WIDGET_VOLL = alt
            with server.lock: server.state.update(daten=daten(wartend=1))

    def test_zweiter_anschluss_liefert_nur_das_widget(self):
        for pfad in ("/", "/status", "/api/auftraege", "/api/verlauf", "/api/auftrag?id=x"):
            self.assertEqual(self.hole(self.p2, pfad, "Bearer " + SCHLUESSEL)[0], 404, pfad)

    def test_hauptanschluss_prueft_weiter_host_und_herkunft(self):
        self.assertEqual(self.hole(self.p1, "/api/widget", "Bearer " + SCHLUESSEL, host="evil.example")[0], 421)
        self.assertEqual(self.hole(self.p1, "/api/widget", "Bearer " + SCHLUESSEL, site="cross-site")[0], 403)

    def test_aus_ohne_konfiguration_404(self):
        konfig.WIDGET_AKTIV = False
        try: self.assertEqual(self.hole(self.p1, "/api/widget", "Bearer " + SCHLUESSEL)[0], 404)
        finally: konfig.WIDGET_AKTIV = True


if __name__ == "__main__":
    unittest.main()
