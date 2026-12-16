# Report a problem

Any signed-in learner or company admin can report a problem from the page they are on.
The report becomes a support ticket that already knows **where** it came from, and the
support desk is emailed the moment it is sent, with a link straight back to that spot.

## For learners

1. Tap the **Report** flag in the top bar (on a phone, the flag on its own). In a
   lesson you can also tap **Report a problem** under "Something wrong on this page?".
   In the iPhone/iPad app, tap the flag at the top of a lesson or a sim.
2. Tap the picture that fits:
   - **The answer is wrong** (a quiz or slide question marks the wrong answer)
   - **Words are wrong** (a typo, a wrong word, hard to read)
   - **Video or sound won't play**
   - **Stuck, can't go on** (Next won't work, a sim won't load)
   - **The page looks broken**
   - **Something else**
3. Typing more is optional. Tick **It stops my work or my training** if it does.
4. Tap **Send report**. You get a report number that starts with your company's
   Tenant ID. Answers arrive on it under **Support**, like any ticket.

The sheet follows the page language (English or Spanish), and the **Listen** button
reads the instructions out loud.

![The Report a problem sheet on a lesson](images/report-a-problem/2-sheet.png)

![The same sheet in Spanish on a phone](images/report-a-problem/4-phone-es.png)

## What is sent automatically

Nobody has to explain where they were. The app sends:

| What                                                               | Where it comes from                                                                        |
| ------------------------------------------------------------------ | ------------------------------------------------------------------------------------------ |
| The page path (never the query string: it can hold sign-in tokens) | the browser                                                                                |
| Course and lesson                                                  | the lesson page; the **server** looks up their titles and the course's **content version** |
| Slide number (of how many)                                         | the slide player                                                                           |
| Question number and text                                           | the one-at-a-time knowledge check                                                          |
| Game or activity name                                              | the game lesson                                                                            |
| Latest sim run (and the sim's build version once sims report it)   | the **server**, from the learner's last launch of that sim                                 |
| Screen size, language, online or offline, browser or app version   | the device                                                                                 |

Pages opt in by marking elements with `data-report-ctx` and `data-report-*`
attributes (see `libs/tenant/src/lib/report-context.ts`). A new player or page gets
the same treatment by adding those attributes; nothing else needs to change.

## For support (Soteria Forge desk and company admins)

- An email goes to `FORGE_SUPPORT_NOTIFY_EMAIL` (and to the company's admins when
  `FORGE_SUPPORT_NOTIFY_TENANT_ADMINS` is on) as soon as the report is sent. It lists
  the course with its content version, the lesson, slide or question, the device,
  and a **Go to the spot** link.
- In the console or admin app the ticket is in the **Support** inbox. Its subject
  reads like a to-do: `Problem: The answer is wrong · Forklift Basics · Pre-use
inspection · slide 7 of 12`. Opening it shows every captured fact and a **Go to the
  spot** button. For slide lessons the link opens the lesson on that slide
  (`?slide=7`).
- Answer on the ticket as usual; the learner sees the reply under Support.

## API

`POST /api/support/problems` with `{reason, note?, blocking?, context}`. Reasons:
`wrong_answer`, `words`, `media`, `stuck`, `broken`, `other`. Unknown context keys are
dropped; a course or lesson id from another company is ignored. See
`backend/apps/support/problems.py`.
