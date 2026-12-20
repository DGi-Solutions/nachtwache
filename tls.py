"""Eigenes TLS-Zertifikat für den Widget-Anschluss im Heimnetz (Standardbibliothek plus das Programm openssl).

Der Anschluss spricht außerhalb von Loopback nur noch verschlüsselt. Das Zertifikat entsteht beim ersten Bedarf (ECDSA P-256, SHA-256,
10 Jahre) im Datenordner unter tls/, der Schlüssel mit Rechten 0600. Es ist selbst ausgestellt: Vertrauen entsteht nicht über eine
Zertifizierungsstelle, sondern über seinen **Fingerabdruck** (SHA-256 des Zertifikats), den der QR-Code der Kopplung mitträgt und den die
App fest hinterlegt (Pinning). Läuft es in weniger als 30 Tagen ab, wird ein neues erzeugt (dann muss neu gekoppelt werden).
"""
import hashlib, os, shutil, ssl, subprocess, tempfile

LAUFZEIT_TAGE = 3650
ERNEUERN_VOR_S = 30 * 86400

_KONFIG = """[req]
distinguished_name = dn
prompt = no
x509_extensions = v3
[dn]
CN = Nachtwache
[v3]
basicConstraints = critical,CA:FALSE
keyUsage = critical,digitalSignature
extendedKeyUsage = serverAuth
"""


def _openssl():
    for p in (shutil.which("openssl"), "/usr/bin/openssl", "/opt/homebrew/bin/openssl", "/usr/local/bin/openssl"):
        if p and os.access(p, os.X_OK):
            return p
    raise OSError("Das Programm openssl wurde nicht gefunden; es wird einmalig für das Zertifikat des Anschlusses gebraucht.")


def _laeuft_bald_ab(openssl, cert):
    r = subprocess.run([openssl, "x509", "-in", cert, "-noout", "-checkend", str(ERNEUERN_VOR_S)], capture_output=True, timeout=20)
    return r.returncode != 0


def sichern(ordner):
    """(Zertifikat, Schlüssel) im Ordner; erzeugt sie, wenn sie fehlen, kaputt sind oder bald ablaufen."""
    cert, key = os.path.join(ordner, "cert.pem"), os.path.join(ordner, "key.pem")
    os.makedirs(ordner, mode=0o700, exist_ok=True)
    os.chmod(ordner, 0o700)
    openssl = _openssl()
    if os.path.isfile(cert) and os.path.isfile(key):
        try:
            if not _laeuft_bald_ab(openssl, cert):
                kontext(cert, key)   # prüft, dass beide zusammenpassen und lesbar sind
                return cert, key
        except (OSError, ssl.SSLError, subprocess.SubprocessError):
            pass
    k_tmp, c_tmp = key + ".neu", cert + ".neu"
    fd, cnf = tempfile.mkstemp(dir=ordner, suffix=".cnf")
    try:
        with os.fdopen(fd, "w") as f:
            f.write(_KONFIG)
        os.close(os.open(k_tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600))
        for befehl in ([openssl, "ecparam", "-genkey", "-name", "prime256v1", "-noout", "-out", k_tmp],
                       [openssl, "req", "-new", "-x509", "-key", k_tmp, "-sha256", "-days", str(LAUFZEIT_TAGE), "-config", cnf, "-out", c_tmp]):
            r = subprocess.run(befehl, capture_output=True, timeout=60)
            if r.returncode != 0:
                raise OSError("Zertifikat konnte nicht erzeugt werden: " + r.stderr.decode("utf-8", "replace")[:120])
        os.chmod(c_tmp, 0o644)
        os.replace(k_tmp, key)
        os.replace(c_tmp, cert)
    finally:
        for p in (cnf, k_tmp, c_tmp):
            try: os.remove(p)
            except OSError: pass
    return cert, key


def fingerabdruck(cert_pfad):
    """SHA-256 des Zertifikats (DER) als 64 Hexzeichen, klein; derselbe Wert, den die App vergleicht."""
    with open(cert_pfad, encoding="ascii") as f:
        return hashlib.sha256(ssl.PEM_cert_to_DER_cert(f.read())).hexdigest()


def kontext(cert, key):
    """Server-Kontext: mindestens TLS 1.2, nur Verfahren mit Vorwärtsgeheimnis (ECDHE) und AEAD."""
    c = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    c.minimum_version = ssl.TLSVersion.TLSv1_2
    c.set_ciphers("ECDHE+AESGCM:ECDHE+CHACHA20")
    c.load_cert_chain(cert, key)
    return c
