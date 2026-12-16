# sfx

Curated courseware sound effects, generated with ElevenLabs (`eleven_text_to_sound_v2`) and shipped as static files in `assets/`. No runtime ElevenLabs dependency.

`scripts/sfx/manifest.json` is the source of truth: each sound has an id, where it is used, a max length, and the generation prompt.

## Regenerating

1. Generate each manifest prompt as a sound effect (ElevenLabs app, API, or the MCP connector) and save the result as `<id>.mp3` in a scratch folder.
2. Run `scripts/sfx/process.sh <scratch-folder>`. It trims leading silence, caps each clip at its `maxSeconds`, fades the tail, normalizes to the manifest's `targetLufs`, limits peaks to about -3 dBFS, and writes mono 44.1 kHz MP3s to `libs/sfx/assets/`. It fails if any file exceeds `maxBytesPerFile`.
3. Listen to the results before committing. Loudness is measured on very short clips, so levels vary by a few LU; adjust by ear.

Needs `ffmpeg` (with `libmp3lame`) and `jq`.

To add or redo only some sounds, pass their ids as the third argument:
`scripts/sfx/process.sh <scratch-folder> libs/sfx/assets pickup,drop`.

## How sounds are played

`SfxService` plays through a small Web Audio mixer where the browser has one: a
gentle compressor (so a fanfare and a tick sit at even levels on phone speakers), a
short room reverb for air, and per-play options:

- `rate`: pitch and speed (`playStreak(n)` uses it to climb a major scale for each
  right answer in a row, up to an octave).
- `pan`: stereo position; games pass `panFor(clientX)` so a card dropped on the
  right sounds a little to the right.
- `volume`: on top of the master level (quiet ticks like `hover` play at about 0.35).
- `vary`: a small random pitch nudge so quickly repeated sounds don't sound machine-made.

Without Web Audio (the server, tests) it falls back to plain audio elements. Sound
is always extra to text and colour, starts muted for reduced-motion learners with
no saved choice, and the learner can mute it.

The drag-and-drop and quiz set (`pickup`, `drop`, `snap`, `hover`, `whoosh`,
`perfect`, `tally`, `shimmer`) was made with `eleven_text_to_sound_v3`; the other
takes are kept in the project files under `game-polish/sfx-candidates/` in case a
sound needs swapping after a listen.
