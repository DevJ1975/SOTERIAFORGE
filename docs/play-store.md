# Shipping Forge Immersive on Google Play

Everything Google Play asks for, written out so it can be pasted in. The app side is
done; the steps marked **Jay** need the Play Console account. Device checks before a
release are in [android-app.md](android-app.md); notifications setup is in
[android-push.md](android-push.md).

| Item             | Value                                                            |
| ---------------- | ---------------------------------------------------------------- |
| App name on Play | Forge Immersive                                                  |
| Package          | `com.soteriaforge.learner` (can never change once uploaded)      |
| Account          | Personal developer account now, converted to Trainovations later |
| Category         | Education                                                        |
| Price            | Free (companies pay for Forge; nothing is sold in the app)       |
| Ads              | No                                                               |
| Target audience  | 18 and over (workplace training)                                 |
| Privacy policy   | https://www.soteriaforge.online/privacy                          |
| Support email    | support@soteriaforge.online                                      |
| Website          | https://www.soteriaforge.online                                  |

## The order things happen

1. **Jay:** finish the account (identity check, and the device check in the Play
   Console app on an Android phone). Personal accounts made after 13 Nov 2023 must run
   a closed test before production; see "Closed test" below.
2. **Jay:** in Play Console, **Create app**: name `Forge Immersive`, default language
   English (United States), App, Free. Tick the declarations.
3. **Jay + Claude:** make the upload key (below) and build the first bundle.
4. **Jay:** upload it to **Testing > Internal testing** (up to 100 people, no review,
   minutes to appear) to check it installs.
5. Fill in **App content** (every answer is below) and the **Store listing**.
6. **Closed testing**: 12 or more testers, 14 days in a row.
7. **Apply for production** (Dashboard). Google answers in about 7 days.
8. After the first upload, copy the **App signing key certificate SHA-256** from
   **Test and release > Setup > App signing** and send it to Claude. It goes in
   `FORGE_ANDROID_CERT_SHA256` on the server so passkeys (fingerprint sign-in) work.

## Upload key

Play App Signing holds the real signing key; we keep an upload key. If the upload key
is ever lost, Google can reset it, so this is low risk, but keep it backed up anyway.

On Jay's Mac, once:

```sh
mkdir -p ~/keys && cd ~/keys
keytool -genkeypair -keystore forge-upload.jks -alias upload \
  -keyalg RSA -keysize 4096 -validity 10000 \
  -dname "CN=Trainovations, O=Trainovations, C=US"
# pick a strong password; save it and the .jks in your password manager
```

Then add to `~/.gradle/gradle.properties` (never to the repository):

```properties
forge.upload.storeFile=/Users/<you>/keys/forge-upload.jks
forge.upload.storePassword=...
forge.upload.keyAlias=upload
forge.upload.keyPassword=...
```

Build the bundle (with the Firebase values from android-push.md in the same file):

```sh
cd android
./gradlew :app:bundleRelease
# upload app/build/outputs/bundle/release/app-release.aab
```

Every upload needs a higher `versionCode` (`app/build.gradle.kts`) and an entry in
`android/CHANGELOG.md`. Before the first public release, set `versionName` to `1.0.0`.

## Closed test (12 testers, 14 days)

Google wants 12 or more people opted in to a closed test for 14 days in a row before a
new personal account can ask for production. Testers who leave early don't count, so
invite 15 to 20.

**Who:** Trainovations staff, friendly customers' supervisors, family with Android
phones. They need a Google account and an Android phone or tablet. Each also needs a
Forge sign-in: use the demo tenant (Granite Peak Distribution) learner logins, or
invite them with the superadmin Invite people page.

**Steps (Jay):**

1. **Testing > Closed testing > Create track** (name it `Field test`).
2. **Testers:** create an email list with everyone's Google account emails.
3. Upload the same `.aab` (or a newer one) to the track, write release notes (below),
   **Send for review**. The first closed release is reviewed (usually 1 to 3 days).
4. Copy the **opt-in link** and send it with the tester note below.
5. Day 1 is the day the 12th tester has opted in. Keep them in for 14 full days. Push
   at least one update during the test (Google asks whether you acted on feedback).
