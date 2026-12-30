//! Nachtwache für den Mac: ein Fenster mit der lokalen Anzeige und die Kurzwerte in der Menüleiste.
//! Start mit --nur-menue (Anmeldedienst): ohne Fenster. Start aus „Programme“ oder Dock: mit Fenster.
mod status;

use objc2::rc::Retained;
use objc2::runtime::{AnyObject, ProtocolObject, Sel};
use objc2::{define_class, msg_send, sel, AllocAnyThread, DefinedClass, MainThreadMarker, MainThreadOnly};
use objc2_app_kit::{
    NSApplication, NSApplicationActivationPolicy, NSApplicationDelegate, NSBackingStoreType, NSColor, NSEventModifierFlags,
    NSFont, NSFontAttributeName, NSFontWeightMedium, NSForegroundColorAttributeName, NSMenu, NSMenuItem, NSStatusBar,
    NSRunningApplication, NSStatusItem, NSWindow, NSWindowDelegate, NSWindowStyleMask, NSWorkspace,
};
use objc2_foundation::{
    NSAttributedString, NSBundle, NSDictionary, NSNotification, NSObject, NSObjectProtocol, NSPoint, NSRect, NSSize, NSString, NSTimer,
    NSURLRequest, NSURL, NSUserDefaults,
};
use objc2_web_kit::{WKNavigationAction, WKUIDelegate, WKWebView, WKWebViewConfiguration, WKWindowFeatures};
use std::cell::{Cell, OnceCell, RefCell};
use std::sync::mpsc::{channel, Receiver};
use std::time::Duration;

const PORT_STANDARD: u16 = 8787;
/// Größe der Anzeige im Fenster: von Haus aus kleiner als im Browser, damit mehr auf einmal zu sehen ist
const ZOOM_STANDARD: f64 = 0.75;
const ZOOM_STUFEN: [f64; 12] = [0.5, 0.6, 0.67, 0.75, 0.85, 0.9, 1.0, 1.1, 1.25, 1.5, 1.75, 2.0];

fn zoom_stufe(jetzt: f64, groesser: bool) -> f64 {
    let naechste = if groesser {
        ZOOM_STUFEN.iter().find(|z| **z > jetzt + 0.001)
    } else {
        ZOOM_STUFEN.iter().rev().find(|z| **z < jetzt - 0.001)
    };
    naechste.copied().unwrap_or(jetzt)
}

fn zoom_gemerkt() -> f64 {
    let z = NSUserDefaults::standardUserDefaults().doubleForKey(&NSString::from_str("zoom"));
    if (ZOOM_STUFEN[0]..=ZOOM_STUFEN[ZOOM_STUFEN.len() - 1]).contains(&z) { z } else { ZOOM_STANDARD }
}

/// NACHTWACHE_PORT, sonst die vom Installer abgelegte Datei, sonst 8787
fn port_ermitteln() -> u16 {
    std::env::var("NACHTWACHE_PORT")
        .ok()
        .or_else(|| std::fs::read_to_string(format!("{}/.local/share/nachtwache/port", std::env::var("HOME").ok()?)).ok())
        .and_then(|p| p.trim().parse().ok())
        .unwrap_or(PORT_STANDARD)
}

/// Nur eine Instanz: beim Start die schon laufenden beenden (etwa wenn der Anmeldedienst neu startet, während das
/// Fenster offen ist). Gibt true zurück, wenn eine davon ein Fenster hatte, damit die neue es wieder öffnet.
fn andere_beenden() -> bool {
    let Some(kennung) = NSBundle::mainBundle().bundleIdentifier() else { return false };
    let ich = NSRunningApplication::currentApplication();
    let laufende = NSRunningApplication::runningApplicationsWithBundleIdentifier(&kennung);
    let mut mit_fenster = false;
    for i in 0..laufende.count() {
        let andere = laufende.objectAtIndex(i);
        if andere.isEqual(Some(&*ich)) {
            continue;
        }
        mit_fenster |= andere.activationPolicy() == NSApplicationActivationPolicy::Regular;
        andere.terminate();
    }
    mit_fenster
}

