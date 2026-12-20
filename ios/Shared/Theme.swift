import SwiftUI

/// Der Look der Nachtwache-Seite: Nachthimmel, ein Mond, ein Turm mit Fackel; Überschrift in Serifen, gesperrt. Farben wie auf der Seite (dunkle Fassung).
enum Nacht {
    static let himmelOben = Color(hex: 0x02040d), himmelMitte = Color(hex: 0x0d1c46), himmelUnten = Color(hex: 0x244a74)
    static let grund = Color(hex: 0x070b18)
    static let karte = Color(hex: 0x111833), kartenRand = Color(hex: 0x263154)
    static let text = Color(hex: 0xecece6), gedaempft = Color(hex: 0x9a9fb4)
    static let akzent = Color(hex: 0x6d93f2), akzent2 = Color(hex: 0xb08cf0)
    static let ok = Color(hex: 0x4cc275), warn = Color(hex: 0xe0a82a), schlecht = Color(hex: 0xef6a5c), kalt = Color(hex: 0x3cc4af)
    static let mond = Color(hex: 0xf6e7b4), fackel = Color(hex: 0xffb347)

    static var hintergrund: LinearGradient {
        LinearGradient(colors: [himmelOben, Color(hex: 0x050818), Color(hex: 0x0a1230)], startPoint: .top, endPoint: .bottom)
    }
    static var titel: Font { .system(size: 26, weight: .semibold, design: .serif) }
}

extension Color {
    init(hex: UInt32) {
        self.init(red: Double((hex >> 16) & 0xff) / 255, green: Double((hex >> 8) & 0xff) / 255, blue: Double(hex & 0xff) / 255)
    }
}

