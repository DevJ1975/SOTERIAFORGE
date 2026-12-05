# Forklift demo course

Loaded by `manage.py seed_forklift_demo` (see the command's docstring).

- `course.json`: the course, its three slide decks with narration scripts, the quiz and
  the two activities. Pictures are named `picture:<key>`; the loader swaps in asset refs.
- `media/`: `<key>.jpg` for each entry under `pictures`, and `<slide id>.mp3` for each
  slide's narration (`a1`-`a6`, `b1`-`b6`, `c1`-`c6`). Generated with ElevenLabs (voice
  and model are recorded under `voice` in `course.json`). Pictures are at most 1920 px
  wide and about 300 KB. A missing file is skipped and reported by the loader. An optional
  `<slide id>.mp4` is stored as that slide's video clip and plays in place of its picture.

The spot positions of the point-and-click inspection (`games.inspection.config.spots`,
`x`/`y` in percent) belong to `media/inspection_side.jpg`: change them together.

`videos` in `course.json` maps a slide id to a Vimeo link. A slide with a link plays the
video in place of its picture; with an empty value it keeps the picture. Video files are
not stored here or on the platform. Six short clips were generated for slides `a2`, `b3`,
`b4`, `c2`, `c4` and `c5` (ElevenLabs flow `jzm316ewRLVydgddnomr`): upload them to Vimeo,
paste the links, and run the loader again.
