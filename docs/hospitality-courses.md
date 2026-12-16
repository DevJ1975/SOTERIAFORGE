# Hospitality Safety courses

Four library courses for hotels, casinos, restaurants and venues, in the learner folder
"Hospitality Safety". The design is in the plan doc (Claude Doc, 2026-12-16). Everything
here is draft (`review.status: "draft"`, version 0.1.0) until Jay or another named
trainer signs it off.

| Folder (`backend/data/library/hospitality/`) | Title                                        | Who takes it                                                 |
| -------------------------------------------- | -------------------------------------------- | ------------------------------------------------------------ |
| `front_to_back`                              | Hospitality Safety: Front to Back of House   | Everyone, about 50 minutes plus the floor check              |
| `housekeeping`                               | Hospitality Safety: Housekeeping and Laundry | Room attendants, housepersons, laundry                       |
| `kitchen`                                    | Hospitality Safety: Kitchen and Stewarding   | Cooks, prep, stewards, dishwashers                           |
| `nevada`                                     | Hospitality Safety: Nevada                   | Nevada properties (`followUps` names it for `site_state` NV) |

## Objectives

Each lesson, game and final-check item is tagged with one of these.

| Id     | The learner can...                                                                                     |
| ------ | ------------------------------------------------------------------------------------------------------ |
| LH.1   | Report an injury, near miss or hazard before the shift ends, and say that reporting is protected.      |
| LH.2   | Guard and call in a spill, clear a trip hazard, and choose a checked ladder or step stool.             |
| LH.3   | Read a cleaner's label pictograms and pick the gear they call for; use the eyewash correctly.          |
| LH.4   | Keep hands off needles and blood they aren't trained to clean up, and wash and report a stick at once. |
| LH.5   | Leave on every alarm by the stairs, bring guests along, and check in at the assembly point.            |
| LH.6   | Spot early heat illness and heat stroke and take the first steps for each.                             |
| LH.7   | Keep a door open and leave when a room feels wrong; step back and signal on a threat.                  |
| LH.8   | Use the lifting aid, push carts, and get a second person for heavy, awkward loads.                     |
| LH.9   | Never mix cleaners (bleach only with water), and get out and report a chemical smell.                  |
| HK.1-4 | Housekeeping track: bed and tub habits, cart and linen, laundry machines, laundry chemicals.           |
| KT.1-4 | Kitchen track: knives and slicers, burns and grease fires, dish room, walk-ins and lifting.            |
| NV.1-3 | Nevada: training language and committee, fast reporting of serious injuries, heat rule and show crews. |

## What the courses may claim

Say "covers training topics in..." and never "meets", "certifies" or "OSHA-approved". The
core course covers topics for hospitality roles in 29 CFR 1910.22, 1910.38 and 1910.39,
with awareness of PPE (1910.132), extinguisher use (1910.157(g)), a hazard communication
refresher and bloodborne pathogen awareness. It does not replace:

- 1910.132(f) training on the PPE the employer actually issues;
- hands-on extinguisher training where employees are expected to use extinguishers;
- full bloodborne pathogen training (1910.1030(g)(2)) for anyone with occupational
  exposure, such as the people who pick up sharps;
- full HazCom training: that is the separate "Hazard Communication: Your Right to Know".

The Nevada add-on does not issue a DOL OSHA 10 card (Jay can teach the card class live as
a #501 trainer; AB 190 entertainment workers need it within 15 days).

## Site profile fields

New: `sharps_contact`, `panic_button`, `safety_committee`, `eyewash_location` (see
docs/site-profile.md). Also used: `report_method`, `safety_contact`, `sds_location`,
`assembly_point`, `emergency_number`. Every slot reads sensibly when empty.

## Rebuilding

Builders live in `scripts/content/hospitality/`:

```
python3 scripts/content/hospitality/build_core.py     # front_to_back
python3 scripts/content/hospitality/build_tracks.py   # housekeeping, kitchen, nevada
python3 scripts/content/hospitality/make_media.py /mnt/project-files/hospitality
python3 scripts/content/hospitality/voice.py apply /mnt/project-files/hospitality/voice
python3 scripts/folders/build_trailers.py --only hospitality
```

`make_media.py` cuts the photo grids into single pictures, splits each deck's Coach Ray
take into one clip per slide (and uses `raw/SLIDE_<id>.mp3` for slides re-recorded after
review), draws the corrosion label in code and copies the GHS pictograms from HazCom.
The raw ElevenLabs downloads are in the project files under `hospitality/raw/`. After a
content change, bump the folder's version with `scripts/content/version.py`.

### Coach Ray reads everything (Listen buttons)

Learners who read little press Listen and should always hear Coach Ray, never the
device's robot voice. `voice.py` covers every game's instructions, every story beat
(situation and choices), every story choice (what happened and the coaching) and every
final-check question with its answers: 173 clips across the four courses.

- `voice.py scripts <dir>` writes the takes (`VOICE_<course>_<n>.txt`, about 2,600
  characters each, clips joined by `[long pause]`).
- Record each take once in ElevenLabs (voice `1S5D8qkOhodSWhgvRavU`, `eleven_v4`) and save
  it as `VOICE_<course>_<n>.mp3` beside the text. Takes are in the project files under
  `hospitality/voice/`.
- `voice.py apply <dir>` cuts each take at its longest pauses and wires the clips in:
  `config.audioUrl`, `scenario.audioUrl` and `choice.audioUrl` as `picture:<stem>`,
  quiz `audio` as `media:<stem>.mp3`.

If a game, story or question's words change, rerun `scripts`, re-record only the takes
whose text changed, then `apply`.

## Reviews done (2026-12-16)

Safety content (CSP) and adult-learning passes, with what changed:

- Kitchen track: the child-labor cite was wrong. Meat slicers are Hazardous Occupations
  Order 10 (29 CFR 570.61); large bakery mixers are Order 11 (570.62), which allows small
  countertop mixers. Slide, trainer note and quiz fixed; slide narration re-recorded.
- Core: "slips and trips are the #1 way people get hurt" could not be backed for
  hotels, where overexertion is often as big. Now "one of the most common"; narration re-recorded.
- Claim wording narrowed (above): the course gives PPE and extinguisher awareness, not
  the employer's 1910.132(f) or hands-on extinguisher training.
- A quiz photo for "dragging chairs" actually showed a chair dolly (the right answer).
  Replaced with a photo of dragging.
- Three final-check items replayed a practice game almost word for word (grease fire,
  keg, unlabeled bottle). Rewritten as new situations; the keg weight claim went with it.
- Answer keys rebalanced to an even A-D spread in every bank; no key is the longest option.
- Every hunt spot and photo answer was checked against its picture.

Open for Jay: course names, whether the floor check is required for completion, Spanish
timing, and Banquets/Engineering/Bar/Security role tracks (phase 2).

## After merge

```
./deploy/vps/deploy.sh
docker compose exec -e DB_USE_OWNER=1 api python manage.py seed_forge_manufacturing --tenant <id> --source data/library/hospitality/front_to_back
docker compose exec -e DB_USE_OWNER=1 api python manage.py seed_forge_manufacturing --tenant <id> --source data/library/hospitality/housekeeping
docker compose exec -e DB_USE_OWNER=1 api python manage.py seed_forge_manufacturing --tenant <id> --source data/library/hospitality/kitchen
docker compose exec -e DB_USE_OWNER=1 api python manage.py seed_forge_manufacturing --tenant <id> --source data/library/hospitality/nevada
docker compose exec -e DB_USE_OWNER=1 api python manage.py seed_course_folders --all-tenants
```

Then each property fills in the new site profile fields.
