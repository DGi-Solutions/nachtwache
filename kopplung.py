"""Kopplung des iPhones mit Nachtwache: ein Einmalcode im QR-Code statt des Schlüssels.

Ablauf: Die Menüleisten-App bittet den Dienst (nur lokal) um eine Kopplung und zeigt den QR-Code. Das iPhone scannt ihn mit der
Kamera, die App öffnet sich und löst den Code am Widget-Anschluss ein. Erst dann erzeugt der Dienst den Zugriffsschlüssel, legt
nur dessen Hash in die config.json und gibt den Schlüssel genau einmal an das iPhone zurück. Der Schlüssel steht also weder auf
dem Bildschirm noch in einer Datei noch im QR-Code. Der Code gilt 2 Minuten, einmal, und verfällt nach 5 Fehlversuchen.
"""
import hashlib, hmac, secrets, socket, threading, time, urllib.parse

GUELTIG_S = 120
MAX_FEHLVERSUCHE = 5


class Kopplung:
    def __init__(self, uhr=time.time):
        self._uhr = uhr
        self._lock = threading.Lock()
        self._hash = None
        self._ablauf = 0.0
        self._fehler = 0
        self.voll = False   # ob die Vollansicht (Aufträge, Diagramme) für das zu koppelnde Telefon freigeschaltet werden soll

    def starten(self, voll=False):
        """Neuer Einmalcode (ersetzt einen offenen). Gespeichert wird nur sein Hash."""
        code = secrets.token_urlsafe(16)
        with self._lock:
            self.voll = bool(voll)
            self._hash = hashlib.sha256(code.encode()).hexdigest()
            self._ablauf = self._uhr() + GUELTIG_S
            self._fehler = 0
        return code

    def einloesen(self, code):
        """True genau einmal für den richtigen, noch gültigen Code; sonst False (Fehlversuche werden gezählt)."""
        gesehen = hashlib.sha256(code.encode("utf-8", "replace")).hexdigest() if isinstance(code, str) and 0 < len(code) <= 200 else ""
        with self._lock:
            if self._hash is None or self._uhr() > self._ablauf:
                self._hash = None
                return False
            if gesehen and hmac.compare_digest(gesehen, self._hash):
                self._hash = None
                return True
            self._fehler += 1
            if self._fehler >= MAX_FEHLVERSUCHE:
                self._hash = None
            return False


def lan_adresse():
    """Die Adresse dieses Rechners im lokalen Netz. Es wird kein Paket gesendet (UDP-Verbindung nur zum Bestimmen der Route)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("192.0.2.1", 9))
        ip = s.getsockname()[0]
    finally:
        s.close()
    if not ip or ip.startswith("127.") or ip == "0.0.0.0":
        raise OSError("keine Adresse im lokalen Netz gefunden")
    return ip


def adresse_text(host, port):
    return ("[%s]:%d" % (host, port)) if ":" in host else ("%s:%d" % (host, port))


def link(host, port, code, fingerabdruck=None):
    """nachtwache://koppeln?a=<Adresse des Widget-Anschlusses>&c=<Einmalcode>[&f=<Fingerabdruck des Zertifikats>]
    Mit Fingerabdruck ist die Adresse https (die App akzeptiert nur genau dieses Zertifikat), ohne nur http (Anschluss nur auf diesem Rechner)."""
    s = "nachtwache://koppeln?a=" + urllib.parse.quote(("https://" if fingerabdruck else "http://") + adresse_text(host, port), safe="") + "&c=" + code
    return s + ("&f=" + fingerabdruck if fingerabdruck else "")