/// Das Zeichen der Seite (64 × 64): Mond, Berge, Turm mit Wächter und Fackel. Nur Pfade, keine Bilddatei.
struct Logo: View {
    /// true: volles Quadrat ohne abgerundete Ecken (für das App-Symbol; iOS rundet selbst)
    var vollflaechig = false
    var body: some View {
        Canvas { ctx, size in
            let k = min(size.width, size.height) / 64
            func p(_ x: Double, _ y: Double) -> CGPoint { CGPoint(x: x * k, y: y * k) }
            let platte = Path(roundedRect: CGRect(x: 0, y: 0, width: 64 * k, height: 64 * k), cornerRadius: (vollflaechig ? 0 : 14) * k)
            ctx.fill(platte, with: .linearGradient(Gradient(colors: [Color(hex: 0x0a1030), Color(hex: 0x1b3560), Color(hex: 0x2a4e78)]), startPoint: p(0, 0), endPoint: p(0, 64)))
            ctx.clip(to: platte)
            for (x, y, r) in [(12.0, 10.0, 0.9), (24, 6, 0.7), (35, 13, 0.8), (9, 24, 0.7), (55, 30, 0.6)] {
                ctx.fill(Path(ellipseIn: CGRect(x: (x - r) * k, y: (y - r) * k, width: 2 * r * k, height: 2 * r * k)), with: .color(.white))
            }
            ctx.drawLayer { l in   // Sichel: Kreis (47|15, r 8) minus Kreis (50,5|12,5, r 7), wie in logo.svg
                l.fill(Path(ellipseIn: CGRect(x: 39 * k, y: 7 * k, width: 16 * k, height: 16 * k)), with: .color(Nacht.mond))
                l.blendMode = .destinationOut
                l.fill(Path(ellipseIn: CGRect(x: 43.5 * k, y: 5.5 * k, width: 14 * k, height: 14 * k)), with: .color(.black))
            }
            var berge = Path(); berge.move(to: p(0, 50)); for (x, y) in [(13.0, 37.0), (22, 45), (30, 33), (42, 48), (52, 40), (64, 49)] { berge.addLine(to: p(x, y)) }
            var flaeche = berge; flaeche.addLine(to: p(64, 64)); flaeche.addLine(to: p(0, 64)); flaeche.closeSubpath()
            ctx.fill(flaeche, with: .color(Color(hex: 0x101f40)))
            ctx.stroke(berge, with: .color(Color(hex: 0xbcd6ff).opacity(0.45)), lineWidth: k)
            ctx.fill(Path(ellipseIn: CGRect(x: 29 * k, y: 14 * k, width: 22 * k, height: 22 * k)),
                     with: .radialGradient(Gradient(colors: [Color(hex: 0xffb04a).opacity(0.85), Color(hex: 0xff8a2a).opacity(0)]), center: p(40, 25), startRadius: 0, endRadius: 11 * k))
            let turm = Color(hex: 0x070b18)
            ctx.fill(Path(CGRect(x: 20 * k, y: 46 * k, width: 24 * k, height: 18 * k)), with: .color(turm))
            for x in [20.0, 29.5, 39] { ctx.fill(Path(CGRect(x: x * k, y: 42 * k, width: 5 * k, height: 4 * k)), with: .color(turm)) }
            var wacht = Path(); wacht.move(to: p(32, 42)); wacht.addLine(to: p(27.6, 42)); wacht.addLine(to: p(29, 30.5))
            wacht.addQuadCurve(to: p(32, 26.5), control: p(29.4, 26.5)); wacht.addQuadCurve(to: p(35, 30.5), control: p(34.6, 26.5)); wacht.addLine(to: p(36.4, 42)); wacht.closeSubpath()
            ctx.fill(wacht, with: .color(Color(hex: 0x04060d)))
            ctx.fill(Path(ellipseIn: CGRect(x: 28.9 * k, y: 24.3 * k, width: 6.2 * k, height: 6.2 * k)), with: .color(Color(hex: 0x04060d)))
            var stab = Path(); stab.move(to: p(36, 35)); stab.addLine(to: p(39.6, 25.5))
            ctx.stroke(stab, with: .color(Color(hex: 0x3a2a1a)), style: StrokeStyle(lineWidth: 1.3 * k, lineCap: .round))
            var flamme = Path(); flamme.move(to: p(39.6, 24.8)); flamme.addCurve(to: p(39.8, 18.6), control1: p(37.8, 22.8), control2: p(38.6, 20.4))
            flamme.addCurve(to: p(39.6, 24.8), control1: p(41, 20.6), control2: p(42.3, 22.6)); flamme.closeSubpath()
            ctx.fill(flamme, with: .color(Nacht.fackel))
        }
        .accessibilityLabel("Nachtwache")
    }
}

/// Nachthimmel mit Sternen und Bergsilhouette, wie der Kopf der Seite
struct Himmel: View {
    var body: some View {
        GeometryReader { g in
            ZStack(alignment: .bottom) {
                LinearGradient(stops: [.init(color: Nacht.himmelOben, location: 0), .init(color: Color(hex: 0x050818), location: 0.42),
                                       .init(color: Nacht.himmelMitte, location: 0.74), .init(color: Nacht.himmelUnten, location: 1)], startPoint: .top, endPoint: .bottom)
                Canvas { ctx, s in
                    for (x, y, r) in [(0.08, 0.12, 1.2), (0.2, 0.3, 0.9), (0.33, 0.08, 1.0), (0.47, 0.22, 0.8), (0.6, 0.1, 1.1), (0.72, 0.34, 0.8), (0.85, 0.16, 1.0), (0.93, 0.4, 0.8), (0.14, 0.5, 0.7), (0.55, 0.45, 0.7)] {
                        ctx.fill(Path(ellipseIn: CGRect(x: x * s.width, y: y * s.height, width: r * 2, height: r * 2)), with: .color(.white.opacity(0.85)))
                    }
                }
                Path { p in
                    let w = g.size.width, h = 46.0
                    p.move(to: CGPoint(x: 0, y: h * 0.6))
                    for (x, y) in [(0.14, 0.2), (0.3, 0.55), (0.46, 0.12), (0.66, 0.5), (0.82, 0.25), (1.0, 0.5)] { p.addLine(to: CGPoint(x: x * w, y: h * y)) }
                    p.addLine(to: CGPoint(x: w, y: h)); p.addLine(to: CGPoint(x: 0, y: h)); p.closeSubpath()
                }
                .fill(Color(hex: 0x101f40).opacity(0.9)).frame(height: 46)
            }
        }
        .allowsHitTesting(false)
    }
}

