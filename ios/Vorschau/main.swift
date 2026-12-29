// Rechnet die Widget-Darstellungen als Bilder (macOS, ohne iOS-Simulator): swift Vorschau/bauen.sh
import SwiftUI
import AppKit

func muster(_ zustand: String, laeuft: Int = 1, wartend: Int = 52, fertig: Int = 23, fehler: Int = 1, vor: TimeInterval = 120, name: String = "Clawbot") -> Anzeige {
    var m = Meldung(); m.arbeiter = name; m.zustand = zustand; m.laeuft = laeuft; m.laeuftMin = 42; m.wartend = wartend
    m.fertig = fertig; m.fehler = fehler; m.tokS = 21; m.gpuPct = 100; m.gpuC = 69
    return Anzeige.von(stand: Stand(meldung: m, abgerufen: Date().addingTimeInterval(-vor)), fehler: nil, konfiguration: Konfiguration())
}

let zeilen: [(String, Anzeige)] = [
    ("arbeitet", muster("arbeitet")),
    ("bereit", muster("bereit", laeuft: 0, wartend: 0, fehler: 0)),
    ("steht still", muster("steht", laeuft: 0)),
    ("keine Verbindung (Stand 40 Min)", muster("arbeitet", vor: 40 * 60)),
    ("Notfall", muster("notfall")),
    ("nicht eingerichtet", Anzeige.von(stand: nil, fehler: nil, konfiguration: Konfiguration())),
    ("Hermes, Schlüssel abgewiesen", Anzeige.von(stand: nil, fehler: .schluesselAbgewiesen, konfiguration: { var k = Konfiguration(); k.anzeigename = "Hermes"; return k }())),
]

struct Sperre: View {   // grobe Nachbildung der Sperrbildschirm-Tinte: helle Schrift auf dunkel
    let a: Anzeige
    var body: some View {
        HStack(alignment: .center, spacing: 14) {
            ZStack { Circle().fill(.white.opacity(0.18)); RundAnsicht(a: a) }.frame(width: 76, height: 76)
            RechteckAnsicht(a: a).frame(width: 160, height: 72, alignment: .leading)
                .padding(.horizontal, 8).background(RoundedRectangle(cornerRadius: 14).fill(.white.opacity(0.12)))
            ZeileAnsicht(a: a).font(.system(size: 15, weight: .medium)).frame(width: 230, alignment: .leading)
        }
        .foregroundStyle(.white).padding(12).background(Color(red: 0.07, green: 0.09, blue: 0.16))
    }
}

struct Kachel: View {
    let a: Anzeige; let breit: Bool; let dunkel: Bool
    var body: some View {
        KachelAnsicht(a: a, breit: breit).padding(16)
            .frame(width: breit ? 338 : 158, height: 158)
            .background(WidgetFond().clipShape(RoundedRectangle(cornerRadius: 22)))
            .environment(\.colorScheme, .dark)
    }
}

struct Blatt: View {
    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            ForEach(Array(zeilen.enumerated()), id: \.offset) { _, z in
                VStack(alignment: .leading, spacing: 4) {
                    Text(z.0).font(.system(size: 11, weight: .semibold)).foregroundStyle(.white.opacity(0.7))
                    Sperre(a: z.1)
                    HStack(spacing: 10) { Kachel(a: z.1, breit: false, dunkel: true); Kachel(a: z.1, breit: true, dunkel: true) }
                }
            }
        }
        .padding(16).background(Color(white: 0.05)).environment(\.colorScheme, .dark)
    }
}

/// Eigene Kachel „Läuft jetzt“: mit Auftrag, ohne Vollansicht, ohne laufenden Auftrag
func auftragMuster(_ lauf: Lauf?, voll: Bool, laeuft: Int) -> Anzeige {
    var m = Meldung(); m.arbeiter = "Clawbot"; m.zustand = laeuft > 0 ? "arbeitet" : "bereit"; m.laeuft = laeuft; m.wartend = 52; m.fertig = 23
    m.voll = voll; m.lauf = lauf
    return Anzeige.von(stand: Stand(meldung: m, abgerufen: Date()), fehler: nil, konfiguration: Konfiguration())
}

struct AuftragBlatt: View {
    let faelle: [Anzeige] = [
        auftragMuster(Lauf(projekt: "projekt-a", ziel: "Lint-Warnungen im Modul auswerten und die drei häufigsten beheben", laeuftS: 720, fristS: 1800, pct: 40, schritt: "Aufgabe gelesen, Plan erstellt", restS: 540), voll: true, laeuft: 1),
        auftragMuster(Lauf(projekt: "projekt-a", ziel: "Bericht prüfen", laeuftS: 1650, fristS: 1800, pct: nil, schritt: nil, restS: nil), voll: true, laeuft: 1),
        auftragMuster(nil, voll: false, laeuft: 1),
        auftragMuster(nil, voll: true, laeuft: 0),
    ]
    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            ForEach(Array(faelle.enumerated()), id: \.offset) { _, a in
                HStack(spacing: 10) {
                    ForEach([false, true], id: \.self) { breit in
                        AuftragKachel(a: a, breit: breit).padding(16).frame(width: breit ? 338 : 158, height: 158)
                            .background(WidgetFond().clipShape(RoundedRectangle(cornerRadius: 22)))
                    }
                    AuftragRechteck(a: a).font(.system(size: 12)).foregroundStyle(.white).frame(width: 160, height: 72, alignment: .leading)
                        .padding(.horizontal, 8).background(RoundedRectangle(cornerRadius: 14).fill(.white.opacity(0.12)))
                }
            }
        }
        .padding(16).background(Color(red: 0.07, green: 0.09, blue: 0.16)).environment(\.colorScheme, .dark)
    }
}

struct Symbol: View {
    var body: some View { Logo(vollflaechig: true).frame(width: 1024, height: 1024) }
}

@MainActor func schreibe<V: View>(_ v: V, _ pfad: String, skala: CGFloat = 2) {
    let r = ImageRenderer(content: v); r.scale = skala
    guard let img = r.nsImage, let t = img.tiffRepresentation, let rep = NSBitmapImageRep(data: t), let png = rep.representation(using: .png, properties: [:]) else { print("FEHLER", pfad); return }
    try? png.write(to: URL(fileURLWithPath: pfad)); print("geschrieben", pfad)
}

MainActor.assumeIsolated {
    let ziel = CommandLine.arguments.count > 1 ? CommandLine.arguments[1] : "."
    if CommandLine.arguments.count > 2 && CommandLine.arguments[2] == "symbol" { schreibe(Symbol(), ziel + "/icon-1024.png", skala: 1) }
    else { schreibe(Blatt(), ziel + "/blatt.png"); schreibe(AuftragBlatt(), ziel + "/auftrag.png") }
}
