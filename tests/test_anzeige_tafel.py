"""Aufgabentafel: optional, ohne Karten unsichtbar, alle Texte maskiert (statische Prüfungen)."""
import os, re, unittest
with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "index.html"), encoding="utf-8") as f: S = f.read()
TEIL = S[S.index("function tfBau"):S.index("const OH_Z=")]

class Tafel(unittest.TestCase):
    def test_standardmaessig_versteckt(self):
        self.assertRegex(S, r'<details[^>]*id="s-tf"[^>]*\bhidden\b'); self.assertIn("tfBau(d.tafel)", S); self.assertIn("sec.hidden=true;return", TEIL)
    def test_alle_kartentexte_maskiert(self):
        for a in re.findall(r"\$\{([^{}`]*\b(?:k|t)\.[a-z]+[^{}`]*)\}", TEIL):
            self.assertTrue(a.startswith("esc(") or a.startswith("TF_S[") or a.startswith("auf.has("), a)
        self.assertIn("${esc(x[1])}", TEIL)

if __name__ == "__main__": unittest.main()
