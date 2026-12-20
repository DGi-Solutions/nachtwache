import Foundation
import Security

/// Zugriffsschlüssel im Schlüsselbund, für App und Widget gemeinsam. „Nach erstem Entsperren“, damit das Widget
/// auch bei gesperrtem Gerät aktualisieren kann.
enum Zugriff {
    private static let dienst = "de.dgi.nachtwache.zugriff"

    private static var gruppe: String? {
        guard let g = Bundle.main.object(forInfoDictionaryKey: "NachtwacheKeychainGroup") as? String, !g.isEmpty, !g.contains("$(") else { return nil }
        return g
    }

    private static func basis(mitGruppe: Bool = true) -> [String: Any] {
        var q: [String: Any] = [kSecClass as String: kSecClassGenericPassword, kSecAttrService as String: dienst, kSecAttrAccount as String: "schluessel"]
        if mitGruppe, let g = gruppe { q[kSecAttrAccessGroup as String] = g }
        return q
    }

    static func lesen() -> String? {
        for mitGruppe in [true, false] {
            var q = basis(mitGruppe: mitGruppe); q[kSecReturnData as String] = true; q[kSecMatchLimit as String] = kSecMatchLimitOne
            var out: CFTypeRef?
            if SecItemCopyMatching(q as CFDictionary, &out) == errSecSuccess, let d = out as? Data { return String(data: d, encoding: .utf8) }
            if gruppe == nil { break }
        }
        return nil
    }

    @discardableResult
    static func speichern(_ schluessel: String) -> Bool {
        let s = schluessel.trimmingCharacters(in: .whitespacesAndNewlines)
        if !s.isEmpty, lesen() == s { return true }   // unverändert: nicht löschen und neu anlegen (sonst kann eine gleichzeitige Abfrage ins Leere lesen)
        SecItemDelete(basis() as CFDictionary); SecItemDelete(basis(mitGruppe: false) as CFDictionary)
        if s.isEmpty { return true }
        // Mit gemeinsamer Gruppe (Signatur mit Team); ohne Team (Simulator, unsignierte Läufe) ohne Gruppe.
        for mitGruppe in [true, false] {
            var q = basis(mitGruppe: mitGruppe); q[kSecValueData as String] = Data(s.utf8); q[kSecAttrAccessible as String] = kSecAttrAccessibleAfterFirstUnlock
            if SecItemAdd(q as CFDictionary, nil) == errSecSuccess { return true }
            if gruppe == nil { break }
        }
        return false
    }
}
