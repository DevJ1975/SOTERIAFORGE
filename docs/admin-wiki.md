# Admin and console wiki

The admin app and the superadmin console each have a **Wiki & FAQ** page (`/wiki`, linked
from the menu and the home page): step-by-step guides with a screenshot for every page,
plus FAQs, in English and Spanish, with search and topic filters. Guides for features that
are still being finished show a "Coming soon" notice instead of steps, so nobody guesses.

- Content: `libs/tenant/src/lib/admin-wiki-content.ts` and `console-wiki-content.ts`
  (one file per app, so the console's pages never ship in the admin bundle).
- Page: `libs/tenant/src/lib/wiki.component.ts`; routes `/wiki` and `/wiki/:slug` in
  `apps/admin` (tenant admins and instructors) and `apps/superadmin`.
- Screenshots: `libs/tenant/src/assets/wiki/admin` and `.../console`.
- Tests: `libs/tenant/src/lib/wiki.spec.ts` fails if a guide has no picture, a picture file
  is missing, or the English and Spanish versions have different steps.
- This page is generated from the content files: `node scripts/wiki/docs.mjs`.

## Keeping it true

When a page changes, change its guide and its screenshot in the same pull request. To
add a guide, add an entry to the content file with `en` and `es`, a `route`, and at
least one step with a `shot`.

## Re-taking the screenshots

Taken from the real apps with the Granite Peak sales demo data (`seed_showcase`), at
1400 x 900 (desktop) and 466 x 678 (folded iPhone Duo), then reduced to 128 colours.

1. API: Postgres with pgvector, `FORGE_MFA_ENFORCED=false`, `DJANGO_DEBUG=true`,
   `STANDARDS_LOCAL_ROOT=/tmp/forge-standards`, Rust wheels installed
   (`install_rust_wheels.py rust-wheels.lock`), then `migrate`, `seed_demo`,
   `seed_showcase --tenant granite --no-process`, and set a known password on the
   accounts you sign in with. `CORS_EXTRA_ORIGINS=http://granite.localhost:4201,http://app.localhost:4202`.
   Run the API on port 8000.
2. Build `admin` and `superadmin` with `--configuration=development` and serve them on
   `granite.localhost:4201` and `app.localhost:4202`. The console must be on `app.`
   (a reserved name, like production's `app.<root>`): on a bare `localhost` it acts in
   the B2C tenant and the library page saves courses to the wrong place.
3. `OUT=<folder> node scripts/wiki/screenshots.mjs admin` (and `console`), then copy
   the files into the asset folders.

<!-- generated below: node scripts/wiki/docs.mjs -->

---

# Admin app: Admin wiki and FAQ

Step-by-step guides for every page in the admin app, each with a picture, plus answers to the questions admins ask most. Search, or pick a topic.

## Getting started

### Find your way around the admin app

_What is on the Admin Console home page, where the menu is, and what your Tenant ID is for._ Page: `/`.

**1. Open the admin app**

Sign in at your organization’s admin address (your company name followed by .admin.soteriaforge.online, unless you were given a different one). Use the email and password from your invite.

The Admin Console home page opens. Each tile is one area of the app; click a tile to open it.

![The Admin Console home page with the Tenant ID box and a grid of tiles](../libs/tenant/src/assets/wiki/admin/home.png)

**2. Use the menu**

The menu across the top lists every area: Home, Wiki & FAQ, Members, Courses, Quizzes and so on. On a computer it wraps onto two rows. On a phone it is one row that scrolls sideways: swipe it to see the rest.

Your account is on the right of the dark top bar: your email, your role, Security (two-step sign-in and password) and Sign out.

**3. Know your Tenant ID**

The box at the top of the home page shows your organization’s 6-digit Tenant ID. Click Copy to copy it.

Course builders type it to connect the Soteria Forge desktop app to your organization. It is not a password: they still sign in with their own account. Support ticket numbers also start with it.

**4. It works on a folded iPhone Duo**

Every page in the admin app works on a phone. Folded, tables scroll sideways inside their box; unfolded, you get the full layout.

![The Admin Console home page on a folded iPhone Duo](../libs/tenant/src/assets/wiki/admin/home-duo-folded.png)

- New here? The first time you open Home, a short tour points out the main areas. Run it again any time from "Take the tour" at the bottom of the page.
- Instructors use the same app but see fewer areas; the menu only shows what your role can open.

#### Questions

**Is the Tenant ID a password? Can I share it?** It is not a password, so sharing it with your course builders and support is fine. Everyone still signs in with their own account.

## People

### Invite people by email

_Add admins, instructors and learners who have an email address, and pick their role._ Page: `/members`.

**1. Open Members**

Click Members in the menu. The page lists everyone in your organization with their sign-in, role and status.

![The Members page with the Invite Member form, the Add Field Worker form and the members table](../libs/tenant/src/assets/wiki/admin/members.png)

**2. Fill in Invite Member**

Type the person’s Email address and, if you like, a Display name.

Pick a role: learner (takes training), instructor (builds content, runs classes, records evaluations) or tenant_admin (everything in this app, including other people’s roles).

Pick the email language: Organization default (set on Branding), English or Español. Then click Invite.

**3. The invite is emailed for you**

Forge emails the invite on its own and the note under the form says so: there is nothing else to do. To send it yourself too (for example by text message), open "Send the link yourself instead" and copy the link.

The person opens the link, chooses a password (at least 8 characters) and is signed in. Until then their status shows invited.

**4. Check the invite email, or send it again**

Under an invited person’s status you see what happened to the email: Invite email sent, queued (it goes out within minutes), failed, or blocked (the address bounced before).

Click Resend invite to make a fresh link and email it again (the old link stops working). The new link also appears at the top to copy. Under the status you can change which language that person’s emails use.

![An invited person with “Invite email sent”, the email language menu and the Resend invite button](../libs/tenant/src/assets/wiki/admin/members-resend.png)

- Invite links last 7 days. If one runs out, the person clicks "Forgot password?" on the sign-in page and types their email: they get a fresh invite link (this needs the server’s email to be working).
- Admins must set up two-step sign-in the first time they sign in. Learners and instructors can turn it on themselves.

### Add field workers who have no email (username and PIN)

_Give people without a company email a username and 6-digit PIN for shared iPads and break-room kiosks._ Page: `/members`.

**1. Fill in Add Field Worker**

On Members, find Add Field Worker. Type the worker’s Full name.

Username and 6-digit PIN are optional: leave them blank and Forge makes them up. Add an email only if they have one.

Click Add worker.

![The Add Field Worker form and the box showing the new username and PIN](../libs/tenant/src/assets/wiki/admin/members-pin.png)

**2. Hand over the sign-in details now**

A box shows the username, the PIN and the address to sign in at. Write them down or hand them over now: the PIN is not shown again.

The worker signs in on the learner portal’s Username & PIN tab.

Click Done to close the box.

**3. Reset or turn off a PIN later**

In the members table, the worker’s Sign-in column shows their username and "PIN". After too many wrong tries it shows PIN locked.

Click Reset PIN in the Actions column: a new PIN is shown once. Learners who have no PIN yet get a Give PIN button instead. Turn off PIN appears for people who also have an email, so they go back to signing in with their password.

- Training notices for people without email go to their supervisor. Set supervisors in Training matrix, Employees.

### Change a role, deactivate someone or export their data

_Promote or demote people, block a leaver from signing in, and download a person’s records._ Page: `/members`.

**1. Change a role**

On Members, use the drop-down in the person’s Role column. The change saves straight away and applies on their next click.

![A row of the members table with the role drop-down and the Deactivate and Export data buttons](../libs/tenant/src/assets/wiki/admin/members-actions.png)

**2. Deactivate a leaver**

Click Deactivate in the Actions column. They can no longer sign in, but their training history stays for your records and reports.

Changed your mind? Click Reactivate.

**3. Export someone’s data**

Click Export data to download everything Forge holds about that person as a file. Use it for a records request from the employee.

- Every role change, deactivation and export is written to the Audit log.
- Deleting a person for good is a privacy request handled by Soteria Forge support. Open a ticket.

#### Questions

**Someone says their invite link doesn’t work.** Invite links last 7 days. On Members, the line under their status says whether the email was sent or failed. Ask them to check spam, then click Resend invite; you can also copy the new link and send it yourself. If emails still don’t arrive, open a support ticket.

**A worker forgot their PIN or it says PIN locked.** On Members, click Reset PIN in their row. The new PIN is shown once: hand it over straight away. Learners see "Forgot your PIN? Ask your supervisor." on the sign-in page.

**Someone forgot their password.** They click "Forgot password?" on the sign-in page and follow the link in the email. If they have no email on their account, give them a PIN on Members instead (Give PIN or Reset PIN).

**What is the difference between learner, instructor and tenant_admin?** Learners take training. Instructors also build content, run live classes, record practical evaluations and sign off credentials. Tenant admins can do everything in the admin app, including inviting people and changing roles.

**Does deactivating someone delete their training records?** No. They can’t sign in any more, but their history stays in reports and the audit log. Reactivate them any time.

## Courses and content

### Build a course: modules, lessons and publishing

_Create a course, organize it into modules, add lessons of any type and publish it for learners._ Page: `/courses`.

**1. Create the course**

Click Courses in the menu. Under New Course, type a Course title and an optional description, then click Create Course.

The course starts as a draft: learners can’t see it yet.

![The Courses page with the New Course form and the list of courses with their status](../libs/tenant/src/assets/wiki/admin/courses.png)

**2. Add modules**

Click Edit on the course. Under Add Module, type a Module title (and an optional label such as "Week 1"), then click Add Module.

Use the arrows to move modules up or down.

![The course editor with Offline access, Certificate validity, Add Module and the list of modules and lessons](../libs/tenant/src/assets/wiki/admin/course-editor.png)

**3. Add lessons**

Click Add lesson inside a module. Give it a title and pick a Content type: slides (build it in Forge), video, quiz, game, unity (simulator), scorm or cmi5.

Fill in what that type needs (for example the quiz to use, or a video link), the estimated minutes and the XP reward, then save.

For a slides lesson, click ✏️ Build slides next to it to open the slide builder.

**4. Publish**

Back on Courses, click Publish. Now you can assign it, require it in the training matrix and learners can find it. Unpublish hides it again without deleting anything.

- The total estimated time at the bottom of the course editor adds up every lesson’s minutes.
- Courses shared to you by Soteria Forge arrive as drafts. Look them over, then publish.

### Build a slide lesson with pictures, video, questions and narration

_Use the slide builder to make a lesson in Forge itself, with a voice that reads each slide._ Page: `/courses`.

**1. Open the slide builder**

In the course editor, add a lesson with Content type slides, save it, then click ✏️ Build slides next to it.

The slide list is on the left, the slide you are editing in the middle, and the tools (＋ Add, 🎨 Look, 🎙 Voice) on the right. On a phone they stack.

![The slide builder with the slide list, the slide being edited and the Add tools](../libs/tenant/src/assets/wiki/admin/slide-builder.png)

**2. Add things to a slide**

Click ＋ Add and pick a block: text, points, a picture, a Vimeo video, a question, a game and more. Click anything on the slide to change it.

To play your own short clip, use Video from your computer (MP4 works best). It plays in place of the slide’s picture.

**3. Choose the look and the voice**

🎨 Look sets the layout, the transition and the background. 🎙 Voice is where you type what the narrator says and pick the voice. The voice is recorded when you publish.

**4. Preview and publish**

Click 👁 Preview to see it as a learner. Changes save on their own; ↶ Undo and ↷ Redo are at the top.

Click Publish. If something needs fixing first, the list tells you what and the Fix button takes you there. Then click Publish to my learners.

- If someone else saves the same lesson while you work, a banner offers to load their version so nothing is overwritten.
- Hide a slide from learners without deleting it with 🙈 Hide from learners.

### Make a quiz and set the pass mark

_Create a graded quiz, add questions and answers, set the pass percentage and attempts, then use it in a course._ Page: `/quizzes`.

**1. Create the quiz**

Click Quizzes in the menu. Type a Quiz title and a pass threshold %, then click Create Quiz. Click Edit to open it.

![The Quizzes page with the New Quiz form and the list of quizzes](../libs/tenant/src/assets/wiki/admin/quizzes.png)

**2. Settings**

Under Settings, set the Pass threshold (%) and Max attempts (leave blank for unlimited). Click Save Settings.

![The quiz editor with Settings, Add Question and the questions list](../libs/tenant/src/assets/wiki/admin/quiz-editor.png)

**3. Add questions**

Under Add Question, pick the Question type, type the prompt and the points, and click Add Question.

For each question, add Options and tick Correct on the right one (or ones). Click Save Quiz when you are done.

**4. Put it in a course**

In the course editor, add a lesson with Content type quiz and pick this quiz.

- Quizzes are graded on the server, so learners can’t see the answers in their browser.
- Never upload a quiz’s answer key to the AI Knowledge Base.

### Make a no-code card game

_Build Flip & Reveal, Match Pairs, Sort Buckets or Scenario Cards games and add them to lessons._ Page: `/games`.

**1. Create the game**

Click Games in the menu. Type a Game title, pick a Template type (Flip & Reveal, Match Pairs, Sort Buckets or Scenario Cards) and click Create Game.

![The Games page with the New Game form and the list of games](../libs/tenant/src/assets/wiki/admin/games.png)

**2. Fill in the cards**

Click Edit. Each template has its own form: cards and reveal text, question and answer pairs, cards and the buckets they belong in, or scenarios with choices (tick Correct on the right ones).

Click Save Game. If something is missing, the page lists what to fix first.

**3. Use it in a course**

In the course editor, add a lesson with Content type game and pick it, or add it to a slide with ＋ Add.

- Point-and-click inspections (like the forklift inspection) are set up when their course is loaded and have no editor here yet.

### Allow offline use and set how long certificates last

_Let learners download a course for places without Wi-Fi, and make certificates expire so renewals are tracked._ Page: `/courses`.

**1. Turn on offline access**

Open the course (Courses, Edit). Under Offline access, tick Available offline. Learners can then download uploaded videos, pictures and narration on their device.

YouTube and Vimeo lessons still need a connection. The Offline column on Courses shows how many lessons can play offline.

![The course editor showing the Offline access and Certificate validity settings](../libs/tenant/src/assets/wiki/admin/course-editor.png)

**2. Set certificate validity**

Under Certificate validity, type how many months certificates stay current, for example 36 for forklift operation. Leave it blank if they never expire.

Learners and admins get reminders 90, 60 and 30 days before a certificate expires. Expiring certificates also show in the Compliance & competency report.

- Every certificate has a code and a QR code. Anyone can scan it, or type the code at soteriaforge.online/verify, to check it is real and in date.

### See what changed in a course and send learners back for retraining

_Courses loaded from Forge’s library have a version and a changelog. See who finished which version, and reopen the course for people trained on an older one after a safety change._ Page: `/courses`.

**1. Open the Versions panel**

Open the course (Courses, Edit) and scroll to the bottom. Courses from Forge’s library (Forklift, Forge Manufacturing, HazCom and the library lessons) have a Versions panel. Courses you built yourself don’t.

What’s changed lists every version, newest first. Major means a safety step or the test changed. Minor means new or reworded material. Patch means typo or layout fixes. A version below 1.0 is a draft waiting for trainer sign-off.

![The Versions panel: current version, what changed, finishes by version and the retraining list](../libs/tenant/src/assets/wiki/admin/course-versions.png)

**2. Check who finished which version**

Finished, by version shows how many learners finished each version. "Before versions were recorded" counts people who finished before Forge kept track.

Each certificate also says which version the learner took, and so does the certificate check page.

**3. Reopen the course for retraining**

After a major change, the people who finished an older major version are listed under Retraining. Tick who should retake it, or Select all.

Pick a Due date (30 days ahead unless you change it) and press Reopen. Their earlier certificate and records stay as they were, and the course shows up again on their home page with the due date.

- Learners see the version on the course page, with a What’s new list. Someone who finished an older version sees what changed since then.
- Nobody is listed for retraining on a draft (0.x) course or after a minor or patch change.

### Put your own plant’s facts into lessons (site profile)

_Fill in your muster point, emergency number and other site facts so courses like Forge Manufacturing show them._ Page: `/site-profile`.

**1. Open Site profile**

Click Site profile in the menu. Each box is one fact that lessons can show, such as your emergency number or where to find safety data sheets.

![The Site profile page with a box for each site fact and the generic wording under each](../libs/tenant/src/assets/wiki/admin/site-profile.png)

**2. Fill in what applies and save**

Type your own wording. Leave a box blank to keep the generic wording shown under it. Click Save.

Learners see your wording inside the lessons the next time they open them.

#### Questions

**Learners can’t see my new course.** Check that it is published (Courses, Publish) and that they have it: assign it on the course page, or require it for their position in the training matrix.

**Can learners train without Wi-Fi?** Yes, for courses with Available offline turned on. They download the course on their device while connected; uploaded videos, pictures and narration then play offline, and progress syncs when they reconnect. YouTube and Vimeo lessons still need a connection.

**How does someone check a certificate is real?** Scan the QR code on the certificate, or type its code at soteriaforge.online/verify. It shows whether it is current, expired, renewed or withdrawn. No sign-in is needed.

## Assigning training

### Assign a course to people with a due date

_Give a published course to chosen learners, with or without a deadline._ Page: `/courses`.

**1. Open the course**

On Courses, make sure the course is published, then click Edit.

**2. Pick learners and a due date**

Scroll to Assign to Learners. Choose people in Select learners, set a Due date if there is one, and click Assign.

The page shows how many were assigned and how many were skipped (people who already have it).

![The Assign to Learners section of the course editor with the learner picker and due date](../libs/tenant/src/assets/wiki/admin/course-assign.png)

- For training that every person in a job must take, use the Training matrix instead: new hires get it automatically.

### Require training by position with the training matrix

_Tick which courses each job needs. Everyone in that job gets them, new hires included, with reminders and refreshers._ Page: `/training-matrix`.

**1. Add positions and tick courses (Matrix tab)**

Click Training matrix. Type a New position name (for example Forklift Operator) and click Add position.

Tick a box to make a course required for that position. Everyone in the position gets it right away. Only published courses appear.

![The Matrix tab with positions down the side, courses across the top and ticked boxes](../libs/tenant/src/assets/wiki/admin/matrix.png)

**2. Set onboarding, due dates and refreshers**

Click a ticked box to open its settings: Onboarding course, Unlocks days after the employee starts the position, Due within days of unlocking and Refresher every months.

Not required removes it. Anyone who hasn’t started the course loses it; started or finished courses are kept.

**3. Give people their positions (Employees tab)**

Open Employees and click Edit on a person. Set their Supervisor, Hire date and where Training notices go, add a position with its Start date, then click Save and load training.

Their required courses load at once. A future start date schedules them.

![The Employees tab with one employee open: supervisor, hire date, positions and required training](../libs/tenant/src/assets/wiki/admin/matrix-employee.png)

**4. See who is behind and print supervisor lists**

Who is behind shows every employee against every required course; filter by position. Start retake gives someone a fresh attempt.

Supervisor print-outs: pick a supervisor and click Print for a list of their team’s due, overdue and upcoming training.

![The Who is behind tab showing employees and the status of each required course](../libs/tenant/src/assets/wiki/admin/matrix-behind.png)

**5. Reminders tab**

Choose whether employees are emailed their reminders, when the supervisor is copied, how many days before the due date to remind (comma separated) and whether admins get a Monday digest of overdue training. Click Save settings.

- People without a company email always have their notices sent to their supervisor.
- Supervisors can print their own list from "My team" in the learner portal.

### Record a practical forklift evaluation

_Record the hands-on evaluation of an operator on a real truck, as 29 CFR 1910.178(l) requires._ Page: `/practical`.

**1. Start a new evaluation**

Click Practical in the menu, then New evaluation. Choose the Operator and Truck type, and fill in the truck make and model, site, training date and evaluation date.

![The Practical evaluations page with the list of recorded evaluations and the New evaluation button](../libs/tenant/src/assets/wiki/admin/practical.png)

**2. Mark each skill**

Under Skills observed on the truck, mark each skill and add a note where it helps. The Overall line shows Pass or Needs practice as you go.

**3. Review and record**

Click Review and record, check the summary, then Confirm and record.

Records can’t be edited. To fix a mistake, click Record a correction on it: the new record supersedes the old one, which is kept unchanged.

- Soteria Forge keeps the record; your organization certifies its operators.
- Practical results and next-due dates appear in the Compliance & competency report.

#### Questions

**Should I assign courses one by one or use the training matrix?** Use the matrix for training everyone in a job must take: new hires get it automatically, with refreshers. Use Assign on the course page for one-off training.

**Who gets training reminders?** The employee by email, and their supervisor according to the Reminders tab. People without a company email always have their notices sent to their supervisor.

**I recorded a practical evaluation with a mistake.** Records can’t be edited, so the history stays honest. Click Record a correction on it: the new record supersedes the old one, which is kept unchanged.

## Badges, crews and the arcade

### Organize learners into cohorts, sections and crews

_Group people for the crew board and for filtering analytics and reports._ Page: `/cohorts`.

**1. Create a cohort**

Click Cohorts. Type a Cohort name, set Starts and Ends if it has dates, and click Create Cohort. Click Open on it.

![The Cohorts & crews page with the New Cohort form and a list of cohorts](../libs/tenant/src/assets/wiki/admin/cohorts.png)

**2. Add sections and crews**

Type a Section name and click Add Section. Inside a section, type a Crew name and click Add Crew.

**3. Put people in a crew**

Tick the learners for the crew and click Save roster. Someone already in another crew is marked; saving moves them.

- Analytics and the Compliance & competency report can be filtered by cohort.

### Create badges and sign off credentials

_Make mission badges that learners earn on their own, and credentials an instructor signs off._ Page: `/badges`.

**1. Create a badge**

Click Badges. Fill in a Key (a short name with no spaces), Name, Description and Icon.

Pick the Kind: Mission (earned automatically) or Credential (instructor sign-off). Pick the Rule (for example Lessons completed or Total XP) and the Target number, then click Create Badge.

![The Badges page with the badge form and the list of badges](../libs/tenant/src/assets/wiki/admin/badges.png)

**2. Sign off a credential**

Click Sign off on a credential badge, choose the Learner and click Award.

**3. Retire a badge**

Retire hides a badge from learners and keeps everyone’s awards. Reactivate brings it back. Delete is only for badges nobody has earned.

### Decide whether your organization joins the arcade boards

_Choose the league, public boards and how your company’s name appears._ Page: `/arcade`.

**1. Open Arcade**

Click Arcade. Simulator runs are scored by the server and ranked on score and mistakes, never on speed.

![The Arcade settings page with League, Public boards and How we appear](../libs/tenant/src/assets/wiki/admin/arcade.png)

**2. Choose what to join**

League: organizations are ranked by average season points per player, once at least five of your people have played.

Public boards: learners can join boards shared with other companies. Each learner still decides, after confirming they are 18 or over, and appears as first initial and last name.

How we appear: show your organization’s name, or type an alias. Click Save.

- Before turning on public boards, check with your legal or works-council contacts where employee monitoring rules apply.
- Arcade results are never used for compliance records.

## Ask Forge (AI)

### Teach Ask Forge with your own documents

_Add the documents Ask Forge (Otis) answers from, per course or per module._ Page: `/knowledge`.

**1. Add a source**

Click Knowledge. Under Add Source, type a Source title and choose the course (and, if you like, one module).

Paste the text, or upload a text, Markdown or text PDF file (2 MB and 40 pages at most). Click Add & Ingest.

![The AI Knowledge Base page with the Add Source form and the list of sources](../libs/tenant/src/assets/wiki/admin/knowledge.png)

**2. Check it was ingested**

A message shows how many chunks were created, and the source appears in the table. Use Replace to update it or Delete to remove it.

- Approve only learner-facing material, never quiz answer keys.
- Web addresses are not fetched. Paste or upload the text you approve.
- A source limited to a module is used only for questions asked from that module’s lessons.

### Review Ask Forge answers learners flagged

_Check answers marked not helpful, questions the sources couldn’t answer and anything a guardrail blocked._ Page: `/coach-review`.

**1. Open Coach review**

Click Coach review. Use Show to pick which answers to see and Period to pick how far back. Learners are shown under a pseudonym.

![The Coach review page with filters and a list of flagged answers](../libs/tenant/src/assets/wiki/admin/coach-review.png)

**2. Review and fix the cause**

Read the question, the answer, the sources used and the learner’s note. If the answer was wrong or missing, add or fix a source in Knowledge.

Type a Review note if you like and click Mark reviewed. Reopen brings it back.

#### Questions

**Ask Forge gave a wrong or empty answer.** Check Coach review for that question. Usually a source is missing or out of date: add or replace it in Knowledge, then mark the item reviewed.

## Reports and records

### See progress and who needs a check-in (Analytics)

_Weekly activity, course progress, lesson results and at-risk learners, filtered by course and cohort._ Page: `/analytics`.

**1. Open Analytics and filter**

Click Analytics. Choose a Course and a Cohort (or leave All), and click Refresh for the latest numbers.

![The Analytics page with filters, weekly activity and course progress](../libs/tenant/src/assets/wiki/admin/analytics.png)

**2. Read the sections**

Weekly activity: active learners and lessons completed per week. Courses: enrolled, completed and average progress. Lessons in this course (when one course is picked): how many got it right first try.

At-risk learners: anyone with no recent activity, an overdue assignment, progress well behind the group or low first-try scores. The page states the exact rules used.

### Run the compliance & competency report (PDF or PowerPoint)

_Your standing today plus quiz, simulator and evaluation results for a period, ready to send or present._ Page: `/client-report`.

**1. Choose the period and filters**

Click Client report. Set From and To, and optionally a Course and Cohort. Click Run report.

![The Compliance & competency report with filters, download options and the summary](../libs/tenant/src/assets/wiki/admin/client-report.png)

**2. Read it on screen**

Sections include compliance by course, cohort, position and supervisor; overdue training; expiring certificates; practical evaluations; regulatory coverage; quiz and simulator results; topics to reinforce; the monthly trend and the learner roster.

**3. Download**

Under Download, pick PDF or PowerPoint and click the download button. Learner roster CSV gives a spreadsheet, and Certificates (PDF) gives every certificate in one file.

- Compliance is always your standing today. The From and To dates only change the quiz, simulator and knowledge-check sections.

### Export members and enrollments to a spreadsheet

_Download CSV files you can open in Excel or Google Sheets._ Page: `/reports`.

**1. Open Reports**

Click Reports. The table shows each enrollment: name, email, course, progress, completed, due and last activity.

Click Export Members CSV or Export Enrollments CSV. The file downloads to your computer.

![The Reports page with the two export buttons and the enrollments table](../libs/tenant/src/assets/wiki/admin/reports.png)

### Look up who did what (Audit log)

_Every sign-in, permission change and sensitive action, newest first, with CSV export for auditors._ Page: `/audit`.

**1. Search the log**

Click Audit log. Type part of an Action (for example "member.role" or "auth."), set From and To, and click Search. Load more shows older entries.

Click Export CSV to send an auditor exactly what you see.

![The Audit log with filters and a list of events](../libs/tenant/src/assets/wiki/admin/audit.png)

- Entries can’t be edited or deleted, by anyone.

### Certificate and completion emails

_How certificates reach learners and admins when a course is finished._

> Coming soon: the guide is added when the feature ships.

#### Questions

**Which report should I send to a client or an auditor?** The Compliance & competency report (PDF or PowerPoint) for the big picture, with the certificates PDF. For evidence of who changed what, export the Audit log as CSV.

## Connect other systems

### Import a SCORM package, or export a course to another LMS

_Bring in SCORM 1.2 or 2004 courses, and give another LMS a small package that opens the course in Forge._ Page: `/standards`.

**1. Import a SCORM package**

Click SCORM in the menu. Type a Package title, choose the SCORM ZIP (up to 50 MB) and click Upload package.

Processing runs in the background. Click Refresh status until it shows ready (or failed, with the reason).

![The SCORM packages page with the upload form, the package list and the export section](../libs/tenant/src/assets/wiki/admin/scorm.png)

**2. Add it to a course**

Under Attach a ready package as a new lesson, pick the Course and Module, give the lesson a title and click Add lesson.

**3. Export for another LMS**

Under Export for an LMS, pick a published course and the Format (SCORM 1.2 or cmi5). For SCORM, type the LMS origins (the https:// address the LMS serves content from), then click Create export.

Download package and upload it to the other LMS. Learners sign in with their Forge account and their progress, completion and score are reported back.

- Upload only content you trust and have permission to use. It runs on a separate, isolated address.
- Revoke stops an export from opening.

### Send training records to your company’s LRS (xAPI)

_If your company keeps training records in its own system, Forge can send each learner’s progress there._ Page: `/lrs`.

**1. Connect**

Click LRS. Type the LRS address (its xAPI endpoint), the Key and the Secret your LMS team gives you.

Choose how learners are named: Forge account number only (no personal details leave Forge) or work email.

Click Connect and test (Save and test once connected). The test only reads from your LRS; it writes nothing. Test again repeats it, and Disconnect removes the connection.

![The LRS page with the address, key, secret and naming choices](../libs/tenant/src/assets/wiki/admin/lrs.png)

**2. Check delivery**

Delivery shows when records were last sent and the latest error. After fixing a problem, click Send failed records again.

- Names are never sent. Only records made while connected are sent; earlier history stays in Forge’s reports.
- Untick Send records now to pause without losing the settings.

## Your organization

### Add your logo and colours (Branding)

_Make the learner portal look like your company._ Page: `/branding`.

**1. Logo, icon and font**

Click Branding. Paste a Logo URL and a Favicon URL (web addresses of the pictures), type a Font Family if you have one, and the Email From Name learners see on emails. Email language sets the language of everyone’s emails (invites, resets, reminders); a person’s own choice on Members wins.

![The Branding page with logo, favicon, font, email name and colours](../libs/tenant/src/assets/wiki/admin/branding.png)

**2. Colours**

Under Colors, pick Primary, Surface, Accent, Text and Text Muted with the colour picker or type a hex code. Check the Preview, then click Save.

- Keep text dark on light colours (or light on dark) so everyone can read it, including people with low vision.

## Security and support

### Set up two-step sign-in and change your password

_Protect your admin account with an authenticator app, keep recovery codes and sign out other devices._ Page: `/security`.

**1. Open Security**

Click Security next to your email at the top right.

![The Security page with two-step sign-in, password and sessions](../libs/tenant/src/assets/wiki/admin/security.png)

**2. Turn on two-step sign-in**

Click Set up authenticator app and scan the QR code with an app such as Google Authenticator, Microsoft Authenticator or 1Password. Type the 6-digit code it shows and click Turn on.

Save the recovery codes somewhere safe, like a password manager. Each works once if you lose your phone. Click I’ve saved them.

**3. Change your password or sign out elsewhere**

Under Password, type your current and new password (at least 8 characters) and click Change password. Your other devices are signed out.

Under Sessions, Sign out of all other devices ends every session but this one.

- Admins must use two-step sign-in. If you lose your phone and your codes, ask another admin or open a ticket with Soteria Forge support.

### Do the quarterly access review

_Check who holds admin and instructor rights, fix anything out of date and sign it off._ Page: `/access-review`.

**1. Check the list**

Click Access review. Each row shows an account, its role, status, whether two-step sign-in is on and the last sign-in.

Deactivate or change anyone who no longer needs their role (on Members).

![The Access review page with the accounts table and the sign-off box](../libs/tenant/src/assets/wiki/admin/access-review.png)

**2. Sign off**

Type Notes (what you changed, or "no changes") and click Sign off review. Export CSV keeps a copy for your records.

- Do it at least once a quarter. The page shows when it was last signed off and by whom.

### Answer learners’ support tickets

_Read and reply to tickets from your learners, and track each one to done._ Page: `/support`.

**1. Open the inbox**

Click the Support tickets tile on Home. Filter with Show, or search by ticket number, name or words in the ticket.

For the full picture-by-picture guide, click "How to answer tickets" on that page.

![The Support tickets inbox with filters and tickets](../libs/tenant/src/assets/wiki/admin/support.png)

**2. Reply and set the status**

Open a ticket, type in Reply to the learner, choose the status to set and click Send reply. A learner’s reply opens the ticket again.

- Tickets can’t be deleted: close them. Soteria Forge support can see and answer your tickets too.

### Check the error log when something breaks

_See server errors and app crashes from your organization, and copy one for support._ Page: `/errors`.

**1. Open the error log**

Click the Error log tile on Home. Pick the Period and Where (Forge server or app crashes), or search.

Open "How to read this page" at the top for what each part means.

![The Error log with totals, filters and a list of errors](../libs/tenant/src/assets/wiki/admin/errors.png)

**2. Send it to support**

Click an error to open it, then Copy for support and paste it into a support ticket.

#### Questions

**I lost my phone with my authenticator app.** Sign in with one of your recovery codes, then set up two-step sign-in again on Security. No codes left? Open a ticket with Soteria Forge support from another admin’s account, or email support@soteriaforge.online with your Tenant ID.

**How do I get help from Soteria Forge?** Open a support ticket (learners do it from the portal; admins can reply to any ticket in Support tickets), or email support@soteriaforge.online with your 6-digit Tenant ID.

---

# Superadmin console: Console wiki and FAQ

Step-by-step guides for the superadmin console, each with a picture, plus answers to common questions. For work inside one organization, use the Wiki & FAQ in its admin app.

## Getting started

### Find your way around the console

_What the Platform Administration home page shows and how the console differs from a tenant’s admin app._ Page: `/`.

**1. The home page**

Platform Administration is the console home. Each card opens one area: Tenants, Invite people, Global Course Library, Cross-tenant Analytics, Support tickets, Error log, Audit log, Access review and Security.

Feature Flags and Billing cards have no page yet; they are placeholders.

![The Platform Administration home page with a card for each area](../libs/tenant/src/assets/wiki/console/home.png)

**2. Console or admin app?**

The console works across every organization: creating and suspending tenants, the shared course library, platform analytics and every organization’s tickets and errors.

Work inside one organization (its members, courses, matrix and reports) happens in that organization’s admin app, the same one its own admins use. Your superadmin account can sign in there too: open the organization’s admin address (its Tenant ID (subdomain) followed by .admin.soteriaforge.online) and sign in as usual. Its guides are in that app’s Wiki & FAQ.

## Organizations (tenants)

### Set up a new organization (provision a tenant)

_Create a customer’s tenant, its web addresses and its first admin in one step._ Page: `/tenants`.

**1. Fill in New Tenant**

Click Tenants. Under New Tenant, type the Tenant ID (subdomain): short, lower-case letters, numbers and hyphens, for example granite. It becomes their web addresses: granite.soteriaforge.online for learners and granite.admin.soteriaforge.online for admins.

Type the Display Name (the company name learners see), the First admin email and a Plan (for example starter). Click Provision Tenant.

![The Tenant Management page with the New Tenant form and the list of tenants](../libs/tenant/src/assets/wiki/console/tenants.png)

**2. Check the new row**

The tenant appears in the table with status active and its own 6-digit Tenant ID (the number support tickets start with and course builders type into the desktop app).

The first admin is emailed an invite link that lasts 7 days. Their address gets its security certificate within minutes, so wait a few minutes before they open it.

**3. Hand over**

Send the first admin to the admin app’s Wiki & FAQ, starting with "Find your way around the admin app" and "Invite people by email".

- The Tenant ID (subdomain) can’t be changed later, so check the spelling.
- Outgoing email not working yet? Leave First admin email blank. Then sign in to the new organization’s admin app with your superadmin account, invite the admin on Members, and send them the Invite link shown there yourself.

### Suspend, reactivate or archive an organization

_Block sign-in for a tenant without losing anything, bring it back, or retire it._ Page: `/tenants`.

**1. Suspend**

On Tenants, click Suspend on the organization’s row. Nobody in it can sign in and its data is hidden, but nothing is deleted. Use it for unpaid invoices or a paused contract.

![The tenants table with Suspend, Activate and Archive buttons](../libs/tenant/src/assets/wiki/console/tenants.png)

**2. Reactivate**

Click Activate on a suspended or archived tenant. Everyone can sign in again with everything as it was.

**3. Archive**

Archive is the retired state for a customer who has left. Like suspend, it keeps the data. Deleting a tenant’s data for good is a separate, confirmed privacy process, never a button here.

- The buttons act straight away, with no confirmation step. Every change is in the Audit log.

### Invite people to any organization (and demo testers)

_Add an admin, instructor, learner or demo tester to any tenant, then send them the one-time link by email or by pasting it anywhere._ Page: `/invites`.

**1. Open Invite people**

Click Invite people in the console menu, or click the Invite button next to an organization on the Tenants page. The demo organization also has a Reset demo button there (see the guide "Reset the sales demo").

![The Tenants page with Invite next to every organization and Reset demo next to the demo](../libs/tenant/src/assets/wiki/console/invite-tenants.png)

**2. Pick the organization, then fill in the person**

Organization: pick from the list. Demo organizations end in "· demo". Type their Email. Name is optional and is only used in the message.

Role: Admin runs the organization in the admin app. Instructor / supervisor teaches live classes, signs off practicals and sees their crews. Learner takes courses in the learner app. Demo tester is only offered for a demo organization (step 3).

Email language: Organization default follows the organization’s Branding setting; pick English or Español to choose for this person. Leave "Also email the invite" ticked (the note under it says so if email isn’t set up on the server; then you copy the link instead). Click Create invite.

![The Invite people form for the demo organization with Demo tester picked and Access lasts 7 days](../libs/tenant/src/assets/wiki/console/invite-demo-tester.png)

**3. Inviting a prospect to try the demo (Demo tester)**

Pick the demo organization, then Demo tester, and choose Access lasts: 3, 7, 14 or 30 days.

A demo tester sees the admin app (dashboards, matrix, reports, courses) and can use the learner app. They can’t add, change or remove people, so the demo logins on your sign-in sheet keep working. They don’t need an authenticator app, because the demo holds only made-up people. After their days run out they can’t sign in; click End access to stop it sooner.

**4. Forge emails it (copying the link is optional)**

After Create invite Forge emails the invite on its own and says "Invite emailed to …": there is nothing else to do. Only if you want to send it yourself (or email isn’t set up), open "Send the link yourself instead" for the Invite link (it works once) with Copy link, and a ready-made Message to paste with Copy message.

Paste it into a text, iMessage, Teams or your own email. The message says where to sign in afterwards: admins and demo testers at the organization’s admin address (for the demo, demo.admin.soteriaforge.online), learners at its learner address (demo.soteriaforge.online).

![An invite ready for a demo tester, with the link, the message to paste and the Waiting to accept list](../libs/tenant/src/assets/wiki/console/invite-link.png)

**5. People who haven’t accepted yet**

Under Waiting to accept (and demo testers, for the demo) you see each person and what happened to their invite email: email sent, email queued (it goes out within minutes), email failed, or email blocked (the address bounced before).

Resend email makes a fresh link and emails it again. New link makes a fresh link without emailing, for you to send. Either way the old link stops working. Cancel invite takes back an invite they haven’t used. End access ends a demo tester’s access now. To see every email Forge sent, open Email in the menu (guide "Check that emails go out").

![Waiting to accept, with each person’s invite email status and the Resend email, New link and Cancel invite buttons](../libs/tenant/src/assets/wiki/console/invite-email-status.png)

- If you invite an email that already has an account there, Forge tells you so. Use New link, or if they already set a password, they click "Forgot password?" on the sign-in page.
- You can’t invite another superadmin from here. Superadmin is a platform role, not a tenant role.

### Check that emails go out (Email page)

_See how sending is set up, send a test email, find any email Forge sent to anyone, and unblock an address that bounced._ Page: `/email`.

**1. Open Email and check the setup**

Click Email in the console menu. The green Sending tag means email works. Not delivering means the server has no mail set up (emails are only written to the server log); Paused means the mail provider asked us to slow down and sending starts again at the time shown. Nothing is lost while paused.

Below are where mail goes out through, the From address, where replies go, the hourly and daily limits, who hears about new support tickets, and counts for the last hour, the last 24 hours, the queue and failures this week.

![The Email page setup card: Sending, GoHighLevel, the From address, limits, counts and the Send test email form](../libs/tenant/src/assets/wiki/console/email-setup.png)

**2. Send a test email**

Type an address under Send a test email to, pick English or Español, and click Send test email. The line underneath says Sent, or the error from the mail provider.

**3. Find an email someone didn’t get**

Under Sent and queued, filter by status, organization or kind (invite, password reset, certificate, reminder and so on), or type part of their address and click Search. Each row shows when, to whom, what, which organization and what happened, with the error if it failed.

Queued emails are retried every minute on their own; Try now sends one straight away. Bodies are never shown, because they hold sign-in links and codes. For an invite, use Resend email on Invite people instead.

![The Sent and queued list with filters, statuses and a Try now button, and the do-not-send list below](../libs/tenant/src/assets/wiki/console/email-log.png)

**4. Unblock an address**

The Do-not-send list holds addresses that bounced or complained; Forge skips them so our emails keep landing in inboxes. Once the person has fixed their mailbox (or you fixed a typo), click Allow again.

- Emails go out in the person’s language: their own choice on the admin People page, else their organization’s Branding setting, else English.
- Every kind of email goes through this one list, so if something wasn’t received, look here first.

### Reset the sales demo

_Put the demo company (Granite Peak Distribution) back to its starting story after people have played with it._ Page: `/invites`.

**1. Open Reset the demo**

Click Reset demo next to the demo organization on the Tenants page, or open Invite people, pick the demo organization and scroll to Reset the demo at the bottom.

Choose whether to keep demo testers’ access. Ticked, prospects you invited can still sign in; their own clicks are still cleared.

Type demo in the box (so a reset is never one stray tap), then click Reset demo. It takes a few seconds.

![The Reset the demo panel with the keep testers box, the confirm box and the Reset demo button](../libs/tenant/src/assets/wiki/console/demo-reset-panel.png)

**2. What a reset does**

Clears what people did: progress, quiz attempts, XP, badges, streaks, practical evaluations, live classes, arcade scores, coach questions and training assignments.

Puts the 18 demo people back with their names, roles, pictures and the same passwords and PINs as your sign-in sheet. People added during demos are removed, and courses built during demos are archived (not deleted). The company name, colours and modules go back, and the story is written again dated from today.

Kept as they are: support tickets, the error log, the email log and the audit trail. The reset itself shows in the Audit log as tenant.demo.reset.

![The Reset the demo panel after a reset finished](../libs/tenant/src/assets/wiki/console/demo-reset-done.png)

- Only an organization on the demo plan can be reset. The database refuses to wipe history for any other organization, and a customer organization can’t be switched to the demo plan.

#### Questions

**Can I rename a tenant’s subdomain?** No. The Tenant ID (subdomain) is permanent because addresses, records and ticket numbers hang off it. The Display Name can be different from it.

**Does suspending a tenant delete anything?** No. Suspend and Archive only block sign-in and hide the data. Activate brings everything back exactly as it was.

**The first admin never got their invite email.** Open Invite people, pick their organization and find them under Waiting to accept: the line under their name says whether the email was sent, failed or blocked. Ask them to check spam, then click Resend email. If it still doesn’t arrive, click New link and send the link yourself (text, chat or your own email). The Email page shows every email and its error.

## Global course library

### Build a course in the global library

_Make a course once that you can share to any number of organizations._ Page: `/library`.

**1. Create the course**

Click Course library. Under New Course, type the Course title and an optional description, then click New Course.

![The Global Course Library with the New Course form and the list of courses](../libs/tenant/src/assets/wiki/console/library.png)

**2. Add modules and lessons**

Click Edit. Change the title, description or status (draft or published) under Course details and click Save details.

Under Add Module, type a Module title (and an optional label) and click Add Module. In a module, type a Lesson title, pick the Content type, add an external address or asset reference if it needs one, and click Add Lesson.

![The library course editor with course details, Add Module and lessons](../libs/tenant/src/assets/wiki/console/library-editor.png)

- Slide lessons, quizzes and games are built in a tenant’s admin app. The library editor holds the course outline.

### Share a library course to organizations

_Copy a library course into one or more tenants as a draft their admins can publish._ Page: `/library`.

**1. Choose the tenants**

On Course library, click Share on the course. Tick the tenants to share it to and click Share.

![The Share panel listing tenants with tick boxes](../libs/tenant/src/assets/wiki/console/library-share.png)

**2. Tell their admins**

The page says how many draft courses were created. Each tenant gets its own copy as a draft, which its admins review and publish on their Courses page.

- Each tenant’s copy is its own: later edits in the library don’t change copies already shared. Share again to send an updated copy.

#### Questions

**I fixed a library course. Do tenants get the fix?** Not automatically. Each shared copy belongs to that tenant. Share the course again to send a new draft, or fix the tenant’s copy in its admin app.

## Support and errors

### Answer tickets from every organization

_One inbox for all tenants’ support tickets, with a tenant filter._ Page: `/support`.

**1. Open Support tickets**

Click the Support tickets card on Home. Every organization’s tickets are here; each shows its tenant. Filter with Show, or search by ticket number (it starts with the tenant’s 6-digit ID), name or words.

![The console Support tickets inbox with tickets from several organizations](../libs/tenant/src/assets/wiki/console/support.png)

**2. Reply**

Open a ticket, type your reply, choose the status and click Send reply. The tenant’s admins see your reply too. "How to answer tickets" on the inbox page has the full guide with pictures.

- New tickets are emailed to the support address set on the server, once outgoing email is working.

### Read the error log with tracebacks

_Server errors and app crashes from every organization, with the full traceback admins don’t see._ Page: `/errors`.

**1. Filter**

Click the Error log card on Home. Pick the Period, Where (Forge server or app crashes) and Organization (or "No organization (signed out)" for errors before sign-in), or search.

![The console Error log with totals, the organization filter and a list of errors](../libs/tenant/src/assets/wiki/console/errors.png)

**2. Open one**

Click an error to see where it happened, the device and the traceback. Copy for support copies it for a developer or a pull request.

- Emails and secrets are scrubbed before errors are saved. Errors are kept for 90 days.

#### Questions

**Who answers a ticket, the tenant’s admin or us?** Either. Tenant admins see and answer their own organization’s tickets; the console sees every organization’s. Both see each other’s replies, so check the conversation before answering.

## Analytics and records

### See platform totals (Cross-tenant Analytics)

_Tenants, members, enrollments and completions across the platform, and per organization._ Page: `/analytics`.

**1. Read the totals**

Click Analytics. The cards at the top show platform totals. The table lists each tenant with its status, plan, members, enrollments and completions.

![Cross-tenant Analytics with total cards and the per-tenant table](../libs/tenant/src/assets/wiki/console/analytics.png)

- Sales demo tenants (plan "demo") are left out of the platform totals.
- For one organization’s detail, use its admin app’s Analytics and Compliance & competency report.

### Search the audit log across organizations

_Every tenant and platform event, with CSV export for evidence requests._ Page: `/audit`.

**1. Search**

Click Audit log. Filter by Action, From and To. Tick Platform events only for console actions such as provisioning and suspending tenants. Click Search.

The Tenant column shows which organization each event belongs to. Export CSV downloads what you see.

![The console Audit log with the Platform events only filter and the Tenant column](../libs/tenant/src/assets/wiki/console/audit.png)

- Entries can’t be edited or deleted, by anyone.

#### Questions

**Someone shows a certificate that looks fake, or one must be withdrawn.** Check its code at soteriaforge.online/verify. To withdraw a real one, a superadmin uses "Withdraw" on it under Issued certificates in the server’s break-glass Django admin (off unless turned on for that job). The check page then shows it as revoked.

**Why don’t the platform totals include the demo tenant?** Tenants on the "demo" plan are sales demos with made-up people, so they are left out of the platform totals on purpose.

## Security

### Review who holds admin rights on the platform

_The quarterly access review across organizations: roles, two-step status and last sign-in, then sign off._ Page: `/access-review`.

**1. Check and sign off**

Click Access review. Check every account still needs its role, and that two-step sign-in is on. Fix anything out of date in that organization’s admin app.

Type Notes and click Sign off review. Export CSV keeps the evidence.

![The console Access review with accounts from every organization](../libs/tenant/src/assets/wiki/console/access-review.png)

### Keep the superadmin account safe

_Two-step sign-in, recovery codes, password changes and signing out other devices._ Page: `/security`.

**1. Open Security**

Click Security on the console home (or next to your email at the top). Two-step sign-in is required for superadmins.

Keep your recovery codes in a password manager. Change your password under Password (at least 8 characters); other devices are signed out. Sessions, Sign out of all other devices ends everything but this one.

![The Security page with two-step sign-in, password and sessions](../libs/tenant/src/assets/wiki/console/security.png)

- Only sign in to the console from your private sign-in address, and never share it.

#### Questions

**I lost the phone with my authenticator app.** Sign in with a recovery code and set up two-step sign-in again on Security. With no codes left, recovery needs someone with server access to reset two-step sign-in for your account.