struct Werte {
    port: u16,
    fenster_beim_start: bool,
    abrufe: OnceCell<Receiver<Option<String>>>,
    symbol: OnceCell<Retained<NSStatusItem>>,
    menue: OnceCell<Retained<NSMenu>>,
    fenster: RefCell<Option<Retained<NSWindow>>>,
    web: RefCell<Option<Retained<WKWebView>>>,
    /// im Fenster steht der Hinweis „Dienst läuft nicht“ statt der Anzeige
    hinweis: Cell<bool>,
    erreichbar: Cell<bool>,
}

define_class!(
    #[unsafe(super(NSObject))]
    #[thread_kind = MainThreadOnly]
    #[name = "NachtwacheDelegate"]
    #[ivars = Werte]
    struct Delegate;

    unsafe impl NSObjectProtocol for Delegate {}

    unsafe impl NSApplicationDelegate for Delegate {
        #[unsafe(method(applicationDidFinishLaunching:))]
        fn gestartet(&self, _n: &NSNotification) {
            self.einrichten();
        }

        #[unsafe(method(applicationShouldHandleReopen:hasVisibleWindows:))]
        fn erneut_geoeffnet(&self, _a: &NSApplication, _sichtbar: bool) -> bool {
            self.zeige_fenster("");
            false
        }

        #[unsafe(method(applicationShouldTerminateAfterLastWindowClosed:))]
        fn weiter_nach_schliessen(&self, _a: &NSApplication) -> bool {
            false
        }
    }

    unsafe impl NSWindowDelegate for Delegate {
        // Beim Schließen wird auch die Web-Ansicht freigegeben, damit im Hintergrund nichts weiter abruft
        #[unsafe(method(windowWillClose:))]
        fn fenster_schliesst(&self, _n: &NSNotification) {
            drop(self.ivars().web.take());
            if let Some(f) = self.ivars().fenster.take() {
                f.setFrameAutosaveName(&NSString::from_str(""));
                f.setContentView(None);
                f.setDelegate(None);
                // erst nach dem Schließen freigeben, AppKit arbeitet hier noch mit dem Fenster
                let _ = Retained::autorelease_ptr(f);
            }
            let app = NSApplication::sharedApplication(self.mtm());
            app.setActivationPolicy(NSApplicationActivationPolicy::Accessory);
        }
    }

    unsafe impl WKUIDelegate for Delegate {
        // Links mit eigenem Fenster (z. B. GitHub) öffnet der Standardbrowser
        #[unsafe(method(webView:createWebViewWithConfiguration:forNavigationAction:windowFeatures:))]
        fn neues_fenster(&self, _w: &WKWebView, _c: &WKWebViewConfiguration, a: &WKNavigationAction, _f: &WKWindowFeatures) -> *mut WKWebView {
            if let Some(url) = unsafe { a.request() }.URL() {
                if url.scheme().is_some_and(|s| matches!(s.to_string().as_str(), "http" | "https")) {
                    NSWorkspace::sharedWorkspace().openURL(&url);
                }
            }
            std::ptr::null_mut()
        }
    }

    impl Delegate {
        #[unsafe(method(tick:))]
        fn takt(&self, _t: &NSTimer) {
            let neueste = self.ivars().abrufe.get().and_then(|r| r.try_iter().last());
            if let Some(antwort) = neueste {
                self.zeige_status(status::auswerten(antwort.as_deref()));
            }
        }

        #[unsafe(method(fensterOeffnen:))]
        fn fenster_oeffnen(&self, _s: Option<&AnyObject>) {
            self.zeige_fenster("");
        }

        #[unsafe(method(browserOeffnen:))]
        fn browser_oeffnen(&self, _s: Option<&AnyObject>) {
            if let Some(url) = self.adresse("") {
                NSWorkspace::sharedWorkspace().openURL(&url);
            }
        }

        #[unsafe(method(iphoneKoppeln:))]
        fn iphone_koppeln(&self, _s: Option<&AnyObject>) {
            self.zeige_fenster("#koppeln");
        }

        #[unsafe(method(vergroessern:))]
        fn vergroessern(&self, _s: Option<&AnyObject>) {
            self.setze_zoom(zoom_stufe(zoom_gemerkt(), true));
        }

        #[unsafe(method(verkleinern:))]
        fn verkleinern(&self, _s: Option<&AnyObject>) {
            self.setze_zoom(zoom_stufe(zoom_gemerkt(), false));
        }

        #[unsafe(method(standardGroesse:))]
        fn standard_groesse(&self, _s: Option<&AnyObject>) {
            self.setze_zoom(ZOOM_STANDARD);
        }

        #[unsafe(method(neuLaden:))]
        fn neu_laden(&self, _s: Option<&AnyObject>) {
            self.lade("");
        }
    }
);

