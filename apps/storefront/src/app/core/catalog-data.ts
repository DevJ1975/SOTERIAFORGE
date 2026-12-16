import { SITE } from './site-content';

/**
 * The public course library: what the homepage "#library" section, the /catalog page and
 * the demo form's "Ask about this course" line all read from.
 *
 * Why a static list: the backend has no public, read-only endpoint for the library yet,
 * and the storefront renders on the server with no data fetching. When that endpoint
 * exists, swap this list for a call and keep the shape.
 *
 * Release rule (Jay, 2026-12-16): a course is "Available now" only once it is merged to
 * main and therefore ships with the next server deploy. Anything still on a draft PR is
 * "Coming soon". Don't put dates on coming courses; we only promise what we can keep.
 * A merged course can stay "Coming soon" while Jay reviews its content: Hospitality is
 * on main but waits for his sign-off (Jay, 2026-12-16 23:24Z "should show coming soon").
 *
 * Claim rules for every line here:
 * - "Covers the training topics in ..." and never "meets", "satisfies" or "compliant".
 * - No OSHA 10 / OSHA 30 card for any course.
 */

/** Where a course is in its release. */
export type CourseStatus = 'available' | 'coming-soon';

export interface CatalogCourse {
  /** Stable id: used in `/demo?course=<id>` links, so don't rename once live. */
  id: string;
  title: string;
  /** One sentence a buyer can scan. */
  description: string;
  status: CourseStatus;
  /** Who it's for, e.g. "Plant crews". */
  audience: string;
  /** Short facts shown as chips: length, lesson count, add-ons. */
  facts: readonly string[];
  /** What it covers, in the wording the claim rules allow. */
  covers: string;
  /**
   * The course folder's trailer, without extension: `.webm`, `.mp4` and `.webp` (poster)
   * sit beside it. These are the same trailers learners see on their Courses page.
   */
  trailer: string;
  /** What the trailer shows, for screen readers. */
  trailerLabel: string;
}

const COURSES = `${SITE}/courses`;

