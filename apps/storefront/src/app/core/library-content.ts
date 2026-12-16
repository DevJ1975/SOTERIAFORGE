import type { FeatureClip } from './features-content';
import { SITE } from './site-content';

/**
 * Copy and screen recordings for the course library sections added in December 2026:
 * the library intro, "Built for crews who learn by seeing" and the Hazard Communication
 * spotlight. The course list itself lives in catalog-data.ts.
 *
 * Every clip here is a real screen recording of the learner app (local build of main,
 * demo company), cropped to the lesson card and re-encoded small. To re-record, see
 * docs/public-site.md ("Recording the moving screenshots").
 */
const LEARN = `/${SITE}/learn`;

/** The learner's Courses page: folders with their trailers playing. */
export const LIBRARY_INTRO = {
  lede:
    'Every course comes ready to assign: narrated by Coach Ray, practiced hands-on, and ' +
    'grouped into folders your crew can find. Add your own site details once and they ' +
    'show up inside the lessons.',
  clip: {
    src: `${LEARN}/folders`,
    label:
      'Screen recording of the learner Courses page: Forklift, Forge Manufacturing, Hazard Communication and Hospitality folders, each with its trailer playing',
    ratio: '720 / 598',
  } satisfies FeatureClip,
} as const;

export interface LearnByScreen {
  title: string;
  body: string;
  clip: FeatureClip;
}

/**
 * Low-literacy design is a selling point (Jay, 2026-12-16: "we will have users that can't
 * read or write well"), so this section says plainly what we built for those learners.
 */
export const LEARN_BY_SEEING = {
  lede:
    'Not everyone on the floor reads well, and nobody should fail safety training because ' +
    'of it. Forge leads with photos, lets learners hear every question, and lets them show ' +
    'what they know by dragging a picture instead of writing an answer.',
  points: [
    'Photo drag-and-drop: sort the real bottle, glove or sign, not a word about it',
    'A Listen button on every activity and every question, in English or Spanish',
    'Picture questions in the final check, with photo answers where it helps',
    'Story lessons with a photo for every moment, where a wrong call rewinds the scene',
    'Big touch targets made for a finger on a phone or tablet',
  ],
  screens: [
    {
      title: 'Drag the photo, not the word.',
      body: 'Hospitality (coming soon): you have bleach in your hand. Which products are safe right after it, and which are never?',
      clip: {
        src: `${LEARN}/hosp-sort`,
        label:
          'Screen recording: a learner drags photos of cleaning products into "OK after bleach" and "Never with bleach", checks the answers and earns 25 XP',
        ratio: '500 / 728',
      },
    },
    {
      title: 'Every question can read itself out.',
      body: 'Picture questions with a Listen button, so a learner can hear the question and the answers before choosing.',
      clip: {
        src: `${LEARN}/hosp-quiz`,
        label:
          'Screen recording of a final check: a question with a DANGER label picture and a Listen button, then a question with a photo of a steward at a dish machine',
        ratio: '540 / 652',
      },
    },
    {
      title: 'Make the call. A wrong one rewinds.',
      body: 'Hazard Communication: Marco gets a new degreaser on the night shift. Learners make the calls he didn’t.',
      clip: {
        src: `${LEARN}/hz-shift`,
        label:
          'Screen recording of a story lesson: Marco holds a new jug, the learner chooses to read the label first, then to put on splash goggles and a face shield',
        ratio: '560 / 592',
      },
    },
    {
      title: 'Find it in the picture.',
      body: 'Hospitality Floor Patrol (coming soon): tap each spot in a hotel corridor, then mark it OK or report it.',
      clip: {
        src: `${LEARN}/hosp-floor`,
        label:
          'Screen recording of a photo hazard hunt: numbered spots in a hotel corridor, a puddle and a curled mat marked as defects, a taped cord marked OK',
        ratio: '620 / 502',
      },
    },
  ] satisfies readonly LearnByScreen[],
} as const;

/** The Hazard Communication spotlight, the newest released course. */
export const HAZCOM_SPOTLIGHT = {
  lede:
    'Ten lessons that start with one splash that didn’t have to happen. Learners read real ' +
    'labels and pictograms, dig through all 16 sections of a safety data sheet, and practice ' +
    'spills, gloves and the eyewash in 3D. A California add-on is ready for crews there.',
  points: [
    'Covers the training topics in 29 CFR 1910.1200(h), including what the 2024 update changes on labels',
    'Label Bench, Pictogram Blitz and SDS Explorer: hands-on, never a wall of text',
    '3D Chemical Storeroom, Glove Locker, Eyewash Drill and Spill Bay games',
    'A supervisor floor check at the end, so it isn’t only a screen',
    'California add-on covering the topics in 8 CCR 5194',
  ],
  slides: {
    src: `${LEARN}/hz-slides`,
    label:
      'Screen recording of a Hazard Communication lesson: narrated slides on the six parts of a shipping label with captions and the 29 CFR 1910.1200(f)(1) reference',
    ratio: '640 / 584',
  } satisfies FeatureClip,
  sort: {
    src: `${LEARN}/hz-sort`,
    label:
      'Screen recording of a Hazard Communication activity: a learner drags nine GHS pictograms into fire and pressure, harms your body, and harms wildlife, then checks the answers',
    ratio: '480 / 788',
  } satisfies FeatureClip,
} as const;