impl Delegate {
    fn new(mtm: MainThreadMarker, port: u16, fenster_beim_start: bool) -> Retained<Self> {
        let this = Self::alloc(mtm).set_ivars(Werte {
            port,
            fenster_beim_start,
            abrufe: OnceCell::new(),
            symbol: OnceCell::new(),
            menue: OnceCell::new(),
            fenster: RefCell::new(None),
            web: RefCell::new(None),
            hinweis: Cell::new(false),
            erreichbar: Cell::new(true),
        });
        unsafe { msg_send![super(this), init] }
    }

    fn einrichten(&self) {
        let mtm = self.mtm();
        let hatte_fenster = andere_beenden();
        let symbol = NSStatusBar::systemStatusBar().statusItemWithLength(-1.0);
        let menue = NSMenu::new(mtm);
        menue.setAutoenablesItems(false);
        symbol.setMenu(Some(&menue));
        let _ = self.ivars().symbol.set(symbol);
        let _ = self.ivars().menue.set(menue);
        self.hauptmenue();
        self.zeige_titel("Nachtwache …", status::Farbe::Normal);
        self.fuelle_menue(&["lädt …".to_string()]);

        let (sender, empfaenger) = channel();
        let port = self.ivars().port;
        std::thread::spawn(move || loop {
            if sender.send(status::abrufen(port)).is_err() {
                break;
            }
            std::thread::sleep(Duration::from_secs(5));
        });
        let _ = self.ivars().abrufe.set(empfaenger);
        unsafe { NSTimer::scheduledTimerWithTimeInterval_target_selector_userInfo_repeats(1.0, self, sel!(tick:), None, true) };

        if self.ivars().fenster_beim_start || hatte_fenster {
            self.zeige_fenster("");
        }
    }

    fn punkt(&self, titel: &str, aktion: Option<Sel>, taste: &str) -> Retained<NSMenuItem> {
        unsafe {
            NSMenuItem::initWithTitle_action_keyEquivalent(NSMenuItem::alloc(self.mtm()), &NSString::from_str(titel), aktion, &NSString::from_str(taste))
        }
    }

    fn eigener_punkt(&self, titel: &str, aktion: Sel, taste: &str) -> Retained<NSMenuItem> {
        let p = self.punkt(titel, Some(aktion), taste);
        unsafe { p.setTarget(Some(self)) };
        p
    }

