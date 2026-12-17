# Oil and Gas Safety courses

The oil and gas module is one shared Offshore Core plus three paths a company admin
switches on: Upstream (drilling and production), Midstream (pipelines, FPSO and export)
and Downstream (onshore refining and petrochemical). The full design is in the plan doc,
"Oil and Gas Safety: Offshore to Refinery (module plan)" (Claude Doc, 2026-12-17).
Everything here is draft (`review.status: "draft"`, version 0.1.x) until Jay or another
named trainer signs it off.

| Folder (`backend/data/library/oil-gas/`)  | Title                              | Who takes it                                    | Status        |
| ----------------------------------------- | ---------------------------------- | ----------------------------------------------- | ------------- |
| `offshore_core`                           | Oil and Gas Safety: Offshore Core  | Everyone going offshore, about 60 minutes       | Draft 0.1.0   |
| (Phase 2) `upstream_*`                    | Upstream path + Kick! well control | Drill crew, production operators                | Not built yet |
| (Phase 3) crane track + Lift Line sim     | Offshore crane and rigging         | Crane operators, riggers, banksmen, roustabouts | Not built yet |
| (Phase 4/5) `midstream_*`, `downstream_*` | Midstream and Downstream paths     | Pipeline, FPSO, refinery crews                  | Not built yet |

## Choosing paths

Company settings > Site profile > "Oil and gas paths to show" (`energy_paths`). Path
courses carry a tag like `energy-path:upstream`; a learner only sees path courses for
the paths listed. Empty means show all. Instructors and admins always see every path.
Offshore Core has no path tag, so everyone sees it. See `docs/site-profile.md`.

## Offshore Core

Story: "Hitch One". Tasha, a green-hat roustabout, does her first 14-day hitch on the
fictional semi-submersible Iron Pelican, with Luis (derrickhand), Marcus (crane operator)
and Grace (OIM). The story is fiction; trainer notes say so.

| Id    | The learner can...                                                                                                                |
| ----- | --------------------------------------------------------------------------------------------------------------------------------- |
| OG.1  | Say who regulates offshore and who's in charge in an emergency; use Stop Work; report before shift end.                           |
| OG.2  | Board a helicopter, ride a personnel basket and use a swing rope safely; call stop on any basket drop; refuse an unsafe transfer. |
| OG.3  | Tell the alarms apart, make safe and go, use the second route, check in at muster and follow PA changes.                          |
| OG.4  | Shout, throw and point for a man overboard; wear the work vest near edges; barricade an open grating.                             |
| OG.5  | Check a permit matches the job and isolations are proved; stop when the job changes; hand over face to face.                      |
| OG.6  | Stay out of drop zones and line of fire; tag lines; hands on only once a load is landed.                                          |
| OG.7  | Keep hands out of pinch points; use push-pull sticks; hold doors and hatches by the handle.                                       |
| OG.8  | Trust detectors over smell; leave upwind or crosswind on any gas alarm; never enter to rescue.                                    |
| OG.9  | Report a leak and keep away; raise the alarm first; know what ESD does and who fights fires.                                      |
| OG.10 | Speak up about fatigue, drink water in heat, stop for weather, follow the hurricane plan, use 988.                                |

Shape: 12 short decks (28 narrated slides, about 12 minutes of Coach Ray), 11 games
(sort, story calls, match pairs; the lower-deck hazard hunt is held back until its
picture and spots exist), a supervisor first-hitch check, and a final drawn from a
40-item bank (15 drawn, 80% to pass, critical items fail the attempt). Valid 12 months.

### What it may claim

"Covers offshore safety awareness topics from BSEE's SEMS rule (30 CFR 250 Subpart S,
including Stop Work and Ultimate Work Authority, 250.1930-1931, and safe work practices,
250.1914), H2S (250.490) and Coast Guard workplace safety and emergency rules (33 CFR 142,
146)." It never replaces hands-on HUET, BOSIET or sea survival, the installation's own
induction and station bill, WellSharp or IWCF well control, or crane operator or rigger
qualification (API RP 2D / 2D-2).

## Review (2026-12-17)

Both review passes were run on the built content before narration was recorded.

**Adult learning (applied).** Ten final-exam items replayed a practice game situation
(basket drop, smoke route, missing bunkmate, lower-deck fall, landing a load, hatch, H2S
smell, monitor alarm, fatigue, squall). Each was rewritten as a new situation testing the
same objective (onlooker sees a basket drop; alarm while bolting a flange; PA moves your
muster; night fall from a lower deck; cargo basket landing; hatch cover; why the nose
fails; personal monitor alarms before the fixed one; noise-wrecked sleep; squall during a
lift), and the permit sort, pinch-point sort and leak match games got new cards so no
practice card is also an exam stem. No answer key is the longest option (keys spread
a 12 / b 7 / c 13 / d 8).

**CSP safety (for Jay to confirm).**

- MUST check: c4_2 and the c4 hunt feedback cite "33 CFR 142 and 30 CFR 250.107" for work
  vests near water. 33 CFR 142.42 is the work vest rule; 250.107 is BSEE's general duty
  clause. Keep or narrow to 142.42.
- MUST keep: no H2S ppm numbers anywhere (site plans and detectors set them).
- Pictures checked against their alt text: no unsafe act shown where the slide calls it
  safe. The basket transfer picture shows riders inside a cage-style basket; fine for a
  crew-transfer capsule, but if the operator uses rope baskets (ride on the outside ring),
  swap the picture.
- Hot work next to an opened flange (c11) is shown on purpose: it's the hazard Tasha stops.

## Media

Pictures: ElevenLabs gpt-image-2.5-sunburst, prompts in `scripts/content/oil_gas/pictures.py`.
Narration: Coach Ray (voice `1S5D8qkOhodSWhgvRavU`, `eleven_v4`), one take per deck joined
by "[long pause]", cut per slide by `scripts/content/oil_gas/make_media.py`. Raw takes and
builder copies are in project files `oil-gas/raw` and `oil-gas/build`.

## Rebuild

    python3 scripts/content/oil_gas/build_core.py          # course.json + exam-bank.json
    python3 scripts/content/oil_gas/make_media.py /mnt/project-files/oil-gas
    python3 scripts/content/version.py bump backend/data/library/oil-gas/offshore_core minor --section Changed -m "..."

## Server

    git pull && ./deploy/vps/deploy.sh
    docker compose exec -e DB_USE_OWNER=1 api python manage.py seed_forge_manufacturing --tenant demo --source data/library/oil-gas/offshore_core --publish
    docker compose exec -e DB_USE_OWNER=1 api python manage.py seed_course_folders --all-tenants

Use `--publish` only on the demo tenant until the content is signed off.
