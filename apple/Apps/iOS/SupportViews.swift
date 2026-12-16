import SwiftUI
import SafariServices
import ForgeAPI
import ForgeBrand
import ForgeLearn

/// Help & support: the public help center, the app tour, and the learner's support
/// tickets. The iPad version of the web's /support pages plus the "Help center" and
/// "Take the tour" links in the learner footer.
///
/// Tickets go to the learner's own company admins first (they know the people and the
/// courses); Forge staff see them too when an admin escalates. Everything here needs a
/// connection: a ticket written offline would sit on the iPad where nobody can answer it,
/// so we say so instead of queueing it.
struct SupportView: View {
    @Environment(AppModel.self) private var app
    @Environment(\.forgeTheme) private var theme
    let me: Me
    /// Replays the first-login tour (owned by the shell so it can cover the whole window).
    let takeTour: () -> Void

    @State private var tickets: [SupportTicket]?
    @State private var error: String?
    @State private var writing = false
    @State private var helpCenter: WebPage?
    @State private var path = NavigationPath()

    var body: some View {
        NavigationStack(path: $path) {
            List {
                Section {
                    Button {
                        helpCenter = WebPage(url: Self.helpCenterURL(app.webOrigin))
                    } label: {
                        Label("Help center", systemImage: "book")
                    }
                    Button(action: takeTour) {
                        Label("Take the tour", systemImage: "sparkles")
                    }
                } footer: {
                    Text("Step-by-step guides in English and Spanish: signing in, lessons, the simulator, live classes and certificates.")
                }

                Section {
                    if let error {
                        Text(error).foregroundStyle(theme.danger)
                    }
                    if let tickets {
                        if tickets.isEmpty {
                            Text("No tickets yet. If something isn't working, tell us here and your training team will answer.")
                                .foregroundStyle(theme.ink2)
                        }
                        ForEach(tickets) { ticket in
                            NavigationLink(value: ticket) { TicketRow(ticket: ticket) }
                        }
                    } else if error == nil {
                        ProgressView().frame(maxWidth: .infinity)
                    }
                } header: {
                    HStack {
                        Text("My tickets")
                        Spacer()
                        Button("New ticket") { writing = true }
                            .keyboardShortcut("n", modifiers: .command)
                            .font(BrandFont.bodyMedium)
                            .textCase(nil)
                    }
                }
            }
            .navigationTitle("Help & support")
            .navigationDestination(for: SupportTicket.self) { ticket in
                TicketThreadView(number: ticket.number) { Task { await load() } }
            }
            .refreshable { await load() }
            .task { await load() }
        }
        .sheet(isPresented: $writing) {
            NewTicketView { ticket in
                // Show the new ticket straight away: that's where the answer will come.
                tickets = [ticket] + (tickets ?? [])
                path.append(ticket)
            }
        }
        .sheet(item: $helpCenter) { page in
            SafariView(url: page.url).ignoresSafeArea()
        }
    }

    private func load() async {
        do {
            // Unanswered and waiting-on-you tickets first, then newest activity.
            tickets = try await app.learn.myTickets().sorted { a, b in
                if a.isDone != b.isDone { return !a.isDone }
                return a.lastActivityAt > b.lastActivityAt
            }
            error = nil
        } catch {
            self.error = isOffline(error)
                ? "Tickets need a connection. The help center works as soon as you're back online."
                : "Your tickets couldn't be loaded. Pull to try again."
        }
    }

    /// The public help center, the same address the web footer uses
    /// (`sfHelpCenterUrl`): www. on the company's root domain.
    static func helpCenterURL(_ webOrigin: URL?) -> URL {
        var root = webOrigin?.host ?? "soteriaforge.online"
        if root.hasPrefix("www.") { root.removeFirst(4) }
        return URL(string: "https://www.\(root)/support/help")!
    }
}

/// A page for `.sheet(item:)`, which needs something Identifiable.
struct WebPage: Identifiable {
    let url: URL
    var id: String { url.absoluteString }
}

private struct TicketRow: View {
    @Environment(\.forgeTheme) private var theme
    let ticket: SupportTicket

    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            HStack(spacing: BrandMetric.space2) {
                if ticket.unread {
                    // A reply from support you haven't opened yet.
                    Circle().fill(theme.ember).frame(width: 8, height: 8)
                        .accessibilityLabel("New reply")
                }
                Text(ticket.subject).font(BrandFont.bodyMedium).foregroundStyle(theme.ink).lineLimit(2)
            }
            HStack(spacing: BrandMetric.space2) {
                Text(ticket.number).monospacedDigit()
                Text("·")
                StatusTag(ticket: ticket)
            }
            .font(BrandFont.small)
            .foregroundStyle(theme.muted)
        }
        .padding(.vertical, 2)
    }
}

