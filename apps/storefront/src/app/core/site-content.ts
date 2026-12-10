/**
 * Copy and media for the public marketing site. Photos under assets/site/ are
 * AI-generated for Soteria Forge (no real people or third-party marks); screenshots
 * under assets/site/product/ are real captures of the Forge apps.
 */

export const SITE = 'assets/site';
export const PRODUCT = 'assets/site/product';

export interface HeroSlide {
  video: string;
  poster: string;
}

/** Subdued hero loops (5 s each), cross-faded. Posters are the stills they came from. */
export const HERO_SLIDES: readonly HeroSlide[] = [
  { video: `${SITE}/loop-aisle.mp4`, poster: `${SITE}/hero-warehouse.webp` },
  { video: `${SITE}/loop-sparks.mp4`, poster: `${SITE}/manufacturing.webp` },
  { video: `${SITE}/loop-aerial.mp4`, poster: `${SITE}/aerial.webp` },
];

export interface Industry {
  title: string;
  image: string;
  line: string;
}

export const INDUSTRIES: readonly Industry[] = [
  {
    title: 'Warehousing',
    image: `${SITE}/crew-huddle-640.webp`,
    line: 'Onboard seasonal crews fast',
  },
  {
    title: 'Forklift fleets',
    image: `${SITE}/forklift-operator-640.webp`,
    line: 'Pre-shift checks to certification',
  },
  {
    title: 'Manufacturing',
    image: `${SITE}/manufacturing-640.webp`,
    line: 'Machine guarding, LOTO, PPE',
  },
  {
    title: 'Construction',
    image: `${SITE}/construction-640.webp`,
    line: 'Field crews, no laptop needed',
  },
];

export interface Proof {
  value: string;
  label: string;
}

export const PROOF: readonly Proof[] = [
  { value: '3D', label: 'forklift simulator in the browser' },
  { value: 'PDF + PPTX', label: 'audit-ready reports' },
  { value: 'Offline', label: 'iPhone and iPad app' },
  { value: '90 days', label: 'free trial after your demo' },
];

export interface Feature {
  id: string;
  eyebrow: string;
  title: string;
  body: string;
  points: readonly string[];
  image: string;
  imageAlt: string;
  /** Real product capture (framed like a screen) rather than a photo. */
  screen?: boolean;
}

export const BUILD_FEATURES: readonly Feature[] = [
  {
    id: 'courses',
    eyebrow: 'Courses and course builder',
    title: 'Build a course on Monday. Train the crew on Tuesday.',
    body: 'Slides with narration and video, quizzes, drag-and-drop and sorting activities, built in the browser by your own team. Bring your SCORM packages too.',
    points: [
      'Slide builder with narration, captions and video',
      'Quizzes, sorting and drag-and-drop activities',
      'SCORM import and a ready-made safety library',
    ],
    image: `${PRODUCT}/sort-activity.webp`,
    imageAlt: 'A Soteria Forge drag-and-drop activity: name the parts of a forklift',
    screen: true,
  },
];

export interface ImmersiveCard {
  title: string;
  body: string;
  image: string;
  imageAlt: string;
}

export const IMMERSIVE_CARDS: readonly ImmersiveCard[] = [
  {
    title: 'Pre-shift inspection',
    body: 'Click every point on the truck, mark it OK or defect, then tag it out. Exactly like the real walkaround.',
    image: `${PRODUCT}/inspection.webp`,
    imageAlt: 'Forge inspection activity with numbered hotspots on a forklift',
  },
  {
    title: 'Immersive slides',
    body: 'Full-bleed scenes with narration and captions instead of bullet points.',
    image: `${PRODUCT}/immersive-slide.webp`,
    imageAlt: 'An immersive Forge slide: Your truck, part by part',
  },
  {
    title: 'Coach Ray simulator lessons',
    body: 'Coach Ray walks learners around the truck, then hands them the controls.',
    image: `${PRODUCT}/sim-launch.webp`,
    imageAlt: 'The Know your truck simulator launch screen with Coach Ray',
  },
];

/** "How Forge Immersive works": the live classroom loop, in order. */
export const IMMERSIVE_STEPS: readonly { title: string; body: string }[] = [
  {
    title: 'Instructor opens the lesson',
    body: 'The presenter runs the scene on a TV or projector. Notes, keys and names stay on the instructor screen.',
  },
  {
    title: 'Crew joins from their phones',
    body: 'Scan the QR code or type a join code. No app hunting, no passwords on the floor.',
  },
  {
    title: 'Everyone plays the scene',
    body: 'Hazard hunts, inspections and sequence challenges. Answers lock in live, the server keeps score.',
  },
  {
    title: 'Results land in the record',
    body: 'XP, completions and competency go straight into the training matrix and client reports.',
  },
];

