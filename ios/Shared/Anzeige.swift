import SwiftUI

/// Was die Anzeige sagt: ein Wort für die Lage, damit man auf dem Sperrbildschirm in einer Sekunde sieht, ob alles läuft.
enum Lage: String {
    case arbeitet, bereit, steht, pausiert, notfall, gestoert, veraltet, keineDaten, nichtEingerichtet

    var symbol: String {
        switch self {
        case .arbeitet: return "moon.stars.fill"
        case .bereit: return "checkmark.circle.fill"
        case .steht: return "exclamationmark.triangle.fill"
        case .pausiert: return "pause.circle.fill"
        case .notfall: return "exclamationmark.octagon.fill"
        case .gestoert: return "bolt.horizontal.circle.fill"
        case .veraltet: return "wifi.exclamationmark"
        case .keineDaten: return "questionmark.circle.fill"
        case .nichtEingerichtet: return "gearshape.fill"
        }
    }
    var wort: String {
        switch self {
        case .arbeitet: return "arbeitet"
        case .bereit: return "bereit"
        case .steht: return "steht still"
        case .pausiert: return "pausiert"
        case .notfall: return "Notfall"
        case .gestoert: return "Quelle gestört"
        case .veraltet: return "keine Verbindung"
        case .keineDaten: return "keine Daten"
        case .nichtEingerichtet: return "einrichten"
        }
    }
    var farbe: Color {
        switch self {
        case .arbeitet: return .green
        case .bereit: return .teal
        case .steht, .veraltet, .pausiert: return .orange
        case .notfall, .gestoert: return .red
        case .keineDaten, .nichtEingerichtet: return .gray
        }
    }
    var kurz: String {
        switch self {
        case .arbeitet: return "arbeitet"
        case .bereit: return "bereit"
        case .steht: return "steht"
        case .pausiert: return "pausiert"
        case .notfall: return "Notfall"
        case .gestoert: return "gestört"
        case .veraltet: return "offline"
        case .keineDaten: return "keine Daten"
        case .nichtEingerichtet: return "einrichten"
        }
    }
    /// Alles, was nicht „läuft oder bereit“ heißt, soll auffallen.
    var warnt: Bool { ![.arbeitet, .bereit].contains(self) }
}

struct Anzeige: Equatable {
    var lage: Lage
    var name: String
    var zusatz: String?          // z. B. Fehlertext bei keineDaten
    var wartend = 0
    var laeuft = 0
    var laeuftMin = 0
    var fertig = 0
    var fehler = 0
    var tokS: Double?
    var gpuPct: Int?
    var gpuC: Int?
    var abgerufen: Date?
    var jetzt = Date()
    var voll = false
    var lauf: Lauf?
    /// Beginn des laufenden Auftrags (für die mitlaufende Uhr im Widget)
    var laufSeit: Date? { guard let t = abgerufen, let s = lauf?.laeuftS else { return nil }; return t.addingTimeInterval(-Double(s)) }

    var wort: String { zusatz ?? lage.wort }
    /// Für enge Flächen (Sperrbildschirm): immer ein kurzes Wort, Fehlertexte stehen dort in der zweiten Zeile
    var kurzwort: String { lage.kurz }
    var hatZahlen: Bool { abgerufen != nil && lage != .nichtEingerichtet }
    /// Zweite Zeile der schmalen Anzeige: Fehlertext, sonst laufender Auftrag, sonst die Zahlen
    var zeile2: String { zusatz ?? laufzeit ?? zahlen }
    /// „gerade eben“, „vor 7 Min“, „vor 1 Std 5 Min“ (zum Zeitpunkt der Anzeige gerechnet, ohne Sekunden)
    var alterText: String? {
        guard let t = abgerufen else { return nil }
        let min = max(0, Int(jetzt.timeIntervalSince(t) / 60))
        if min < 1 { return "gerade eben" }
        if min < 60 { return "vor \(min) Min" }
        return min < 1440 ? "vor \(min / 60) Std \(min % 60) Min" : "vor \(min / 1440) T"
    }

    /// „52 warten · 23 fertig“, bei Fehlern „· 1 Fehler“
    var zahlen: String {
        var t = "\(wartend) warten · \(fertig) fertig"
        if fehler > 0 { t += " · \(fehler) Fehler" }
        return t
    }
    /// Bei laufendem Auftrag: „läuft seit 42 Min“
    var laufzeit: String? {
        guard lage == .arbeitet, laeuft > 0 else { return nil }
        return laeuftMin >= 60 ? "läuft seit \(laeuftMin / 60) Std \(laeuftMin % 60) Min" : "läuft seit \(laeuftMin) Min"
    }
    /// Anteil „heute erledigt“ von allem, was heute dran war oder ist (für den Ring)
    var anteil: Double {
        let g = Double(fertig + wartend + laeuft)
        return g > 0 ? min(1, Double(fertig) / g) : 0
    }

    static func von(stand: Stand?, fehler: AbrufFehler?, konfiguration k: Konfiguration, jetzt: Date = Date()) -> Anzeige {
        guard let stand else {
            switch fehler {
            case .nichtEingerichtet?, nil: return Anzeige(lage: .nichtEingerichtet, name: nameOhneStand(k))
            case let f?: return Anzeige(lage: .keineDaten, name: nameOhneStand(k), zusatz: kurz(f))
            }
        }
        let m = stand.meldung
        var a = Anzeige(lage: .keineDaten, name: k.anzeigename.trimmingCharacters(in: .whitespaces).isEmpty ? m.arbeiter : k.anzeigename,
                        wartend: m.wartend, laeuft: m.laeuft, laeuftMin: m.laeuftMin, fertig: m.fertig, fehler: m.fehler,
                        tokS: m.tokS, gpuPct: m.gpuPct, gpuC: m.gpuC, abgerufen: stand.abgerufen, jetzt: jetzt)
        a.voll = m.voll; a.lauf = m.lauf
        if let f = fehler, [.schluesselAbgewiesen, .endpunktAus, .adresseUngueltig, .zertifikatAbweichend, .fingerabdruckUngueltig].contains(f) { a.lage = .keineDaten; a.zusatz = kurz(f); return a }
        let alterMin = jetzt.timeIntervalSince(stand.abgerufen) / 60 + Double(m.alterS ?? 0) / 60
        if alterMin > Double(max(5, k.veraltetNachMin)) { a.lage = .veraltet; return a }
        switch m.zustand {
        case "arbeitet": a.lage = .arbeitet
        case "bereit": a.lage = .bereit
        case "steht": a.lage = .steht
        case "pausiert": a.lage = .pausiert
        case "notfall": a.lage = .notfall
        case "gestoert": a.lage = .gestoert
        default: a.lage = .keineDaten
        }
        return a
    }

    private static func nameOhneStand(_ k: Konfiguration) -> String {
        let n = k.anzeigename.trimmingCharacters(in: .whitespaces)
        return n.isEmpty ? "Nachtwache" : n
    }
    private static func kurz(_ f: AbrufFehler) -> String {
        switch f {
        case .nichtEingerichtet: return "einrichten"
        case .adresseUngueltig: return "Adresse ungültig"
        case .netz: return "nicht erreichbar"
        case .schluesselAbgewiesen: return "Schlüssel falsch"
        case .endpunktAus: return "Widget am Server aus"
        case .ungueltig: return "Antwort unlesbar"
        case .kopplungAbgelehnt: return "Code abgelaufen"
        case .zertifikatAbweichend: return "Zertifikat neu koppeln"
        case .fingerabdruckUngueltig: return "Fingerabdruck ungültig"
        }
    }
}
