import os, sys, tempfile, time, unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ.setdefault("NACHTWACHE_CONFIG", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "demo", "config.demo.json"))
import verlauf  # noqa: E402


def status(live, aktiv, punkte=()):
    return {"ki": {"active_generations": aktiv}, "tokens": {"live_aus_tok_s": live}, "verlauf": list(punkte)}


class Tempo(unittest.TestCase):
    def test_live_null_nur_solange_etwas_rechnet(self):
        self.assertIsNone(verlauf.bereinigt(status(0.0, 1))["tokens"]["live_aus_tok_s"])
        self.assertEqual(verlauf.bereinigt(status(0.0, 0))["tokens"]["live_aus_tok_s"], 0.0)
        self.assertEqual(verlauf.bereinigt(status(91.5, 1))["tokens"]["live_aus_tok_s"], 91.5)

    def test_verlauf_und_original(self):
        roh = status(0.0, 1, [{"aus_tok_s": 0.0, "gpu_pct": 99}, {"aus_tok_s": 0.0, "gpu_pct": 3},
                              {"aus_tok_s": 88.0, "gpu_pct": 99}, {"aus_tok_s": 0.0}])
        self.assertEqual([p["aus_tok_s"] for p in verlauf.bereinigt(roh)["verlauf"]], [None, 0.0, 88.0, 0.0])
        self.assertEqual(roh["tokens"]["live_aus_tok_s"], 0.0)
        self.assertEqual(roh["verlauf"][0]["aus_tok_s"], 0.0)

    def test_langzeitverlauf_laesst_unbekannte_werte_aus(self):
        alt = verlauf.DB
        with tempfile.TemporaryDirectory() as ordner:
            verlauf.DB = os.path.join(ordner, "v.db")
            try:
                t = int(time.time()) - 100
                verlauf.merke([{"t": t, "aus_tok_s": 0.0, "gpu_pct": 99}, {"t": t + 12, "aus_tok_s": 80.0, "gpu_pct": 99},
                               {"t": t + 24, "aus_tok_s": 0.0, "gpu_pct": 0}])
                self.assertEqual([p["aus_tok_s"] for p in verlauf.abfrage("30m")["punkte"]], [None, 80.0, 0.0])
                werte = [p["aus_tok_s"] for p in verlauf.abfrage("7d")["punkte"]]
                self.assertTrue(werte and max(v for v in werte if v is not None) >= 40)
            finally:
                verlauf.DB = alt


if __name__ == "__main__":
    unittest.main()
