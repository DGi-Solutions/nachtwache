import SwiftUI
import UIKit

/// Der Falz eines faltbaren Geräts (iPhone Duo halb geklappt): der Bereich, an dem Inhalt in zwei Teile zerfallen soll.
/// `rahmen` steht in Fensterkoordinaten. Ohne Gelenk (oder geschlossen/ganz offen) gibt es keinen Falz.
struct Falz: Equatable {
    var rahmen: CGRect
    /// Liegt der Falz quer (Oberteil und Unterteil) oder längs (links und rechts)?
    var quer: Bool { rahmen.width >= rahmen.height }
}

private struct FalzSchluessel: EnvironmentKey { static let defaultValue: Falz? = nil }

extension EnvironmentValues {
    var falz: Falz? {
        get { self[FalzSchluessel.self] }
        set { self[FalzSchluessel.self] = newValue }
    }
}

/// Unsichtbare Ansicht, die den Falz über die reservierten Bereiche von UIKit (iOS 27.1) abfragt.
/// Auf älteren iOS-Fassungen und Geräten ohne Gelenk meldet sie immer nil.
private final class FalzMesser: UIView {
    var gemeldet: ((Falz?) -> Void)?
    private var letzter: Falz??

    override func layoutSubviews() {
        super.layoutSubviews()
        var neu: Falz?
        if #available(iOS 27.1, *) {
            if let r = reservedRegions(kind: .division).first(where: { $0.isActive }) {
                neu = Falz(rahmen: convert(r.frame, to: nil))
            }
        }
        if letzter == nil || letzter! != neu {
            letzter = .some(neu)
            DispatchQueue.main.async { [weak self] in self?.gemeldet?(neu) }
        }
    }
}

private struct FalzSensor: UIViewRepresentable {
    @Binding var falz: Falz?
    func makeUIView(context: Context) -> UIView {
        let v = FalzMesser()
        v.isUserInteractionEnabled = false
        v.gemeldet = { f in falz = f }
        return v
    }
    func updateUIView(_ v: UIView, context: Context) {}
}

extension View {
    /// Stellt der Ansicht und ihren Unteransichten den Falz als Umgebungswert `\.falz` bereit
    func falzErkennen() -> some View { modifier(FalzErkennung()) }
}

private struct FalzErkennung: ViewModifier {
    @State private var falz: Falz?
    func body(content: Content) -> some View {
        content
            .background(FalzSensor(falz: $falz).ignoresSafeArea().allowsHitTesting(false))
            .environment(\.falz, falz)
    }
}
