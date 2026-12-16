/**
 * Otis's built-in answers. Used for the suggestion chips, and whenever the live
 * model is off, busy or unreachable, so a visitor always gets a useful reply.
 */

export interface OtisAnswer {
  /** Lower-case words or phrases that pick this answer. */
  keys: readonly string[];
  reply: string;
  /** Optional follow-up link shown under the reply. */
  link?: { label: string; href: string };
  /** Recorded reply in the Otis voice: assets/site/otis/<audio>.mp3. */
  audio?: string;
}

export const OTIS_GREETING =
  "Hi, I'm Otis, the Soteria Forge guide. Ask me anything about the platform, or tap a question below.";
export const OTIS_GREETING_AUDIO = 'greeting';

export const OTIS_CHIPS: readonly string[] = [
  'How does the forklift simulator work?',
  'Does it work offline?',
  'What reports do auditors get?',
  'How does the 90-day trial work?',
  "I'm a student. Where do I log in?",
];

export const OTIS_ANSWERS: readonly OtisAnswer[] = [
  {
    keys: ['student', 'log in', 'login', 'sign in', 'signin', 'learner', 'password', 'pin'],
    reply:
      'Learners sign in on their company’s Forge site. Tap Student login at the top of the page, enter your company’s Forge address or 6-digit Tenant ID, and I’ll take you there. On a shared iPad, use your username and PIN.',
    link: { label: 'Go to Student login', href: '/login' },
    audio: 'student-login',
  },
  {
    keys: ['simulator', 'sim', 'forklift', '3d', 'drive', 'coach ray'],
    reply:
      'The forklift simulator runs right in the browser. Coach Ray walks the learner around the truck, then they do a pre-shift check, find the defect, tag it out and drive the route. Every step maps to the OSHA forklift standard, and the result lands in their training record.',
    link: { label: 'See the simulator', href: '/#immersive' },
    audio: 'simulator',
  },
  {
    keys: ['immersive', 'emerge', 'scene', 'hazard', 'presenter', 'tv', 'projector', 'join code'],
    reply:
      'Forge Immersive turns a lesson into a live scene. The instructor puts it on a TV or projector, the crew joins on their phones with a code, and everyone plays hazard hunts, inspections and quick challenges together. Scores and completions go straight into the training record.',
    link: { label: 'How Immersive works', href: '/#immersive-live' },
    audio: 'immersive',
  },
  {
    keys: ['offline', 'iphone', 'ipad', 'app', 'mobile', 'phone', 'wifi', 'wi-fi'],
    reply:
      'Yes. The Soteria Forge iPhone and iPad app saves lessons for offline use and syncs progress when it’s back online. Shared floor devices sign in with your company’s Tenant ID, then each worker uses a username and PIN.',
    audio: 'offline',
  },
  {
    keys: [
      'report',
      'audit',
      'auditor',
      'compliance',
      'competency',
      'pdf',
      'powerpoint',
      'pptx',
      'certificate',
    ],
    reply:
      'Admins can export a compliance and competency report as PDF or PowerPoint, broken down by position and supervisor, with quiz, simulator and knowledge-check results. Completion certificates are included.',
    link: { label: 'See reporting', href: '/#prove-it' },
    audio: 'reports',
  },
  {
    keys: [
      'matrix',
      'position',
      'role',
      'auto',
      'enroll',
      'reminder',
      'due',
      'recert',
      'refresher',
      'expire',
    ],
    reply:
      'The training matrix lists the courses each position needs. Assign someone a position and their courses enroll automatically, with reminders 7 days and 1 day before the due date and when it’s overdue. Refresher training is tracked too.',
    audio: 'matrix',
  },
  {
    keys: ['zoom', 'live class', 'instructor', 'webinar', 'virtual', 'classroom'],
    reply:
      'Live classes run in Forge Engage with Zoom built in, so instructors teach, poll and quiz without juggling tools. Attendance and results are recorded automatically.',
    audio: 'live-classes',
  },
  {
    keys: ['game', 'games', 'crew game', 'xp', 'badge', 'leaderboard', 'fun', 'hazard board'],
    reply:
      'Crew games like Hazard Board turn a safety talk into a team competition on everyone’s phones. Learners earn XP and badges, and there are streaks and leaderboards to keep them coming back.',
    audio: 'games',
  },
  {
    keys: ['ai', 'tutor', 'otis', 'question', 'chatbot', 'hallucinat'],
    reply:
      'Inside lessons, I answer learners’ questions using only your company’s approved course content, I show where the answer came from, and I say so when I’m not sure. Learners can type or talk to me.',
    audio: 'ai-tutor',
  },
  {
    keys: ['soc', 'security', 'secure', 'privacy', 'mfa', 'encrypt', 'data'],
    reply:
      'Soteria Forge is built to SOC 2 controls: multi-factor sign-in, audit logs, encryption, and row-level isolation between companies. We’re happy to walk your security team through it on a demo.',
    link: { label: 'Security details', href: '/#security' },
    audio: 'security',
  },
  {
    keys: [
      'trial',
      'free',
      '90',
      'ninety',
      'demo',
      'start',
      'try',
      'sign up',
      'signup',
      'register',
    ],
    reply:
      'Book a live demo with the form on this page. After the demo your team gets a free 90-day trial with full access and setup help. Sign-ups go through our team, so there’s nothing to install today.',
    link: { label: 'Book a demo', href: '/demo' },
    audio: 'trial',
  },
  {
    keys: ['price', 'pricing', 'cost', 'how much', 'quote', 'license'],
    reply:
      'Pricing depends on team size and what you need, so we cover it on the demo. Book one and we’ll put together a quote with your free 90-day trial.',
    link: { label: 'Book a demo', href: '/demo' },
    audio: 'pricing',
  },
  {
    keys: ['course', 'builder', 'scorm', 'library', 'create', 'author', 'content'],
    reply:
      'Your team can build courses in the browser: slides with narration and video, quizzes, sorting and drag-and-drop activities. You can import SCORM packages and start from our safety library.',
    audio: 'course-builder',
  },
  {
    keys: ['who', 'trainovations', 'company', 'las vegas', 'about'],
    reply:
      'Soteria Forge is made in Las Vegas by Trainovations, a safety-training company. We built it for crews who work on their feet, not at desks.',
    audio: 'about',
  },
];

export const OTIS_FALLBACK: OtisAnswer = {
  keys: [],
  reply:
    "Good question. I don't have that one handy, but our team does. Book a quick demo and they'll answer it on your use case.",
  link: { label: 'Book a demo', href: '/demo' },
  audio: 'fallback',
};

/** The best built-in answer for a question (most matching keys wins). */
export function builtInAnswer(question: string): OtisAnswer {
  const q = ` ${question.toLowerCase().replace(/[^a-z0-9' -]/g, ' ')} `;
  let best: OtisAnswer = OTIS_FALLBACK;
  let bestScore = 0;
  for (const answer of OTIS_ANSWERS) {
    const score = answer.keys.reduce(
      (n, key) => (q.includes(key.length <= 3 ? ` ${key} ` : key) ? n + key.length : n),
      0,
    );
    if (score > bestScore) {
      best = answer;
      bestScore = score;
    }
  }
  return best;
}
