import SwiftUI
import ForgeAPI
import ForgeBrand
import ForgeLearn

/// Report a problem from a lesson: the iPad/iPhone version of the web's flag sheet
/// (libs/tenant/src/lib/report-problem.component.ts).
///
/// Six big picture buttons rather than a form, because many Forge learners read little
/// and work in gloves; the Listen button reads the instructions out loud. The app sends
/// the lesson (and slide, when it knows it) so support never has to ask "which lesson?".
struct ReportProblemSheet: View {
    @Environment(AppModel.self) private var app
    @Environment(\.forgeTheme) private var theme
    @Environment(\.dismiss) private var dismiss

    let lessonId: String
    let lessonTitle: String
    var courseId: String?
    var slide: Int?
    var slideCount: Int?

    @State private var reason: String?
    @State private var note = ""
    @State private var blocking = false
    @State private var sending = false
    @State private var error: String?
    @State private var sent: SupportTicket?

    private var spanish: Bool { (Locale.preferredLanguages.first ?? "").lowercased().hasPrefix("es") }
    private func t(_ en: String, _ es: String) -> String { spanish ? es : en }

    /// value, English, Spanish, SF Symbol. Same reasons and order as the web.
    private let reasons: [(String, String, String, String)] = [
        ("wrong_answer", "The answer is wrong", "La respuesta está mal", "xmark.seal"),
        ("words", "Words are wrong", "Las palabras están mal", "textformat"),
        ("media", "Video or sound won't play", "El video o el sonido no funciona", "speaker.slash"),
        ("stuck", "Stuck, can't go on", "Atorado, no puedo seguir", "hand.raised"),
        ("broken", "The page looks broken", "La página se ve mal", "rectangle.badge.xmark"),
        ("other", "Something else", "Otra cosa", "ellipsis.bubble"),
    ]

    var body: some View {
        NavigationStack {
            ScrollView {
                if let sent {
                    done(sent)
                } else {
                    form
                }
            }
            .background(theme.cream.ignoresSafeArea())
            .navigationTitle(t("Report a problem", "Reportar un problema"))
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button(sent == nil ? t("Cancel", "Cancelar") : t("Close", "Cerrar")) { dismiss() }
                }
            }
        }
    }

    private var lede: String {
        t(
            "Tap the picture that fits. We send the lesson you are on, so you do not have to explain where.",
            "Toque la imagen que corresponde. Enviamos la lección donde está, así no tiene que explicar dónde."
        )
    }

    private var form: some View {
        VStack(alignment: .leading, spacing: BrandMetric.space3) {
            HStack {
                Text(lede).font(BrandFont.body).foregroundStyle(theme.ink2)
                Spacer(minLength: 8)
                ListenButton(key: "report-problem", text: lede, what: t("the instructions", "las instrucciones"))
            }
            Label(spot, systemImage: "mappin.and.ellipse")
                .font(BrandFont.small)
                .foregroundStyle(theme.ink2)

            LazyVGrid(columns: [GridItem(.adaptive(minimum: 150), spacing: 10)], spacing: 10) {
                ForEach(reasons, id: \.0) { value, en, es, symbol in
                    Button {
                        reason = value
                    } label: {
                        VStack(spacing: 8) {
                            Image(systemName: symbol).font(.system(size: 34))
                            Text(spanish ? es : en)
                                .font(BrandFont.bodyMedium)
                                .multilineTextAlignment(.center)
                        }
                        .frame(maxWidth: .infinity, minHeight: 104)
                        .padding(8)
                        .background(
                            RoundedRectangle(cornerRadius: 12)
                                .fill(reason == value ? theme.ember.opacity(0.12) : Color.white)
                        )
                        .overlay(
                            RoundedRectangle(cornerRadius: 12)
                                .stroke(reason == value ? theme.ember : Color.gray.opacity(0.35), lineWidth: reason == value ? 3 : 1.5)
                        )
                    }
                    .buttonStyle(.plain)
                    .foregroundStyle(theme.ember)
                    .accessibilityAddTraits(reason == value ? .isSelected : [])
                }
            }

            Text(t("Tell us more (you can skip this)", "Cuéntenos más (puede saltar esto)"))
                .font(BrandFont.bodyMedium)
            TextField(
                t("For example: the video stops after 10 seconds", "Por ejemplo: el video se detiene a los 10 segundos"),
                text: $note, axis: .vertical
            )
            .lineLimit(3...6)
            .textFieldStyle(.roundedBorder)

            Toggle(t("It stops my work or my training", "Me impide trabajar o hacer mi capacitación"), isOn: $blocking)
                .frame(minHeight: 44)

            if let error {
                Text(error).foregroundStyle(.red).font(BrandFont.small)
            }
            Button {
                Task { await send() }
            } label: {
                Text(sending ? t("Sending…", "Enviando…") : t("Send report", "Enviar reporte"))
                    .frame(maxWidth: .infinity, minHeight: 48)
            }
            .buttonStyle(.borderedProminent)
            .tint(theme.ember)
            .disabled(sending)
        }
        .padding(BrandMetric.space4)
    }

    private var spot: String {
        guard let slide else { return lessonTitle }
        let of = slideCount.map { t(" of \($0)", " de \($0)") } ?? ""
        return "\(lessonTitle) · \(t("slide", "diapositiva")) \(slide)\(of)"
    }

    private func done(_ ticket: SupportTicket) -> some View {
        VStack(spacing: BrandMetric.space3) {
            Image(systemName: "checkmark.circle.fill")
                .font(.system(size: 56))
                .foregroundStyle(.green)
            Text(t("Thank you! We got it.", "¡Gracias! Lo recibimos.")).font(BrandFont.sectionTitle)
            Text(t("Your report number is \(ticket.number). We will answer on it under Support.",
                   "Su número de reporte es \(ticket.number). Le responderemos en Soporte."))
                .multilineTextAlignment(.center)
        }
        .padding(BrandMetric.space4)
        .frame(maxWidth: .infinity)
    }

    /// "2.3 (41)", and the device line the ticket stores (same as a normal ticket's).
    private static var appVersion: String {
        let info = Bundle.main.infoDictionary
        let version = info?["CFBundleShortVersionString"] as? String ?? "?"
        let build = info?["CFBundleVersion"] as? String ?? "?"
        return "\(version) (\(build))"
    }

    private static var device: String {
        let current = UIDevice.current
        return "Forge Immersive \(appVersion); \(current.model); \(current.systemName) \(current.systemVersion)"
    }

    private func send() async {
        guard let reason else {
            error = t("Tap a picture first.", "Primero toque una imagen.")
            return
        }
        sending = true
        defer { sending = false }
        error = nil
        let size = UIScreen.main.bounds.size
        let context = ProblemContext(
            courseId: courseId,
            lessonId: lessonId,
            pageTitle: lessonTitle,
            slide: slide,
            slideCount: slideCount,
            appVersion: Self.appVersion,
            screen: "\(Int(size.width))x\(Int(size.height))",
            lang: Locale.preferredLanguages.first
        )
        do {
            sent = try await app.learn.reportProblem(
                reason: reason, note: note.trimmingCharacters(in: .whitespacesAndNewlines),
                blocking: blocking, context: context, device: Self.device
            )
        } catch {
            self.error = isOffline(error)
                ? t("You're offline. Send it when you're back online.", "No hay conexión. Envíelo cuando vuelva a tener conexión.")
                : error.localizedDescription
        }
    }
}
