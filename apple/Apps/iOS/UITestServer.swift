import Foundation
import ForgeAPI
import ForgeAuth

/// A pretend Forge server for the UI tests in `apple/Apps/UITests`.
///
/// The tests launch the app with `-ForgeUITest` (plus one of the switches below) and the
/// app then answers its own API calls from this file instead of going to the network.
/// That keeps the tests fast and repeatable on CI, where there is no Forge backend, and
/// lets them act out things that are awkward to stage against a real server: no signal
/// at launch, a session revoked mid-use, a build the server says is too old.
///
/// Only debug builds contain the server. A release (App Store) build compiles
/// `isRunning` to `false` and nothing else from here.
///
/// The people and numbers below are made up for the tests. The PIN, code and Tenant ID
/// are written into the tests too, so change both together.
enum UITestServer {
    /// True while the UI tests drive the app.
    static var isRunning: Bool {
        #if DEBUG
        ProcessInfo.processInfo.arguments.contains("-ForgeUITest")
        #else
        false
        #endif
    }

    /// The section the app opens on during a UI test: `-ForgeUITestOpen account`. Without
    /// it a test run always starts on Home, whatever section the last run left showing
    /// (the shell keeps its section in SceneStorage, which outlives a relaunch).
    static var openingSection: String? {
        #if DEBUG
        guard isRunning else { return nil }
        let arguments = ProcessInfo.processInfo.arguments
        guard let flag = arguments.firstIndex(of: "-ForgeUITestOpen"), flag + 1 < arguments.count else {
            return "home"
        }
        return arguments[flag + 1]
        #else
        nil
        #endif
    }

    #if DEBUG
    /// What `AppModel` uses instead of the Keychain and URLSession.shared.
    struct Configuration {
        let session: URLSession
        let tokens: TokenStore
        let profiles: ProfileStore
    }

    /// Nil unless this is a UI test run. Called once, at launch.
    static func configuration() -> Configuration? {
        guard isRunning else { return nil }
        // Each test starts from a clean install: no shared-iPad setup, no last
        // organization, no read messages left over from the test before.
        if let bundle = Bundle.main.bundleIdentifier {
            UserDefaults.standard.removePersistentDomain(forName: bundle)
        }
        let config = URLSessionConfiguration.ephemeral
        config.protocolClasses = [Responder.self]
        let signedIn = has("-ForgeUITestSignedIn")
        return Configuration(
            session: URLSession(configuration: config),
            tokens: MemoryTokenStore(signedIn ? Tokens(access: "test-access", refresh: "test-refresh") : nil),
            profiles: MemoryProfileStore(signedIn ? Fixtures.me : nil)
        )
    }

    private static func has(_ flag: String) -> Bool {
        ProcessInfo.processInfo.arguments.contains(flag)
    }

    // MARK: Switches

    /// Every request fails the way it does in airplane mode.
    static var offline: Bool { has("-ForgeUITestOffline") }
    /// `me` still works but the next call gets a 401 and the refresh is refused, as when
    /// an admin switches the learner off while they are using the app.
    static var sessionEnds: Bool { has("-ForgeUITestSessionEnds") }
    /// The server says this build is older than the minimum it supports.
    static var updateRequired: Bool { has("-ForgeUITestUpdateRequired") }

    // MARK: Answers

