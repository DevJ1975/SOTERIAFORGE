# Translated courses (Mexican Spanish, Brazilian Portuguese, Arabic)

Plan doc: https://claude.ai/artifact/KDsXsPfCBBNMSMZoAphfsh (approved by Jay 2026-12-11).
Order: Mexican Spanish (`es-MX`), then Brazilian Portuguese (`pt-BR`), then Arabic (`ar`,
Modern Standard Arabic, right to left).

## How a translated course works

- A translation is its own course, with its own title, lessons, quiz and Coach Ray audio.
- `Course.language` says which language it is in. `Course.translation_of` points at the
  English course it was translated from. The English course and its copies form a family.
- The training matrix still names the English course. When it enrolls a worker, it picks the
  published copy in the worker's language (`Member.language`), and a finished copy in any
  language meets the requirement. Draft copies are never used.
- Helpers live in `backend/apps/learning/languages.py`.

## Where the files go

Each lesson folder gets an `i18n/<locale>/` folder beside its English files. Lessons live in
`backend/data/library/general-industry/<topic>/` (for example `osha`, `loto`, `pit`):

```
backend/data/library/general-industry/<topic>/
  course.json            English
  exam-bank.json         English
  media/                 English pictures, videos and Ray clips
  i18n/es-MX/
    course.json          same keys and ids, translated text, Ray's es-MX voice
    exam-bank.json       same items and answers, translated text
    media/*.mp3          Ray's Spanish clips, one per slide id (required)
    media/*.jpg          only pictures that need Spanish signs or labels (optional)
```

Pictures and videos fall back to the English `media/`. Narration never does: a slide with
no Spanish clip plays without audio and the loader lists it as missing.
Game text needs no extra file. The `games` section of the translated `course.json` holds every
label, finding and feedback line under the same game key and ids as the English one, and the
Unity kit reads game text from `course.json` by that key. To show a game in Spanish it reads
`i18n/es-MX/course.json` instead. Never edit `games/*.game.json`; `build_games.py` regenerates
them, and scoring is the same in every language.

## Steps for each lesson

1. Wait for the English to be final (safety review fixes merged).
2. Translate with the glossary: `content/i18n/glossary/<locale>.json`. The native reviewer
   approves the glossary before any lesson is translated.
3. Check the shape against the English (ids, answers, option counts, points):

   ```
   cd backend
   uv run python manage.py check_translation <lesson folder> --lang es-MX
   ```

   Errors fail the command. Text still in English is listed (`--strict` fails on it).

4. Native safety professional review, then back-translation of every warning, procedure step
   and exam answer. Record the reviewer in the file's `review` block (`status`, `reviewer`,
   `credential`, `reviewedOn`).
5. Record Ray's lines with the language's Ray voice (ElevenLabs, `language_code` set).
   Mexican Spanish Ray = "Kadavi" (voice id `7DjUUzW7cLU7MpcphGek`, model `eleven_v4`), chosen by Jay 2026-12-11.
6. Load it, after the English course is loaded:

   ```
   uv run python manage.py seed_forge_manufacturing --tenant <id> --all --lang es-MX [--publish]
   ```

   Only lessons with an `i18n/es-MX/course.json` load; the rest are listed.

7. Pilot with 5 workers who read that language, fix what they misread, then publish.

## Style for Mexican Spanish

- "tú", like the apps (`es.json`). Plain words, short sentences, 6th to 8th grade reading level.
- Mexican words: montacargas, lentes de seguridad, extintor, botas con casquillo, reportar.
- Keep standard numbers as written (29 CFR 1910.147). Spell out OSHA once per lesson.
- Keep the claim wording: alineado con los temas de OSHA 10 Industria General y los supera.
  Never imply a DOL card.

## Not built yet

- Learner and admin screens to pick a language (Member.language is set by the API later).
- Language shown on reports and bilingual certificates.
- Right-to-left layout for Arabic in the apps, PDFs and Unity.
