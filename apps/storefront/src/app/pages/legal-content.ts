/**
 * Terms of service, privacy policy, data processing agreement (DPA) and
 * subprocessor list for soteriaforge.online.
 *
 * DRAFT: written from what the platform actually does (docs/compliance/,
 * docs/compliance/subprocessors.md), for counsel to review. Keep `LEGAL_DRAFT`
 * true until a lawyer signs them off; every page then says so at the top.
 * When the data the platform collects, or a vendor it uses, changes, update
 * these texts and docs/compliance/subprocessors.md in the same pull request.
 * `node scripts/legal-to-markdown.mjs` writes the same text to
 * docs/legal/*.md for redlining.
 */
export const LEGAL_DRAFT = true;
export const LEGAL_UPDATED = '2026-12-10';

/** Where privacy, data and legal requests go. Not the sales address. */
export const LEGAL_CONTACT = 'support@soteriaforge.online';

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

export type LegalDocKey = 'terms' | 'privacy' | 'dpa' | 'subprocessors';

// Confirm the exact registered name and state of formation before sign-off.
const COMPANY = 'Trainovation Technologies, LLC';
const SERVICE = 'Soteria Forge';

/** Subprocessors, shared by the privacy policy, the DPA and the /subprocessors page. */
export const SUBPROCESSORS: readonly {
  readonly name: string;
  readonly purpose: string;
  readonly data: string;
  readonly location: string;
}[] = [
  {
    name: 'Newfold Digital, Inc. (Bluehost)',
    purpose: 'Server hosting: application, database, file storage and backups',
    data: 'All customer data',
    location: 'United States',
  },
  {
    name: 'Backblaze, Inc. (B2)',
    purpose: 'Off-site copies of our backups, encrypted before they leave our server',
    data: 'Encrypted backups of all customer data; Backblaze does not hold the key',
    location: 'United States',
  },
  {
    name: 'Railway Corporation',
    purpose: 'Application hosting while we finish moving to our own server',
    data: 'All customer data',
    location: 'United States',
  },
  {
    name: 'HighLevel, Inc. (GoHighLevel)',
    purpose:
      'Customer relationship management for demo, contact and support requests, purchases, and sending account emails',
    data: 'Name, email, phone and company of people who contact us or buy; name and email of people we email',
    location: 'United States',
  },
  {
    name: 'Stripe, Inc.',
    purpose: 'Card payments for purchases made through our checkout',
    data: 'Buyer name, email, billing details and card data (we never see full card numbers)',
    location: 'United States',
  },
  {
    name: 'Vercel, Inc. (AI Gateway)',
    purpose: 'Routes AI tutor and website assistant questions to the AI model provider',
    data: 'The question, relevant course text and recent conversation; no names or emails',
    location: 'United States',
  },
  {
    name: 'DeepInfra, Inc.',
    purpose: 'Runs the AI language model behind the tutor, reached through Vercel AI Gateway',
    data: 'Same as Vercel AI Gateway; not used to train models',
    location: 'United States',
  },
  {
    name: 'ElevenLabs, Inc.',
    purpose: 'Text-to-speech for the Otis assistant on our website',
    data: 'The text of Otis’s replies; no names or emails',
    location: 'United States',
  },
  {
    name: 'Zoom Communications, Inc.',
    purpose: 'Live classes, when the organization uses Zoom for them',
    data: 'Attendee display names, audio and video',
    location: 'United States',
  },
  {
    name: 'Functional Software, Inc. (Sentry)',
    purpose: 'Error monitoring',
    data: 'Technical error details, with names, emails and request bodies removed',
    location: 'United States',
  },
  {
    name: 'ImprovMX',
    purpose: 'Forwards email sent to our support and sales addresses',
    data: 'Content of emails you send us',
    location: 'United States and European Union',
  },
];

