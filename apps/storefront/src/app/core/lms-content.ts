/**
 * Copy for the "safety training LMS" part of the home page: the answer-first summary,
 * the comparison with a general-purpose LMS and the buyer FAQ (also sent as FAQPage
 * JSON-LD and repeated in /llms.txt).
 *
 * Claim rules: say "built to SOC 2 controls", never certified; Forge Manufacturing is
 * aligned with the OSHA 10 General Industry topics but is not an Outreach course and
 * issues no DOL card; only list features that are on main.
 */

export interface LmsCompareRow {
  readonly need: string;
  readonly generic: string;
  readonly forge: string;
}

export interface LmsFaq {
  readonly q: string;
  readonly a: string;
}

/** One-paragraph definition, written so it can be quoted on its own. */
export const LMS_SUMMARY =
  'Soteria Forge is a safety training learning management system (LMS) for warehouses, ' +
  'manufacturing plants, forklift fleets and construction crews. It assigns the right ' +
  'OSHA-aligned training to every position, delivers it on any screen, including offline on ' +
  'iPhone and iPad, and keeps the training records your auditors ask for.';

export const LMS_POINTS: readonly string[] = [
  'Safety course library included, plus your own courses and SCORM packages',
  'Hands-on 3D simulators and activities instead of slide decks and multiple choice',
  'Training matrix by position, with automatic enrollment and due-date reminders',
  'PDF and PowerPoint compliance reports, certificates with a QR check and expiry reminders',
];

export const LMS_COMPARE: readonly LmsCompareRow[] = [
  {
    need: 'Safety courses',
    generic: 'Bring your own content or buy a separate library.',
    forge:
      'Library included: Forge Manufacturing (14 lessons), forklift, Hazard Communication and fire extinguisher training, plus your own courses. Hospitality Safety is coming soon.',
  },
  {
    need: 'Hands-on practice',
    generic: 'Videos and multiple-choice quizzes.',
    forge:
      '3D forklift and fire extinguisher simulators, plus sorting, matching and find-the-hazard activities.',
  },
  {
    need: 'Classroom training',
    generic: 'A separate tool, or none.',
    forge:
      'Forge Immersive puts the scene on the training-room TV while the crew plays on their phones. Zoom live classes are built in.',
  },
  {
    need: 'Who takes what',
    generic: 'Manual enrollments and spreadsheets.',
    forge:
      'A training matrix by position: the right courses enroll themselves, with 7-day, 1-day and overdue reminders.',
  },
  {
    need: 'Training on the floor',
    generic: 'Needs a laptop and Wi-Fi.',
    forge: 'An iPhone and iPad app that works offline, with shared floor iPads and PIN sign-in.',
  },
  {
    need: 'Proof for audits',
    generic: 'A completions export.',
    forge:
      'Compliance and competency reports as PDF or PowerPoint, seat time, and certificates anyone can check by QR code.',
  },
  {
    need: 'eLearning standards',
    generic: 'SCORM, sometimes.',
    forge: 'SCORM and cmi5 import, and xAPI statements sent to your own LRS.',
  },
  {
    need: 'Help for learners',
    generic: 'Email the training team.',
    forge:
      'Otis, an AI tutor that answers from your own approved courses, plus support tickets inside the learner app.',
  },
];