export const CATALOG_COURSES: readonly CatalogCourse[] = [
  {
    id: 'forge-manufacturing',
    title: 'Forge Manufacturing',
    description:
      'Fourteen plant-floor lessons, from exits and electrical to lockout and machine guarding, then a final exam.',
    status: 'available',
    audience: 'Plant and production crews',
    facts: ['14 lessons + final exam', 'About 9 hours', '52 activities'],
    covers:
      'Covers the training topics of OSHA 10 General Industry and goes beyond them. It is not an OSHA Outreach course and issues no card.',
    trailer: `/${COURSES}/forge-manufacturing`,
    trailerLabel:
      'Trailer for Forge Manufacturing: plant crews, machine guarding, lockout and walking surfaces',
  },
  {
    id: 'forklift',
    title: 'Forklift Operator',
    description:
      'Learn the truck with Coach Ray, then practice the pre-shift inspection and warehouse and yard shifts in the 3D simulator.',
    status: 'available',
    audience: 'Forklift and powered industrial truck operators',
    facts: ['Coach Ray lessons', 'Pre-shift inspection', '3D simulator'],
    covers:
      'Covers the formal-instruction topics in 29 CFR 1910.178(l). The hands-on evaluation on your own truck is still done by your evaluator.',
    trailer: `/${COURSES}/forklift`,
    trailerLabel: 'Trailer for Forklift Operator: the walkaround, then driving in the simulator',
  },
  {
    id: 'hazcom',
    title: 'Hazard Communication: Your Right to Know',
    description:
      'Read labels and pictograms, find what you need on the safety data sheet, and know what to do when something spills or splashes.',
    status: 'available',
    audience: 'Anyone who works with or near chemicals',
    facts: ['10 lessons', '3D storeroom, glove and eyewash games', 'California add-on'],
    covers:
      'Covers the training topics in 29 CFR 1910.1200(h), including the 2024 label updates. The California add-on covers the topics in 8 CCR 5194.',
    trailer: `/${COURSES}/hazcom`,
    trailerLabel:
      'Trailer for Hazard Communication: a splash at a sink, labels, pictograms and the eyewash',
  },
  {
    id: 'hospitality',
    title: 'Hospitality Safety: Front to Back of House',
    description:
      'For hotels, casinos, restaurants and venues: slips, chemicals, needles and blood, alarms, heat, threats and lifting, then a short track for each role.',
    status: 'coming-soon',
    audience: 'Hotel, casino, restaurant and venue staff',
    facts: [
      'Core course + role tracks',
      'Housekeeping and laundry',
      'Kitchen and stewarding',
      'Nevada add-on',
    ],
    covers:
      'Covers the safety training topics hospitality crews need across walking surfaces, exits and emergencies, chemicals and bloodborne pathogen awareness. The Nevada add-on covers the state’s written-program and safety-committee topics.',
    trailer: `/${COURSES}/hospitality`,
    trailerLabel: 'Trailer for Hospitality Safety: housekeepers, kitchen crews and hotel corridors',
  },
  {
    id: 'heat',
    title: 'Heat Illness Prevention: Beat the Heat',
    description:
      'Spot the early signs, cool down in time and help a coworker, told through one hot shift in a hotel laundry.',
    status: 'coming-soon',
    audience: 'Indoor and outdoor crews',
    facts: ['9 lessons', 'Nevada add-on', 'California add-on'],
    covers:
      'Covers the training topics in Nevada’s heat illness regulation and in Cal/OSHA 3395 and 3396 through its state add-ons.',
    trailer: `/${COURSES}/heat`,
    trailerLabel: 'Trailer for Heat Illness Prevention: a hot laundry shift, water, shade and rest',
  },
  {
    id: 'workplace-violence-ca',
    title: 'Workplace Violence Prevention: California',
    description:
      'The yearly course for California workplaces: warning signs, how to report, and what to do if violence happens.',
    status: 'coming-soon',
    audience: 'California employees, every year',
    facts: ['Yearly refresher', 'Photo practice calls', 'California only'],
    covers: 'Covers the training topics in California Labor Code 6401.9.',
    trailer: `/${COURSES}/workplace-violence`,
    trailerLabel:
      'Trailer for Workplace Violence Prevention: a front counter, a break room and a calm talk',
  },
  {
    id: 'warehouse',
    title: 'Warehouse Safety: Dock to Rack',
    description:
      'Peak week at a Las Vegas distribution center: docks, conveyors, racking, charging, heat and lifting.',
    status: 'coming-soon',
    audience: 'Warehouse and distribution crews',
    facts: ['Story + 8 lessons', 'Photo activities', 'Final check'],
    covers:
      'Covers the training topics in the hazard areas of OSHA’s warehousing emphasis program (CPL 03-00-026).',
    trailer: `/${COURSES}/warehouse-safety`,
    trailerLabel: 'Trailer for Warehouse Safety: the dock, racking and conveyors',
  },
  {
    id: 'construction',
    title: 'Construction Safety: Focus Four',
    description:
      'Falls, struck-by, caught-in and electrocution, with 3D Site Walk sims where you inspect a scaffold and a deck edge yourself.',
    status: 'coming-soon',
    audience: 'Construction crews and foremen',
    facts: ['3D Site Walk sims', 'Role-play episodes', 'Nevada and California rules'],
    covers:
      'Covers the training topics in 29 CFR 1926.503(a) for fall protection. It is not an OSHA Outreach course and issues no card.',
    trailer: `/${COURSES}/construction`,
    trailerLabel: 'Trailer for Construction Safety: a scaffold, a deck edge and the Site Walk sims',
  },
];

/** Short labels for the status chip. */
export const STATUS_LABEL: Record<CourseStatus, string> = {
  available: 'Available now',
  'coming-soon': 'Coming soon',
};

/**
 * Ids the first placeholder catalog used (live until 2026-12-16). Old `?course=` links in
 * emails or bookmarks still prefill the demo form with the right course.
 */
const LEGACY_IDS: Record<string, string> = {
  'forklift-safety': 'forklift',
  'hazard-communication': 'hazcom',
};

/** The course for a `?course=` id, or undefined when it isn't one of ours. */
export function findCourse(id: string | undefined): CatalogCourse | undefined {
  if (!id) return undefined;
  const wanted = LEGACY_IDS[id] ?? id;
  return CATALOG_COURSES.find((c) => c.id === wanted);
}
