/** Content for the public Support page. Keep answers true to the product. */

export const SUPPORT_EMAIL = 'support@soteriaforge.online';

export interface HelpTopic {
  title: string;
  points: readonly string[];
}

export interface HelpGroup {
  id: string;
  audience: string;
  intro: string;
  topics: readonly HelpTopic[];
}

export const HELP_GROUPS: readonly HelpGroup[] = [
  {
    id: 'learners',
    audience: 'Learners',
    intro: 'Signing in, taking lessons and getting your certificate.',
    topics: [
      {
        title: 'Signing in',
        points: [
          'Use Student login at the top of this site and enter your company’s Forge address or 6-digit Tenant ID.',
          'On a shared iPad or phone at work, open the Soteria Forge app, enter the Tenant ID, then your username and PIN.',
          'Forgot your PIN? Your supervisor or training admin can reset it.',
        ],
      },
      {
        title: 'Lessons and the simulator',
        points: [
          'Your assigned courses are on your home screen, with due dates.',
          'The forklift simulator runs in the browser with keyboard or touch controls. If it can’t run on your device, a slide version covers the same steps.',
          'Stuck on a lesson? Ask Otis inside the lesson. He answers from your company’s course.',
        ],
      },
      {
        title: 'Offline and certificates',
        points: [
          'In the iPhone and iPad app, saved lessons work without Wi-Fi and sync when you’re back online.',
          'When you finish a course, your certificate of completion is in your training record.',
        ],
      },
    ],
  },
  {
    id: 'admins',
    audience: 'Training admins',
    intro: 'People, courses, live classes and reports.',
    topics: [
      {
        title: 'People and positions',
        points: [
          'Add learners one at a time or invite them in bulk, and give each one a position.',
          'The training matrix enrolls people in the courses their position needs, with reminders before and after the due date.',
          'Set up shared floor devices with your Tenant ID and give workers a username and PIN.',
        ],
      },
      {
        title: 'Courses and live classes',
        points: [
          'Build slide courses with narration, video, quizzes and activities, or import SCORM packages.',
          'Run live classes in Forge Engage with Zoom built in, or put a Forge Immersive scene on the training-room TV.',
        ],
      },
      {
        title: 'Reports and audits',
        points: [
          'Export compliance and competency reports as PDF or PowerPoint, by position and supervisor.',
          'Every sensitive change is in the audit log, with who and when.',
        ],
      },
    ],
  },
];

export interface Faq {
  q: string;
  a: string;
}

export const SUPPORT_FAQ: readonly Faq[] = [
  {
    q: 'Where do I log in?',
    a: 'Learners sign in on their company’s own Forge site. Use Student login on this site and enter your company’s Forge address or 6-digit Tenant ID. Admins use the admin site link from their welcome email.',
  },
  {
    q: 'I forgot my password or PIN.',
    a: 'Use “Forgot password” on your company’s sign-in page to get a reset email. PINs on shared devices are reset by your supervisor or training admin.',
  },
  {
    q: 'What is a Tenant ID?',
    a: 'It’s your company’s 6-digit number in Soteria Forge. Shared iPads and phones use it to find your company before each worker signs in. Your training admin has it.',
  },
  {
    q: 'Does the app work without Wi-Fi?',
    a: 'Yes. The iPhone and iPad app saves lessons for offline use and syncs progress, quizzes and completions when the device is back online.',
  },
  {
    q: 'Which browsers and devices are supported?',
    a: 'Current versions of Chrome, Edge, Safari and Firefox on computers, plus the Soteria Forge app on iPhone and iPad. The simulator works best on a laptop or tablet.',
  },
  {
    q: 'How do I get my certificate?',
    a: 'Finish every lesson and pass any quiz in the course. Your certificate of completion appears in your training record, and your admin can download it too.',
  },
  {
    q: 'How do I start a trial for my team?',
    a: 'Book a live demo. After the demo your team gets a free 90-day trial with full access and setup help.',
  },
  {
    q: 'How fast will support reply?',
    a: 'We answer support requests within one business day, usually sooner. For anything urgent on the floor, include your company name and a phone number.',
  },
];

export const SUPPORT_TOPICS = [
  'Signing in',
  'A lesson or the simulator',
  'iPhone or iPad app',
  'Live class or Zoom',
  'Reports or certificates',
  'Billing or my plan',
  'Something else',
] as const;

export const SUPPORT_ROLES = ['Learner', 'Supervisor or instructor', 'Training admin'] as const;
