# Forge Immersive for Android: devices and checks

How the Android app fits each kind of device, and the hand checks to run before a
Play release. Developer setup is in [android/README.md](../android/README.md); Google
Play steps are in [play-store.md](play-store.md); company tablets are in
[android-emm.md](android-emm.md).

## What it runs on

| Device                                            | What the learner gets                                                                                                                              |
| ------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------- |
| Phone (Android 10 and up)                         | Bottom bar, one column. Works one-handed.                                                                                                          |
| Folding phone, closed                             | Same as a phone.                                                                                                                                   |
| Folding phone, open like a book                   | Side rail, two columns on Home; in a live class the stage and the answer buttons sit side by side.                                                 |
| Folding phone, half open on a table               | In a live class the stage is on the top half and the buttons on the bottom (tabletop).                                                             |
| Tablet                                            | Side rail, wider cards, two columns.                                                                                                               |
| Chromebook, Samsung DeX, desktop windows          | Opens in a 1024 x 720 window that can be resized down to 360 x 480 without losing the lesson. Keyboard and mouse work; arrow keys move the slides. |
| Presenter clicker or keyboard case                | Page Down, right arrow or Space: next slide. Page Up or left arrow: back.                                                                          |
| Budget phones (Android Go, 2 to 3 GB)             | A still logo instead of the intro video; class video sends and receives only the size each tile shows, and nothing for tiles off screen.           |
| Shared tablet on a stand (company device manager) | Username and PIN sign-in, optional kiosk mode that keeps Forge on screen. See [android-emm.md](android-emm.md).                                    |

The layout follows the window, not the device: a phone app in a DeX window gets the
tablet layout when the window is wide enough, and the other way round.

## Release checks by hand

CI runs 190+ automatic tests on every change (phone, open-fold and desktop sizes,
English and Spanish). These are the things a test can't see. Run them on the closed
test build before asking Google for production (see play-store.md).

**Phone**

- [ ] Fresh install: intro plays, tap skips it, sign-in shows. Rotate during the intro: it doesn't replay.
- [ ] Sign in, the tour shows once; sign out and back in as the same person: no tour.
- [ ] "Allow notifications?" appears once (Android 13+). Send yourself an announcement from the admin app; it arrives with the app closed, and the tap opens Messages.
- [ ] Open a course, start a lesson, turn on airplane mode, finish it, turn it off: progress reaches the web within a minute.
- [ ] Report a problem from a lesson: the email support gets names the course, lesson and slide.

**Folding phone (Galaxy Z Fold or Pixel Fold)**

- [ ] Open the phone mid-lesson: the lesson stays where it was and the side rail appears.
- [ ] Join a live class, half fold it on a table: stage on top, buttons below.

**Tablet, Chromebook or DeX**

- [ ] Resize the window from full screen to small and back during a lesson: nothing restarts.
- [ ] Arrow keys and a clicker move the slides. Tab moves between buttons, Enter presses.
- [ ] Mouse wheel scrolls every list.

**TalkBack (Settings > Accessibility > TalkBack)**

- [ ] Every button says what it does ("Report a problem", "Messages, 2 new", "Move up: Lock out").
- [ ] Headings jump (swipe up then right, "Headings") on Home, Training, Messages, Help.
- [ ] Put-in-order questions work with the up and down buttons alone.
- [ ] A message card says "collapsed" or "expanded".

**Spanish (Settings > System > Languages > App languages > Forge > Español)**

- [ ] Every screen in Spanish, including notifications and the permission prompts' lead-in text.
- [ ] No text cut off on a small phone at the largest font size (Settings > Display > Font size).

**Budget phone (Android Go or any 2 to 3 GB phone)**

- [ ] Cold start to the sign-in screen in under 4 seconds.
- [ ] A 20-person class video stays smooth with the camera off; the phone doesn't get hot in 10 minutes.

Record which devices you used in the release's entry in `android/CHANGELOG.md`.
