#!/usr/bin/env python3
"""Erzeugt einen Zugriffsschlüssel für den Widget-Endpunkt.

Der Schlüssel erscheint nur hier (in Ihrem Terminal) und kommt in die App; in config.json gehört nur der Hash.
Aufruf:  python3 widget_token.py
"""
import hashlib, secrets

schluessel = secrets.token_urlsafe(32)
print("Zugriffsschlüssel (in die App eintragen, sonst nirgends speichern oder teilen):")
print("  " + schluessel)
print()
print('In config.json eintragen (nur der Hash, nicht der Schlüssel):')
print('  "widget": { "token_sha256": "' + hashlib.sha256(schluessel.encode()).hexdigest() + '", "lauschen": "" }')
