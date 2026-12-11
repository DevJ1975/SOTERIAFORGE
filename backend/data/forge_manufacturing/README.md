# Forge Manufacturing lessons

Loaded by `manage.py seed_forge_manufacturing` (see the command's docstring). One folder
per lesson; today only the Design-phase prototype:

- `l07_loto/course.json`: Lesson 7 Lockout/Tagout. Three narrated slide decks (`a`, `b`,
  `c`, with instructor notes for the classroom), a picture sort board ("Live or stored
  energy?"), scenario cards ("Two jobs, your call"), the 3-item knowledge check, and
  Lockout Breakout, a `procedure` lesson in the content-pack format (steps, unsafe
  actions, faults) compiled by `apps.library.packs` and played in the Forge player.
- `l07_loto/exam-bank.json`: the lesson's 12 final-exam bank items, each with its
  objective code (GI.LOTO.1 to .4). Not loaded yet; the final exam is built in Phase 3.
- `l07_loto/media/`: `<key>.jpg` for each entry under `pictures` (at most 1920 px wide,
  about 300 KB) and `<slide id>.mp3` for each slide's narration. Missing files are skipped
  and reported.

Every safety statement is a draft for Jay's technical review (`review` in course.json);
until it is approved the lesson loads as a draft and its run is not ranked in the arcade.

Design pack (storyboard, script, items, test plan):
https://claude.ai/artifact/6tmTpKuZfrKNc6ZeXusxD9

On the server (Coolify terminal, API container):

    python manage.py seed_forge_manufacturing --tenant <tenant id> \
        --player-url "$FORGE_PLAYER_URL"

Media (2026-12-11): pictures are ElevenLabs gpt-image-2.5-sunburst renders (one take each) and
narration is Coach Ray, the forklift sim's voice (ElevenLabs "Nick", `1S5D8qkOhodSWhgvRavU`,
model `eleven_v4`). Both live in the ElevenLabs flow "Forge Manufacturing L07 Lockout/Tagout
media"; regenerate a single file there rather than the whole set.
