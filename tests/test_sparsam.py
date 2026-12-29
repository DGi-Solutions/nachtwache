"""Die Seite läuft oft stundenlang nebenher: sie darf den Rechner nicht dauerhaft beschäftigen."""
import os
import re
import unittest
import urllib.parse

WURZEL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
with open(os.path.join(WURZEL, "index.html"), encoding="utf-8") as f:
    SEITE = f.read()
# Auch die als data:-Adresse eingebettete Kopfgrafik prüfen
ALLES = urllib.parse.unquote(SEITE)


class Sparsam(unittest.TestCase):
    def test_keine_animationen(self):
        self.assertNotIn("@keyframes", ALLES)
        self.assertIsNone(re.search(r"animation\s*:\s*(?!none)", ALLES))
        self.assertNotIn("<animate", ALLES)

    def test_keine_weichzeichner_hinter_karten(self):
        self.assertNotIn("backdrop-filter", SEITE)
        self.assertNotIn("mix-blend-mode", SEITE)
        self.assertNotRegex(SEITE, r"background-attachment\s*:\s*fixed|\)\s*fixed;")

    def test_versteckter_tab_ruft_nichts_ab(self):
        self.assertIn("setInterval(()=>{if(!document.hidden)tick()},5000)", SEITE)
        self.assertNotIn("setInterval(tick,", SEITE)

    def test_nur_geaendertes_wird_neu_gezeichnet(self):
        self.assertIn("if(el.__h!==h)", SEITE)
        self.assertIn("kZeichnen(kHtml)", SEITE)
        for bereich in ("wsListe", "wsLauf", "spar", "ki"):
            self.assertIn("setz($('%s')," % bereich, SEITE)
            self.assertNotIn("$('%s').innerHTML=" % bereich, SEITE)


if __name__ == "__main__":
    unittest.main()
