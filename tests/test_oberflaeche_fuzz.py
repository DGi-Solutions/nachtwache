"""Fuzz-Test der Oberfläche im echten Chrome (wird übersprungen, wenn Chrome fehlt).

Jeder Abschnitt der status.json (und die Auftragsdateien) werden vollständig mit Nutzlasten gefüllt. Danach darf im
fertig gezeichneten DOM weder ein eingeschleustes Element stehen (Beweis für fehlendes Maskieren) noch ein Skript
gelaufen sein. Die Prüfung auf das Element (pwn-i) ist die eigentliche: Mit der Nonce-Richtlinie blockiert der Browser
onerror ohnehin, die Skript-Prüfung schlägt bei einer neuen Maskierungslücke deshalb nicht an. Nicht abgedeckt: die
Einzelansicht eines Auftrags (erst nach einem Klick; im Code gelesen).
"""
import copy, json, os, socket, subprocess, sys, tempfile, threading, time, unittest, http.server

HIER = os.path.dirname(os.path.abspath(__file__))
WURZEL = os.path.dirname(HIER)
CHROME = os.environ.get("CHROME_BIN", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
NUTZLAST = '<i id=pwn-i></i><img src=x onerror="document.documentElement.dataset.pwn=1">'
NUTZLAST2 = '"><i id=pwn-i></i><img src=x onerror="document.documentElement.dataset.pwn=1">'


def frei():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p


def fuelle(x, nutzlast):
    if isinstance(x, dict): return {k: fuelle(v, nutzlast) for k, v in x.items()}
    if isinstance(x, list): return [fuelle(v, nutzlast) for v in x]
    return nutzlast


@unittest.skipUnless(os.path.exists(CHROME), "Chrome nicht gefunden (CHROME_BIN setzen)")
class OberflaecheFuzz(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="nachtwache-fuzz-")
        cls.port = frei()
        daten = os.path.join(cls.tmp, "daten")
        os.makedirs(daten)
        cfg = {"port": cls.port, "quelle": "lokal", "pfade": {"status_json": os.path.join(daten, "status.json"),
               "warteschlange": os.path.join(daten, "queue")}, "projekte": [{"key": "projekt-a", "name": "Projekt A"}],
               "datenordner": os.path.join(cls.tmp, "dash")}
        json.dump(cfg, open(os.path.join(cls.tmp, "config.json"), "w"))
        sys.path[:0] = [WURZEL, os.path.join(WURZEL, "demo")]
        import erzeuge_demo as dg    # nur zum Erzeugen der Testdaten (eigener Prozess für den Server, siehe unten)
        dg.ZIEL, dg.QUEUE = daten, os.path.join(daten, "queue")
        import datetime
        dg.lege_queue(datetime.datetime.now().astimezone())
        t = time.time()
        cls.status = dg.status([dg.messpunkt(t - 7200 + 12 * k) for k in range(600)], {"ein": 1, "aus": 1, "n": 1})
        cls.statuspfad = os.path.join(daten, "status.json")
        cls.queue = dg.QUEUE
        # Der Server läuft in einem eigenen Python-Prozess: die Konfiguration wird beim Import gelesen und würde sonst von
        # anderen Tests im selben Prozess (anderer Port) übernommen.
        starter = ("import sys; sys.path.insert(0, %r); import server, auftraege; server.POLL_PAUSE = 0.5; auftraege.LISTE_PAUSE = 1; "
                   "auftraege.start(); import threading; threading.Thread(target=server.poll, daemon=True).start(); "
                   "import http.server; http.server.ThreadingHTTPServer(('127.0.0.1', %d), server.H).serve_forever()") % (WURZEL, cls.port)
        env = dict(os.environ, NACHTWACHE_CONFIG=os.path.join(cls.tmp, "config.json"))
        cls.proc = subprocess.Popen([sys.executable, "-I", "-c", starter], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(50):
            try: socket.create_connection(("127.0.0.1", cls.port), timeout=0.2).close(); break
            except OSError: time.sleep(0.2)

    @classmethod
    def tearDownClass(cls):
        cls.proc.terminate(); cls.proc.wait(timeout=10)

    def schreibe(self, d):
        tmp = self.statuspfad + ".tmp"; json.dump(d, open(tmp, "w")); os.replace(tmp, self.statuspfad)

    def dom(self):
        time.sleep(2)   # Abruf und Auftragsliste laufen im Test sekündlich
        r = subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--user-data-dir=" + os.path.join(self.tmp, "chrome"),
                            "--virtual-time-budget=9000", "--dump-dom", f"http://127.0.0.1:{self.port}/"],
                           capture_output=True, timeout=90)
        return r.stdout.decode("utf-8", "replace")

    def pruefe(self, name, dom):
        self.assertIn("Nachtwache", dom, name + ": Seite nicht geladen")
        self.assertNotIn('<i id="pwn-i">', dom, f"{name}: eingeschleustes Element im DOM (Maskierung fehlt)")
        self.assertNotIn("data-pwn", dom, f"{name}: eingeschleustes Skript wurde ausgeführt")

    def test_status_abschnitte(self):
        for nutzlast in (NUTZLAST, NUTZLAST2):
            for abschnitt in ("ki", "tokens", "gpu", "system", "nas_luefter", "warteschlange", "nacht", "verlauf"):
                d = copy.deepcopy(self.status)
                d[abschnitt] = fuelle(d[abschnitt], nutzlast)
                self.schreibe(d)
                with self.subTest(abschnitt=abschnitt, nutzlast=nutzlast[:3]):
                    self.pruefe(abschnitt, self.dom())

    def test_auftragsdateien(self):
        import glob
        orig = {}
        for f in glob.glob(self.queue + "/*/*.json"):
            orig[f] = open(f).read()
            j = json.loads(orig[f]); json.dump(fuelle(j, NUTZLAST), open(f, "w"))
        try:
            self.schreibe(self.status)
            time.sleep(3)
            self.pruefe("Aufträge", self.dom())
        finally:
            for f, t in orig.items(): open(f, "w").write(t)


if __name__ == "__main__":
    unittest.main()
