import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("NACHTWACHE_CONFIG", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "demo", "config.demo.json"))
import konfig, server

class LuefterMax(unittest.TestCase):
    def setUp(self):
        self.vorher = konfig.CFG.get("luefter_max")

    def tearDown(self):
        konfig.CFG["luefter_max"] = self.vorher

    def test_aus_der_konfiguration(self):
        konfig.CFG["luefter_max"] = {"system": 2000, "prozessor": 1800}
        daten = {"nas_luefter": {"sys_rpm": 1000}}
        d = server.mit_luefter_max(daten)
        self.assertEqual((d["nas_luefter"]["sys_max_rpm"], d["nas_luefter"]["cpu_max_rpm"]), (2000, 1800))
        self.assertNotIn("sys_max_rpm", daten["nas_luefter"], "die abgerufenen Daten bleiben unverändert")

    def test_ohne_angabe_bleibt_alles_wie_geliefert(self):
        for m in ({"system": 0, "prozessor": 0}, None, "x", {"system": "viel"}):
            konfig.CFG["luefter_max"] = m
            daten = {"nas_luefter": {"sys_rpm": 1000, "sys_max_rpm": 2100}}
            self.assertEqual(server.mit_luefter_max(daten), daten, m)

    def test_ohne_luefterdaten(self):
        konfig.CFG["luefter_max"] = {"system": 2000}
        for daten in ({}, {"nas_luefter": None}, None):
            self.assertEqual(server.mit_luefter_max(daten), daten)

if __name__ == "__main__":
    unittest.main()