export const PRIVACY_POLICY: LegalDoc = {
  title: 'Privacy policy',
  description:
    'What Soteria Forge collects about learners, admins and visitors, why, and your choices.',
  sections: [
    {
      heading: 'Who we are',
      body: [
        `${SERVICE} is a safety-training platform operated by ${COMPANY} ("we", "us"), based in Las Vegas, Nevada, USA.`,
        `Most people use ${SERVICE} because their employer or training provider (the "organization") signed them up. For that training data the organization decides what is collected and why (it is the "controller"), and we process it for them under our data processing agreement. For our own public programs, purchases made directly from us, and this website, we are the controller.`,
      ],
    },
    {
      heading: 'What we collect',
      body: [
        [
          'Account details: name, work email, or a username and PIN (stored only as a hash) for people without email; organization, role, job position and, if you add one, a profile photo or avatar.',
          'Training records: enrollments, lesson progress, quiz and knowledge-check answers, scores, simulator results, completions, certificates, badges, points, and the crews and cohorts you belong to.',
          'Practical evaluations: when an evaluator records a hands-on evaluation (such as a forklift operator evaluation), the skills checked, the result and the evaluator’s notes.',
          'Live classes: when you joined and left, whether you raised your hand, and your answers to in-class polls, votes and games.',
          'AI tutor questions (Otis), when your organization turns the tutor on: the question and answer, stored under a pseudonym with emails and phone numbers removed, and deleted after 90 days.',
          'Website assistant questions you type to Otis on this website, and any details you put in our demo, contact or support forms (name, email, phone, company, team size, message).',
          'Purchases: the buyer’s name, email and billing details. Card payments are handled by Stripe; we never see or store full card numbers.',
          'Technical data: IP address, device and browser type, and request logs, used for security and troubleshooting.',
        ],
      ],
    },
    {
      heading: 'How we use it',
      body: [
        [
          'To deliver training, track completion and issue certificates and verifiable badges.',
          'To give your organization the reports and records it needs, including records that workplace-safety rules require it to keep.',
          'To answer questions through the AI tutor, using your organization’s approved course material.',
          'To keep the platform secure: sign-in protection, multi-factor sign-in for administrators, rate limits and an audit log of administrative actions.',
          'To send account emails such as invitations, reminders, password resets and certificates.',
          'To reply to demo, contact and support requests, and to process purchases. If you tick the marketing box on one of our forms, to send you news about our products; you can unsubscribe at any time.',
        ],
        'We do not sell or share personal data for advertising, we do not show ads, and we do not use third-party tracking or analytics cookies.',
      ],
    },
    {
      heading: 'AI features',
      body: [
        'The AI tutor and the website assistant send your question, the relevant course text and the recent conversation to an AI model through Vercel AI Gateway. Names and emails are not sent. Our account is set so that model providers may not use these prompts to train their models.',
        'If you speak to Otis instead of typing, your browser or device turns your speech into text. Depending on your browser this may be done by its maker (for example Apple or Google) under their own privacy terms. We receive only the text.',
        'AI answers can be wrong. They do not replace your site’s procedures or your supervisor.',
      ],
    },
    {
      heading: 'Cookies and storage on your device',
      body: [
        'We use one strictly necessary cookie that keeps you signed in. The apps also keep some data on your device, such as your language and sound settings and training progress saved while you are offline, so it can sync when you reconnect. None of this is used for tracking.',
      ],
    },
    {
      heading: 'Who we share it with',
      body: [
        'Your organization’s administrators, instructors and evaluators see your training records. We use the service providers (subprocessors) listed on our subprocessors page to run the platform, and we hold each to written data-protection terms. We share data with authorities only when the law requires it, and with a buyer of our business only under the same promises as this policy.',
      ],
    },
    {
      heading: 'Where your data is stored',
      body: [
        `${SERVICE} is hosted in the United States. If you use it from outside the United States, your data is transferred there. Where the law requires it, we use recognized safeguards such as the European Commission’s standard contractual clauses.`,
      ],
    },
    {
      heading: 'How long we keep it',
      body: [
        [
          'Training records: while your organization uses Soteria Forge and as its record-keeping duties require. When an organization leaves, we delete its data 30 days after the end of its contract, after offering an export.',
          'AI tutor conversations: 90 days.',
          'Demo, contact and support requests: as long as we have a business relationship with you, or until you ask us to delete them.',
          'Backups: daily backups for 35 days and monthly backups for 13 months, encrypted and stored on our server and off-site, then they expire.',
          'Server logs: 30 days, or 90 days for security events.',
        ],
      ],
    },
    {
      heading: 'Your rights',
      body: [
        'You can ask for a copy of your data, ask us to correct it, or ask us to delete it. If you trained through an organization, contact its administrator first: they can export or correct your records, and we act on deletion requests they confirm. When we delete an account we remove your name, email, sign-in details, free-text answers and AI tutor questions, and the matching contact in our email system. Records the law requires your employer to keep, such as operator evaluations, stay linked to an anonymous account.',
        'Depending on where you live (for example under the GDPR, UK GDPR, or California and other US state privacy laws) you may also have the right to object to or restrict how we use your data, to receive it in a portable format, and to complain to a data-protection authority. We will not treat you differently for using these rights. We answer requests within 30 days.',
      ],
    },
    {
      heading: 'Security',
      body: [
        'Data is encrypted in transit and at rest. Each organization’s data is kept apart at the database level. Passwords and PINs are stored only as hashes, administrators sign in with a second factor, idle sessions sign out, and administrative actions are recorded in a tamper-resistant audit log. Our controls follow the SOC 2 framework. If a breach affects your data, we will tell your organization, or you, as the law requires.',
      ],
    },
    {
      heading: 'Children',
      body: [
        `${SERVICE} is meant for workers and is not directed at children under 16. We do not knowingly collect their data; if you think we have, contact us and we will delete it.`,
      ],
    },
    {
      heading: 'Language',
      body: [
        'Courses are available in English and Spanish. This policy is published in English; if we publish a translation and the two differ, the English version applies.',
      ],
    },
    {
      heading: 'Changes',
      body: [
        'We will post changes here and update the date above. For significant changes we will also tell organizations directly before they take effect.',
      ],
    },
  ],
};