export const PROVE_POINTS: readonly { title: string; body: string }[] = [
  {
    title: 'Training matrix by position',
    body: 'Assign a position and the right courses enroll themselves, onboarding first.',
  },
  {
    title: 'Due-date reminders',
    body: '7 days, 1 day and overdue notices. Supervisors are copied when it slips.',
  },
  {
    title: 'Refreshers and recertification',
    body: 'Expiry is tracked per cycle and the retake opens 30 days early.',
  },
  {
    title: 'Client and auditor reports',
    body: 'Compliance and competency by position and supervisor, as PDF or PowerPoint.',
  },
];

export const SECURITY_POINTS: readonly { title: string; body: string }[] = [
  { title: 'Multi-factor sign-in', body: 'Authenticator codes for admins and instructors.' },
  { title: 'Audit log', body: 'Every sensitive change is recorded with who and when.' },
  { title: 'Tenant isolation', body: 'Row-level security keeps each company’s data apart.' },
  { title: 'Encrypted', body: 'TLS everywhere, secrets and MFA seeds encrypted at rest.' },
];

export interface DemoLink {
  title: string;
  body: string;
  cta: string;
  href: string;
  /** In-page anchor or route; false means an absolute link. */
  internal: boolean;
}

export const DEMO_LINKS: readonly DemoLink[] = [
  {
    title: 'Book a live demo',
    body: '30 minutes with our team, on your use case. Your free 90-day trial starts after.',
    cta: 'Book my demo',
    href: '/demo',
    internal: true,
  },
  {
    title: 'Watch the 4-minute tour',
    body: 'See a course, the simulator, live classes and reports, start to finish.',
    cta: 'Play the tour',
    href: '/#tour',
    internal: true,
  },
  {
    title: 'Ask Otis anything',
    body: 'Our AI guide knows the product inside out. Talk or type.',
    cta: 'Ask Otis',
    href: '#otis',
    internal: true,
  },
];

/** Implementation and Enablement Services: the people who set Forge up, teach it and prove it worked. */
export const SERVICES_TRUST =
  'Delivered by certified safety professionals, workforce training professionals and human resource professionals.';

export const SERVICE_STEPS: readonly {
  letter: string;
  phase: string;
  title: string;
  body: string;
}[] = [
  {
    letter: 'A',
    phase: 'Analyze',
    title: 'Discovery on your floor',
    body:
      'We walk the site, interview your people and map the skills gaps and compliance needs by position.',
  },
  {
    letter: 'D',
    phase: 'Design',
    title: 'A plan you sign off',
    body:
      'A training matrix for every position and a course plan built around how your crew really works.',
  },
  {
    letter: 'D',
    phase: 'Develop',
    title: 'Built on your equipment',
    body:
      'Forge courses and immersive scenarios made from your procedures, your machines and your sites.',
  },
  {
    letter: 'I',
    phase: 'Implement',
    title: 'Set up and taught',
    body:
      'Forge branded and live, your courses brought in, classes taught in your room and your trainers trained.',
  },
  {
    letter: 'E',
    phase: 'Evaluate',
    title: 'Proof it worked',
    body: 'Outcomes reports, audit-ready records and content refreshes, so the results hold up.',
  },
];

export const SERVICE_PACKAGES: readonly {
  name: string;
  who: string;
  points: readonly string[];
}[] = [
  {
    name: 'Forge Ready',
    who: 'One site, starting fresh',
    points: [
      'Discovery Sprint',
      'Forge set up and branded',
      'Two classroom days',
      'A year of Forge',
    ],
  },
  {
    name: 'Forge Program',
    who: 'A skills gap on your own equipment',
    points: [
      'Discovery and ADDIE design',
      'Custom courses and an immersive scenario',
      'Classroom delivery and train-the-trainer',
      'Quarterly outcomes reports',
    ],
  },
  {
    name: 'Workforce Pathway',
    who: 'Workforce boards, colleges and funded programs',
    points: [
      'Priced per learner, in cohorts',
      'Forge and simulator seats',
      'Classroom days and badges',
      'Outcomes report for the funder',
    ],
  },
];
