import Foundation
#if canImport(FoundationNetworking)
import FoundationNetworking
#endif
import ForgeAPI
import ForgeCore
import ForgeLive

/// Lessons saved on the device for offline use, and the answers and completions waiting
/// to reach the server. One folder per organization, under Application Support, kept out
/// of backups and protected until first unlock.
///
/// Course content (lessons, outlines) is shared by everyone in the organization, so it
/// sits at the top of the folder. What belongs to one person (their outbox and their
/// enrollment list) is kept per member: on a shared iPad several people use the same
/// organization folder, and one person's unsent answers must never be sent under the
/// next person's sign-in, nor thrown away just because the iPad changed hands while it
/// was offline. Each member's outbox waits until that same member signs in again.
///
/// Only the learner copy is saved (no answer keys), so offline answers are graded by the
/// server when they are sent. A course can be saved only when its author allows it
/// (`availableOffline`).
public actor OfflineLibrary {
    /// Something to send when the device is back online.
    public struct Pending: Codable, Sendable, Equatable, Identifiable {
        public enum Kind: String, Codable, Sendable {
            case answer, complete
        }

        public var id: UUID
        public var kind: Kind
        public var lessonId: String
        public var answer: StoredAnswer?
        public var createdAt: Date
    }

    /// `BeatAnswerBody` in a form that can be stored.
    public struct StoredAnswer: Codable, Sendable, Equatable {
        public var beatId: String
        public var taps: [Tap]?
        public var order: [String]?
        public var opened: [String]?
        public var optionId: String?

        public init(_ body: BeatAnswerBody) {
            beatId = body.beatId
            taps = body.taps
            order = body.order
            opened = body.opened
            optionId = body.optionId
        }

        public var body: BeatAnswerBody {
            BeatAnswerBody(beatId: beatId, taps: taps, order: order, opened: opened, optionId: optionId)
        }
    }

    /// What was sent when the outbox was flushed.
    public struct FlushReport: Sendable, Equatable {
        public var sent = 0
        public var dropped = 0
        public var remaining = 0
        public var results: [String: BeatAttemptResult] = [:]
    }

    private let folder: URL
    /// File names for this member's own things ("outbox-<member>.json"). Nil when nobody
    /// is signed in: then nothing can be queued and the outbox reads as empty.
    private let member: String?
    private let encoder = JSONEncoder()
    private let decoder = JSONDecoder()

    /// `root` is for tests; the app uses Application Support.
    public init(tenant: String, member: String? = nil, root: URL? = nil) {
        let base = root ?? FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0]
            .appendingPathComponent("ForgeImmersive", isDirectory: true)
        folder = base.appendingPathComponent(Self.safeName(tenant) ?? "default", isDirectory: true)
        self.member = member.flatMap(Self.safeName)
    }

    /// Ids come from the server, but they still end up in file names: keep only
    /// characters that can't walk out of the folder.
    private static func safeName(_ raw: String) -> String? {
        let safe = raw.filter { $0.isLetter || $0.isNumber || $0 == "-" || $0 == "_" }
        return safe.isEmpty ? nil : safe
    }

    private var outboxFile: String? { member.map { "outbox-\($0).json" } }
    private var enrollmentsFile: String? { member.map { "enrollments-\($0).json" } }

    // MARK: Lessons and courses

    public func save(_ lesson: PublishedLesson) throws {
        try write(lesson, to: "lesson-\(lesson.lessonId).json")
    }

    public func lesson(_ id: String) -> PublishedLesson? {
        read(PublishedLesson.self, from: "lesson-\(id).json")
    }

    public func save(_ course: CourseOutline) throws {
        try write(course, to: "course-\(course.id).json")
    }

    public func course(_ id: String) -> CourseOutline? {
        read(CourseOutline.self, from: "course-\(id).json")
    }

    public func save(enrollments: [MyEnrollment]) throws {
        guard let enrollmentsFile else { return }
        try write(enrollments, to: enrollmentsFile)
    }

    public func enrollments() -> [MyEnrollment]? {
        enrollmentsFile.flatMap { read([MyEnrollment].self, from: $0) }
    }

    /// Ids of the lessons saved on this device: slide decks (`lesson-`) and lesson
    /// pages saved with their video (`detail-`).
    public func savedLessonIds() -> Set<String> {
        let names = (try? FileManager.default.contentsOfDirectory(atPath: folder.path)) ?? []
        return Set(names.compactMap { name in
            guard name.hasSuffix(".json") else { return nil }
            for prefix in ["lesson-", "detail-"] where name.hasPrefix(prefix) {
                return String(name.dropFirst(prefix.count).dropLast(".json".count))
            }
            return nil
        })
    }

    /// Download every in-app lesson of a course (the author must allow offline use):
    /// the lesson page, the deck, and with `assets` every picture, narration track and
    /// video clip it uses, so the whole lesson plays without a connection.
    @discardableResult
    public func download(course: CourseOutline, using api: LearnAPI, assets: AssetStore? = nil) async throws -> Int {
        guard course.availableOffline == true else {
            throw APIError(status: 0, message: "This course isn't available offline.")
        }
        try save(course)
        var saved = 0
        for lesson in course.lessons where lesson.playsInApp {
            let published = try await api.published(lesson.id)
            try save(published)
            try save(try await api.lesson(lesson.id))
            for ref in published.assetRefs {
                try await assets?.save(ref)
            }
            saved += 1
        }
        // Video lessons whose file is stored on Forge come along too. A Vimeo or YouTube
        // link can't be kept, so those stay online-only (the server's offline report
        // says the same).
        if let assets {
            for lesson in course.lessons where lesson.contentType == "video" {
                let detail = try await api.lesson(lesson.id)
                guard detail.assetId != nil, !detail.externalUrl.lowercased().hasPrefix("http") else { continue }
                try await assets.save(detail.assetRef)
                try save(detail)
                saved += 1
            }
        }
        return saved
    }

    /// The lesson page (title, key points, quiz) as last downloaded.
    public func save(_ detail: LessonDetail) throws {
        try write(detail, to: "detail-\(detail.id).json")
    }

    public func detail(_ id: String) -> LessonDetail? {
        read(LessonDetail.self, from: "detail-\(id).json")
    }

    /// Remove everything saved for this organization, every member's outbox included.
    /// Only for "remove this organization from the device", never a routine sign-out.
    public func clear() {
        try? FileManager.default.removeItem(at: folder)
    }

    /// Sign-out on a shared iPad: forget what this person was enrolled in, so the next
    /// person doesn't see it. Their outbox stays if anything is still in it (the flush
    /// before sign-out failed, usually because the iPad is offline); it is sent the next
    /// time they sign in, under their own session. Shared course content stays too.
    public func forgetMember() {
        let fm = FileManager.default
        if let enrollmentsFile {
            try? fm.removeItem(at: folder.appendingPathComponent(enrollmentsFile))
        }
        if let outboxFile, pending().isEmpty {
            try? fm.removeItem(at: folder.appendingPathComponent(outboxFile))
        }
    }

    // MARK: Outbox

    public func pending() -> [Pending] {
        outboxFile.flatMap { read([Pending].self, from: $0) } ?? []
    }

    private func savePending(_ items: [Pending]) throws {
        guard let outboxFile else {
            // Nobody is signed in, so there is no one to send this as. The player only
            // queues while signed in, so reaching this is a bug, not a user mistake.
            throw APIError(status: 0, message: "Sign in to save your progress.")
        }
        try write(items, to: outboxFile)
    }

    public func enqueue(answer: BeatAnswerBody, lessonId: String) throws {
        var items = pending()
        items.append(Pending(id: UUID(), kind: .answer, lessonId: lessonId, answer: StoredAnswer(answer), createdAt: Date()))
        try savePending(items)
    }

    public func enqueue(completion lessonId: String) throws {
        var items = pending()
        guard !items.contains(where: { $0.kind == .complete && $0.lessonId == lessonId }) else { return }
        items.append(Pending(id: UUID(), kind: .complete, lessonId: lessonId, answer: nil, createdAt: Date()))
        try savePending(items)
    }

    /// Send what is waiting, oldest first. Stops at the first network failure (still
    /// offline) and keeps the rest; drops an item the server refuses (it would never
    /// succeed). Answers are safe to resend: the server keeps the first one.
    public func flush(using api: LearnAPI) async -> FlushReport {
        var items = pending()
        var report = FlushReport()
        while let item = items.first {
            do {
                switch item.kind {
                case .answer:
                    if let answer = item.answer {
                        report.results[answer.beatId] = try await api.answer(item.lessonId, answer.body)
                    }
                case .complete:
                    _ = try await api.complete(item.lessonId)
                }
                report.sent += 1
                items.removeFirst()
            } catch let error as APIError where error.status >= 400 && error.status < 500 && error.status != 401 && error.status != 429 {
                report.dropped += 1
                items.removeFirst()
            } catch {
                break
            }
            try? savePending(items)
        }
        report.remaining = items.count
        return report
    }

    // MARK: Files

    private func write<T: Encodable>(_ value: T, to name: String) throws {
        let fm = FileManager.default
        if !fm.fileExists(atPath: folder.path) {
            try fm.createDirectory(at: folder, withIntermediateDirectories: true)
            var url = folder
            var values = URLResourceValues()
            values.isExcludedFromBackup = true
            try? url.setResourceValues(values)
        }
        let data = try encoder.encode(value)
        #if os(iOS)
        try data.write(to: folder.appendingPathComponent(name), options: [.atomic, .completeFileProtectionUntilFirstUserAuthentication])
        #else
        try data.write(to: folder.appendingPathComponent(name), options: .atomic)
        #endif
    }

    private func read<T: Decodable>(_ type: T.Type, from name: String) -> T? {
        guard let data = try? Data(contentsOf: folder.appendingPathComponent(name)) else { return nil }
        return try? decoder.decode(type, from: data)
    }
}

/// True for errors that mean "no connection" rather than "the server said no".
public func isOffline(_ error: Error) -> Bool {
    if error is URLError { return true }
    let ns = error as NSError
    return ns.domain == NSURLErrorDomain
}