export const LMS_FAQ: readonly LmsFaq[] = [
  {
    q: 'What is Soteria Forge?',
    a: LMS_SUMMARY,
  },
  {
    q: 'What is a safety training LMS?',
    a: 'A safety training LMS is a learning management system built for workplace safety. Besides assigning and tracking courses like any LMS, it ships with safety content tied to the OSHA standards, lets workers practice hazardous tasks safely, tracks who is due for refreshers by job role, and produces training records ready for an audit. Soteria Forge is one.',
  },
  {
    q: 'How is Soteria Forge different from a general-purpose LMS?',
    a: 'A general-purpose LMS stores and tracks courses you bring. Soteria Forge also includes the safety courses, 3D simulators for tasks like forklift operation and fire extinguisher use, live classroom games on the training-room TV, an offline app for the floor, and a training matrix that assigns courses by position.',
  },
  {
    q: 'Which OSHA topics does Soteria Forge cover?',
    a: 'Forge Manufacturing has 14 lessons: OSHA rights, walking and working surfaces, exits and fire prevention, electrical, PPE, hazard communication, lockout/tagout, machine guarding, powered industrial trucks, materials handling, ergonomics, hazardous materials and combustible dust, confined spaces and safety programs. Each lesson is tagged to its 29 CFR 1910 section. There is also forklift training (1910.178), a fire extinguisher trainer (1910.157), a full Hazard Communication course (1910.1200). Hospitality Safety for hotels, casinos and restaurants is coming soon.',
  },
  {
    q: 'Which safety courses are in the library?',
    a: 'Available now: Forge Manufacturing, Forklift Operator and Hazard Communication: Your Right to Know (with a California add-on). Coming soon: Hospitality Safety: Front to Back of House (with housekeeping, kitchen and Nevada add-ons), Heat Illness Prevention (with Nevada and California add-ons), Workplace Violence Prevention for California, Warehouse Safety: Dock to Rack and Construction Safety: Focus Four with 3D Site Walk simulators.',
  },
  {
    q: 'Does Soteria Forge work for workers who struggle to read?',
    a: 'Yes, that is how it is designed. Activities lead with photos that learners drag and sort, final checks use picture questions, and every activity and question has a Listen button that reads it aloud in English or Spanish. Story lessons show a photo for every moment, so learners can follow without reading long text.',
  },
  {
    q: 'Does Soteria Forge issue OSHA 10 or OSHA 30 cards?',
    a: 'No. Forge Manufacturing is aligned with, and goes beyond, the OSHA 10 General Industry topics, but it is not an OSHA Outreach Training Program course and does not issue a Department of Labor card. Learners get a Soteria Forge certificate with a QR code anyone can check.',
  },
  {
    q: 'Can we add our own training and SCORM courses?',
    a: 'Yes. Your team can build courses in the browser with narrated slides, video, quizzes and drag-and-drop activities, and you can import SCORM and cmi5 packages. Your plant’s own safety contact, emergency number, assembly point and SDS location can drop into the included lessons.',
  },
  {
    q: 'Does it work without Wi-Fi?',
    a: 'Yes. The iPhone and iPad app saves lessons, quizzes, videos and narration to the device and syncs progress when it is back online. Shared floor iPads sign in with your company’s Tenant ID, then each worker uses a username and PIN.',
  },
  {
    q: 'How does Soteria Forge help with safety training records and audits?',
    a: 'Every completion, quiz score and minute of seat time is recorded. You can export compliance and competency reports by position and supervisor as PDF or PowerPoint, certificates carry a QR check that shows whether they are current, expired or withdrawn, and reminders go out 90, 60 and 30 days before a certificate expires.',
  },
  {
    q: 'Who is Soteria Forge for?',
    a: 'Employers whose people work on their feet around real hazards: warehouses and distribution centers, manufacturing plants, forklift fleets and construction crews. It suits a single site starting fresh as well as multi-site companies, staffing firms and workforce programs training in cohorts.',
  },
  {
    q: 'Is Soteria Forge secure?',
    a: 'Soteria Forge is built to SOC 2 controls. Admins and instructors sign in with multi-factor authentication, sensitive changes go to an audit log, row-level security keeps each company’s data apart, and data is encrypted in transit and at rest.',
  },
  {
    q: 'Is Soteria Forge available in Spanish?',
    a: 'The help center is in English and Spanish today. Forge Manufacturing in Spanish is in testing, with a native speaker reviewing every line before it ships. Portuguese and Arabic are coming soon.',
  },
  {
    q: 'How much does Soteria Forge cost, and is there a free trial?',
    a: 'Pricing depends on the number of learners and whether you want our team’s setup and classroom services. Book a 30-minute live demo and your free 90-day trial starts after it, with no credit card.',
  },
  {
    q: 'Who makes Soteria Forge?',
    a: 'Soteria Forge is made in Las Vegas, Nevada by Trainovation Technologies, LLC (Trainovations). Setup, course design and classroom delivery are done by certified safety professionals, workforce training professionals and human resource professionals.',
  },
];

/** Date the home page copy last changed (WebPage.dateModified, sitemap lastmod). */
export const SEO_UPDATED = '2026-12-16';

/**
 * Real product screens, listed as SoftwareApplication.screenshot and in the image
 * sitemap so search engines can show them. Paths are relative to the site root.
 */
export const SCREENSHOTS: readonly { id: string; path: string; caption: string }[] = [
  {
    id: 'forklift-sim',
    path: 'assets/site/product/sim-gameplay.webp',
    caption:
      'Soteria Forge 3D forklift simulator: Coach Ray coaching a pre-shift check in a warehouse',
  },
  {
    id: 'fire-trainer',
    path: 'assets/site/features/fire-pass.webp',
    caption:
      'Soteria Forge fire extinguisher trainer: Coach Ray asks the learner to check the gauge (29 CFR 1910.157)',
  },
  {
    id: 'fire-bay',
    path: 'assets/site/features/fire-bay.webp',
    caption: 'A solvent fire in the 3D training bay of the Soteria Forge fire extinguisher trainer',
  },
  {
    id: 'mfg-lesson',
    path: 'assets/site/features/mfg-slides.webp',
    caption:
      'Forge Manufacturing lockout/tagout lesson: narrated slide with captions and the 29 CFR 1910.147 reference',
  },
  {
    id: 'mfg-activity',
    path: 'assets/site/features/mfg-sort.webp',
    caption: 'Forge Manufacturing activity: sort pictures into live energy and stored energy',
  },
  {
    id: 'inspection',
    path: 'assets/site/product/inspection.webp',
    caption: 'Forklift pre-shift inspection activity with numbered hotspots in Soteria Forge',
  },
  {
    id: 'report',
    path: 'assets/site/product/client-report.webp',
    caption: 'Soteria Forge compliance and competency report with PDF and PowerPoint export',
  },
  {
    id: 'course-builder',
    path: 'assets/site/product/sort-activity.webp',
    caption: 'Soteria Forge course builder drag-and-drop activity: name the parts of a forklift',
  },
  {
    id: 'live-class',
    path: 'assets/site/product/engage-live.webp',
    caption: 'Forge Engage live class screen with Zoom mode',
  },
  {
    id: 'phone-lesson',
    path: 'assets/site/product/phone-lesson.webp',
    caption: 'A Soteria Forge safety lesson on a phone, available offline',
  },
  {
    id: 'arcade',
    path: 'assets/site/features/arcade.webp',
    caption: 'The Forge Arcade in the learner app: simulator cabinets and the daily challenge',
  },
  {
    id: 'certificate',
    path: 'assets/site/features/credentials.webp',
    caption: 'A Soteria Forge certificate of completion with a QR code anyone can check',
  },
];

