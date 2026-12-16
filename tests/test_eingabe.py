"""Tests für den optionalen Schreibweg „Neuer Auftrag / Frage“ (POST /api/neu): aus, wenn nicht konfiguriert; sonst nur mit Token,
eigener Herkunft, JSON, bekanntem Projekt, erlaubter Art und begrenztem Text ohne Steuerzeichen; höchstens 10 pro Stunde;
schreibt nur eine kleine private Anfragedatei."""
import http.client, http.server, json, os, shutil, stat, sys, tempfile, threading, unittest

HIER = os.path.dirname(os.path.abspath(__file__))
WURZEL = os.path.dirname(HIER)
os.environ["NACHTWACHE_CONFIG"] = os.path.join(WURZEL, "demo", "config.demo.json")
sys.path.insert(0, WURZEL)
import konfig, server  # noqa: E402


class Eingabe(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), server.H)
        cls.port = cls.srv.server_address[1]
        konfig.ERLAUBTE_HOSTS.add(f"127.0.0.1:{cls.port}")
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.projekt = konfig.PROJEKT_KEYS[0]

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown(); cls.tmp.cleanup()

    def setUp(self):
        self.alt = konfig.EIN_AUSGANG
        self.aus = os.path.join(self.tmp.name, "aus")
        shutil.rmtree(self.aus, ignore_errors=True)
        os.makedirs(self.aus, mode=0o700)
        konfig.EIN_AUSGANG = self.aus
        server.EIN_ZEITEN[:] = []

    def tearDown(self):
        konfig.EIN_AUSGANG = self.alt
        server.EIN_ZEITEN[:] = []

    def koerper(self, **k):
        d = {"projekt": self.projekt, "typ": "frage", "text": "Was ist der Stand von Aufgabe 3?"}
        d.update(k)
        return d

    def post(self, koerper=None, host=None, kopf=None, roh=None):
        h = {"Host": host or f"127.0.0.1:{self.port}", "Content-Type": "application/json", "X-Nachtwache-Token": konfig.TOKEN}
        h.update(kopf or {})
        h = {k: v for k, v in h.items() if v is not None}
        b = roh if roh is not None else json.dumps(koerper if koerper is not None else self.koerper()).encode()
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        c.putrequest("POST", "/api/neu", skip_host=True)
        for k, v in h.items(): c.putheader(k, v)
        c.putheader("Content-Length", str(len(b))); c.endheaders(b)
        r = c.getresponse(); r.read()
        return r.status

    def dateien(self):
        return [n for n in os.listdir(self.aus)]

    def test_aus_ohne_konfiguration(self):
        konfig.EIN_AUSGANG = None
        self.assertEqual(self.post(), 404)

    def test_erfolg_schreibt_nur_eine_kleine_private_datei(self):
        self.assertEqual(self.post(koerper=self.koerper(typ="aufgabe", text="Zeile 1\r\nZeile 2 – Umlaute äöü")), 200)
        (n,) = self.dateien()
        self.assertRegex(n, r"^e\d{8}-\d{6}-[0-9a-f]{6}\.json$")
        p = os.path.join(self.aus, n)
        self.assertEqual(stat.S_IMODE(os.stat(p).st_mode), 0o600)
        d = json.load(open(p, encoding="utf-8"))
        self.assertEqual(sorted(d), ["aktion", "gewuenscht", "id", "projekt", "text", "typ"])
        self.assertEqual((d["aktion"], d["typ"], d["projekt"]), ("neu", "aufgabe", self.projekt))
        self.assertEqual(d["text"], "Zeile 1\nZeile 2 – Umlaute äöü")
        self.assertEqual(d["id"] + ".json", n)

    def test_token_herkunft_und_inhaltstyp(self):
        self.assertEqual(self.post(kopf={"X-Nachtwache-Token": None}), 403)
        self.assertEqual(self.post(kopf={"X-Nachtwache-Token": "falsch"}), 403)
        self.assertEqual(self.post(kopf={"Sec-Fetch-Site": "cross-site"}), 403)
        self.assertEqual(self.post(kopf={"Sec-Fetch-Site": "same-site"}), 403)
        self.assertEqual(self.post(kopf={"Origin": "http://evil.example"}), 403)
        self.assertEqual(self.post(kopf={"Content-Type": "text/plain"}), 415)
        self.assertEqual(self.post(kopf={"Content-Type": "application/x-www-form-urlencoded"}), 415)
        self.assertEqual(self.post(host="evil.example"), 421)
        self.assertEqual(self.dateien(), [])

    def test_eingaben_werden_geprueft(self):
        schlecht = [self.koerper(projekt="unbekannt"), self.koerper(projekt=5), self.koerper(projekt="../x"),
                    self.koerper(typ="loeschen"), self.koerper(typ=None), self.koerper(text=""), self.koerper(text="   \n "),
                    self.koerper(text=5), self.koerper(text="a" * 4001), self.koerper(text="böse\x00Zeichen"),
                    self.koerper(text="Escape\x1b[31m"), {}, [], "text"]
        for k in schlecht:
            self.assertEqual(self.post(koerper=k), 400, str(k)[:60])
        self.assertEqual(self.post(roh=b"kein json"), 400)
        self.assertEqual(self.post(roh=b"x" * 20001), 413)
        self.assertEqual(self.dateien(), [])

    def test_grenzen_des_textes(self):
        self.assertEqual(self.post(koerper=self.koerper(text="a" * 4000)), 200)
        self.assertEqual(self.post(koerper=self.koerper(text="Tab\tund\nZeilenumbruch erlaubt")), 200)

    def test_hoechstens_zehn_pro_stunde(self):
        for _ in range(10): self.assertEqual(self.post(), 200)
        self.assertEqual(self.post(), 429)
        self.assertEqual(len(self.dateien()), 10)

    def test_vorziehen_bleibt_getrennt(self):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        b = json.dumps(self.koerper()).encode()
        c.putrequest("POST", "/api/prioritaet", skip_host=True)
        for k, v in {"Host": f"127.0.0.1:{self.port}", "Content-Type": "application/json", "X-Nachtwache-Token": konfig.TOKEN}.items(): c.putheader(k, v)
        c.putheader("Content-Length", str(len(b))); c.endheaders(b)
        r = c.getresponse(); r.read()
        self.assertEqual(r.status, 404)   # Vorziehen ist hier nicht konfiguriert
        self.assertEqual(self.dateien(), [])


if __name__ == "__main__":
    unittest.main()