export const TERMS_OF_SERVICE: LegalDoc = {
  title: 'Terms of service',
  description: 'The agreement for organizations and people who use Soteria Forge.',
  sections: [
    {
      heading: '1. The agreement',
      body: [
        `These terms are between ${COMPANY} ("we", "us") and the organization that subscribes to ${SERVICE} (the "customer"), and they also set the rules for every person who uses it (a "user"). If the customer has signed a separate order form or agreement with us, that document wins where it differs from these terms.`,
        'By signing an order, starting a trial, or signing in, you accept these terms. If you accept for an organization, you confirm you are allowed to bind it.',
      ],
    },
    {
      heading: '2. Beta and trials',
      body: [
        `${SERVICE} is in beta. Beta and trial access is free unless an order says otherwise, may change or end at any time, and is provided without any service commitment. At the end of a trial, the customer’s data stays available for export for 30 days unless the customer subscribes.`,
      ],
    },
    {
      heading: '3. Accounts',
      body: [
        'The customer decides who gets an account and is responsible for its users following these terms. Users must keep passwords, PINs and second factors to themselves and tell their administrator or us if they think someone else has used their account. Seats are for named people and may not be shared, though a seat can be moved to a new person when someone leaves.',
      ],
    },
    {
      heading: '4. Fees and payment',
      body: [
        'Fees, seat counts and the subscription term are set in the order, invoice or checkout page. Invoices are due within 30 days unless they say otherwise. Subscriptions renew for the same term unless either side gives notice before the renewal date. Fees exclude taxes, which the customer pays where they apply. Refunds are handled case by case; contact us.',
      ],
    },
    {
      heading: '5. Customer data',
      body: [
        'The customer owns the data it and its users put into Soteria Forge, including training records and uploaded content ("customer data"). We use customer data only to provide, secure and support the service, as described in our data processing agreement, which forms part of these terms. We do not use customer data to train AI models.',
        'The customer is responsible for having the right to give us customer data and for telling its users how their data is used.',
      ],
    },
    {
      heading: '6. Acceptable use',
      body: [
        [
          'Do not share course content outside your organization unless your license allows it.',
          'Do not try to get around security, access other people’s data, or probe, scan or load-test the service without our written permission.',
          'Do not upload unlawful, infringing or harmful content, or malware.',
          'Do not copy, resell or reverse engineer the service, or use it to build a competing product.',
          'Do not use automated tools to take courses or complete assessments on someone else’s behalf.',
        ],
      ],
    },
    {
      heading: '7. Safety training is not a substitute for supervision',
      body: [
        `${SERVICE} supports safety training. It does not replace site-specific training, hands-on evaluation by a qualified person, or the employer’s legal duties, for example OSHA’s requirement that employers evaluate and certify powered industrial truck operators. Simulators, games and quizzes are learning aids, not a license to operate equipment. The customer remains responsible for deciding who is qualified to do a job.`,
        'AI tutor answers are generated automatically and can be wrong or incomplete. Follow your site’s procedures, the equipment manufacturer’s instructions, and your supervisor.',
      ],
    },
    {
      heading: '8. Certificates and records',
      body: [
        'Certificates and badges show that a user completed training in Soteria Forge on a given date. They do not certify that anyone is competent to perform work. The customer is responsible for keeping the records the law requires; exports are available at any time.',
      ],
    },
    {
      heading: '9. Our content and intellectual property',
      body: [
        'The service, its software and our course content belong to us or our licensors. We give the customer a non-exclusive, non-transferable right to use them during the subscription for its own workforce training. Content the customer uploads stays the customer’s; the customer gives us the rights we need to host it and show it to its users. If you send us suggestions, we may use them without obligation.',
      ],
    },
    {
      heading: '10. Third-party services',
      body: [
        'Some features connect to services we do not control, such as Zoom for live classes or an AI assistant the customer connects to author courses. Their own terms apply, and we are not responsible for them.',
      ],
    },
    {
      heading: '11. Confidentiality',
      body: [
        'Each side will keep the other’s non-public information confidential, use it only for this agreement, and protect it with reasonable care. This does not cover information that is public, already known, independently developed, or that the law requires a side to disclose.',
      ],
    },
    {
      heading: '12. Availability, support and changes',
      body: [
        'We work to keep the service available and secure, and we provide support by email at the address below. We do not promise the service will be uninterrupted or error-free. We may improve and change features; we will not materially reduce the core training, reporting or export features during a paid term. We will post material changes to these terms here with a new date and tell customers at least 30 days before they take effect.',
      ],
    },
    {
      heading: '13. Suspension and termination',
      body: [
        'The customer can remove a user’s access at any time. We may suspend an account that breaks these terms or puts the service or others at risk, and will tell the customer when we can. Either side may end the agreement if the other materially breaches it and does not fix the breach within 30 days of notice. When the agreement ends, the customer can export its data for 30 days, after which we delete it as described in the data processing agreement.',
      ],
    },
    {
      heading: '14. Warranties',
      body: [
        'Each side confirms it has the right to enter this agreement. Except as stated in these terms, the service is provided "as is" and we make no other warranties, including implied warranties of merchantability, fitness for a particular purpose or non-infringement, to the extent the law allows.',
      ],
    },
    {
      heading: '15. Liability',
      body: [
        'To the extent the law allows: neither side is liable for indirect, incidental, special, consequential or punitive damages, or lost profits, revenue or data; and each side’s total liability under this agreement is limited to the fees the customer paid us in the 12 months before the claim (or $100 if none). These limits do not apply to a customer’s payment obligations, a breach of confidentiality, either side’s indemnity obligations, or liability that cannot be limited by law.',
      ],
    },
    {
      heading: '16. Indemnity',
      body: [
        'We will defend the customer against a third-party claim that the service, as we provide it, infringes their intellectual property, and pay the resulting damages. The customer will defend us against a third-party claim arising from customer data or from the customer’s use of the service in breach of these terms. The defended side must notify the other promptly and let it control the defense.',
      ],
    },
    {
      heading: '17. General',
      body: [
        'These terms are governed by the laws of the State of Nevada, USA, and disputes go to the state or federal courts in Clark County, Nevada. Neither side may assign this agreement without the other’s consent, except to a buyer of its business. Neither side is responsible for delays caused by events beyond its reasonable control. If any part is unenforceable, the rest still applies. These terms, the order and the data processing agreement are the whole agreement on this subject. If we publish a translation and it differs from the English version, the English version applies.',
      ],
    },
  ],
};

