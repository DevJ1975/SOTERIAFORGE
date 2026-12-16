/*
 * The safety wording on the Ideas board, kept in one file so a safety professional can
 * review it in one place. Checked with the CSP safety content review on 2026-12-16
 * (findings in docs/ideas-board.md, "Safety wording").
 *
 * Why it exists: a worker who spots a hazard might post it on the board and walk away,
 * believing they've reported it. Admins read the board when they get to it, so an
 * urgent hazard needs a person, right now. The callout shows whenever "Safety at my
 * site" is picked, before they post, and the short reminder shows on every safety idea.
 *
 * Review notes that shaped the words (don't undo them without another review):
 * - The emergency line comes first: someone reading top-down with a person hurt must
 *   hit "call 911" before anything else.
 * - "Say stop" covers the about-to-happen case, before "tell your supervisor".
 * - "Warn people, stay out of danger yourself" replaced "keep people away until it is
 *   handled", which could keep a worker standing next to a leak or a fire.
 * - We don't promise an email to admins (it can be switched off, and email can fail);
 *   we say plainly that the board is not read right away.
 * - The reporting-rights line states the law (OSH Act section 11(c)), not a promise
 *   about what the company will do. Have counsel look at it for state-plan wording.
 */

export interface SafetyCallout {
  title: string;
  points: readonly string[];
  footer: string;
}

export const SAFETY_CALLOUT: SafetyCallout = {
  title: 'Could someone get hurt right now? Don’t wait for the board.',
  points: [
    'Someone hurt, a fire or a chemical leak: call 911 or your site’s emergency number first.',
    'If someone is about to get hurt, say stop. Then tell your supervisor or lead in person or by phone right away.',
    'Warn people nearby. Stay out of danger yourself.',
  ],
  footer:
    'This board is for ideas that make work safer over time. Admins read it, but not always right away. OSHA rules protect your right to report a hazard.',
};

/** Short version under a safety idea on the board and on its page. */
export const SAFETY_REMINDER =
  'Hazard right now? Tell your supervisor now. This board is not an emergency report.';

/** What "Post anonymously" means, said plainly on the form. */
export const ANONYMOUS_HELP =
  'Your name won’t show anywhere in the app: not to coworkers, not to your company’s admins. Soteria Forge privately keeps a link to you so you can find it under My ideas and get updates by email (if you have one on file). Anonymous ideas don’t earn XP. If you write details only you would know, people may still guess who wrote it.';
