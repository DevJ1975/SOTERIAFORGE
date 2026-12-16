# Course versions and changelogs

Every course Forge ships from content files has a version number and a changelog that
says, in plain words, what changed in each version. This page explains what the numbers
mean, how to bump them, what Forge records about them, and what admins and learners see.

Games and sims have their own versions (Unity builds, the fire trainer): see
`docs/versioning.md`. This page is about course content: lessons, slides, quizzes,
games' scoring files and final exams.

## What is versioned

A **content unit** is any folder with a `CHANGELOG.md` in it, plus each content pack.

| Unit                                                                           | Where the version lives                                     |
| ------------------------------------------------------------------------------ | ----------------------------------------------------------- |
| Library lessons (`backend/data/library/general-industry/<topic>/`)             | `"version"` in `course.json`                                |
| HazCom Right to Know and the California add-on                                 | `"version"` in `course.json`                                |
| Forge Manufacturing final exam (`courses/forge-manufacturing/final_exam/`)     | `"version"` in `course.json`                                |
| Forge Manufacturing course list (`courses/forge-manufacturing/`)               | `VERSION` file                                              |
| Forklift demo (`backend/data/forklift_demo/`)                                  | `"version"` in `course.json`                                |
| Forklift full course and classroom (`forklift_course/`, `forklift_classroom/`) | `VERSION` file                                              |
| Content packs (`content/packs/<pack>.json`)                                    | `"version"` in the pack, changelog in `<pack>.CHANGELOG.md` |

A folder keeps its version in **one** place: `course.json` or a `VERSION` file, never
both (the seed refuses a folder with two). Translations in `<topic>/i18n/<locale>/` that
have their own `course.json` get their own `CHANGELOG.md` and version, because a Spanish
copy can change without the English one changing.

The current version of every unit is in `backend/data/content-versions.json` (the
"lock" file), together with a fingerprint of its files.

## What the numbers mean

Versions are `MAJOR.MINOR.PATCH`, for example `1.4.2`. Pick the part to bump by what
the change means for a learner who already finished the course:

| Bump                          | When                                                                                             | Example                                                                              | Learners who finished it                 |
| ----------------------------- | ------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------ | ---------------------------------------- |
| **Major** (`1.4.2` → `2.0.0`) | A safety step, a rule or the test changed, so what they learned could now be wrong or incomplete | New eyewash step order; pass mark from 70% to 80%; a question's right answer changed | Show as **retraining due** for the admin |
| **Minor** (`1.4.2` → `1.5.0`) | New or reworded material that doesn't change what is right                                       | A new game, an extra slide, clearer wording, a new picture                           | Nothing to do; they see "What's new"     |
| **Patch** (`1.4.2` → `1.4.3`) | Typos, layout, moved files, behind-the-scenes fixes                                              | Fixed a spelling mistake; a picture that didn't load                                 | Nothing to do                            |

**0.x means draft.** A version below `1.0.0` is a draft waiting for trainer sign-off
(its `review.status` is `draft`). Nobody is ever sent back for retraining on a 0.x
course, whatever changed. When a trainer approves it, bump to `1.0.0`; a course marked
approved must be `1.0.0` or higher, and a draft must stay below it (CI checks both).

## Changelog format

Each `CHANGELOG.md` follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/):

```markdown
# Changelog: Lockout/Tagout

What changed in this lesson, newest first. How to version it: docs/course-versioning.md.

## [0.2.1] - 2026-12-11

### Changed

- The quiz now passes at 67%, so all three questions count.

## [0.2.0] - 2026-12-10

### Added

- "At your site" lines that show your plant's own lockout contact.
```

- Sections are **Added**, **Changed**, **Fixed** and **Removed**.
- Write each line for a trainer or a learner, not a developer: what they will see, not
  which file changed.
- HTML comments (`<!-- PR 128 -->`) are allowed for developers and are never shown in
  the apps.
- The newest entry must match the unit's version, versions must go up, and dates must
  not go backwards. The seed refuses a changelog that breaks these rules.

## How to change course content

