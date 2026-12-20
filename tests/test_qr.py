import os, sys, unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import qr


class QrCode(unittest.TestCase):
    def test_reed_solomon_bekanntes_beispiel(self):
        # Version 1-M, Daten des verbreiteten Beispiels „HELLO WORLD“ (Alphanumerik): 16 Datenwörter, 10 Prüfwörter
        daten = [32, 91, 11, 120, 209, 114, 220, 77, 67, 64, 236, 17, 236, 17, 236, 17]
        self.assertEqual(qr._rs_rest(daten, qr._rs_teiler(10)), [196, 35, 39, 119, 235, 215, 231, 226, 93, 23])

    def test_groessen_und_suchmuster(self):
        # Byte-Kapazität je Version bei Fehlerkorrektur M: 14, 26, 42, 62, 84, 106, 122, 152, 180, 213
        for laenge, erwartet in ((1, 21), (14, 21), (15, 25), (26, 25), (27, 29), (42, 29), (43, 33), (62, 33), (63, 37), (84, 37), (85, 41),
                                 (106, 41), (107, 45), (122, 45), (123, 49), (152, 49), (153, 53), (180, 53), (181, 57), (213, 57)):
            m = qr.erzeuge("a" * laenge)
            self.assertEqual(len(m), erwartet, laenge)
            self.assertTrue(all(len(z) == erwartet for z in m))
            for x0, y0 in ((0, 0), (erwartet - 7, 0), (0, erwartet - 7)):
                muster = ["".join("1" if m[y0 + y][x0 + x] else "0" for x in range(7)) for y in range(7)]
                self.assertEqual(muster, ["1111111", "1000001", "1011101", "1011101", "1011101", "1000001", "1111111"])
            self.assertEqual("".join("1" if m[6][x] else "0" for x in range(8, erwartet - 8)), ("10" * erwartet)[:erwartet - 16])   # Taktmuster

    def test_gleicher_text_gleiche_matrix(self):
        self.assertEqual(qr.erzeuge("nachtwache://koppeln?a=x&c=y"), qr.erzeuge("nachtwache://koppeln?a=x&c=y"))
        self.assertNotEqual(qr.erzeuge("a"), qr.erzeuge("b"))

    def test_zu_lang_und_umlaute(self):
        with self.assertRaises(ValueError): qr.erzeuge("a" * 214)
        self.assertGreater(len(qr.erzeuge("Grüße")), 20)   # UTF-8, mehr Bytes als Zeichen

    def test_zeilen_als_text(self):
        z = qr.zeilen(qr.erzeuge("x"))
        self.assertEqual(len(z), 21); self.assertTrue(all(set(r) <= {"0", "1"} for r in z))


if __name__ == "__main__":
    unittest.main()