export const DATA_PROCESSING_AGREEMENT: LegalDoc = {
  title: 'Data processing agreement',
  description:
    'How Trainovation Technologies processes personal data for organizations that use Soteria Forge.',
  sections: [
    {
      heading: '1. Scope',
      body: [
        `This data processing agreement ("DPA") is part of the terms of service, or other agreement, between ${COMPANY} ("processor", "we") and the customer organization ("customer"). It applies to personal data that we process for the customer when providing ${SERVICE} ("customer personal data"). If this DPA and the agreement conflict about personal data, this DPA wins. A countersigned copy is available on request.`,
      ],
    },
    {
      heading: '2. Roles',
      body: [
        'The customer is the controller (or a processor acting for its own client) and we are its processor or service provider. Each side follows the data-protection laws that apply to it, including, where relevant, the GDPR, UK GDPR, the California Consumer Privacy Act (CCPA) and other US state privacy laws.',
      ],
    },
    {
      heading: '3. Instructions',
      body: [
        'We process customer personal data only on the customer’s documented instructions: the agreement, this DPA, and the customer’s use and configuration of the service. We will tell the customer if we believe an instruction breaks the law. We do not sell or share customer personal data, use it for targeted advertising, combine it with other data except as needed to provide the service, or use it to train AI models.',
      ],
    },
    {
      heading: '4. Our people',
      body: [
        'Everyone we allow to access customer personal data is bound by confidentiality, is trained on our security policies, and gets only the access their job needs. Access is reviewed regularly.',
      ],
    },
    {
      heading: '5. Security',
      body: [
        'We maintain the technical and organizational measures in Annex 2 and may improve them over time, but will not materially weaken them during the agreement.',
      ],
    },
    {
      heading: '6. Subprocessors',
      body: [
        'The customer authorizes the subprocessors listed on our subprocessors page. We bind each to data-protection terms at least as protective as this DPA and remain responsible for them. We will give at least 30 days’ notice (by email to the customer’s admin contact and on the subprocessors page) before adding or replacing one. If the customer objects on reasonable data-protection grounds and we cannot resolve it, the customer may end the affected service and receive a refund of prepaid fees for the unused term.',
      ],
    },
    {
      heading: '7. Helping the customer',
      body: [
        'Administrators can export, correct and delete learner records in the service. Where they cannot, we will help the customer answer requests from individuals, and pass on any request we receive directly. We will also give reasonable help with data-protection impact assessments and with consultations with regulators.',
      ],
    },
    {
      heading: '8. Security incidents',
      body: [
        'We will notify the customer without undue delay, and within 72 hours, after becoming aware of a breach of security leading to accidental or unlawful destruction, loss, alteration, unauthorized disclosure of, or access to customer personal data. The notice will describe what happened, the data and people affected, likely consequences and what we are doing about it, and we will update it as we learn more.',
      ],
    },
    {
      heading: '9. Return and deletion',
      body: [
        'Administrators can export customer data at any time. When the agreement ends, we keep customer personal data for 30 days so the customer can export it, then delete it from live systems. Copies in encrypted backups expire within 13 months. We may keep data longer only where the law requires it, and then only for that purpose.',
      ],
    },
    {
      heading: '10. Audits',
      body: [
        'Our security program is built to SOC 2 controls. On request, once a year, we will answer the customer’s reasonable security questionnaire and share our policies and, once available, our independent audit report under confidentiality. If those are not enough to show compliance, or a regulator requires it, the customer may audit us, at its own cost, with 30 days’ notice, during business hours and in a way that protects other customers’ data.',
      ],
    },
    {
      heading: '11. International transfers',
      body: [
        'Customer personal data is stored and processed in the United States. Where data-protection law requires a transfer mechanism, the European Commission’s Standard Contractual Clauses (Module 2, controller to processor, or Module 3, processor to processor) and, for UK data, the UK International Data Transfer Addendum are incorporated into this DPA, with the annexes below as their appendices, Irish law and courts for the Clauses, and the optional clauses left out.',
      ],
    },
    {
      heading: 'Annex 1: Details of the processing',
      body: [
        [
          'Subject matter and duration: providing Soteria Forge for the term of the agreement, plus the 30-day export period.',
          'Purpose: online and live safety training, assessment, simulation, certification, reporting and support.',
          'People: the customer’s employees, contractors, learners, instructors, evaluators and administrators.',
          'Data: name, work email or username, organization, role and position, profile photo or avatar, training progress, answers, scores, evaluations and certificates, live-class participation, AI tutor questions, and technical and audit logs.',
          'Sensitive data: none is required. Customers should not put health or other special-category data into free-text fields.',
          'Frequency: continuous, while the customer uses the service.',
        ],
      ],
    },
    {
      heading: 'Annex 2: Security measures',
      body: [
        [
          'Encryption of data in transit (TLS) and at rest; sensitive secrets such as second-factor seeds are encrypted at field level.',
          'Each customer’s data is separated at the database level (row-level security), not just in application code.',
          'Passwords and PINs stored only as salted hashes; minimum password length; rate limits on sign-in, reset and second-factor attempts.',
          'Multi-factor authentication required for administrators; idle sign-out, session limits and "sign out everywhere".',
          'Tamper-resistant audit log of administrative actions, and periodic access reviews with recorded sign-off.',
          'Hardened servers: key-only remote access, firewall, automatic security updates and intrusion blocking.',
          'Encrypted daily backups kept 35 days and monthly backups kept 13 months, with an off-site copy and a weekly automated restore test; documented business-continuity and disaster-recovery plan.',
          'Error reports scrubbed of names, emails and request bodies; AI tutor logs pseudonymized and deleted after 90 days.',
          'Written security policies covering access control, change management, incident response, vendor management and data retention, reviewed at least yearly.',
        ],
      ],
    },
    {
      heading: 'Annex 3: Subprocessors',
      body: ['The current list is on our subprocessors page and forms part of this DPA.'],
    },
  ],
};

