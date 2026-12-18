import XCTest

/// End-to-end tests of the iPhone / iPad app.
///
/// Each test launches the real app with `-ForgeUITest`, which swaps the network for the
/// pretend server in `iOS/UITestServer.swift` and starts from a clean install. The
/// learner (Pat Lee), the code 123456, the Tenant ID 246810 and the PIN 2468 come from
/// that file's `Fixtures`.
///
/// CI runs the whole class twice: on an iPhone and on an iPad simulator. Tests that only
/// make sense on one of them skip themselves on the other.
final class ForgeImmersiveUITests: XCTestCase {
    private var app: XCUIApplication!

    override func setUpWithError() throws {
        continueAfterFailure = false
        XCUIDevice.shared.orientation = .portrait
    }

    override func tearDownWithError() throws {
        // Leave the simulator upright for whichever test runs next.
        XCUIDevice.shared.orientation = .portrait
    }

    // MARK: Signing in

    func testEmailCodeSignInOpensHome() throws {
        launch()
        signInWithEmailCode()

        let greeting = element("home.greeting")
        XCTAssertTrue(greeting.waitForExistence(timeout: 10))
        XCTAssertTrue(greeting.label.contains("Pat"), "greeting was \(greeting.label)")
        // The course to continue and the unread announcement both come from the server.
        XCTAssertTrue(text(containing: "Forklift Operator Safety").waitForExistence(timeout: 5))
        XCTAssertTrue(text(containing: "Dock 4 is closed Friday").exists)
    }

    func testAWrongCodeSaysSoAndStaysPut() throws {
        launch()
        requestCode()
        let code = app.textFields["signin.code"]
        code.tap()
        code.typeText("000000")
        XCTAssertTrue(text(containing: "wrong or has expired").waitForExistence(timeout: 5))
        XCTAssertFalse(element("home.greeting").exists)
    }

    func testTheEmailButtonWaitsForAnAddress() throws {
        launch()
        let send = app.buttons["Email me a code"]
        XCTAssertTrue(send.waitForExistence(timeout: 10))
        XCTAssertFalse(send.isEnabled)
        let email = app.textFields["signin.email"]
        email.tap()
        email.typeText("pat.lee")
        XCTAssertFalse(send.isEnabled, "no @ yet")
        email.typeText("@granitepeak.test")
        XCTAssertTrue(send.isEnabled)
    }

    func testThePrivacyPolicyIsReachableBeforeSignIn() throws {
        launch()
        XCTAssertTrue(control("Privacy policy").waitForExistence(timeout: 10))
    }

    // MARK: Shared iPad

    func testASharedIPadSignsInWithUsernameAndPIN() throws {
        try onlyOnIPad()
        launch()
        let setUp = app.buttons["Set up a shared iPad"]
        XCTAssertTrue(setUp.waitForExistence(timeout: 10))
        setUp.tap()

        let tenantID = app.textFields["device.tenantId"]
        XCTAssertTrue(tenantID.waitForExistence(timeout: 5))
        tenantID.tap()
        tenantID.typeText("24681")
        XCTAssertFalse(app.buttons["Continue"].isEnabled, "five digits isn't a Tenant ID")
        tenantID.typeText("0")
        app.buttons["Continue"].tap()

        XCTAssertTrue(text(containing: "Granite Peak Distribution").waitForExistence(timeout: 5))
        let username = app.textFields["pin.username"]
        username.tap()
        // The trailing space is what autocomplete leaves behind; the app trims it.
        username.typeText("pat.lee ")
        let pin = app.secureTextFields["pin.pin"]
        pin.tap()
        pin.typeText("2468")
        app.buttons["Sign in"].tap()

        XCTAssertTrue(element("home.greeting").waitForExistence(timeout: 10))
    }

    func testAnUnknownTenantIDIsExplained() throws {
        try onlyOnIPad()
        launch()
        app.buttons["Set up a shared iPad"].tap()
        let tenantID = app.textFields["device.tenantId"]
        XCTAssertTrue(tenantID.waitForExistence(timeout: 5))
        tenantID.tap()
        tenantID.typeText("999999")
        app.buttons["Continue"].tap()
        XCTAssertTrue(text(containing: "No organization has that Tenant ID").waitForExistence(timeout: 5))
    }

    func testPhonesDontOfferSharedDeviceMode() throws {
        try onlyOnIPhone()
        launch()
        XCTAssertTrue(app.buttons["Email me a code"].waitForExistence(timeout: 10))
        XCTAssertFalse(app.buttons["Set up a shared iPad"].exists)
    }

