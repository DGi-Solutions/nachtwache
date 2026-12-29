import SwiftUI
import WidgetKit

struct Eintrag: TimelineEntry {
    let date: Date
    let anzeige: Anzeige
}

struct Lieferant: TimelineProvider {
    func placeholder(in context: Context) -> Eintrag { Eintrag(date: Date(), anzeige: Lieferant.muster) }

    func getSnapshot(in context: Context, completion: @escaping (Eintrag) -> Void) {
        if context.isPreview { completion(Eintrag(date: Date(), anzeige: Lieferant.muster)); return }
        Task { completion(await Lieferant.eintrag(Date())) }
    }

    func getTimeline(in context: Context, completion: @escaping (Timeline<Eintrag>) -> Void) {
        Task {
            let jetzt = Date()
            let (stand, fehler) = await Abruf.auffrischen()
            let k = Speicher.konfiguration()
            // Drei Stützpunkte: bleibt ein neuer Abruf aus, kippt die Anzeige von selbst auf „keine Verbindung“
            let eintraege = [0, 10, 25].map { m -> Eintrag in
                let t = jetzt.addingTimeInterval(Double(m) * 60)
                return Eintrag(date: t, anzeige: Anzeige.von(stand: stand, fehler: m == 0 ? fehler : nil, konfiguration: k, jetzt: t))
            }
            completion(Timeline(entries: eintraege, policy: .after(jetzt.addingTimeInterval(15 * 60))))
        }
    }

    static func eintrag(_ t: Date) async -> Eintrag {
        let (stand, fehler) = await Abruf.auffrischen()
        return Eintrag(date: t, anzeige: Anzeige.von(stand: stand, fehler: fehler, konfiguration: Speicher.konfiguration(), jetzt: t))
    }

    static var muster: Anzeige {
        var m = Meldung(); m.arbeiter = "Clawbot"; m.zustand = "arbeitet"; m.laeuft = 1; m.laeuftMin = 12; m.wartend = 52; m.fertig = 23; m.fehler = 1; m.tokS = 21; m.gpuPct = 100; m.gpuC = 69
        m.voll = true; m.lauf = Lauf(projekt: "projekt-a", ziel: "Lint-Warnungen im Modul auswerten", laeuftS: 720, fristS: 1800, pct: 40, schritt: "Schritt 2 von 6: Code lesen", restS: nil)
        return Anzeige.von(stand: Stand(meldung: m, abgerufen: Date()), fehler: nil, konfiguration: Konfiguration())
    }
}

struct WidgetAnsicht: View {
    @Environment(\.widgetFamily) private var familie
    let e: Eintrag

    private var homeBildschirm: Bool { familie == .systemSmall || familie == .systemMedium }

    var body: some View {
        inhalt
            .containerBackground(for: .widget) {
                if homeBildschirm { WidgetFond() } else { Rectangle().fill(.fill.tertiary) }
            }
    }

    @ViewBuilder private var inhalt: some View {
        switch familie {
        case .accessoryCircular:
            ZStack { AccessoryWidgetBackground(); RundAnsicht(a: e.anzeige) }.widgetAccentable()
        case .accessoryRectangular:
            RechteckAnsicht(a: e.anzeige).widgetAccentable()
        case .accessoryInline:
            ZeileAnsicht(a: e.anzeige)
        case .systemMedium:
            KachelAnsicht(a: e.anzeige, breit: true)
        default:
            KachelAnsicht(a: e.anzeige, breit: false)
        }
    }
}

struct NachtwacheWidget: Widget {
    let kind = "NachtwacheStatus"
    var body: some WidgetConfiguration {
        StaticConfiguration(kind: kind, provider: Lieferant()) { e in
            WidgetAnsicht(e: e)
                .widgetURL(URL(string: "nachtwache://status"))
        }
        .configurationDisplayName("Nachtwache")
        .description("Zeigt, ob Ihr Arbeiter (Clawbot, Hermes …) richtig arbeitet.")
        .supportedFamilies([.accessoryCircular, .accessoryRectangular, .accessoryInline, .systemSmall, .systemMedium])
    }
}

struct AuftragWidgetAnsicht: View {
    @Environment(\.widgetFamily) private var familie
    let e: Eintrag

    var body: some View {
        Group {
            if familie == .accessoryRectangular { AuftragRechteck(a: e.anzeige).widgetAccentable() }
            else { AuftragKachel(a: e.anzeige, breit: familie == .systemMedium) }
        }
        .containerBackground(for: .widget) {
            if familie == .accessoryRectangular { Rectangle().fill(.fill.tertiary) } else { WidgetFond() }
        }
    }
}

/// Eigene Kachel für den laufenden Auftrag
struct AuftragWidget: Widget {
    let kind = "NachtwacheAuftrag"
    var body: some WidgetConfiguration {
        StaticConfiguration(kind: kind, provider: Lieferant()) { e in
            AuftragWidgetAnsicht(e: e)
                .widgetURL(URL(string: "nachtwache://status"))
        }
        .configurationDisplayName("Läuft jetzt")
        .description("Der Auftrag, an dem Ihr Arbeiter gerade sitzt, mit Zeit und gemeldetem Fortschritt.")
        .supportedFamilies([.accessoryRectangular, .systemSmall, .systemMedium])
    }
}

@main
struct NachtwacheWidgets: WidgetBundle {
    var body: some Widget {
        NachtwacheWidget()
        AuftragWidget()
    }
}
