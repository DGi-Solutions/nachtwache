"""Tests für den optionalen Schreibweg „Vorziehen“ (POST /api/prioritaet): aus, wenn nicht konfiguriert; sonst nur
mit Token, eigener Herkunft, JSON, gültiger Auftrags-ID eines wartenden Auftrags; schreibt nur eine kleine Anfragedatei."""
import http.client, http.server, json, os, shutil, stat, sys, tempfile, threading, unittest

HIER = os.path.dirname(os.path.abspath(__file__))
WURZEL = os.path.dirname(HIER)
os.environ["NACHTWACHE_CONFIG"] = os.path.join(WURZEL, "demo", "config.demo.json")
sys.path.insert(0, WURZEL)
import konfig, server  # noqa: E402

ID = "w20261216-095000-abcdef"


class Prioritaet(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), server.H)
        cls.port = cls.srv.server_address[1]
        konfig.ERLAUBTE_HOSTS.add(f"127.0.0.1:{cls.port}")
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        server.state["daten"] = {"warteschlange": {"wartend_liste": [{"id": ID}]}}

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown(); cls.tmp.cleanup(); server.state["daten"] = None

    def setUp(self):
        self.alt = konfig.PRIO_AUSGANG
        self.aus = os.path.join(self.tmp.name, "aus")
        shutil.rmtree(self.aus, ignore_errors=True)
        os.makedirs(self.aus, mode=0o700)
        konfig.PRIO_AUSGANG = self.aus

    def tearDown(self):
        konfig.PRIO_AUSGANG = self.alt

    def post(self, koerper=None, host=None, kopf=None, roh=None):
        h = {"Host": host or f"127.0.0.1:{self.port}", "Content-Type": "application/json", "X-Nachtwache-Token": konfig.TOKEN}
        h.update(kopf or {})
        h = {k: v for k, v in h.items() if v is not None}
        b = roh if roh is not None else json.dumps(koerper if koerper is not None else {"id": ID}).encode()
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        c.putrequest("POST", "/api/prioritaet", skip_host=True)
        for k, v in h.items(): c.putheader(k, v)
        c.putheader("Content-Length", str(len(b))); c.endheaders(b)
        return c.getresponse().status

    def dateien(self):
        return [n for n in os.listdir(self.aus)]

    def test_aus_ohne_konfiguration(self):
        konfig.PRIO_AUSGANG = None
        self.assertEqual(self.post(), 404)

    def test_erfolg_schreibt_nur_eine_kleine_privat_datei(self):
        self.assertEqual(self.post(), 200)
        self.assertEqual(self.dateien(), [ID + ".json"])
        p = os.path.join(self.aus, ID + ".json")
        self.assertEqual(stat.S_IMODE(os.stat(p).st_mode), 0o600)
        d = json.load(open(p))
        self.assertEqual(sorted(d), ["aktion", "gewuenscht", "id"]); self.assertEqual(d["aktion"], "vorziehen")
        self.assertEqual(self.post(), 200)   # wiederholbar
        self.assertEqual(len(self.dateien()), 1)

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
        for k in ({"id": "../../etc/passwd"}, {"id": 5}, {"id": None}, {}, {"id": ID + "x"}, {"id": "w20261216-095000-ABCDEF"}):
            self.assertIn(self.post(koerper=k), (400,), k)
        self.assertEqual(self.post(roh=b"kein json"), 400)
        self.assertEqual(self.post(roh=b"x" * 600), 413)
        self.assertEqual(self.post(koerper={"id": "w20261216-095000-000000"}), 404)   # nicht (mehr) wartend
        self.assertEqual(self.dateien(), [])

    def test_obergrenze_offener_anfragen(self):
        for i in range(100): open(os.path.join(self.aus, f"x{i}.json"), "w").close()
        self.assertEqual(self.post(), 429)

    def test_angefragte_werden_gemeldet(self):
        self.assertEqual(server.prio_angefragt(), [])
        self.post()
        os.makedirs(os.path.join(self.aus, "erledigt"), exist_ok=True)
        open(os.path.join(self.aus, "erledigt", "w20261215-101010-123456.json"), "w").close()
        open(os.path.join(self.aus, "unsinn.json"), "w").close()
        self.assertEqual(server.prio_angefragt(), ["w20261215-101010-123456", ID])

    def test_seite_nennt_token_nur_wenn_aktiv(self):
        self.assertIn(konfig.TOKEN, konfig.seiten_konfig().get("token", ""))
        konfig.PRIO_AUSGANG = None
        self.assertNotIn("token", konfig.seiten_konfig()); self.assertFalse(konfig.seiten_konfig()["prio"])


if __name__ == "__main__":
    unittest.main()