private struct StatusTag: View {
    @Environment(\.forgeTheme) private var theme
    let ticket: SupportTicket

    var body: some View {
        Text(ticket.statusLabel)
            .font(BrandFont.caption)
            .foregroundStyle(ticket.needsMe ? theme.ember : ticket.isDone ? theme.success : theme.ink2)
    }
}

// MARK: - New ticket

struct NewTicketView: View {
    @Environment(AppModel.self) private var app
    @Environment(\.forgeTheme) private var theme
    @Environment(\.dismiss) private var dismiss
    let opened: (SupportTicket) -> Void

    @State private var options: SupportOptions?
    @State private var subject = ""
    @State private var details = ""
    @State private var category = "app"
    @State private var urgent = false
    @State private var sending = false
    @State private var error: String?

    private var ready: Bool {
        !subject.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty
            && !details.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty
    }

    var body: some View {
        NavigationStack {
            Form {
                Section("What's it about?") {
                    TextField("Short summary", text: $subject)
                        .onChange(of: subject) { _, new in
                            // The server stops at 200 characters; stop here so nothing is cut silently.
                            if new.count > 200 { subject = String(new.prefix(200)) }
                        }
                    Picker("Topic", selection: $category) {
                        ForEach(options?.categories ?? Self.fallbackCategories) { choice in
                            Text(choice.label).tag(choice.value)
                        }
                    }
                }
                Section {
                    TextEditor(text: $details)
                        .frame(minHeight: 160)
                        .accessibilityLabel("What happened")
                } header: {
                    Text("What happened?")
                } footer: {
                    Text("Which course or lesson, what you tapped, and what you saw. We add your device and app version for you.")
                }
                Section {
                    Toggle("It stops my work", isOn: $urgent)
                }
                if let error {
                    Section { Text(error).foregroundStyle(theme.danger) }
                }
            }
            .navigationTitle("New ticket")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) { Button("Cancel") { dismiss() } }
                ToolbarItem(placement: .confirmationAction) {
                    if sending {
                        ProgressView()
                    } else {
                        Button("Send") { Task { await send() } }.disabled(!ready)
                    }
                }
            }
            .task { options = try? await app.learn.supportOptions() }
        }
        // A half-written ticket shouldn't vanish with a stray swipe.
        .interactiveDismissDisabled(!details.isEmpty)
    }

    /// The server's categories, used until (or if) support/options can't be reached.
    private static let fallbackCategories: [SupportOptions.Choice] = [
        .init(value: "signing_in", label: "Signing in"),
        .init(value: "lesson", label: "A lesson or the simulator"),
        .init(value: "app", label: "iPhone or iPad app"),
        .init(value: "live_class", label: "Live class or Zoom"),
        .init(value: "certificates", label: "Reports or certificates"),
        .init(value: "other", label: "Something else"),
    ]

    /// "Forge Immersive 1.4 (212); iPad; iPadOS 18.2": stored on the ticket so support can
    /// tell which app build and system the learner is on without asking them.
    private static var device: String {
        let info = Bundle.main.infoDictionary
        let version = info?["CFBundleShortVersionString"] as? String ?? "?"
        let build = info?["CFBundleVersion"] as? String ?? "?"
        let current = UIDevice.current
        return "Forge Immersive \(version) (\(build)); \(current.model); \(current.systemName) \(current.systemVersion)"
    }

    private func send() async {
        sending = true
        defer { sending = false }
        do {
            let ticket = try await app.learn.openTicket(
                subject: subject, body: details, category: category,
                priority: urgent ? "high" : "normal", device: Self.device
            )
            dismiss()
            opened(ticket)
        } catch {
            self.error = isOffline(error)
                ? "You're offline. Your ticket is still here: send it when you're back online."
                : error.localizedDescription
        }
    }
}

// MARK: - One ticket

struct TicketThreadView: View {
    @Environment(AppModel.self) private var app
    @Environment(\.forgeTheme) private var theme
    let number: String
    /// Tells the list to refresh (read markers and status change here).
    let changed: () -> Void

    @State private var thread: SupportThread?
    @State private var draft = ""
    @State private var sending = false
    @State private var error: String?

