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

/** The flagship upcoming course, shown large. */
export const ROADMAP_FEATURE = {
  title: 'Forge Manufacturing',
  kind: 'New course',
  status: 'In development' as RoadmapStatus,
  body:
    'Ten core hours for plant crews, aligned with and going beyond the OSHA 10 General ' +
    'Industry topics. Take it online at your own pace with one live class, or run it in ' +
    'the training room with Forge Immersive. Your site’s own photos, contacts and ' +
    'procedures drop into every lesson.',
  points: [
    'Lockout/tagout, machine guarding and forklift awareness in depth',
    'A 3D game in every lesson, scored on what you find, never on speed',
    'XP, levels and badges that never reward the unsafe shortcut',
  ],
  image: `${UP}/hero.webp`,
  imageSmall: `${UP}/hero-640.webp`,
  imageAlt: 'A worker in a hard hat and hi-vis vest walking a clean, well-lit plant floor',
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
    title: 'Hazard Hunt 3D',
    kind: '3D hazard game',
    status: 'In development',
    body:
      'Walk a maintenance bay, warehouse or loading dock and find every hazard. Scores ' +
      'come from what you find and the controls you choose, never from a countdown.',
    image: `${UP}/game.webp`,
    imageSmall: `${UP}/game-640.webp`,
    imageAlt: 'A 3D maintenance bay with hazards outlined in orange during a Hazard Hunt game',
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
] as const;

/** Crew games for live classes. */
export const ROADMAP_GAMES: readonly string[] = [
  'Crew Walkaround',
  'Near-Miss Relay',
  'Root Cause Detectives',
  'Shift Survival',
  'Hazard Bingo',
];
