# Picture quizzes and read-aloud

Many Forge learners read little, or not at all, in any language. A quiz full of
sentences tests their reading, not whether they know which glove to wear. These
features let a course ask with pictures and be heard instead of read.

## What learners get

- **Listen button** on every quiz question, every game and every beat of a story game.
  It plays a recorded Coach Ray clip when the content has one; otherwise the device's
  own voice reads the question and each answer ("A: ..., B: ..."). Tap again to stop.
  The device voice speaks the learner's language: English (US) or Spanish (Mexican
  Spanish, the variant our Spanish courses use). It works offline.
- **A photo on the question** ("Which glove goes with this drum?").
- **Photo answers**: when any answer has a picture, the answers show as big photo
  tiles. An answer can be a photo with no words at all.
- **Photo drag-and-drop matching**: a matching question whose left-hand items have
  photos shows each photo with an empty slot. Learners drag the word onto the photo,
  or tap the word and then the photo (phones, gloves, screen readers, switches).
- **Picture sort games**: sort-board cards can be picture-only (the word is hidden but
  still read aloud and by screen readers), and each box can show a picture of the real
  bin or cabinet. On the iPhone/iPad app the sort game is now a photo board with drag
  and tap, like the web.

Grading does not change: the server grades picture answers exactly like word answers,
and learners' copies never say which picture is right.

## How to add them (admin app)

Quizzes, open a quiz, then on each question:

1. **Question picture**: Upload picture, or paste an `asset:...` ref or an `https://`
   link. Then type what the picture shows.
2. **Read-aloud clip (optional)**: upload an MP3 of Coach Ray reading the question and
   its answers. Leave it empty and the device's voice reads the words.
3. **Options**: each option has its own Picture field. With a picture, the option's
   words are optional.
4. **Matching**: once the answer key has its "left:right" pairs, a Pictures section
   lists every item. Add photos to the left-hand items to turn the question into photo
   drag-and-drop.

Save is refused while any picture has no description.

## Rules (the server enforces them)

- Pictures and clips must be an uploaded file (`asset:<uuid>`) or an `https://` link.
  Nothing else (no `http:`, `data:` or `javascript:` links).
- Every picture needs a description (`alt`, up to 300 characters). It is what screen
  readers say and what Listen reads for a picture answer. **Never put the answer in it**
  ("Correct glove" gives it away; "Thick green rubber glove" doesn't). The same goes for
  file names of linked pictures.
- An option needs words or a picture.
- A matching picture is keyed by the item's exact text in the answer key. A typo means
  the picture never shows, so the checks name it.

## Recording Coach Ray clips

- English: ElevenLabs voice `1S5D8qkOhodSWhgvRavU` (Coach Ray), model `eleven_v4`.
- Spanish (es-MX): voice `7DjUUzW7cLU7MpcphGek` (Kadavi, Coach Ray es-MX), `eleven_v4`.
- Read the question, then each answer with its letter, the way the device voice does:
  "Which glove goes with this drum? A: thick green rubber glove. B: thin cotton glove."
  For picture answers, read the picture descriptions.
- Upload the MP3 as the question's read-aloud clip. Translated course copies carry their
  own clips.

## In course files

Quiz JSON (`quizQuestion` in `libs/shared/src/lib/schemas/quiz.ts`):

```json
{
  "id": "q04",
  "type": "mcq",
  "prompt": "Which glove goes with this drum?",
  "image": { "src": "asset:<uuid>", "alt": "A blue drum labelled sulfuric acid" },
  "audio": "asset:<uuid>",
  "options": [
    {
      "id": "a",
      "text": "",
      "isCorrect": true,
      "image": { "src": "asset:<uuid>", "alt": "Thick green rubber glove" }
    },
    { "id": "b", "text": "", "image": { "src": "asset:<uuid>", "alt": "Thin cotton glove" } }
  ]
}
```

Matching with photos:

```json
{
  "type": "matching",
  "prompt": "Drag each word onto its pictogram.",
  "answerKey": ["Flame:Flammable", "Skull:Toxic"],
  "matchingImages": {
    "Flame": { "src": "asset:<uuid>", "alt": "Pictogram: a flame" },
    "Skull": { "src": "asset:<uuid>", "alt": "Pictogram: skull and crossbones" }
  }
}
```

Games (`libs/games/src/lib/card-game.model.ts`): `audioUrl` on any game config (Coach
Ray reading the title and instructions); on `sort_buckets` cards `pictureOnly: true`
and `imageAlt`; on buckets `imageUrl` and `imageAlt`.

Content packs (`docs/content-packs.md`): quiz items take `image` and `audio`.

Course content that adds pictures or clips is a content change: bump the course version
(`docs/course-versioning.md`).

## Where the code is

- Server checks and the learner copy: `backend/apps/assessments/grading.py`
  (`ImageSerializer`, `MediaRefField`, `public_question`), `authoring.py`.
- Web: `libs/sfx/src/lib/read-aloud.service.ts` and `read-aloud-button.component.ts`,
  `apps/learner/src/app/pages/lesson/knowledge-check.component.ts` and
  `picture-match.component.ts`, `libs/games` (sort board, game player, story cards),
  `apps/admin/src/app/pages/quiz-media-field.component.ts`.
- iPhone/iPad: `apple/Apps/iOS/ReadAloud.swift`, `QuizView.swift`,
  `CardGameView.swift` (sort board); models in `ForgeLearn/Lessons.swift` and
  `CardGames.swift`.