6. After day 14: **Dashboard > Apply for production**. Google asks how testers were
   recruited, what feedback came in and what changed. Draft answers below.

**Tester note (paste into the email):**

> Thanks for helping test Forge Immersive, our safety training app, before it goes on
> Google Play. 1) Open this link on your Android phone and tap "Become a tester":
> &lt;opt-in link&gt;. 2) Install Forge Immersive from the Play Store link on that page. 3) Sign in with the details below and do one short lesson. 4) Keep the app installed
> for 14 days and open it a few times a week. Tell us anything odd with the flag
> button on any lesson, or reply to this email. Sign-in: &lt;username / password&gt;.

**Production application, draft answers:**

- _How did you recruit testers?_ Colleagues and customer contacts who use Android
  phones at work, invited by email to a closed test with an opt-in link.
- _How easy was it to recruit?_ Easy; they were already using the web version.
- _Describe the feedback and what you changed._ Fill in from the problem reports and
  emails (Report a problem lands in support tickets tagged `android`).
- _Who is the app for?_ Workers whose employer uses Soteria Forge for safety training.
- _How is the app different from the web?_ Works offline, notifications, live class
  join by QR code, fingerprint sign-in, shared-tablet mode.
- _Expected installs in year one?_ 1,000 to 10,000.

## Store listing (English)

**Short description (80 characters max):**

> Safety training for your crew: short lessons, games, live classes, offline.

**Full description:**

> Forge Immersive is the mobile app for Soteria Forge, the safety training platform
> your employer uses. Sign in with your work account and your training is right there.
>
> • Short lessons with pictures, narration and read-along captions
> • Quizzes, drag-and-drop photo games and hands-on simulations
> • Save courses and train with no signal; progress sends when you're back online
> • Join your trainer's live class with a code or by scanning the QR on the screen
> • Hazard Board, crew games and polls during class, plus video with your trainer
> • Certificates, badges and your progress in one place
> • Notifications for new training, due dates and messages from your company
> • English and Spanish
> • Works on phones, tablets, folding phones and Chromebooks
> • Shared tablets: sign in with a username and PIN
> • Report a problem from any lesson with one tap
>
> You need a Forge account from your employer to sign in. Companies: learn more at
> soteriaforge.online.

## Store listing (Spanish, es-419 "Español (Latinoamérica)")

Add it under **Store presence > Store listings > Add translation**. Use es-419 and also
es-US so Spanish speakers in the US see it.

**Descripción breve:**

> Capacitación de seguridad para tu equipo: lecciones cortas, juegos y sin señal.

**Descripción completa:**

> Forge Immersive es la app de Soteria Forge, la plataforma de capacitación en
> seguridad que usa tu empresa. Inicia sesión con tu cuenta de trabajo y ahí está tu
> capacitación.
>
> • Lecciones cortas con fotos, narración y subtítulos para leer al mismo tiempo
> • Preguntas, juegos de arrastrar fotos y simulaciones prácticas
> • Guarda cursos y capacítate sin señal; tu avance se envía al volver a conectarte
> • Únete a la clase en vivo de tu instructor con un código o escaneando el QR
> • Hazard Board, juegos en equipo y votaciones en clase, y video con tu instructor
> • Certificados, insignias y tu avance en un solo lugar
> • Avisos de capacitación nueva, fechas límite y mensajes de tu empresa
> • En español e inglés
> • Funciona en teléfonos, tabletas, teléfonos plegables y Chromebooks
> • Tabletas compartidas: entra con usuario y PIN
> • Reporta un problema desde cualquier lección con un toque
>
> Necesitas una cuenta de Forge de tu empresa para entrar. Empresas: más información en
> soteriaforge.online.

## Graphics

