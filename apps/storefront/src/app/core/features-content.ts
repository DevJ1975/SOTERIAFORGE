import { SITE } from './site-content';

/** Looping screen recordings and stills of shipped features (self-hosted, no CDN). */
const FX = `/${SITE}/features`;

export interface FeatureClip {
  /** Path without extension: `.webm`, `.mp4` and `.webp` (poster) sit beside it. */
  src: string;
  label: string;
  /** CSS aspect ratio of the recording. */
  ratio: string;
}

/** Forge Manufacturing: the first manufacturing course, now in the catalog. */
export const MANUFACTURING = {
  lede:
    'Fourteen narrated lessons for plant crews, aligned with and going beyond the OSHA 10 ' +
    'General Industry topics, plus a final exam. Coach Ray tells each story, every slide ' +
    'is tied to the standard behind it, and the practice is hands-on, never a wall of ' +
    'multiple choice.',
  points: [
    '14 lessons: OSHA rights, walking surfaces, exits and fire, electrical, PPE, HazCom, lockout/tagout, machine guarding, forklifts, materials handling, ergonomics, combustible dust, confined spaces and safety programs',
    '52 interactive activities: sort the pictures, match, find the hazard, make the call',
    'Narration with captions on every slide, and each lesson tagged to its 29 CFR section',
    'A 50-question final exam; 80% to pass',
    'Your plant’s own safety contact, emergency number, assembly point and SDS location drop into the lessons',
    'Seat time is recorded for every learner, ready for your training records',
  ],
  slides: {
    src: `${FX}/mfg-slides`,
    label:
      'Screen recording of a Forge Manufacturing lockout/tagout lesson: narrated slides on live and stored energy, with captions and the 29 CFR 1910.147 reference',
    ratio: '782 / 628',
  } satisfies FeatureClip,
  sort: {
    src: `${FX}/mfg-sort`,
    label:
      'Screen recording of a Forge Manufacturing activity: a learner sorts eight pictures into live energy and stored energy, then checks the answers',
    ratio: '840 / 1160',
  } satisfies FeatureClip,
} as const;

/** The Unity fire extinguisher trainer (PASS) with Coach Ray. */
export const FIRE_TRAINER = {
  url: 'https://firetrainer.soteriaforge.online/',
  points: [
    'Pick the right extinguisher for the fire class, or decide to get out',
    'Pull, aim, squeeze and sweep on a live fire in a 3D training bay',
    'A scored fire check at the end; the wrong extinguisher on a dangerous fire fails',
    'Eight fire safety interactive lessons, built to OSHA 29 CFR 1910.157, that work offline',
    'Install it on a phone, tablet or laptop, or play it as a cabinet in the Forge Arcade',
  ],
  clip: {
    src: `${FX}/fire-pass`,
    label:
      'Screens from the Soteria Forge fire extinguisher trainer: Coach Ray asks the learner to check the gauge, a solvent fire and a deep fryer fire in the training bay, the extinguisher board by fire class, and Coach Ray up close',
    ratio: '16 / 9',
  } satisfies FeatureClip,
  still: `/${SITE}/features/fire-bay.webp`,
  stillAlt:
    'A solvent fire burning in the fire pan of the 3D training bay, with an extinguisher at the ready',
} as const;

/** Arcade, certificates and badges: what keeps crews coming back. */
export const REWARDS: readonly {
  title: string;
  eyebrow: string;
  body: string;
  clip: FeatureClip;
}[] = [
  {
    eyebrow: 'Forge Arcade',
    title: 'Every simulator is a cabinet.',
    body: 'Pick a cabinet, press start and chase the daily challenge. The server keeps score, safe calls build the streak, and there’s no clock: nothing here rewards rushing. Company and learner both opt in before a name shows on the shared boards.',
    clip: {
      src: `${FX}/arcade`,
      label:
        'The Forge Arcade carousel in the learner app: a Skills Check cabinet with Press Start and the daily challenge, then the next cabinet',
      ratio: '960 / 676',
    },
  },
  {
    eyebrow: 'Certificates and badges',
    title: 'Proof that checks out.',
    body: 'Every certificate carries a code and a QR that anyone can scan to see whether it is current, expired or withdrawn. Learners earn up to 22 badges, each a signed credential they can keep and share.',
    clip: {
      src: `${FX}/credentials`,
      label:
        'A Forge certificate of completion with its QR code, the public certificate check showing Valid certificate, then the learner’s 22 mission badges',
      ratio: '3 / 2',
    },
  },
];

/** PDFs for the buyer to take to their boss (added by the one-pager work, PR 117). */
export const CASE_DOWNLOADS: readonly { label: string; href: string; detail: string }[] = [
  {
    label: 'One-page overview (PDF)',
    href: `/${SITE}/downloads/Soteria-Forge-One-Pager.pdf`,
    detail: 'What Forge is and what it does, on one page.',
  },
  {
    label: 'Business case + ROI worksheet (PDF)',
    href: `/${SITE}/downloads/Soteria-Forge-Business-Case.pdf`,
    detail: 'The costs it cuts, with a fillable worksheet for your own numbers.',
  },
];
