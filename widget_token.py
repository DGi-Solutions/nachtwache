#!/usr/bin/env python3
"""Erzeugt einen Zugriffsschlüssel für den Widget-Endpunkt oder zeigt den Fingerabdruck des Zertifikats.

Der Schlüssel erscheint nur hier (in Ihrem Terminal) und kommt in die App; in config.json gehört nur der Hash.
Aufruf:  python3 widget_token.py                 neuer Zugriffsschlüssel
         python3 widget_token.py --fingerabdruck  Fingerabdruck des Zertifikats des Widget-Anschlusses (für die Eingabe von Hand in der App)
"""
import hashlib, os, secrets, sys


def fingerabdruck_zeigen():
    try:
        import konfig, tls
        cert = os.path.join(os.path.dirname(os.path.abspath(konfig.CFG_PFAD)), "tls", "cert.pem")
        if not os.path.isfile(cert):
            print("Noch kein Zertifikat: es entsteht, sobald der Widget-Anschluss (widget.lauschen) zum ersten Mal verschlüsselt startet. Dienst starten, dann erneut aufrufen.")
            return 1
        fp = tls.fingerabdruck(cert)
    except SystemExit as e:
        print(e); return 1
    print("Fingerabdruck des Zertifikats (SHA-256), in der App unter „Zertifikat-Fingerabdruck“ eintragen:")
    print("  " + fp)
    print("  " + ":".join(fp[i:i + 2] for i in range(0, 64, 2)).upper())
    return 0


if "--fingerabdruck" in sys.argv[1:]:
    raise SystemExit(fingerabdruck_zeigen())

schluessel = secrets.token_urlsafe(32)
print("Zugriffsschlüssel (in die App eintragen, sonst nirgends speichern oder teilen):")
print("  " + schluessel)
print()
print('In config.json eintragen (nur der Hash, nicht der Schlüssel):')
print('  "widget": { "token_sha256": "' + hashlib.sha256(schluessel.encode()).hexdigest() + '", "lauschen": "" }')
print()
print("Für die Eingabe von Hand braucht die App zusätzlich den Fingerabdruck des Zertifikats: python3 widget_token.py --fingerabdruck")
