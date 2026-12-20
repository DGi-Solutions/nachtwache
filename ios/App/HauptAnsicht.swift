import SwiftUI
import WidgetKit

struct HauptAnsicht: View {
    @Environment(\.scenePhase) private var phase
    @Binding var kopplung: KopplungsLink?
    @State private var koppelt = false
    @State private var kopplungsMeldung: String?
    @State private var konfig = Speicher.konfiguration()
    @State private var schluessel = Zugriff.lesen() ?? ""
    @State private var stand = Speicher.stand()
    @State private var fehler: AbrufFehler?
    @State private var laedt = false
    @State private var eigenerName = false

    private var anzeige: Anzeige { Anzeige.von(stand: stand, fehler: fehler, konfiguration: konfig) }

    var body: some View {
        NavigationStack {
            Form {
                if let m = kopplungsMeldung {
                    Section { Label(m, systemImage: m.hasPrefix("Gekoppelt") ? "checkmark.circle" : "exclamationmark.triangle").font(.footnote) }
                }
                Section {
                    KachelAnsicht(a: anzeige, breit: true).frame(minHeight: 120)
                    if let f = fehler, f != .nichtEingerichtet {
                        Label(f.text, systemImage: "exclamationmark.triangle").font(.footnote).foregroundStyle(.orange)
                    }
                    Button { Task { await pruefen() } } label: {
                        HStack { Text("Jetzt abrufen"); Spacer(); if laedt { ProgressView() } }
                    }.disabled(laedt)
                }
                Section {
                    TextField("https://192.168.1.20:8790", text: $konfig.adresse)
                        .textInputAutocapitalization(.never).autocorrectionDisabled().keyboardType(.URL).textContentType(.URL)
                    SecureField("Zugriffsschlüssel", text: $schluessel)
                        .textInputAutocapitalization(.never).autocorrectionDisabled()
                    TextField("Zertifikat-Fingerabdruck (SHA-256)", text: Binding(get: { konfig.fingerabdruck ?? "" }, set: { konfig.fingerabdruck = $0.isEmpty ? nil : $0 }))
                        .textInputAutocapitalization(.never).autocorrectionDisabled().font(.footnote.monospaced())
                } header: { Text("Server") } footer: {
                    Text("Am einfachsten koppeln Sie per QR-Code („iPhone koppeln“ in Nachtwache auf dem Mac); dann ist alles eingetragen und die Verbindung verschlüsselt. Von Hand: https:// mit Adresse und Port, dazu den Fingerabdruck, den Nachtwache auf dem Rechner mit `python3 widget_token.py` anzeigt. Hinter einem eigenen Tunnel mit öffentlichem Zertifikat bleibt der Fingerabdruck leer.")
                }
                Section {
                    Picker("Anzeigename", selection: Binding(get: { auswahl }, set: { setzeAuswahl($0) })) {
                        Text("Vom Server").tag("")
                        ForEach(Konfiguration.vorschlaege, id: \.self) { Text($0).tag($0) }
                        Text("Eigener Name").tag("\u{0}eigen")
                    }
                    if eigenerName {
                        TextField("Name", text: $konfig.anzeigename).textInputAutocapitalization(.words).autocorrectionDisabled()
                    }
                    Stepper("Veraltet nach \(konfig.veraltetNachMin) Min", value: $konfig.veraltetNachMin, in: 10...120, step: 5)
                } header: { Text("Anzeige") } footer: {
                    Text("Der Name erscheint im Widget, z. B. für Clawbot oder Hermes. „Veraltet“ warnt, wenn das Telefon den Server so lange nicht erreicht hat.")
                }
                Section("Widgets hinzufügen") {
                    Label("Sperrbildschirm: lange auf den Sperrbildschirm drücken, Anpassen, Widgets hinzufügen, Nachtwache.", systemImage: "lock.iphone")
                    Label("Home-Bildschirm: lange auf eine freie Stelle drücken, plus, Nachtwache.", systemImage: "square.grid.2x2")
                }.font(.footnote)
            }
            .navigationTitle("Nachtwache")
            .scrollDismissesKeyboard(.interactively)
            .alert("Mit diesem Mac koppeln?", isPresented: Binding(get: { kopplung != nil }, set: { if !$0 { kopplung = nil } }), presenting: kopplung) { l in
                Button("Koppeln") { Task { await koppeln(l) } }
                Button("Abbrechen", role: .cancel) {}
            } message: { l in
                Text("Adresse: \(l.adresseText)\nDie bisherige Einrichtung (Adresse und Zugriffsschlüssel) wird ersetzt. Koppeln Sie nur mit Ihrem eigenen Rechner.")
            }
            .onChange(of: konfig) { _, neu in Speicher.sichern(neu); WidgetCenter.shared.reloadAllTimelines() }
            .onChange(of: schluessel) { _, neu in Zugriff.speichern(neu); WidgetCenter.shared.reloadAllTimelines() }
            .onChange(of: phase) { _, p in if p == .active { Task { await pruefen() } } }
            .task { eigenerName = !konfig.anzeigename.isEmpty && !Konfiguration.vorschlaege.contains(konfig.anzeigename); await pruefen() }
        }
    }

    private var auswahl: String {
        if eigenerName { return "\u{0}eigen" }
        return konfig.anzeigename
    }
    private func setzeAuswahl(_ v: String) {
        if v == "\u{0}eigen" { eigenerName = true; if Konfiguration.vorschlaege.contains(konfig.anzeigename) { konfig.anzeigename = "" } }
        else { eigenerName = false; konfig.anzeigename = v }
    }

    private func koppeln(_ l: KopplungsLink) async {
        koppelt = true; defer { koppelt = false }
        kopplungsMeldung = "Koppelt …"
        do {
            let r = try await Kopplung.einloesen(l)
            konfig.adresse = l.adresseText; konfig.fingerabdruck = l.fingerabdruck
            if !r.name.isEmpty, !eigenerName { konfig.anzeigename = "" }   // ohne eigenen Namen gilt der Name des Servers
            schluessel = r.schluessel
            Speicher.sichern(konfig); Zugriff.speichern(r.schluessel)   // sofort ablegen: die Abfrage unten liest aus dem Speicher, bevor onChange feuert
            kopplungsMeldung = "Gekoppelt mit \(l.adresse.host ?? "dem Mac")."
            await pruefen()
        } catch let f as AbrufFehler {
            kopplungsMeldung = f.text
        } catch {
            kopplungsMeldung = AbrufFehler.netz.text
        }
    }

    private func pruefen() async {
        laedt = true; defer { laedt = false }
        let r = await Abruf.auffrischen()
        stand = r.stand; fehler = r.fehler
        WidgetCenter.shared.reloadAllTimelines()
    }
}
