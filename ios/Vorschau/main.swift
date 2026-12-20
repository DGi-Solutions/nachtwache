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
            .background(RoundedRectangle(cornerRadius: 22).fill(dunkel ? Color(white: 0.17) : Color(white: 0.93)))
            .environment(\.colorScheme, dunkel ? .dark : .light)
    }
}

struct Blatt: View {
    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            ForEach(Array(zeilen.enumerated()), id: \.offset) { _, z in
                VStack(alignment: .leading, spacing: 4) {
                    Text(z.0).font(.system(size: 11, weight: .semibold)).foregroundStyle(.white.opacity(0.7))
                    Sperre(a: z.1)
                    HStack(spacing: 10) { Kachel(a: z.1, breit: false, dunkel: true); Kachel(a: z.1, breit: true, dunkel: true); Kachel(a: z.1, breit: false, dunkel: false) }
                }
            }
        }
        .padding(16).background(Color(white: 0.05)).environment(\.colorScheme, .dark)
    }
}

struct Symbol: View {
    var body: some View {
        ZStack {
            LinearGradient(colors: [Color(red: 0.05, green: 0.08, blue: 0.20), Color(red: 0.16, green: 0.20, blue: 0.45)], startPoint: .top, endPoint: .bottom)
            Image(systemName: "moon.stars.fill").font(.system(size: 520, weight: .regular)).foregroundStyle(.white)
        }.frame(width: 1024, height: 1024)
    }
}

@MainActor func schreibe<V: View>(_ v: V, _ pfad: String, skala: CGFloat = 2) {
    let r = ImageRenderer(content: v); r.scale = skala
    guard let img = r.nsImage, let t = img.tiffRepresentation, let rep = NSBitmapImageRep(data: t), let png = rep.representation(using: .png, properties: [:]) else { print("FEHLER", pfad); return }
    try? png.write(to: URL(fileURLWithPath: pfad)); print("geschrieben", pfad)
}

MainActor.assumeIsolated {
    let ziel = CommandLine.arguments.count > 1 ? CommandLine.arguments[1] : "."
    if CommandLine.arguments.count > 2 && CommandLine.arguments[2] == "symbol" { schreibe(Symbol(), ziel + "/icon-1024.png", skala: 1) }
    else { schreibe(Blatt(), ziel + "/blatt.png") }
}
