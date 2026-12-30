import json, os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("NACHTWACHE_CONFIG", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "demo", "config.demo.json"))
import server

class ClaudeAnteil(unittest.TestCase):
    def test_rechnung(self):
        a = server.claude_anteil({"usd_heute": 100, "usd_monat": 1000, "umfang": "Test"}, 50, 100, 0.9)
        self.assertEqual((a["heute_eur"], a["monat_eur"], a["heute_pct"], a["monat_pct"]), (90.0, 900.0, 35.7, 10.0))

    def test_nichts_verbraucht_heute(self):
        self.assertIsNone(server.claude_anteil({"usd_heute": 0, "usd_monat": 10}, 0, 1, 1)["heute_pct"])

    def test_unbrauchbar(self):
        for v in (None, {}, [], "x", {"usd_heute": 1}, {"usd_heute": "a", "usd_monat": 1}, {"usd_heute": 1, "usd_monat": 0},
                  {"usd_heute": -1, "usd_monat": 5}, {"usd_heute": 1, "usd_monat": float("nan")}):
            self.assertIsNone(server.claude_anteil(v, 1, 1, 1), v)

    def test_ersparnis_ohne_feld(self):
        self.assertIsNone(server.ersparnis({})["claude"])

    def test_vergleich_je_modell(self):
        preise = json.load(open(server.PREISE))
        e = server.ersparnis({})
        self.assertEqual([v["id"] for v in e["vergleiche"]], list(preise["modelle"]))
        self.assertEqual(e["id"], preise["modell"])
        vor = next(v for v in e["vergleiche"] if v["id"] == e["id"])
        for feld in ("modell", "heute", "monat", "teile_heute", "teile_monat"):
            self.assertEqual(e[feld], vor[feld], feld)

    def test_anteil_gleich_bei_jedem_vergleichsmodell(self):
        heute = __import__("datetime").date.today().isoformat()
        d = {"stand": heute, "claude_verbrauch": {"usd_heute": 10, "usd_monat": 100}}
        alt = server.tage_laden
        server.tage_laden = lambda: {heute: {"ein": 2_000_000, "aus": 500_000}}
        try:
            e = server.ersparnis(d)
        finally:
            server.tage_laden = alt
        self.assertGreater(len({v["monat"][0] for v in e["vergleiche"]}), 1)   # die Gegenwerte unterscheiden sich
        for v in e["vergleiche"]:
            self.assertEqual(v["claude"], e["claude"], v["id"])                # der Anteil nicht
            self.assertEqual(v["basis_monat"], e["monat"], v["id"])
        self.assertEqual(e["claude"]["lokal_eur"], e["monat"][0])

    def test_vergleich_unbrauchbarer_eintrag(self):
        preise = json.load(open(server.PREISE)); preise["modelle"]["kaputt"] = {"name": "Kaputt"}
        with tempfile.TemporaryDirectory() as d:
            alt = server.PREISE; server.PREISE = os.path.join(d, "preise.json")
            try:
                json.dump(preise, open(server.PREISE, "w"))
                self.assertNotIn("kaputt", [v["id"] for v in server.ersparnis({})["vergleiche"]])
                preise["modell"] = "kaputt"; json.dump(preise, open(server.PREISE, "w"))
                self.assertIn("fehler", server.ersparnis({}))
            finally:
                server.PREISE = alt

if __name__ == "__main__": unittest.main()