export const SUBPROCESSOR_PAGE: LegalDoc = {
  title: 'Subprocessors',
  description: 'The service providers that process personal data for Soteria Forge.',
  sections: [
    {
      heading: 'Current subprocessors',
      body: [
        'These companies help us run Soteria Forge and may process personal data for our customers. Each is bound by data-protection terms. We give customers at least 30 days’ notice before adding or replacing one.',
        SUBPROCESSORS.map(
          (s) => `${s.name}: ${s.purpose}. Data: ${s.data}. Location: ${s.location}.`,
        ),
      ],
    },
  ],
};

export const LEGAL_DOCS: Readonly<Record<LegalDocKey, LegalDoc>> = {
  terms: TERMS_OF_SERVICE,
  privacy: PRIVACY_POLICY,
  dpa: DATA_PROCESSING_AGREEMENT,
  subprocessors: SUBPROCESSOR_PAGE,
};

/** Links shown under every legal page, so readers can move between them. */
export const LEGAL_LINKS: readonly { readonly key: LegalDocKey; readonly label: string }[] = [
  { key: 'terms', label: 'Terms of service' },
  { key: 'privacy', label: 'Privacy policy' },
  { key: 'dpa', label: 'Data processing agreement' },
  { key: 'subprocessors', label: 'Subprocessors' },
];