/** The muted looping screen recordings on the home page, as VideoObjects. */
export const SCREEN_LOOPS: readonly {
  path: string;
  name: string;
  description: string;
  duration: string;
  /** When the clip was recorded; defaults to 2026-12-12, when the first loops went up. */
  uploadDate?: string;
}[] = [
  {
    path: 'assets/site/features/mfg-slides',
    name: 'Forge Manufacturing lockout/tagout lesson (screen recording)',
    description:
      'Narrated slides on live and stored energy, with captions and the 29 CFR 1910.147 reference, in the Soteria Forge safety training LMS.',
    duration: 'PT12S',
  },
  {
    path: 'assets/site/features/mfg-sort',
    name: 'Forge Manufacturing sorting activity (screen recording)',
    description:
      'A learner sorts eight pictures into live energy and stored energy, then checks the answers.',
    duration: 'PT13S',
  },
  {
    path: 'assets/site/features/fire-pass',
    name: 'Soteria Forge fire extinguisher trainer (screens)',
    description:
      'Coach Ray asks the learner to check the gauge, fires in the 3D training bay, and the extinguisher board by fire class.',
    duration: 'PT16S',
  },
  {
    path: 'assets/site/features/arcade',
    name: 'Forge Arcade (screen recording)',
    description: 'Simulator cabinets and the daily challenge in the Soteria Forge learner app.',
    duration: 'PT6S',
  },
  {
    path: 'assets/site/features/credentials',
    name: 'Soteria Forge certificates and badges (screens)',
    description:
      'A certificate with its QR code, the public certificate check showing Valid, and the learner’s mission badges.',
    duration: 'PT9S',
  },
  {
    path: 'assets/site/learn/folders',
    name: 'Soteria Forge course folders with trailers (screen recording)',
    description:
      'The learner Courses page: Forklift, Forge Manufacturing, Hazard Communication and Hospitality folders, each with its trailer.',
    duration: 'PT9S',
    uploadDate: '2026-12-16',
  },
  {
    path: 'assets/site/learn/hz-slides',
    name: 'Hazard Communication lesson: the six parts of a label (screen recording)',
    description:
      'Narrated slides with captions on the six parts of a shipping label, tied to 29 CFR 1910.1200(f)(1).',
    duration: 'PT15S',
    uploadDate: '2026-12-16',
  },
  {
    path: 'assets/site/learn/hz-sort',
    name: 'Hazard Communication pictogram sort (screen recording)',
    description:
      'A learner drags nine GHS pictograms into the kind of harm each warns about, then checks the answers.',
    duration: 'PT20S',
    uploadDate: '2026-12-16',
  },
  {
    path: 'assets/site/learn/hz-shift',
    name: 'Hazard Communication story lesson: Marco’s shift (screen recording)',
    description:
      'A photo story where the learner makes the calls Marco didn’t: read the label first, then wear splash goggles and a face shield.',
    duration: 'PT12S',
    uploadDate: '2026-12-16',
  },
  {
    path: 'assets/site/learn/hosp-sort',
    name: 'Hospitality Safety photo drag-and-drop: Never Mix (screen recording)',
    description:
      'A learner drags photos of cleaning products into safe after bleach and never with bleach.',
    duration: 'PT13S',
    uploadDate: '2026-12-16',
  },
  {
    path: 'assets/site/learn/hosp-quiz',
    name: 'Hospitality Safety picture questions with Listen (screen recording)',
    description:
      'Final check questions with photos and a Listen button that reads each question aloud.',
    duration: 'PT11S',
    uploadDate: '2026-12-16',
  },
  {
    path: 'assets/site/learn/hosp-floor',
    name: 'Hospitality Safety Floor Patrol photo hazard hunt (screen recording)',
    description:
      'A learner taps numbered spots in a hotel corridor and marks each one OK or a defect.',
    duration: 'PT15S',
    uploadDate: '2026-12-16',
  },
];