/// Kopf der Übersicht: Himmel, Zeichen, Serifen-Überschrift, darunter eine Zeile (Stand)
struct NachtKopf: View {
    var zeile: String
    var body: some View {
        ZStack(alignment: .bottomLeading) {
            Himmel()
            HStack(spacing: 14) {
                Logo().frame(width: 56, height: 56).shadow(color: .black.opacity(0.5), radius: 6, y: 3)
                VStack(alignment: .leading, spacing: 3) {
                    Text("Nachtwache").font(Nacht.titel).tracking(5).textCase(.uppercase).foregroundStyle(.white).shadow(color: .black.opacity(0.7), radius: 8, y: 2)
                        .lineLimit(1).minimumScaleFactor(0.6)
                    Text(zeile).font(.footnote).foregroundStyle(Color(hex: 0xe1ecff).opacity(0.8))
                }
            }
            .padding(.horizontal, 20).padding(.bottom, 22)
        }
        .frame(height: 170)
        .clipShape(RoundedRectangle(cornerRadius: 18, style: .continuous))
        .overlay(RoundedRectangle(cornerRadius: 18, style: .continuous).stroke(Nacht.kartenRand, lineWidth: 1))
    }
}

/// Kartenfläche im dunklen Look
struct Karte<Inhalt: View>: View {
    @ViewBuilder var inhalt: () -> Inhalt
    var body: some View {
        VStack(alignment: .leading, spacing: 10) { inhalt() }.padding(14).frame(maxWidth: .infinity, alignment: .leading)
            .background(Nacht.karte, in: RoundedRectangle(cornerRadius: 14, style: .continuous))
            .overlay(RoundedRectangle(cornerRadius: 14, style: .continuous).stroke(Nacht.kartenRand, lineWidth: 1))
    }
}

/// Hintergrund der Home-Bildschirm-Widgets: Nachthimmel mit ein paar Sternen und flacher Bergsilhouette, wie der Kopf der Seite
struct WidgetFond: View {
    var body: some View {
        ZStack(alignment: .bottom) {
            LinearGradient(stops: [.init(color: Nacht.himmelOben, location: 0), .init(color: Color(hex: 0x070b1c), location: 0.5),
                                   .init(color: Color(hex: 0x14295a), location: 1)], startPoint: .top, endPoint: .bottom)
            Canvas { ctx, s in
                for (x, y, r) in [(0.1, 0.1, 0.9), (0.3, 0.05, 0.7), (0.52, 0.16, 0.8), (0.74, 0.07, 0.9), (0.9, 0.2, 0.7), (0.62, 0.34, 0.6), (0.04, 0.38, 0.6)] {
                    ctx.fill(Path(ellipseIn: CGRect(x: x * s.width, y: y * s.height, width: r * 2, height: r * 2)), with: .color(.white.opacity(0.75)))
                }
            }
            GeometryReader { g in
                Path { p in
                    let w = g.size.width, h = g.size.height, t = h - 26
                    p.move(to: CGPoint(x: 0, y: t + 12))
                    for (x, y) in [(0.16, 0.0), (0.34, 14.0), (0.52, -4.0), (0.72, 12.0), (0.88, 2.0), (1.0, 10.0)] { p.addLine(to: CGPoint(x: x * w, y: t + y)) }
                    p.addLine(to: CGPoint(x: w, y: h)); p.addLine(to: CGPoint(x: 0, y: h)); p.closeSubpath()
                }.fill(Color(hex: 0x101f40).opacity(0.85))
            }
        }
    }
}
