import SwiftUI
import WidgetKit

@main
struct NachtwacheApp: App {
    @State private var kopplung: KopplungsLink?

    var body: some Scene {
        WindowGroup {
            HauptAnsicht(kopplung: $kopplung)
                .onOpenURL { url in if let l = KopplungsLink.von(url) { kopplung = l } }
        }
    }
}