    // MARK: Edge cases around the session

    /// No signal at launch must not sign the learner out: their saved lessons are only
    /// reachable when signed in.
    func testOpeningWithNoSignalKeepsTheLearnerSignedIn() throws {
        launch("-ForgeUITestSignedIn", "-ForgeUITestOffline")
        XCTAssertTrue(element("home.greeting").waitForExistence(timeout: 10))
        XCTAssertTrue(text(containing: "offline").waitForExistence(timeout: 10))
        XCTAssertFalse(app.buttons["Email me a code"].exists)
    }

    /// The server ends the session (an admin switched the learner off): one trip back to
    /// sign-in, with the reason, instead of every screen failing on its own.
    func testAnEndedSessionGoesBackToSignIn() throws {
        launch("-ForgeUITestSignedIn", "-ForgeUITestSessionEnds")
        XCTAssertTrue(text(containing: "Your session ended").waitForExistence(timeout: 15))
        XCTAssertTrue(app.buttons["Email me a code"].exists)
    }

    func testATooOldBuildAsksForTheUpdate() throws {
        launch("-ForgeUITestUpdateRequired")
        XCTAssertTrue(text(containing: "Update Forge to keep going").waitForExistence(timeout: 10))
        XCTAssertFalse(app.buttons["Email me a code"].exists)
    }

    // MARK: Account

    func testAccountOffersPrivacyAndDeletion() throws {
        // This test is about what Account offers; getting there through the sidebar is
        // covered by testSignOutReturnsToSignIn. So an iPad starts on Account directly.
        // A phone goes through More: Account is past the fifth tab, and a section chosen
        // from code behind More shows the More list rather than the section.
        if isIPad {
            launch("-ForgeUITestSignedIn", "-ForgeUITestOpen", "account")
        } else {
            launch("-ForgeUITestSignedIn")
            XCTAssertTrue(element("home.greeting").waitForExistence(timeout: 10))
            open("Account")
        }
        // The privacy link is near the top of Account and nowhere else once signed in.
        XCTAssertTrue(control("Privacy policy").waitForExistence(timeout: 15), "Account is showing")

        let delete = app.buttons["Delete my account"]
        XCTAssertTrue(scrollTo(delete))
        // The row can exist while still under the bottom edge; bring it fully on
        // screen so the tap lands on it.
        for _ in 0..<3 where !delete.isHittable { app.swipeUp() }
        delete.tap()
        let confirm = app.buttons["Send request"]
        if !confirm.waitForExistence(timeout: 10) {
            // CI can't hand back screenshots, so print what is on screen instead;
            // the element tree shows where the tap went.
            print(app.debugDescription)
            XCTFail("the delete question appears")
            return
        }
        confirm.tap()
        XCTAssertTrue(text(containing: "Request GPD-1001 sent").waitForExistence(timeout: 5))
        XCTAssertTrue(scrollTo(control("Privacy policy")), "privacy policy link in Account")
    }

    func testSignOutReturnsToSignIn() throws {
        launch("-ForgeUITestSignedIn")
        XCTAssertTrue(element("home.greeting").waitForExistence(timeout: 10))
        open("Account")
        let signOut = app.buttons["Sign out"]
        XCTAssertTrue(scrollTo(signOut))
        signOut.tap()
        XCTAssertTrue(app.buttons["Email me a code"].waitForExistence(timeout: 10))
    }

    // MARK: Layout on each device

    /// iPad: a sidebar, in both orientations. iPhone: a tab bar. Home keeps its content
    /// when the device turns.
    func testTheLayoutFitsTheDevice() throws {
        launch("-ForgeUITestSignedIn")
        XCTAssertTrue(element("home.greeting").waitForExistence(timeout: 10))

        if isIPad {
            XCUIDevice.shared.orientation = .landscapeLeft
            XCTAssertTrue(app.staticTexts["My training"].waitForExistence(timeout: 5), "sidebar row")
            XCTAssertFalse(app.tabBars.firstMatch.exists, "an iPad gets the sidebar, not a tab bar")
            XCTAssertTrue(text(containing: "Forklift Operator Safety").exists)
            XCUIDevice.shared.orientation = .portrait
            XCTAssertTrue(element("home.greeting").waitForExistence(timeout: 5))
            XCTAssertTrue(text(containing: "Forklift Operator Safety").exists)
        } else {
            XCTAssertTrue(app.tabBars.firstMatch.exists)
            XCTAssertTrue(app.tabBars.buttons["Messages"].exists, "Messages is one of the first four tabs")
            XCUIDevice.shared.orientation = .landscapeLeft
            XCTAssertTrue(element("home.greeting").waitForExistence(timeout: 5))
        }
        attachScreenshot(named: isIPad ? "ipad-home" : "iphone-home")
    }

