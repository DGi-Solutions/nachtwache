import os, sys, tempfile, unittest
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

if __name__ == "__main__": unittest.main()
