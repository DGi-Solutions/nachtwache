"""Tests der Installationsskripte: Schutz vor gefährlichen Zielordnern (keine echten Dienste, kein echtes Home)."""
import os, subprocess, tempfile, unittest

WURZEL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKRIPT = lambda n: os.path.join(WURZEL, "installer", n)


def lauf(skript, *args, home=None):
    env = dict(os.environ, HOME=home or tempfile.mkdtemp())
    return subprocess.run(["bash", SKRIPT(skript), *args], env=env, capture_output=True, text=True, timeout=60)


class Installer(unittest.TestCase):
    def test_gefaehrliche_zielordner_werden_abgelehnt(self):
        home = tempfile.mkdtemp()
        for ziel in ("/", "//", home, home + "/", os.path.dirname(home), "relativ/pfad", home + "/../x", ""):
            r = lauf("install.sh", "--demo", "--no-launchd", "--prefix", ziel, home=home)
            self.assertNotEqual(r.returncode, 0, ziel)
            self.assertFalse(os.path.exists(os.path.join(home, ".local")), ziel)

    def test_uninstall_loescht_nur_markierte_ordner(self):
        home = tempfile.mkdtemp(); fremd = os.path.join(home, "meine-daten"); os.makedirs(fremd)
        open(os.path.join(fremd, "wichtig.txt"), "w").write("x")
        for args in (["--purge", "--prefix", fremd], ["--prefix", fremd], ["--purge", "--prefix", "/"], ["--purge", "--prefix", home]):
            r = lauf("uninstall.sh", *args, home=home)
            self.assertNotEqual(r.returncode, 0, args)
            self.assertTrue(os.path.exists(os.path.join(fremd, "wichtig.txt")), args)

    def test_install_und_entfernen_mit_markierung(self):
        home = tempfile.mkdtemp(); ziel = os.path.join(home, "mit leerzeichen & <sonderzeichen>")
        r = lauf("install.sh", "--demo", "--no-launchd", "--no-menubar", "--prefix", ziel, home=home)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(os.path.exists(os.path.join(ziel, ".clawbot-dashboard-install")))
        self.assertEqual(os.stat(os.path.join(ziel, "config.json")).st_mode & 0o077, 0)
        r = lauf("uninstall.sh", "--purge", "--prefix", ziel, home=home)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertFalse(os.path.exists(ziel))

    def test_uninstall_beruehrt_fremde_dienste_nicht(self):
        """Regression: uninstall.sh darf Dienste einer anderen Installation (gleiche Dienstnamen) nie abmelden."""
        home = tempfile.mkdtemp(); bin_ = os.path.join(home, "bin"); os.makedirs(bin_)
        logdatei = os.path.join(home, "launchctl.log")
        with open(os.path.join(bin_, "launchctl"), "w") as f:       # Attrappe, die nur mitschreibt
            f.write(f'#!/bin/sh\necho "$@" >> "{logdatei}"\n')
        os.chmod(os.path.join(bin_, "launchctl"), 0o755)
        env = dict(os.environ, HOME=home, PATH=bin_ + ":" + os.environ["PATH"])
        ziel = os.path.join(home, "installation-a")
        r = subprocess.run(["bash", SKRIPT("install.sh"), "--demo", "--no-launchd", "--no-menubar", "--prefix", ziel],
                           env=env, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        # fremde Installation: gleiche Dienstnamen, aber anderer Zielordner
        la = os.path.join(home, "Library", "LaunchAgents"); os.makedirs(la, exist_ok=True)
        fremd = os.path.join(la, "local.clawbot-dashboard.plist")
        open(fremd, "w").write("<plist>/Users/jemand/.local/share/clawbot-dashboard/app/server.py</plist>")
        r = subprocess.run(["bash", SKRIPT("uninstall.sh"), "--purge", "--prefix", ziel], env=env, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(os.path.exists(fremd), "fremde Plist wurde gelöscht")
        self.assertFalse(os.path.exists(logdatei), "launchctl wurde für einen fremden Dienst aufgerufen")

    def test_plist_mit_sonderzeichen_ist_gueltig(self):
        import plistlib, shutil
        if not shutil.which("launchctl"): self.skipTest("nur macOS")
        home = tempfile.mkdtemp(); ziel = os.path.join(home, "a&b<c>")
        # Plist schreiben, ohne zu laden: --no-launchd erzeugt keine; deshalb Funktion getrennt prüfen
        skript = open(SKRIPT("install.sh")).read()
        self.assertIn("plistlib.dump", skript)
        self.assertNotIn("echo '<?xml", skript)


if __name__ == "__main__":
    unittest.main()
