import SwiftUI
import ForgeBrand

/// The first-login tour: the app's version of apps/learner/src/app/first-run-tour.ts.
///
/// The web tour points at parts of the page; the app's layout changes shape (sidebar on
/// an iPad, tab bar on an iPhone, either on an iPhone Duo), so here it's a short card
/// deck over the window instead. Same rules as the web:
/// - Shows once per person per device, after their first sign-in.
/// - English or Spanish, starting from the device language; the choice is remembered.
/// - Skip any time; replay from Help & support, "Take the tour".
struct AppTour: View {
    @Environment(\.forgeTheme) private var theme
    @Environment(\.dismiss) private var dismiss
    @AppStorage("forgeTourLang") private var lang: String = AppTour.deviceLanguage
    @State private var index = 0

    /// What each step says on an iPad and on an iPhone, where the sections sit
    /// in a different place.
    let compact: Bool

    var body: some View {
        let steps = AppTour.steps(spanish: lang == "es", compact: compact)
        let step = steps[min(index, steps.count - 1)]
        VStack(alignment: .leading, spacing: BrandMetric.space4) {
            HStack {
                Picker("Language", selection: $lang) {
                    Text("English").tag("en")
                    Text("Español").tag("es")
                }
                .pickerStyle(.segmented)
                .frame(maxWidth: 220)
                Spacer()
                Button(lang == "es" ? "Saltar" : "Skip") { dismiss() }
                    .foregroundStyle(theme.ink2)
            }

            Image(systemName: step.icon)
                .font(.system(size: 40, weight: .semibold))
                .foregroundStyle(theme.ember)
                .accessibilityHidden(true)
                .padding(.top, BrandMetric.space4)
            Text(step.title)
                .font(BrandFont.pageTitle)
                .foregroundStyle(theme.ink)
                .fixedSize(horizontal: false, vertical: true)
            Text(step.body)
                .font(.body)
                .foregroundStyle(theme.ink2)
                .fixedSize(horizontal: false, vertical: true)

            Spacer(minLength: BrandMetric.space4)

            HStack {
                // Progress dots: where you are in the deck.
                HStack(spacing: 6) {
                    ForEach(steps.indices, id: \.self) { i in
                        Circle()
                            .fill(i == index ? theme.ember : theme.line)
                            .frame(width: 7, height: 7)
                    }
                }
                .accessibilityElement()
                .accessibilityLabel(lang == "es" ? "Paso \(index + 1) de \(steps.count)" : "Step \(index + 1) of \(steps.count)")
                Spacer()
                if index > 0 {
                    Button(lang == "es" ? "Atrás" : "Back") { withAnimation { index -= 1 } }
                        .buttonStyle(ForgeSecondaryButtonStyle())
                        .keyboardShortcut(.leftArrow, modifiers: [])
                }
                if index < steps.count - 1 {
                    Button(lang == "es" ? "Siguiente" : "Next") { withAnimation { index += 1 } }
                        .buttonStyle(ForgePrimaryButtonStyle())
                        .keyboardShortcut(.rightArrow, modifiers: [])
                } else {
                    Button(lang == "es" ? "Listo" : "Done") { dismiss() }
                        .buttonStyle(ForgePrimaryButtonStyle())
                        .keyboardShortcut(.defaultAction)
                }
            }
        }
        .padding(BrandMetric.space6)
        .frame(maxWidth: 560)
        .background(theme.cream.ignoresSafeArea())
        .presentationDetents([.medium, .large])
        .presentationDragIndicator(.visible)
    }

    struct Step {
        let icon: String
        let title: String
        let body: String
    }

    /// "es" when the device's first language is Spanish, otherwise English: the same
    /// starting point as the web tour (navigator.languages).
    nonisolated static var deviceLanguage: String {
        Locale.preferredLanguages.first?.hasPrefix("es") == true ? "es" : "en"
    }

    /// The tour's "seen" flag, per signed-in member, so a shared iPad still greets each
    /// new person once.
    nonisolated static func seenKey(member: String) -> String { "forgeTourSeen.learner.\(member)" }

    static func steps(spanish: Bool, compact: Bool) -> [Step] {
        if spanish {
            return [
                Step(icon: "hand.wave", title: "Bienvenido a Soteria Forge",
                     body: "Aquí tienes un recorrido de 30 segundos para que sepas dónde está todo. Puedes saltarlo cuando quieras."),
                Step(icon: compact ? "dock.rectangle" : "sidebar.left", title: "Tu formación, a un toque",
                     body: (compact ? "Las secciones están en la barra de abajo. " : "Las secciones están en la barra lateral (o usa Comando-1 a 7 con un teclado). ")
                        + "Home muestra lo asignado y sus fechas límite, My training tiene todo lo que puedes tomar, Join a class es para clases en vivo y My progress muestra tus XP, insignias y tu equipo."),
                Step(icon: "arrow.down.circle", title: "Entrena sin señal",
                     body: "Abre un curso y toca “Save for offline” (guardar sin conexión) para llevarlo: videos, imágenes y narración incluidos. Tu progreso se envía solo cuando vuelves a tener señal."),
                Step(icon: "person.crop.circle", title: "Hazlo tuyo",
                     body: "En Account eliges un avatar o agregas una foto. Tu racha de días crece cada día que entrenas."),
                Step(icon: "questionmark.circle", title: "La ayuda siempre está aquí",
                     body: "En Help & support están las guías paso a paso y tus tickets de soporte. Repite este recorrido desde “Take the tour”."),
            ]
        }
        return [
            Step(icon: "hand.wave", title: "Welcome to Soteria Forge",
                 body: "Here’s a 30-second look around so you know where everything is. You can skip it any time."),
            Step(icon: compact ? "dock.rectangle" : "sidebar.left", title: "Your training, one tap away",
                 body: (compact ? "Sections are in the bar at the bottom. " : "Sections are in the sidebar (or press Command-1 to 7 on a keyboard). ")
                    + "Home shows what’s assigned to you and when it’s due, My training has everything you can take, Join a class is for live classes, and My progress shows your XP, badges and your crew."),
            Step(icon: "arrow.down.circle", title: "Train without signal",
                 body: "Open a course and tap “Save for offline” to take it with you, videos, pictures and narration included. Your progress sends itself when you’re back in signal."),
            Step(icon: "person.crop.circle", title: "Make it yours",
                 body: "Pick an avatar or add a photo in Account. Your day streak grows each day you train."),
            Step(icon: "questionmark.circle", title: "Help is always here",
                 body: "Help & support has step-by-step guides and your support tickets. Replay this tour from “Take the tour”."),
        ]
    }
}
