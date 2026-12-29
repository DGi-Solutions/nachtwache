import os, sys, unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import sammler  # noqa: E402


class GpuAngaben(unittest.TestCase):
    def test_nvidia(self):
        aus = "Beispiel GPU, 580.1, 70.00, 3105, 7001, 4, 8\n"
        with mock.patch.object(sammler, "lauf", return_value=aus):
            self.assertEqual(sammler.gpu_daten_nvidia(), {
                "name": "Beispiel GPU", "treiber": "580.1", "leistung_max_w": 70, "takt_max_mhz": 3105,
                "speichertakt_max_mhz": 7001, "pcie_gen": 4, "pcie_breite": 8})

    def test_fehlende_werte_fallen_weg(self):
        with mock.patch.object(sammler, "lauf", return_value="GPU, 1.0, [N/A], [N/A], 7001, 4, 8\n"):
            d = sammler.gpu_daten_nvidia()
        self.assertNotIn("leistung_max_w", d)
        self.assertNotIn("takt_max_mhz", d)

    def test_fehler_liefert_leer(self):
        with mock.patch.object(sammler, "lauf", return_value=""):
            self.assertEqual(sammler.gpu_daten_nvidia(), {})


if __name__ == "__main__":
    unittest.main()
