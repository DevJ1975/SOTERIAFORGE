# Arcade carousel and the December 2026 badges

How the Forge Arcade's featured-cabinets carousel works, the 14 new badges, and what
to do after deploying. Screenshots are in `docs/arcade-badges/`.

## 1. The arcade carousel (learner app, `/arcade`)

![Arcade carousel on desktop](arcade-badges/1-arcade-carousel-desktop.jpg)

At the top of the Arcade a banner cycles through the cabinets, like an arcade's attract
mode. Each slide shows the key art, the category, the title, your best score this season
(or `---` if you haven't played), a **Play** button (**Press start** for the daily
challenge) and **High scores**, which opens that cabinet's board further down the page.

**What it shows, in order:** today's daily challenge, then ranked cabinets you haven't
played this season, then ranked ones you have, then practice rounds. At most 8 slides;
every cabinet is still listed in **Cabinets** below it.

**How it moves:**

- A new slide every 6 seconds.
- It stops while the mouse is over it, while anything in it has keyboard focus, and
  while the browser tab is hidden.
- **Pause** (bottom right) stops it until **Play** is pressed. Pressing next, previous or
  a dot also stops it, because the learner chose a slide.
- If the device is set to reduce motion, it starts paused and slides don't fade or zoom.
- Arrow keys move between slides; on phones and tablets, swipe left or right.

![After pressing next twice](arcade-badges/2-arcade-carousel-next.jpg)

**iPhone Duo:** folded, the art sits on top and the words under it; unfolded it is the
wide banner. Neither layout scrolls sideways (this also fixed a sideways scroll the
Arcade page already had on the unfolded, upright screen).

| Folded (466 × 678)                         | Unfolded (890 × 626)                     | Unfolded, upright (626 × 890)                    |
| ------------------------------------------ | ---------------------------------------- | ------------------------------------------------ |
| ![](arcade-badges/3-duo-folded-arcade.jpg) | ![](arcade-badges/4-duo-open-arcade.jpg) | ![](arcade-badges/5-duo-open-upright-arcade.jpg) |

### Key art

Four pictures made with ElevenLabs (GPT Image 2.5), in
`apps/learner/public/assets/arcade/`:

| File                   | Used for                                                               |
| ---------------------- | ---------------------------------------------------------------------- |
| `fire.jpg`             | games whose key starts `fire/` (PASS check, the coming Quest VR check) |
| `forklift.jpg`         | `forklift/...` games, and any **Equipment** game                       |
| `construction.jpg`     | **Construction** games                                                 |
| `general-industry.jpg` | **General industry** and cross-industry games                          |

To give a new pack its own art: add `apps/learner/public/assets/arcade/<pack>.jpg`
(1280 × 720, dark on the left for the words) and a line in `PACK_ART` in
`apps/learner/src/app/pages/arcade/arcade-carousel.component.ts`.

## 2. The new badges

![All 22 mission badges](arcade-badges/8-home-badges-desktop.jpg)

The starter catalog goes from 8 to 22 badges. The icons are new line icons in the kit
style (24 × 24, round caps, in `libs/ui/src/assets/forge/icons/` and the design kit).

| Badge            | Earned by                                      | Icon                  |
| ---------------- | ---------------------------------------------- | --------------------- |
| Journeyman       | 10 lessons                                     | `badge-hardhat`       |
| Foreman          | 25 lessons                                     | `badge-crane`         |
| Inspector        | 10 graded quizzes passed                       | `badge-clipboard`     |
| Iron Week        | 7-day Pulse streak                             | `flame`               |
| Steel Month      | 30-day Pulse streak                            | `badge-flame-shield`  |
| Veteran          | level 5                                        | `badge-chevrons`      |
| Master Hand      | level 10                                       | `badge-star-ring`     |
| Triple Certified | 3 courses finished                             | `badge-stack`         |
| 1K Club          | 1,000 XP                                       | `badge-gear`          |
| First Quarter    | a ranked run in the Arcade                     | `badge-joystick`      |
| Cabinet Crawler  | ranked runs on 5 different cabinets            | `badge-cabinet`       |
| Clean Sweep      | 3 different cabinets passed with zero mistakes | `badge-sparkle-check` |
| Bullseye         | a perfect 100 on any cabinet                   | `badge-target`        |
| Daily Driver     | 5 daily challenges played                      | `badge-calendar-bolt` |

**Arcade badges only count ranked runs** (the server's replay of a signed-off cabinet).
Practice rounds, practice runs after the three ranked ones, and runs that look
implausible never count. A badge is awarded the moment the run is judged, and the run's
debrief says "Badge earned: …".

**Home › Mission badges** now shows earned badges first, then in progress, then locked,
and **Show all 22 badges** opens the rest. Folded iPhone Duo:

![Badges on a folded iPhone Duo](arcade-badges/9-duo-folded-home-badges.jpg)

### Admins (admin app › Badges)

- The four new rules are in the **Rule** list: _Arcade: cabinets played_, _clean runs on
  different cabinets_, _best score on any cabinet_, _daily challenges played_. So an
  admin can make, say, "Forklift Ace: best score 95".
- The **Icon** list has the 13 new icons, with a preview next to it, and each badge in the
  table shows its icon.
- Like every starter badge, the new ones can be renamed, re-targeted or retired.

## 3. After deploying

Nothing to run by hand. Migration `gamification 0007_badge_rules_arcade` adds the 14
badges to every tenant that already has badges (a key the tenant already uses is left
alone), and new tenants get all 22. Existing learners pick up badges they already
qualify for at their next lesson completion or ranked arcade run.

Note: PR 103 (seat time and game XP) also adds a `gamification 0007`. Whichever of the
two merges second needs its migration renumbered to 0008 (or a merge migration) before
deploy; `makemigrations --check` in CI will flag it.

## 4. Tests

- `backend/tests/test_badges.py`: the 22-badge catalog, arcade measures (cabinets across
  seasons, clean runs, best score, dailies), progress on locked arcade badges.
- `backend/tests/test_arcade.py`: a first ranked run earns First Quarter once (and a
  perfect run Bullseye); a run that doesn't rank earns no arcade badge.
- `apps/learner/.../arcade-carousel.component.spec.ts`: order, art, auto-advance,
  pause, hover, buttons and dots, hidden slides, High scores.