    // MARK: Helpers

    @discardableResult
    private func launch(_ flags: String...) -> XCUIApplication {
        let app = XCUIApplication()
        app.launchArguments = ["-ForgeUITest", "-ForgeSkipIntro"] + flags
        app.launch()
        self.app = app
        return app
    }

    private var isIPad: Bool { UIDevice.current.userInterfaceIdiom == .pad }

    private func onlyOnIPad() throws {
        try XCTSkipUnless(isIPad, "iPad only")
    }

    private func onlyOnIPhone() throws {
        try XCTSkipIf(isIPad, "iPhone only")
    }

    private func requestCode() {
        let email = app.textFields["signin.email"]
        XCTAssertTrue(email.waitForExistence(timeout: 10))
        email.tap()
        email.typeText("pat.lee@granitepeak.test")
        app.buttons["Email me a code"].tap()
        XCTAssertTrue(app.textFields["signin.code"].waitForExistence(timeout: 5))
    }

    private func signInWithEmailCode() {
        requestCode()
        let code = app.textFields["signin.code"]
        code.tap()
        // Six digits sign in on their own, as when iOS fills the code from the email.
        code.typeText("123456")
    }

    /// Goes to a section: the sidebar on an iPad, the tab bar (or its More list) on a phone.
    private func open(_ section: String) {
        if isIPad {
            // The sidebar is always showing in landscape; in portrait it hides.
            XCUIDevice.shared.orientation = .landscapeLeft
            let row = element("sidebar.\(section.lowercased())")
            XCTAssertTrue(row.waitForExistence(timeout: 5), "sidebar row for \(section)")
            // The identifier lands on the row's icon, and inside a List cell
            // XCUITest reports that icon as "not hittable" even when it is on
            // screen. Tapping its point on the screen goes to the cell, which
            // is what a finger would do.
            row.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.5)).tap()
            if !app.navigationBars[section].waitForExistence(timeout: 5) {
                // A narrow Split View window can still fold the sidebar away;
                // open it with the toolbar button and try once more.
                // The first tap may also just have been slow, in which case the
                // row is gone by now and there is nothing more to do here; the
                // test itself checks what the section shows.
                let toggle = app.buttons["ToggleSidebar"]
                if toggle.exists { toggle.tap() }
                if row.waitForExistence(timeout: 2) {
                    row.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.5)).tap()
                }
            }
            return
        }
        let tab = app.tabBars.buttons[section]
        if tab.exists {
            tab.tap()
        } else {
            app.tabBars.buttons["More"].tap()
            let row = app.staticTexts[section]
            XCTAssertTrue(row.waitForExistence(timeout: 5))
            row.tap()
        }
    }

    /// A link or button by its title. SwiftUI's `Link` shows up as either, depending on
    /// where it sits (a Form row is a button, a link in a stack is a link).
    private func control(_ title: String) -> XCUIElement {
        app.descendants(matching: .any)
            .matching(NSPredicate(format: "(elementType == %d OR elementType == %d) AND label == %@",
                                  XCUIElement.ElementType.link.rawValue,
                                  XCUIElement.ElementType.button.rawValue, title))
            .firstMatch
    }

    private func element(_ identifier: String) -> XCUIElement {
        app.descendants(matching: .any).matching(identifier: identifier).firstMatch
    }

    private func text(containing fragment: String) -> XCUIElement {
        app.descendants(matching: .any)
            .matching(NSPredicate(format: "label CONTAINS[c] %@", fragment))
            .firstMatch
    }

    /// Forms build their rows lazily, so a row further down may not exist until the
    /// list has been scrolled to it.
    ///
    /// Only existence is checked: `isHittable` is unreliable for Form rows on iPad (it
    /// can say false for a row that taps fine), and `tap()` scrolls a row into view.
    @discardableResult
    private func scrollTo(_ element: XCUIElement, attempts: Int = 6) -> Bool {
        for _ in 0..<attempts {
            if element.waitForExistence(timeout: 1) { return true }
            app.swipeUp()
        }
        return element.exists
    }

    private func attachScreenshot(named name: String) {
        let shot = XCTAttachment(screenshot: app.screenshot())
        shot.name = name
        shot.lifetime = .keepAlways
        add(shot)
    }
}