    /// The status code and JSON body for one request.
    static func answer(method: String, path: String, query: String?, body: Data?) -> (Int, String) {
        let fields = (body.flatMap { try? JSONSerialization.jsonObject(with: $0) } as? [String: Any]) ?? [:]
        switch (method, path) {
        case ("GET", "app/ios"):
            return updateRequired
                ? (200, #"{"latestVersion":"99.0","minimumVersion":"99.0","storeUrl":null,"note":null}"#)
                : (200, #"{"latestVersion":null,"minimumVersion":null,"storeUrl":null,"note":null}"#)

        case ("POST", "auth/email/start"):
            return (204, "")
        case ("POST", "auth/email/verify"):
            return fields["code"] as? String == Fixtures.emailCode
                ? (200, Fixtures.tokens)
                : (400, #"{"detail":"That code is wrong or has expired. Ask for a new one."}"#)
        case ("POST", "auth/pin"):
            let good = fields["username"] as? String == Fixtures.username && fields["pin"] as? String == Fixtures.pin
            return good ? (200, Fixtures.tokens) : (400, #"{"detail":"That username and PIN don't match."}"#)
        case ("POST", "auth/refresh"):
            return sessionEnds ? (401, #"{"detail":"Session expired."}"#) : (200, Fixtures.tokens)
        case ("POST", "auth/logout"), ("POST", "notify/devices"), ("DELETE", "notify/devices"):
            return (204, "")

        case ("GET", "tenant/lookup"):
            return query == "number=\(Fixtures.tenantNumber)"
                ? (200, Fixtures.tenant)
                : (404, #"{"detail":"Not found."}"#)
        case ("GET", "tenant/branding"):
            return (200, Fixtures.tenant)

        case ("GET", "me"):
            return (200, Fixtures.meJSON)
        case ("GET", _) where sessionEnds:
            // Everything after `me` is refused, so the app has to refresh, and can't.
            return (401, #"{"detail":"Token expired."}"#)
        case ("GET", "announcements"):
            return (200, Fixtures.announcements)
        case ("GET", "enrollments/me"):
            return (200, Fixtures.enrollments)
        case ("GET", "me/progress"):
            return (200, Fixtures.scoreCard)
        case ("GET", "auth/passkeys"):
            return (200, #"{"passkeys":[],"canAdd":true,"reason":"","needsPassword":true}"#)
        case ("GET", "me/badges"):
            return (200, Fixtures.badges)
        case ("GET", "leaderboard/crews"):
            return (200, Fixtures.crewBoard)
        case ("GET", "arcade/games"):
            return (200, Fixtures.arcadeGames)
        case ("GET", "arcade/daily"):
            return (200, Fixtures.arcadeDaily)
        case ("GET", "arcade/standings"):
            return (200, Fixtures.arcadeStandings)
        case ("GET", "arcade/me"):
            return (200, Fixtures.arcadeProfile)
        case ("GET", "support/tickets"):
            return (200, #"{"tickets":[]}"#)
        case ("POST", "support/tickets"):
            return (201, Fixtures.ticket(subject: fields["subject"] as? String ?? ""))

        default:
            return (404, #"{"detail":"Not found."}"#)
        }
    }

    /// Hands every request of the test URLSession to `answer`.
    final class Responder: URLProtocol, @unchecked Sendable {
        override class func canInit(with request: URLRequest) -> Bool { true }
        override class func canonicalRequest(for request: URLRequest) -> URLRequest { request }

        override func startLoading() {
            guard let url = request.url else { return }
            if UITestServer.offline {
                client?.urlProtocol(self, didFailWithError: URLError(.notConnectedToInternet))
                return
            }
            // "/api/enrollments/me" -> "enrollments/me"
            var path = url.path
            if path.hasPrefix("/api/") { path.removeFirst(5) }
            let (status, text) = UITestServer.answer(
                method: request.httpMethod ?? "GET",
                path: path,
                query: url.query,
                body: requestBody()
            )
            let response = HTTPURLResponse(
                url: url, statusCode: status, httpVersion: "HTTP/1.1",
                headerFields: ["Content-Type": "application/json"]
            )
            if let response {
                client?.urlProtocol(self, didReceive: response, cacheStoragePolicy: .notAllowed)
            }
            client?.urlProtocol(self, didLoad: Data(text.utf8))
            client?.urlProtocolDidFinishLoading(self)
        }

        override func stopLoading() {}

        /// URLSession moves a request's body into a stream before a URLProtocol sees it.
        private func requestBody() -> Data? {
            if let body = request.httpBody { return body }
            guard let stream = request.httpBodyStream else { return nil }
            stream.open()
            defer { stream.close() }
            var data = Data()
            var buffer = [UInt8](repeating: 0, count: 4096)
            while stream.hasBytesAvailable {
                let count = stream.read(&buffer, maxLength: buffer.count)
                if count <= 0 { break }
                data.append(buffer, count: count)
            }
            return data
        }
    }
    #endif
}

#if DEBUG
/// The made-up learner and organization the UI tests sign in as.
enum Fixtures {
    static let emailCode = "123456"
    static let username = "pat.lee"
    static let pin = "2468"
    static let tenantNumber = "246810"

    static let tokens = #"{"access":"test-access","refresh":"test-refresh","expiresIn":900}"#
    static let tenant = #"{"id":"granite-peak","name":"Granite Peak Distribution","branding":null}"#

    static let meJSON = """
    {"member":{"uid":"m-pat","email":"pat.lee@granitepeak.test","username":"pat.lee",\
    "displayName":"Pat Lee","avatar":null,"role":"learner","status":"active"},\
    "tenant":{"id":"granite-peak","name":"Granite Peak Distribution"},\
    "canAuthor":false,"avatarUrl":null}
    """

    static var me: Me? { try? JSONDecoder().decode(Me.self, from: Data(meJSON.utf8)) }

    static let announcements = """
    {"announcements":[{"id":"a1","title":"Dock 4 is closed Friday","body":"Use dock 2 for all \
    deliveries while the leveler is repaired.","link":"","fromForge":false,"audience":"everyone",\
    "createdAt":"2026-12-17T15:00:00Z"},\
    {"id":"a2","title":"Heat plan starts Monday","body":"Water, rest and shade breaks every \
    hour on the yard. Tell your lead if you feel dizzy.","link":"","fromForge":false,\
    "audience":"everyone","createdAt":"2026-12-16T15:00:00Z"},\
    {"id":"a3","title":"New course: Hazard Communication","body":"Learn to read a label and a \
    safety data sheet in 20 minutes.","link":"","fromForge":true,"audience":"everyone",\
    "createdAt":"2026-12-15T15:00:00Z"}]}
    """

    static let enrollments = """
    [{"id":"e1","courseId":"c-forklift","progressPct":40,"dueAt":null,"completedAt":null,\
    "assigned":true,"lastActivityAt":"2026-12-17T15:00:00Z","createdAt":"2026-12-01T15:00:00Z",\
    "course":{"id":"c-forklift","title":"Forklift Operator Safety"},\
    "nextLesson":{"id":"l3","title":"Pre-use inspection","moduleTitle":"Before you drive","estimatedMinutes":8}},\
    {"id":"e2","courseId":"c-heat","progressPct":0,"dueAt":"2026-12-31T23:00:00Z","completedAt":null,\
    "assigned":true,"lastActivityAt":null,"createdAt":"2026-12-10T15:00:00Z",\
    "course":{"id":"c-heat","title":"Heat Illness Prevention"},\
    "nextLesson":{"id":"h1","title":"Why heat is dangerous","moduleTitle":"Know the signs","estimatedMinutes":6}},\
    {"id":"e3","courseId":"c-fire","progressPct":70,"dueAt":null,"completedAt":null,\
    "assigned":false,"lastActivityAt":"2026-12-15T15:00:00Z","createdAt":"2026-12-05T15:00:00Z",\
    "course":{"id":"c-fire","title":"Fire Extinguisher PASS"},\
    "nextLesson":{"id":"f4","title":"Practice in 3D","moduleTitle":"Hands on","estimatedMinutes":10}},\
    {"id":"e4","courseId":"c-hazcom","progressPct":100,"dueAt":null,"completedAt":"2026-12-12T15:00:00Z",\
    "assigned":true,"lastActivityAt":"2026-12-12T15:00:00Z","createdAt":"2026-11-20T15:00:00Z",\
    "course":{"id":"c-hazcom","title":"Hazard Communication"},"nextLesson":null}]
    """

    static let badges = """
    [{"id":"b1","key":"first-lesson","name":"First steps","description":"Finish your first lesson.",\
    "icon":"badge-recruit","kind":"mission","state":"earned","progress":null,\
    "earnedAt":"2026-12-02T15:00:00Z","awardId":"w1"},\
    {"id":"b2","key":"streak-3","name":"Three in a row","description":"Train three days in a row.",\
    "icon":"badge-streak","kind":"mission","state":"earned","progress":null,\
    "earnedAt":"2026-12-18T15:00:00Z","awardId":"w2"},\
    {"id":"b3","key":"hazcom","name":"HazCom certified","description":"Pass Hazard Communication.",\
    "icon":"badge-credential","kind":"credential","state":"credential","progress":null,\
    "earnedAt":"2026-12-12T15:00:00Z","awardId":"w3"},\
    {"id":"b4","key":"courses-5","name":"Five courses","description":"Finish five courses.",\
    "icon":"badge-books","kind":"mission","state":"progress","progress":{"current":1,"target":5},\
    "earnedAt":null,"awardId":null}]
    """

    static let crewBoard = """
    {"period":"weekly","scoring":"Average XP per crew member this week.","crews":[\
    {"rank":1,"crewId":"cr1","name":"Night Shift Dock","score":420,"memberCount":12,"mine":false},\
    {"rank":2,"crewId":"cr2","name":"Yard Crew","score":385,"memberCount":9,"mine":true},\
    {"rank":3,"crewId":"cr3","name":"Receiving","score":310,"memberCount":15,"mine":false}]}
    """

    static let arcadeGames = """
    {"season":"Winter 2026","games":[\
    {"key":"fire-pass","title":"Fire Extinguisher PASS","category":"general-industry","ranked":true,\
    "daily":true,"lessonId":"f4","courseId":"c-fire","enrolled":true,\
    "best":{"score":8650,"clean":true,"passed":true,"rankedAttempts":3}},\
    {"key":"forklift-yard","title":"Forklift Yard Run","category":"equipment","ranked":true,\
    "daily":false,"lessonId":"l5","courseId":"c-forklift","enrolled":true,\
    "best":{"score":7200,"clean":false,"passed":true,"rankedAttempts":2}},\
    {"key":"hazard-hunt","title":"Storeroom Hazard Hunt","category":"cross-industry","ranked":true,\
    "daily":false,"lessonId":"z2","courseId":"c-hazcom","enrolled":true,"best":null}]}
    """

    static let arcadeDaily = """
    {"day":"2026-12-18","game":{"key":"fire-pass","title":"Fire Extinguisher PASS",\
    "category":"general-industry"},"lessonId":"f4","rankedAttemptUsed":false}
    """

    static let arcadeStandings = """
    {"season":"Winter 2026","top":[\
    {"rank":1,"handle":"M. Ortiz","crew":"Granite Peak Distribution","points":24800,"cleanRuns":9,"games":3},\
    {"rank":2,"handle":"P. Lee","crew":"Granite Peak Distribution","points":21950,"cleanRuns":7,"games":3},\
    {"rank":3,"handle":"D. Nguyen","crew":"Desert Ridge Builders","points":19400,"cleanRuns":6,"games":2}],\
    "me":{"rank":2,"band":null,"of":40,"onBoard":true,"points":21950,"score":null}}
    """

    static let arcadeProfile = """
    {"name":"P. Lee","joined":true,"handle":"P. Lee","onBoards":true,"tenantAllowsBoards":true,\
    "tenantInLeague":true}
    """

    static let scoreCard = """
    {"totalXp":1250,"todayXp":40,"level":4,"xpIntoLevel":250,"xpToNext":500,"streakDays":3,\
    "strip":[false,false,false,false,false,false,false,false,false,false,false,true,true,true],"crew":null}
    """

    static func ticket(subject: String) -> String {
        let safe = subject.replacingOccurrences(of: "\\", with: "").replacingOccurrences(of: "\"", with: "'")
        return """
        {"id":"t1","number":"GPD-1001","subject":"\(safe)","category":"other","categoryLabel":"Something else",\
        "priority":"normal","status":"open","statusLabel":"Open","createdAt":"2026-12-18T15:00:00Z",\
        "lastActivityAt":"2026-12-18T15:00:00Z","resolvedAt":null,"unread":false,"messageCount":1}
        """
    }
}
#endif
