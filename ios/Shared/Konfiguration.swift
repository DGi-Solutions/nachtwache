import Foundation

/// Einstellungen ohne Geheimnis (Adresse, Anzeigename). Der Zugriffsschlüssel liegt im Schlüsselbund (Zugriff.swift).
struct Konfiguration: Codable, Equatable {
    var adresse: String = ""
    /// Leer = den Namen nehmen, den der Server meldet (config.json: "arbeiter"). Sonst z. B. „Clawbot“ oder „Hermes“.
    var anzeigename: String = ""
    /// Ab so vielen Minuten ohne erfolgreichen Abruf gilt die Anzeige als veraltet.
    var veraltetNachMin: Int = 20
    /// SHA-256 des Zertifikats des Servers (64 Hexzeichen), gesetzt bei der Kopplung. Leer = normale Zertifikatsprüfung (öffentliches Zertifikat).
    var fingerabdruck: String?

    static let vorschlaege = ["Clawbot", "Hermes"]
}

enum Speicher {
    /// Gemeinsamer Speicher von App und Widget (App Group). Ohne Gruppe (z. B. Vorschau) fällt er auf die normalen Einstellungen zurück.
    static let gruppe = "group.de.dgi.nachtwache"
    static var defaults: UserDefaults { UserDefaults(suiteName: gruppe) ?? .standard }

    static func konfiguration() -> Konfiguration {
        guard let d = defaults.data(forKey: "konfiguration"), let k = try? JSONDecoder().decode(Konfiguration.self, from: d) else { return Konfiguration() }
        return k
    }
    static func sichern(_ k: Konfiguration) {
        if let d = try? JSONEncoder().encode(k) { defaults.set(d, forKey: "konfiguration") }
    }
    static func stand() -> Stand? {
        guard let d = defaults.data(forKey: "stand") else { return nil }
        return try? JSONDecoder().decode(Stand.self, from: d)
    }
    static func sichern(_ s: Stand) {
        if let d = try? JSONEncoder().encode(s) { defaults.set(d, forKey: "stand") }
    }
    static func standLoeschen() { defaults.removeObject(forKey: "stand") }
}