| Asset             | Size                | Plan                                                                                                      |
| ----------------- | ------------------- | --------------------------------------------------------------------------------------------------------- |
| App icon          | 512 x 512 PNG       | The shield on charcoal (same as the launcher icon), exported at 512.                                      |
| Feature graphic   | 1024 x 500 PNG/JPG  | Charcoal background, shield, "Safety training that works on the floor", a phone with Home.                |
| Phone screenshots | 4 to 8, 1080 x 1920 | Home, a lesson slide with captions, a photo drag-and-drop, live class answer, offline saved, certificate. |
| 7" tablet         | 2 to 4              | Home with side rail, live class side by side.                                                             |
| 10" tablet        | 2 to 4              | Same as 7", larger.                                                                                       |
| Chromebook        | optional            | A lesson in a desktop window.                                                                             |

Take screenshots on the demo tenant (Granite Peak), never a real customer's data.
Make the Spanish set the same way with the phone set to Español.

## App content answers

**Privacy policy:** https://www.soteriaforge.online/privacy

**Ads:** No ads.

**App access:** All functions need sign-in. Give Google a demo learner login on the
demo tenant (username, password, and "Tenant: demo"), plus the note: "Use the demo
company. Open Training, pick Forklift Basics, start any lesson. To try a live class,
none is needed; all other features work without one."

**Content rating (IARC questionnaire):** Category: Education / Reference. Violence:
no (safety training mentions injuries in text and photos; answer "no" to depictions
of violence unless a course with injury images is in the demo). Users can
interact or exchange content: no (there is no chat or messaging between users; polls
in a live class are answers, and support messages go to staff). Shares location: no. Purchases: no. Expected rating: Everyone
/ PEGI 3.

**Target audience and content:** 18 and over only. Not designed for children.

**News app:** No. **COVID-19 app:** No. **Government app:** No. **Financial
features:** None. **Health:** None.

**Data safety** (everything below is "collected", linked to the user's account, used
only for app functionality and account management, never shared with third parties
for their own use, never used for ads):

| Data type (Play's names)                    | Collected | Why                                                          | Optional? |
| ------------------------------------------- | --------- | ------------------------------------------------------------ | --------- |
| Personal info > Name                        | Yes       | Shown on certificates and to the company's admins            | No        |
| Personal info > Email address               | Yes       | Sign-in and notices                                          | No        |
| Personal info > User IDs                    | Yes       | The Forge account id                                         | No        |
| Photos and videos > Photos                  | Yes       | Profile picture, if the learner adds one                     | Yes       |
| App activity > App interactions             | Yes       | Lesson progress, answers, scores, arcade scores              | No        |
| App activity > Other user-generated content | Yes       | Support questions and problem reports                        | Yes       |
| App info and performance > Diagnostics      | Yes       | The phone model and app version attached to a problem report | Yes       |
| Device or other IDs                         | Yes       | The notification token, so messages reach this phone         | Yes       |

Not collected: location, contacts, calendar, messages, files, health, financial info,
web history, installed apps, crash logs (there is no crash reporting SDK).

Audio and camera in live classes: **not collected**. They're streamed live to the
class and not stored (Play's "processed ephemerally" case). If class recording is ever
switched on, change this to "Audio > Voice or sound recordings" and "Photos and videos

> Videos" before that release.

**Security practices:** Data is encrypted in transit: Yes (HTTPS only, cleartext is
blocked in the manifest). Users can request deletion: Yes. Deletion URL:
https://www.soteriaforge.online/privacy (the "Your rights" section says how to ask;
the app also has "Delete my account" in Help and support). Independent security
review: No (until SOC 2 is done).

**Permissions Google will ask about:** none of ours are on Google's restricted list
(no SMS, call log, location, all-files or accessibility service). Camera and
microphone are only asked for when the learner turns them on in a live class.

## Release notes (first closed test)

> First test build. Sign in, do a lesson, try saving a course for offline. Tap the flag
> on any lesson to tell us about a problem.

> Primera versión de prueba. Inicia sesión, haz una lección y prueba guardar un curso
> para usarlo sin señal. Toca la bandera en cualquier lección para avisarnos de un
> problema.

## Later: moving to the Trainovations organization account

When the D-U-N-S number and the verified website are ready, Play Console **Settings >
Developer account > Account details > Change account type** converts this account in
place; the app, its reviews and its testers stay. Allow 72 hours. It can't go back to
personal afterwards. Until then the store shows Jay's name as the developer.
