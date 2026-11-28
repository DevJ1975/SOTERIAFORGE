# SME review checklist for the starter packs

All three packs were drafted by Claude on 2026-11-28 and are `review.status: "draft"`.
Until a qualified reviewer approves a pack (status, reviewer, credential, reviewedOn):
it imports as drafts, it cannot be published, and its simulators are not ranked.

General checks for every lesson are in [docs/content-packs.md](../../docs/content-packs.md#review).
Below are the specific points the drafting flagged as uncertain. Fix in the pack, bump its
`version`, run `backend/scripts/validate_pack.py`, then set the review block.

## Engine limits that affect content (all packs)

- A fault can **add** required steps but not remove later ones. Fault runs therefore end
  as if the defect was dealt with ("tag out / replace and continue", "competent person
  re-inspects, then entry goes ahead"). Confirm each such sequence is acceptable, or ask
  for a "stop the job" ending in the engine.
- Hazard points (20–40), pass score (80), minutes and XP are defaults, not reviewed values.
  Confirm which hazards are `critical` (a critical one fails the run).

## construction-core (29 CFR 1926)

1. Still cited at section/paragraph only, check the numbers: ladder points under 1926.1053(b)
   (stable/level, slippery surfaces, clear top and bottom, nonconductive rails near energized
   equipment, "Do Not Use" tagging, face the ladder / one hand / no loads; from memory roughly
   (b)(7), (b)(8), (b)(10), (b)(13), (b)(17)(i), (b)(20)–(22), not confident enough to cite);
   no ladders or makeshift devices on scaffold platforms under 1926.451(f) (likely (f)(14)–(15));
   dump-body support 1926.601(b) (likely (b)(10)); falling-object protection 1926.451(h).
2. Practice, not a 1926 requirement as worded: locks in addition to tags (1926.417 requires
   tags), one tag per person and never removing another's tag, live-dead-live tester check,
   spotter positioning, checking the reverse alarm while spotting, telling the crew before
   re-energizing, ladder rung locks, tying off the ladder top where (b)(1) doesn't require it.
3. Circuit-tagging: 1926.416/417 only. Decide whether the lesson needs qualified-person,
   NFPA 70E (shock/arc-flash boundaries, PPE) or a lock requirement from the employer's program.

### Second-pass review (Claude, 2026-11-28)

Changed (version 0.2.0):

- Citations narrowed to the paragraph where confident: 1926.502(d)(16)(iii), (i)(1)–(4);
  1926.501(b)(4)(i)/(ii); 1926.451(b)(1), (c)(2), (e)(1), (f)(1), (f)(4), (f)(7), (f)(12),
  (f)(13); 1926.651(g)(1)(i); 1926.416(a)(1)/(a)(3); 1926.417(b)/(c); 1926.600(a)(3)(i);
  1926.404(f)(6) (new: ground-pin feedback, path to ground). The figures in the old item 1
  (6 ft, 2× load / axle load, 10 ft, 4 ft / 25 ft, 2 ft, 5 ft) match the standard.
- Ladder: `climb` now comes before `secure-top` (you can't tie off the top before climbing);
  `secure-top` no longer implies tying off is always required. Power-line feedback no longer
  suggests nonconductive rails make contact safe.
- Trench: the egress ladder must be inside the trench box, so reaching it never means leaving
  the protection; `climb-wall` feedback says the same.
- Now critical (were points): `tape-only` (walking away from a > 6 ft hole behind tape),
  `bypass-gfci` (moving a faulting tool to an unprotected outlet), `remove-other-tag`
  (removes another worker's only protection). Confirm.
- GFCI test step no longer cites 1926.404(b)(1) as if it required the button test.
- Spotter: alarm check reworded (alarm OR observer under 601(b)(4)); dump-body step now
  includes shutting down per 600(a)(3)(ii).
- Circuit-tagging briefing now says the lesson doesn't qualify the learner for electrical work;
  `own-tag` no longer attributes one-tag-per-person to 1926.417; the restore step adds closing
  up the work and removing all of your own tags.
- Hole cover: "overlap onto solid floor" no longer presented as a 1926.502(i) requirement;
  "Colour" spelling fixed. Hi-vis quiz item (1926.651(d)) checked and kept.

Still needs a human SME:

- `backing-truck-spotter`: added in 0.2.1 the critical hazard `under-raised-body` (going under
  an unblocked raised body). Check its wording and cite (1926.601(b), 1926.600(a)(3)).
- `tag-one-point` (ignoring the generator transfer switch) stays 30 points; test-before-touch
  backstops it, but it may warrant `critical`.
- Scaffold guardrails taught as "all open sides and ends": confirm the 14 in front-edge
  exception (1926.451(b)(3)) and guardrails vs. PFAS for the scaffold type.
- 1926.404(f)(6) (cited) and 1926.601(b)(10) (suggested) are from memory: confirm.
- No pack `disclaimer` is set; consider one saying this supplements, and does not replace,
  site-specific and competent-person training.

## general-industry-core (29 CFR 1910)

### Second-pass review (Claude, 2026-11-28)

Pack bumped to 0.2.0; still `draft`. Checked against 1910.147, .212, .219, .146 and .1200
(text current through 91 FR 1696, Jan 2026) and .132/.133/.138, .155, .157, .38.

Changed:

- LOTO apply: working under a coworker's lock is now `critical` (it fails the run; their
  lock comes off when they leave). Tag-only feedback now says "full employee protection",
  cited (c)(3)(ii). Arcade distractor "unplug it and keep the plug" removed: for cord-and-plug
  equipment that is a correct control (1910.147(a)(2)(iii)(A)).
- LOTO restore: the final step now reads "With every lock off, restore energy…", so the
  coworker-lock fault no longer teaches restarting with someone else's lock on.
- Guarding: belt/pulley guarding cited to 1910.219 (the specific standard) instead of
  .212(a)(1); the spindle hazard feedback and a key point now say gloves off, sleeves
  fastened, rings off, hair tied back at a turning spindle.
- Confined spaces: test order cited to (d)(5)(iii) (the permit-entry rule); (c)(5)(ii)(C)
  is the alternate-procedures paragraph and was removed. Meter/bump-test items cited to
  (d)(4)(i). Toxics-last reason taken from Appendix B. Signing cited (e)(2), (j)(2).
  "The attendant never enters" corrected to match the Note to (i)(4) (attendant rescue
  only if the program allows it and the attendant is trained, equipped and relieved).
- HazCom: (f)(1) label elements, (g)(8) and the (c) signal-word definition confirmed; label
  key point and quiz now say U.S. address and U.S. phone. Legibility cited (f)(10), workplace
  labels (f)(6), SDS sections cited with Appendix D; mixing feedback names Sections 7 and 10.
- Extinguishers: the total-evacuation quiz explanation now matches 157(a) (applies only
  when no extinguishers are available) and adds (b)(1) (provided but not for employee
  use: only (e) and (f) apply). Arcade "fire spread" item cited to 1910.155.

Still needs a human SME:

1. LOTO: skipping the try test is 30 points, not critical. Confirm, or make it critical.
   Confirm the fault endings: the unlisted second source is isolated and the job goes on,
   and the coworker lock is assumed cleared by the employer's removal procedure.
2. Guarding: defeated-interlock feedback still cited to 212(a)(1) by inference; the
   pre-use interlock test is employer/manufacturer practice. A gloves-off step was not
   added because ids/structure were frozen. Add one if the engine allows.
3. Confined spaces: the bump test is not named in 1910.146 (cited to (d)(4)(i) plus the
   manufacturer). Retrieval-line hazards (snag, unclip) are practice judgments. Low-oxygen
   fault: testing continues through flammables and toxics before ventilating. Confirm.
4. HazCom: the (f)(8) immediate-use portable-container exemption is still not taught (the
   step defers to "your workplace labeling system"). Mixing chemicals stays critical.
5. PPE: 1910.133 / 1910.138 at section level; no PPE hazard is critical.
6. Extinguishers: PASS, exit-behind, aim-at-base and fire-class points hang on 157(g)(1)
   ("general principles") by inference. They are practice, not regulatory text.
7. Briefings say "your employer has trained/assigned you". Check they don't imply the
   lesson authorizes anyone.

## equipment-sims (1910 and 1926; never both in one lesson)

### Second-pass review (Claude, 2026-11-28)

Pack bumped to 0.2.0. Status stays `draft`; no slugs, ids or structure changed. Each
lesson still cites one family only. Changed:

- Power lines (crane pre-lift, crane quiz): the encroachment stop step now names all three
  1926.1408 options (deenergize and visibly ground; 20 ft with encroachment prevention
  measures; Table A with the utility's voltage plus the same measures). The "assume low
  voltage" feedback no longer reads as "20 ft is enough": never guess the voltage, and the
  measures are required too. More clearance over 350 kV cited to 1926.1409. Quiz item 4 no
  longer contradicts itself (unknown voltage, then "up to 350 kV").
- Loads over people: 1926.1425 asks for hoisting routes that minimize exposure (where
  available) and keeps people out of the fall zone, with exceptions; 1910.179(n) says the
  operator avoids carrying loads over people. Feedback and why-text no longer attribute
  "never" to the standards. The hazards stay critical as practice.
- LMI fault (crane shift inspection): operational-aid deficiencies go under 1926.1415/.1416,
  not the 1926.1412(d)(2) out-of-service rule. The step now says no lifting until repaired
  or the 1926.1416 measures are in place, and that the employer or manufacturer may require
  the crane to stay down. 1926.1413(a) and 1926.1416 added to the lesson cites.
- Body belts: the tie-off step said "body belt or harness". It now says full-body harness;
  body belts aren't permitted for fall arrest. Harness and lanyard inspection and removal
  cited to 1926.502(d)(21).
- Citations tightened: 1910.178(m)(2), (m)(3) in the forklift hazards; 1926.1402(b)
  ground, (c) controlling entity; 1926.1424(a)(2) barriers; 1926.602(a)(9)(i) horn,
  (a)(9)(ii) alarm or observer; 1926.600(a)(3)(i) lowered or blocked; 1910.184(c) knots,
  padding, clear of loads; 1910.184(f) wire-rope removal criteria.
- Crane course description: operators are certified by an accredited testing organization
  and evaluated by the employer (1926.1427), not certified by the employer.
- Smaller: the aerial-lift deaths claim softened; skid-steer "never under raised arms"
  tied to the manufacturer's lift-arm support or blocking; data plate cited to 1910.178(a);
  the battery cover is opened to dissipate heat (1910.178(g)); the observer-out-of-sight
  quiz item now explains its reasoning as practice; the charger step also checks the cable.

Still needs a human SME:

1. Cited at section or paragraph level on purpose; check before approving: 1910.178(g)
   items (acid into water, smoking, arcs, metal on batteries, covers, brake set);
   1910.178(a) nameplates (believed (a)(6)); 1910.179(n) (believed (n)(3)(vi) loads over
   people, (n)(4)(i)/(ii) upper limit); 1910.184(c) (believed (c)(2), (c)(7), (c)(9)) and
   (f) (believed (f)(5)); 1926.451(f) wired rail and ladders on platforms (believed (f)(4),
   (f)(15)); 1926.1412(d)(3) for operational aids.
2. LMI fault: 1926.1416(e) lets work continue with temporary alternative measures for a
   Category II aid. Decide whether the lesson teaches that or a site "stay down" rule.
3. Wire rope sling ID tag: the "missing tag, remove from service" fault is uncited. Confirm
   whether 1910.184 requires identification on wire rope slings, or cite ASME B30.9 or
   site policy.
4. Engine order limit: in the battery lesson's cracked-plug and spill faults, the learner
   can connect the charger before swapping the charger or cleaning the spill, with no
   penalty, because a fault step can't be a prerequisite of a normal step. Needs an engine
   change or acceptance.
5. The construction mobile-crane graded quiz sits in the general-industry module
   ("Rigging and overhead cranes"). Moving it is a structure change. Bridge cranes and
   slings still have only the practice arcade quiz; add a general-industry graded quiz if
   they must be tested.
6. ROPS: whether 1926.1000 covers skid steers; seat belt, seat-bar interlock and attachment
   locking rely on manufacturer instructions.
7. Scissor lifts framed as mobile scaffolds (1926.451/452(w)); the learner's pre-use check
   is not the competent-person scaffold inspection before each shift. Confirm the framing.
8. Failed backup alarm: machine stays in use without backing until repaired or an observer
   is assigned (1926.602(a)(9)(ii)); site policy may prefer a tag-out.
9. Learner role-plays "the competent person your employer designated" in the crane shift
   inspection and sling lessons: confirm the framing.
10. Uncited practice steps: tilt and motion alarms, bridge-crane brake and pendant checks,
    side pull, charger off before connect and disconnect, forklift seat belt.
11. Non-critical: skid-steer seat belt (40 points), boom gate left open (30 points).