    /// Menü oben am Bildschirm, solange das Fenster offen ist (damit Kopieren, Einfügen und Tastenkürzel gehen)
    fn hauptmenue(&self) {
        let mtm = self.mtm();
        let leiste = NSMenu::new(mtm);
        let untermenue = |titel: &str, punkte: Vec<Retained<NSMenuItem>>| {
            let m = NSMenu::initWithTitle(NSMenu::alloc(mtm), &NSString::from_str(titel));
            for p in punkte {
                m.addItem(&p);
            }
            let kopf = self.punkt(titel, None, "");
            kopf.setSubmenu(Some(&m));
            leiste.addItem(&kopf);
        };
        // ⌘Q schließt nur das Fenster; die Anzeige in der Menüleiste läuft weiter
        untermenue("Nachtwache", vec![self.punkt("Fenster schließen", Some(sel!(performClose:)), "q")]);
        let wieder = self.punkt("Wiederholen", Some(sel!(redo:)), "z");
        wieder.setKeyEquivalentModifierMask(NSEventModifierFlags::Command | NSEventModifierFlags::Shift);
        untermenue(
            "Bearbeiten",
            vec![
                self.punkt("Widerrufen", Some(sel!(undo:)), "z"),
                wieder,
                self.punkt("Ausschneiden", Some(sel!(cut:)), "x"),
                self.punkt("Kopieren", Some(sel!(copy:)), "c"),
                self.punkt("Einsetzen", Some(sel!(paste:)), "v"),
                self.punkt("Alles auswählen", Some(sel!(selectAll:)), "a"),
            ],
        );
        untermenue(
            "Darstellung",
            vec![
                self.eigener_punkt("Vergrößern", sel!(vergroessern:), "+"),
                self.eigener_punkt("Verkleinern", sel!(verkleinern:), "-"),
                self.eigener_punkt("Standardgröße", sel!(standardGroesse:), "0"),
                self.eigener_punkt("Neu laden", sel!(neuLaden:), "r"),
            ],
        );
        untermenue(
            "Fenster",
            vec![
                self.punkt("Im Dock ablegen", Some(sel!(performMiniaturize:)), "m"),
                self.punkt("Schließen", Some(sel!(performClose:)), "w"),
            ],
        );
        NSApplication::sharedApplication(mtm).setMainMenu(Some(&leiste));
    }

    fn fuelle_menue(&self, zeilen: &[String]) {
        let Some(menue) = self.ivars().menue.get() else { return };
        menue.removeAllItems();
        for z in zeilen.iter().filter(|z| !z.is_empty()) {
            let p = self.punkt(z, None, "");
            p.setEnabled(false);
            menue.addItem(&p);
        }
        menue.addItem(&NSMenuItem::separatorItem(self.mtm()));
        menue.addItem(&self.eigener_punkt("Fenster öffnen", sel!(fensterOeffnen:), "o"));
        menue.addItem(&self.eigener_punkt("Im Browser öffnen", sel!(browserOeffnen:), ""));
        menue.addItem(&self.eigener_punkt("iPhone koppeln …", sel!(iphoneKoppeln:), "k"));
        let ende = self.punkt("Beenden", Some(sel!(terminate:)), "");
        menue.addItem(&ende);
    }

    fn zeige_titel(&self, text: &str, farbe: status::Farbe) {
        let Some(knopf) = self.ivars().symbol.get().and_then(|s| s.button(self.mtm())) else { return };
        let schrift = NSFont::monospacedDigitSystemFontOfSize_weight(12.0, unsafe { NSFontWeightMedium });
        let farbe = match farbe {
            status::Farbe::Normal => None,
            status::Farbe::Warnung => Some(NSColor::systemOrangeColor()),
            status::Farbe::Fehler => Some(NSColor::systemRedColor()),
        };
        let mut schluessel: Vec<&NSString> = vec![unsafe { NSFontAttributeName }];
        let mut werte: Vec<&AnyObject> = vec![&schrift];
        if let Some(f) = farbe.as_deref() {
            schluessel.push(unsafe { NSForegroundColorAttributeName });
            werte.push(f);
        }
        let attribute = NSDictionary::from_slices(&schluessel, &werte);
        let titel = unsafe { NSAttributedString::initWithString_attributes(NSAttributedString::alloc(), &NSString::from_str(text), Some(&attribute)) };
        knopf.setAttributedTitle(&titel);
    }

    fn zeige_status(&self, a: status::Anzeige) {
        self.zeige_titel(&a.titel, a.farbe);
        self.fuelle_menue(&a.zeilen);
        self.ivars().erreichbar.set(a.erreichbar);
        // Dienst wieder da: den Hinweis im Fenster durch die Anzeige ersetzen
        if a.erreichbar && self.ivars().hinweis.get() {
            self.lade("");
        }
    }

    fn setze_zoom(&self, zoom: f64) {
        NSUserDefaults::standardUserDefaults().setDouble_forKey(zoom, &NSString::from_str("zoom"));
        if let Some(web) = self.ivars().web.borrow().as_ref() {
            unsafe { web.setPageZoom(zoom) };
        }
    }