1. Edit the lesson (slides, quiz, games, pictures).
2. From the repository root, bump the version and write the changelog line in one go:

   ```bash
   python scripts/content/version.py bump backend/data/library/general-industry/hazcom minor --section Changed -m "Section B, eye splash: go to the eyewash first."
   ```

   Repeat `-m` for more lines. Use `--section Added`, `Fixed` or `Removed` as needed.

3. Read the new entry in the folder's `CHANGELOG.md` and fix the wording if needed.
4. Commit the content, the `CHANGELOG.md` and `backend/data/content-versions.json`
   together.

Other commands:

```bash
python scripts/content/version.py status   # which units changed since their version
python scripts/content/version.py lock     # after editing a version and changelog by hand
```

**CI check.** `backend/tests/test_content_versions.py` fails the build when a unit's
files changed but its version didn't, when a changelog and version disagree, or when a
new course folder has no changelog. The fix is always: run `bump`, or after a hand edit,
`lock`.

What counts as content: every file in the folder except `VERSION`, `CHANGELOG.md`,
`README.md`, Python build scripts and folders that are units of their own. So a builder
script change on its own needs no bump, but the `course.json` it rebuilds does.

## What Forge records

- **On the course.** Each seed (`seed_forge_manufacturing`, `seed_forklift_demo`,
  `seed_forklift_course`, `seed_forklift_classroom`, `import_content_pack`) stores the
  version and the parsed changelog on the course. Re-seeding the same version changes
  nothing. A new version writes one audit entry (`learning.course.version`, old and new
  version, and whether it was major, minor or patch).
- **When a learner finishes.** The version they finished is saved on their enrollment,
  copied to their completion record when the course is reopened (refresher or
  retraining), and printed on their certificate's verify line ("Course version 1.0.1").
  The public certificate check (`/verify`) returns it too.
- **xAPI.** Statements sent to a tenant's LRS carry the extension
  `https://soteriaforge.com/xapi/extensions/course-version` with the version the learner
  took (or the current version while they are still working on it).
- **Data export.** The admin data export includes the version on enrollments,
  completion history and certificates.

Learners who finished before versions were recorded show as "Before versions were
recorded". They are not counted as due for retraining, because we can't know what they
took.

## What admins see

Open a course in the admin app (**Courses**, **Edit**). Courses loaded from content files
have a **Versions** panel at the bottom:

1. The current version, with a note if it is still a draft (0.x).
2. **What's changed**: every version, newest first, marked major, minor or patch.
3. **Finished, by version**: how many learners finished each version.
4. **Retraining after a safety or assessment change**: learners who finished an older
   major version. Tick who should retake it (or **Select all**), pick a **Due date**
   (30 days ahead by default) and press **Reopen for N learners**. Their finished pass
   is archived first, so their old certificate and records stay as they were, and the
   course shows up again on their home page with the due date. Each reopen writes an
   audit entry (`learning.course.retrain`).

Courses built in the admin app's course builder have no version and no panel.

## What learners see

The course page shows "Version X" with a **What's new** list of the latest changes. A
learner who finished an older version sees "You finished version X. Here's what changed
since then." with the list already open. Draft courses (0.x) say so.

Both apps show this in English and Spanish and fit the iPhone Duo folded (466 × 678)
and open (890 × 626) screens.

## On the server

After a release with content changes, deploy and re-seed as usual; the seed stamps the
new versions. From the Coolify terminal, one line each:

```bash
cd /opt/soteriaforge/deploy/vps && ./deploy.sh
```

```bash
cd /opt/soteriaforge/deploy/vps && docker compose exec -e DB_USE_OWNER=1 api python manage.py seed_forge_manufacturing --tenant demo --all
```

```bash
cd /opt/soteriaforge/deploy/vps && docker compose exec -e DB_USE_OWNER=1 api python manage.py seed_forge_manufacturing --tenant demo --source data/library/general-industry/hazcom_right_to_know
```

Replace `demo` with the tenant's id. Re-run the forklift seeds with the same flags you
used last time (for example `--au-url`), or their Coach Ray lessons are left out. The first seed after this change stamps every course
with its current version (the audit entry says "first").
