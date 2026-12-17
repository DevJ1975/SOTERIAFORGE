import { SITE } from './site-content';

const UP = `${SITE}/upcoming`;

/** How far along an upcoming product is. Keep these honest: no dates we can't keep. */
export type RoadmapStatus = 'In testing' | 'In development' | 'In design';

export interface RoadmapItem {
  title: string;
  kind: string;
  status: RoadmapStatus;
  body: string;
  image: string;
  imageSmall: string;
  imageAlt: string;
}

/** The flagship upcoming item, shown large. */
export const ROADMAP_FEATURE = {
  title: 'Forge 3D games',
  kind: 'Unity games for every lesson',
  status: 'In development' as RoadmapStatus,
  body:
    'The Forge Manufacturing activities are moving into full 3D. Hazard Hunt sends you ' +
    'through a dim plant bay with a flashlight and a limited number of tags; Procedure ' +
    'Bench has you run a lockout or a pre-start check step by step, where skipping a ' +
    'critical step caps your score. Built for the browser and the training-room TV.',
  points: [
    'Six reusable game templates across the general industry library',
    'Scored on what you find and why, never on speed',
    'XP, levels and badges that never reward the unsafe shortcut',
  ],
  image: `${UP}/game.webp`,
  imageSmall: `${UP}/game-640.webp`,
  imageAlt: 'A 3D maintenance bay with hazards outlined in orange during a Hazard Hunt game',
} as const;

/** Upcoming sims, games and apps. */
export const ROADMAP_ITEMS: readonly RoadmapItem[] = [
  {
    title: 'Lockout Breakout',
    kind: 'Lockout/tagout sim',
    status: 'In development',
    body:
      'Shut down a conveyor the right way: isolate hydraulic, pneumatic and gravity ' +
      'energy, apply your locks and tags, then try-start to prove it is safe.',
    image: `${UP}/loto.webp`,
    imageSmall: `${UP}/loto-640.webp`,
    imageAlt: 'Gloved hands placing a red lock and danger tag on an electrical disconnect',
  },
  {
    title: 'Guard Duty',
    kind: 'Machine guarding sim',
    status: 'In development',
    body:
      'Find the point of operation and the nip points on a press, match the right guard, ' +
      'and spot the interlock someone bypassed.',
    image: `${UP}/press.webp`,
    imageSmall: `${UP}/press-640.webp`,
    imageAlt: 'An industrial press with yellow guarding, light curtains and a two-hand control',
  },
  {
    title: 'Forge Immersive apps',
    kind: 'Mac, iPhone and iPad',
    status: 'In testing',
    body:
      'Native apps for the training room. The instructor runs scenes on the TV from a Mac; ' +
      'the crew joins on iPhone or iPad, and lessons work offline on the floor.',
    image: `${SITE}/classroom-game.webp`,
    imageSmall: `${SITE}/classroom-game-640.webp`,
    imageAlt: 'A crew in hi-vis vests playing a game together on tablets in a training room',
  },
  {
    title: 'Forge in more languages',
    kind: 'Spanish, Portuguese, Arabic',
    status: 'In testing',
    body:
      'Forge Manufacturing in Spanish, lessons and activities, with a native ' +
      'speaker reviewing every line before it ships. Portuguese and Arabic are coming soon.',
    image: `${UP}/hero.webp`,
    imageSmall: `${UP}/hero-640.webp`,
    imageAlt: 'A worker in a hard hat and hi-vis vest walking a clean, well-lit plant floor',
  },
] as const;

/** Crew games for live classes. */
export const ROADMAP_GAMES: readonly string[] = [
  'Crew Walkaround',
  'Near-Miss Relay',
  'Root Cause Detectives',
  'Shift Survival',
  'Hazard Bingo',
];