    var body: some View {
        ScrollViewReader { scroller in
            ScrollView {
                LazyVStack(alignment: .leading, spacing: BrandMetric.space3) {
                    if let thread {
                        header(thread.ticket)
                        ForEach(thread.messages) { message in
                            MessageBubble(message: message).id(message.id)
                        }
                    } else if error == nil {
                        ProgressView().frame(maxWidth: .infinity).padding()
                    }
                    if let error {
                        Text(error).font(BrandFont.body).foregroundStyle(theme.danger)
                    }
                }
                .padding(BrandMetric.space4)
                .frame(maxWidth: 760)
                .frame(maxWidth: .infinity)
            }
            .onChange(of: thread?.messages.count) { _, _ in
                if let last = thread?.messages.last {
                    withAnimation { scroller.scrollTo(last.id, anchor: .bottom) }
                }
            }
        }
        .background(theme.cream.ignoresSafeArea())
        .safeAreaInset(edge: .bottom) { composer }
        .navigationTitle(number)
        .navigationBarTitleDisplayMode(.inline)
        .toolbar {
            if let ticket = thread?.ticket {
                ToolbarItem(placement: .primaryAction) {
                    // Learners may close their own ticket ("it's sorted") or reopen it.
                    if ticket.isDone {
                        Button("Reopen") { Task { await send(status: "open") } }
                    } else {
                        Button("Close ticket") { Task { await send(status: "closed") } }
                    }
                }
            }
        }
        .task { await load() }
        .refreshable { await load() }
    }

    private func header(_ ticket: SupportTicket) -> some View {
        VStack(alignment: .leading, spacing: 4) {
            Text(ticket.subject).font(BrandFont.sectionTitle).foregroundStyle(theme.ink).accessibilityAddTraits(.isHeader)
            HStack(spacing: BrandMetric.space2) {
                Text(ticket.categoryLabel)
                Text("·")
                StatusTag(ticket: ticket)
                if ticket.priority == "high" {
                    Text("·")
                    Text("Stops my work").foregroundStyle(theme.danger)
                }
            }
            .font(BrandFont.small)
            .foregroundStyle(theme.muted)
        }
        .padding(.bottom, BrandMetric.space2)
    }

    private var composer: some View {
        HStack(alignment: .bottom, spacing: BrandMetric.space2) {
            TextField("Write a reply", text: $draft, axis: .vertical)
                .lineLimit(1...6)
                .textFieldStyle(.roundedBorder)
            Button {
                Task { await send(status: nil) }
            } label: {
                if sending { ProgressView() } else { Image(systemName: "paperplane.fill") }
            }
            .buttonStyle(.borderedProminent)
            .tint(theme.ember)
            .keyboardShortcut(.return, modifiers: .command)
            .disabled(draft.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty || sending)
            .accessibilityLabel("Send reply")
        }
        .padding(BrandMetric.space3)
        .background(.bar)
    }

    private func load() async {
        do {
            thread = try await app.learn.ticket(number)
            error = nil
            // Opening it cleared the "new reply" dot on the server.
            changed()
        } catch {
            self.error = isOffline(error) ? "This ticket needs a connection." : error.localizedDescription
        }
    }

    private func send(status: String?) async {
        sending = true
        defer { sending = false }
        do {
            _ = try await app.learn.reply(to: number, body: draft, status: status)
            draft = ""
            await load()
        } catch {
            // Keep the draft: the learner shouldn't have to type it again.
            self.error = isOffline(error)
                ? "You're offline. Your reply is still in the box: send it when you're back online."
                : error.localizedDescription
        }
    }
}

private struct MessageBubble: View {
    @Environment(\.forgeTheme) private var theme
    let message: SupportMessage

    var body: some View {
        VStack(alignment: message.staff ? .leading : .trailing, spacing: 4) {
            if !message.body.isEmpty {
                Text(message.body)
                    .font(BrandFont.body)
                    .foregroundStyle(message.staff ? theme.ink : Color.white)
                    .textSelection(.enabled)
                    .padding(BrandMetric.space3)
                    .background(
                        RoundedRectangle(cornerRadius: BrandMetric.radiusMd)
                            .fill(message.staff ? theme.surface : theme.charcoal)
                    )
                    .overlay(
                        RoundedRectangle(cornerRadius: BrandMetric.radiusMd)
                            .strokeBorder(message.staff ? theme.line : Color.clear)
                    )
            }
            HStack(spacing: 4) {
                Text(message.staff ? message.authorName : "You")
                if let when = MyProgressView.date(message.createdAt) {
                    Text("·")
                    Text(when, format: .dateTime.month().day().hour().minute())
                }
                if let change = message.statusChangeLabel {
                    Text("·")
                    Text("Marked \(change.lowercased())")
                }
            }
            .font(BrandFont.caption)
            .foregroundStyle(theme.muted)
        }
        .frame(maxWidth: .infinity, alignment: message.staff ? .leading : .trailing)
        .padding(message.staff ? .trailing : .leading, 60)
        .accessibilityElement(children: .combine)
    }
}

/// The help center in an in-app Safari sheet: Reader, sharing, and the learner's own
/// cookies stay Safari's, and closing it lands them back where they were.
struct SafariView: UIViewControllerRepresentable {
    let url: URL

    func makeUIViewController(context: Context) -> SFSafariViewController {
        let controller = SFSafariViewController(url: url)
        controller.dismissButtonStyle = .close
        return controller
    }

    func updateUIViewController(_ controller: SFSafariViewController, context: Context) {}
}
