/**
 * Privacy policy and terms of service text.
 *
 * DRAFT: written from what the platform actually does (docs/compliance.md), for
 * counsel to review. Keep `LEGAL_DRAFT` true until they sign it off; the pages
 * then say so at the top. When the data the platform collects changes, update the
 * privacy policy in the same pull request.
 */
export const LEGAL_DRAFT = true;
export const LEGAL_UPDATED = '2026-12-04';

export interface LegalSection {
  readonly heading: string;
  /** Paragraphs; a paragraph that is an array renders as a bulleted list. */
  readonly body: readonly (string | readonly string[])[];
}

export interface LegalDoc {
  readonly title: string;
  readonly description: string;
  readonly sections: readonly LegalSection[];
}

const COMPANY = 'Trainovation Technologies, LLC';

export const PRIVACY_POLICY: LegalDoc = {
  title: 'Privacy policy',
  description: 'What Soteria Forge collects about learners and staff, why, and your choices.',
  sections: [
    {
      heading: 'Who we are',
      body: [
        `Soteria Forge is a safety-training platform operated by ${COMPANY} ("we"). Most people use Soteria Forge because their employer or training provider (the "organization") signed them up. For that training data, the organization decides what is collected and why, and we process it on its behalf. For our public programs (for example OSHA 10 and 30 courses) and this website, we decide.`,
      ],
    },
    {
      heading: 'What we collect',
      body: [
        [
          'Account details: name, work email, or a username and a PIN (stored only as a hash) for people without email, your organization and your role.',
          'Training records: enrollments, lesson progress, knowledge-check and quiz answers, scores, completions, badges, points, and the crews and cohorts you belong to.',
          'Practical evaluations: when an evaluator records a hands-on evaluation (such as a forklift operator evaluation), the skills checked, the result and the evaluator’s notes.',
          'Live classes: when you joined and left, whether you raised your hand, and your answers to in-class polls and quizzes.',
          'Questions to the AI tutor, when your organization turns it on. They are stored under a pseudonym, with emails and phone numbers removed, and deleted after 90 days.',
          'Public program sign-ups: contact name, email, company name, phone number and the number of seats.',
          'Technical data: IP address, browser type and request logs, kept by our hosting provider for security and troubleshooting.',
        ],
      ],
    },
    {
      heading: 'How we use it',
      body: [
        [
          'To deliver training, track completion and issue certificates and verifiable badges.',
          'To give your organization the reports and records it needs, including records that workplace-safety rules require it to keep.',
          'To keep the platform secure: sign-in protection, rate limits and an audit log of administrative actions.',
          'To answer support requests and send account emails such as invitations and password resets.',
        ],
        'We do not sell personal data, show advertising, or use third-party tracking or analytics cookies.',
      ],
    },
    {
      heading: 'Cookies',
      body: [
        'We use one strictly necessary cookie that keeps you signed in. It is not used for tracking and cannot be turned off without signing out.',
      ],
    },
    {
      heading: 'Who we share it with',
      body: [
        'Your organization’s administrators and instructors see your training records. We use these service providers (subprocessors) to run the platform:',
        [
          'Railway Corporation: application hosting, database and file storage (United States).',
          'Our email delivery provider: invitations and password-reset emails.',
          'Zoom Video Communications: live classes, when your organization uses Zoom for them.',
          'Sentry (Functional Software, Inc.): error reports, sent without names or emails.',
        ],
        'If your organization connects an AI assistant to Soteria Forge to author courses, that assistant sees the course content it works on. We share data with authorities only when the law requires it.',
      ],
    },
    {
      heading: 'How long we keep it',
      body: [
        'Training records are kept while your organization uses Soteria Forge and as its record-keeping duties require. AI tutor questions are deleted after 90 days. Backups expire on a rolling schedule. When an organization leaves, we delete its data on request after providing an export.',
      ],
    },
    {
      heading: 'Your rights',
      body: [
        'You can ask for a copy of your data or ask us to delete it. If you trained through an organization, contact its administrator first; they can export your data, and we act on deletion requests they confirm. When we delete an account we remove your name, email, sign-in details, free-text answers and AI tutor questions. Records the law requires your employer to keep, such as operator evaluations, stay linked to an anonymous account.',
        'Depending on where you live (for example under the GDPR or California law) you may also have rights to correct your data, object to or restrict its use, and complain to a data-protection authority.',
      ],
    },
    {
      heading: 'Security',
      body: [
        'Data is encrypted in transit and at rest, each organization’s data is kept apart at the database level, passwords and PINs are stored only as hashes, and administrative actions are recorded in a tamper-resistant audit log.',
      ],
    },
    {
      heading: 'Children',
      body: [
        'Soteria Forge is meant for workers and is not directed at children under 16. We do not knowingly collect their data.',
      ],
    },
    {
      heading: 'Changes and contact',
      body: [
        'We will post changes here and update the date above; for significant changes we will also tell organizations directly.',
      ],
    },
  ],
};

export const TERMS_OF_SERVICE: LegalDoc = {
  title: 'Terms of service',
  description: 'The rules for using Soteria Forge.',
  sections: [
    {
      heading: 'The agreement',
      body: [
        `These terms are between you and ${COMPANY}. If your organization has a separate agreement with us, that agreement governs its use and these terms cover your individual use. By signing in you accept these terms.`,
      ],
    },
    {
      heading: 'Your account',
      body: [
        'Keep your password or PIN to yourself, and tell your administrator or us if you think someone else has used your account. You are responsible for what happens under your account.',
      ],
    },
    {
      heading: 'Acceptable use',
      body: [
        'Do not share course content outside your organization, try to get around security or access other people’s data, upload unlawful content, or use the platform to overload or disrupt the service.',
      ],
    },
    {
      heading: 'Training is not a substitute for supervision',
      body: [
        'Soteria Forge supports safety training; it does not replace site-specific training, hands-on evaluation by a qualified person, or the employer’s legal duties. AI tutor answers can be wrong: follow your site’s procedures and your supervisor.',
      ],
    },
    {
      heading: 'Content',
      body: [
        'Course content belongs to us, our licensors or your organization. Content your organization uploads stays theirs; they give us the rights we need to host and show it to their learners.',
      ],
    },
    {
      heading: 'Availability and changes',
      body: [
        'We work to keep the service available but do not promise it will be uninterrupted. We may change features; material changes to these terms will be posted here with a new date.',
      ],
    },
    {
      heading: 'Ending access',
      body: [
        'Your organization can remove your access. We may suspend accounts that break these terms or put the service or others at risk.',
      ],
    },
    {
      heading: 'Liability',
      body: [
        'To the extent the law allows, the service is provided as is, and we are not liable for indirect or consequential losses. Nothing here limits liability that cannot be limited by law.',
      ],
    },
  ],
};