    fn adresse(&self, anhang: &str) -> Option<Retained<NSURL>> {
        NSURL::URLWithString(&NSString::from_str(&format!("http://127.0.0.1:{}/{anhang}", self.ivars().port)))
    }

    fn lade(&self, anhang: &str) {
        let Some(web) = self.ivars().web.borrow().clone() else { return };
        if status::abrufen(self.ivars().port).is_none() {
            self.ivars().hinweis.set(true);
            let html = "<meta charset=utf-8><style>body{font:15px -apple-system;background:#0b0e1a;color:#e8ebf5;text-align:center;padding:120px 40px}</style>\
                        <h2>Der Anzeige-Dienst läuft nicht</h2><p>Sobald er wieder antwortet, erscheint die Anzeige von selbst.</p>";
            unsafe { web.loadHTMLString_baseURL(&NSString::from_str(html), None) };
            return;
        }
        self.ivars().hinweis.set(false);
        if let Some(url) = self.adresse(anhang) {
            unsafe { web.loadRequest(&NSURLRequest::requestWithURL(&url)) };
        }
    }

    fn zeige_fenster(&self, anhang: &str) {
        let mtm = self.mtm();
        let app = NSApplication::sharedApplication(mtm);
        app.setActivationPolicy(NSApplicationActivationPolicy::Regular);
        let vorhanden = self.ivars().fenster.borrow().clone();
        let fenster = match vorhanden {
            Some(f) => {
                if !anhang.is_empty() {
                    self.lade(anhang);
                }
                f
            }
            None => {
                let rahmen = NSRect::new(NSPoint::new(0.0, 0.0), NSSize::new(1280.0, 860.0));
                let stil = NSWindowStyleMask::Titled | NSWindowStyleMask::Closable | NSWindowStyleMask::Miniaturizable | NSWindowStyleMask::Resizable;
                let f = unsafe { NSWindow::initWithContentRect_styleMask_backing_defer(NSWindow::alloc(mtm), rahmen, stil, NSBackingStoreType::Buffered, false) };
                unsafe { f.setReleasedWhenClosed(false) };
                f.setTitle(&NSString::from_str("Nachtwache"));
                f.setMinSize(NSSize::new(480.0, 400.0));
                let web = unsafe { WKWebView::initWithFrame_configuration(WKWebView::alloc(mtm), rahmen, &WKWebViewConfiguration::new(mtm)) };
                unsafe { web.setUIDelegate(Some(ProtocolObject::from_ref(self))) };
                unsafe { web.setPageZoom(zoom_gemerkt()) };
                unsafe { web.setAllowsMagnification(true) };
                f.setContentView(Some(&web));
                f.setDelegate(Some(ProtocolObject::from_ref(self)));
                f.center();
                f.setFrameAutosaveName(&NSString::from_str("NachtwacheFenster"));
                *self.ivars().web.borrow_mut() = Some(web);
                *self.ivars().fenster.borrow_mut() = Some(f.clone());
                self.lade(anhang);
                f
            }
        };
        fenster.makeKeyAndOrderFront(None);
        #[allow(deprecated)]
        app.activateIgnoringOtherApps(true);
    }
}

fn main() {
    let mtm = MainThreadMarker::new().expect("Start im Hauptthread");
    let nur_menue = std::env::args().any(|a| a == "--nur-menue");
    let app = NSApplication::sharedApplication(mtm);
    app.setActivationPolicy(NSApplicationActivationPolicy::Accessory);
    let delegate = Delegate::new(mtm, port_ermitteln(), !nur_menue);
    app.setDelegate(Some(ProtocolObject::from_ref(&*delegate)));
    app.run();
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn zoomstufen() {
        assert_eq!(zoom_stufe(0.75, true), 0.85);
        assert_eq!(zoom_stufe(0.75, false), 0.67);
        assert_eq!(zoom_stufe(0.5, false), 0.5);
        assert_eq!(zoom_stufe(2.0, true), 2.0);
        assert!(ZOOM_STUFEN.contains(&ZOOM_STANDARD));
    }
}
