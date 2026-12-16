"""Build "Warehouse Safety: Dock to Rack" (course.json) from this script.

    python backend/data/library/courses/warehouse-safety/build_dock_to_rack.py

Writes backend/data/library/warehouse/dock_to_rack/course.json. Edit the words here, not
in the JSON, then run it again: the JSON is generated so the slide ids, picture keys and
quiz ids stay consistent across nine lessons.

Why a script: the course is mostly assembled from Forge Manufacturing lessons that are
already in the library (their pictures and their reviewed hazard hunts), plus new
warehouse slides. The script borrows those pieces by reference (`"from"` on a picture,
see `picture_path` in seed_forklift_demo.py) instead of copying files, and re-keys them
so two borrowed pictures that share a file name ("aisle_scan.jpg" exists in two lessons)
never collide.

Every slide's narration is recorded by Coach Ray; the clip for slide <id> is
media/<id>.mp3. If you change a narration script, re-record that one clip.

The story (Tasha's first peak week at a Las Vegas distribution center) is fictional.
"""

import copy
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
LIBRARY = HERE.parent.parent
OUT = LIBRARY / "warehouse" / "dock_to_rack" / "course.json"

VOICE_ID = "1S5D8qkOhodSWhgvRavU"  # Coach Ray (ElevenLabs "Nick"), same as every Forge course
VOICE = {
    "provider": "elevenlabs",
    "id": VOICE_ID,
    "name": "Coach Ray (Nick - Warm, Smooth & Powerful)",
    "model": "eleven_v4",
}
DARK = {"kind": "color", "color": "#1B1E23"}
NEP = "OSHA directive CPL 03-00-026"

# Library lessons we borrow from, and the short prefix their picture keys get here.
BORROW = {
    "pit": "general-industry/pit",
    "mh": "general-industry/materials_handling",
    "ws": "general-industry/walking_surfaces",
    "ef": "general-industry/exit_fire",
    "er": "general-industry/ergonomics",
    "ppe": "general-industry/ppe",
    "mg": "general-industry/machine_guarding",
    "hc": "general-industry/hazcom_right_to_know",
}


def load(topic: str) -> dict:
    return json.loads((LIBRARY / BORROW[topic] / "course.json").read_text(encoding="utf-8"))


# --- small builders, the same shapes the Forge Manufacturing lessons use ---------------


def slide(id, title, layout, narr, blocks, transition="slide", bg=None, notes=""):
    s = {
        "id": id,
        "title": title,
        "layout": layout,
        "transition": transition,
        "blocks": blocks,
        "narration": {"script": narr, "voice": f"eleven:{VOICE_ID}"},
    }
    if bg:
        s["background"] = bg
    if notes:
        s["notes"] = notes
    return s


def pic(id, key, alt):
    return {"type": "picture", "id": id, "assetRef": f"picture:{key}", "alt": alt}


def bul(id, items):
    return {"type": "bullets", "id": id, "items": items}


def txt(id, t):
    return {"type": "text", "id": id, "text": t}


def call(id, tone, t):
    return {"type": "callout", "id": id, "tone": tone, "text": t}


def picbg(key):
    return {"kind": "picture", "assetRef": f"picture:{key}", "dim": True}


def scen(id, prompt, choices):
    return {
        "id": id,
        "prompt": prompt,
        "choices": [
            {"id": c[0], "text": c[1], "isCorrect": c[2], "feedback": c[3]} for c in choices
        ],
    }


def calls(title, scenarios):
    """The "Two calls on the floor" game that closes each lesson."""
    return {
        "title": title,
        "config": {
            "kind": "scenario_cards",
            "title": "Two calls on the floor. What do you do?",
            "passMark": 100,
            "scenarios": scenarios,
        },
    }


def photo(id: str, key: str, label: str) -> dict:
    """A sort card that is mostly picture. Many warehouse learners read little English,
    so the photo carries the meaning and the label is a few words at most."""
    return {"id": id, "label": label, "imageUrl": f"picture:{key}"}


def as_story(game: dict, beats: dict) -> dict:
    """Play a scenario game one scene at a time, each with its photo (story mode), so a
    learner who reads slowly sees the situation before reading the choices.
    `beats` maps scenario id -> (picture key, description for screen readers)."""
    config = game["config"]
    config["mode"] = "story"
    for scenario in config["scenarios"]:
        key, alt = beats[scenario["id"]]
        scenario["imageUrl"] = f"picture:{key}"
        scenario["imageAlt"] = alt
    assert set(beats) == {sc["id"] for sc in config["scenarios"]}
    return game


def borrowed_game(topic: str, key: str, title: str, **changes) -> dict:
    """A reviewed game from a library lesson, its pictures re-keyed for this course."""
    game = copy.deepcopy(load(topic)["games"][key])
    config = game["config"]
    if config.get("imageUrl", "").startswith("picture:"):
        config["imageUrl"] = f"picture:{topic}_{config['imageUrl'][8:]}"
    config.update(changes)
    return {"title": title, "config": config}


# --- pictures ---------------------------------------------------------------------------

NEW_PICTURES = [
    "cover", "story_huddle", "story_redlight", "story_creep", "restraint_light",
    "trailer_inside", "jack_stand", "pallet_jack", "order_picker", "amr", "flue_space",
    "sprinkler_bad", "rack_climb", "mezz_gate", "rolling_ladder", "baler", "conveyor_jam",
    "charging", "lithium", "leak", "heat_dock", "dock_hunt",
    # Photo cards for the sorting games (added for learners who read little).
    "trailer_nostand", "trailer_hole", "trailer_dark", "wheel_chock", "hoodie_tucked",
    "jam_reach", "baler_reach", "conveyor_climb", "pull_jack", "reach_high", "bend_low",
]  # fmt: skip

BORROWED_PICTURES = {
    "pit": ["rear_swing", "eye_contact", "aisle_scan", "certified"],
    "mh": ["rack_damage", "rack_label", "store_scan", "conveyor", "good_lift"],
    "ws": ["dock_edge", "housekeeping", "aisle_scan", "ladder_tagged"],
    "ef": ["exit_sign", "exit_corridor", "extinguishers"],
    "er": ["repetition", "lift_table", "report_early"],
    "ppe": ["feet"],
    "mg": ["nip"],
    "hc": ["sds"],
}  # fmt: skip


def pictures() -> dict:
    out = {key: {"file": f"{key}.jpg"} for key in NEW_PICTURES}
    for topic, keys in BORROWED_PICTURES.items():
        for key in keys:
            out[f"{topic}_{key}"] = {"file": f"{key}.jpg", "from": BORROW[topic]}
    return out


# --- Lesson 0: Peak week ------------------------------------------------------------------

l0 = [
    slide(
        "l0_1",
        "Peak week",
        "title",
        "Las Vegas, the second week of December. Tasha is three days into her first job at a "
        "distribution center, and it's peak week: twice the freight, new people on every "
        "shift, and a rate on the board. Her lead, Luis, ends every huddle the same way. "
        "'Nobody's rate is worth a trip to the hospital.' I'm Coach Ray. Let's walk Tasha's "
        "week, from the dock to the top of the rack.",
        [txt("l0_1-t", "Nobody's rate is worth a trip to the hospital.")],
        transition="fade",
        bg=picbg("story_huddle"),
        notes="Tasha, Luis and the building are fictional. Ask: what's different about our "
        "building in peak season?",
    ),
    slide(
        "l0_2",
        "Why warehouses get extra attention",
        "media_right",
        "Warehouses are fast, crowded and full of heavy things that move. That's why OSHA "
        "runs a special inspection program for warehouses and delivery centers, through at "
        "least 2031. Inspectors look at seven things: trucks, storage, floors and edges, "
        "exits, fire protection, heat, and ergonomics. This course covers all seven, in the "
        "order you meet them on a shift.",
        [
            pic(
                "l0_2-p",
                "cover",
                "A distribution center floor at the start of a shift, with dock doors on the left, tall racks, a green walkway and a forklift waiting at a crossing.",
            ),
            bul(
                "l0_2-b",
                [
                    "Trucks and people",
                    "Racks and storage",
                    "Floors, edges and ladders",
                    "Exits and fire protection",
                    "Heat",
                    "Lifting, pace and your body",
                    "Docks, conveyors, leaks and PPE",
                ],
            ),
            call("l0_2-c", "rule", f"{NEP}: OSHA's warehousing emphasis program."),
        ],
    ),
    slide(
        "l0_3",
        "Day one, door four",
        "title",
        "Tasha's first close call came on day one, at door four. Before we get there, make "
        "the three calls she had to make on her first shift.",
        [txt("l0_3-t", "What would you do?")],
        transition="zoom",
        bg=DARK,
    ),
]

g_story = {
    "title": "Tasha's first shift",
    "config": {
        "kind": "scenario_cards",
        "title": "Tasha's first shift. What should she do?",
        "passMark": 67,
        "scenarios": [
            scen(
                "rate",
                "It's 6:10 a.m. Luis says the rate is up 20% this week. Tasha's scanner shows a pick at the far end of the building, and the fastest way is straight across the forklift aisle.",
                [
                    (
                        "a",
                        "Cut across the forklift aisle. It's only 30 feet.",
                        False,
                        "Thirty feet in a truck aisle is where pedestrians get hit. The walkway costs seconds.",
                    ),
                    (
                        "b",
                        "Take the marked walkway and crosswalk, even if it's longer.",
                        True,
                        "Right. The walkway and crosswalks are where trucks expect you.",
                    ),
                    (
                        "c",
                        "Jog across while no truck is in sight.",
                        False,
                        "Trucks come around rack ends with no warning. Use the walkway.",
                    ),
                ],
            ),
            scen(
                "buds",
                "A coworker says everyone wears one earbud to get through peak week. 'You can still hear the horns.'",
                [
                    (
                        "a",
                        "Wear one earbud, low volume.",
                        False,
                        "Horns, back-up alarms and shouts are how the floor warns you. Keep both ears open.",
                    ),
                    (
                        "b",
                        "Leave them out on the floor.",
                        True,
                        "Right. Earbuds out wherever trucks run, unless your site issues hearing protection for that area.",
                    ),
                    (
                        "c",
                        "Wear them only in the pick aisles.",
                        False,
                        "Pick aisles have trucks too. Keep both ears open.",
                    ),
                ],
            ),
            scen(
                "door4",
                "Luis sends Tasha to stage a pallet at door four. The light by the door is red, the trailer door is open, and nobody is around.",
                [
                    (
                        "a",
                        "Take the pallet in quickly. The trailer is right there.",
                        False,
                        "Red means the trailer isn't locked to the dock. It can roll away under you.",
                    ),
                    (
                        "b",
                        "Stop, don't enter, and ask Luis or the dock lead.",
                        True,
                        "Right. Red light, nobody goes in. You'll see why in Lesson 2.",
                    ),
                    (
                        "c",
                        "Kick the dock plate down and go.",
                        False,
                        "Don't touch the dock controls unless you're trained, and never enter on red.",
                    ),
                ],
            ),
        ],
    },
}

# --- Lesson 1: Trucks and people -------------------------------------------------------

l1 = [
    slide(
        "l1_1",
        "Trucks don't stop like cars",
        "media_right",
        "A loaded forklift can weigh as much as three cars. It steers with the back wheels, so "
        "the back end swings out on every turn. The load and the mast block the driver's "
        "view, and on a smooth floor it needs room to stop. So the person on foot has to do "
        "their part. In a warehouse, that's usually you.",
        [
            pic(
                "l1_1-p",
                "pit_rear_swing",
                "An overhead view of a forklift turning, its counterweight swinging wide toward the rack.",
            ),
            bul(
                "l1_1-b",
                [
                    "Heavy, with most weight in the back.",
                    "Steers from the back: the rear swings out.",
                    "The load blocks the driver's view.",
                    "Needs room to stop.",
                ],
            ),
        ],
    ),
    slide(
        "l1_2",
        "Walkways, crosswalks, eye contact",
        "media_left",
        "Stay in the marked walkway. Cross at crosswalks. Before you step in front of or "
        "behind any truck, stop and make eye contact with the driver, and wait for the nod. "
        "If you can't see their eyes, they can't see you. Earbuds out and phone away "
        "wherever trucks run, and stop when you hear a horn.",
        [
            pic(
                "l1_2-p",
                "pit_eye_contact",
                "A worker at a crosswalk raising a hand to a stopped forklift driver, who nods back.",
            ),
            bul(
                "l1_2-b",
                [
                    "Walkways and crosswalks only.",
                    "Stop. Eye contact. Wait for the nod.",
                    "Earbuds out, phone away.",
                    "Hear a horn? Stop and look.",
                ],
            ),
            call("l1_2-c", "rule", "29 CFR 1910.176(a): aisles kept clear and marked."),
        ],
    ),
    slide(
        "l1_3",
        "Pallet jacks and stand-ups are trucks too",
        "media_right",
        "Electric pallet jacks, stand-up trucks, reach trucks and order pickers are all "
        "powered industrial trucks. The same rules apply: only trained and evaluated people "
        "drive them, travel at a safe speed, and look where you're going. A powered pallet "
        "jack can crush a foot or pin you against a rack just like a forklift.",
        [
            pic(
                "l1_3-p",
                "pallet_jack",
                "A worker riding a stand-on electric pallet jack down a wide aisle beside a guarded green walkway.",
            ),
            bul(
                "l1_3-b",
                [
                    "Powered pallet jacks, stand-ups, reach trucks, order pickers.",
                    "Trained and evaluated before you drive one.",
                    "Keep feet clear of the forks and wheels.",
                ],
            ),
            call("l1_3-c", "rule", "29 CFR 1910.178(a) and (l)."),
        ],
    ),
    slide(
        "l1_4",
        "Order pickers work up high",
        "media_left",
        "An order picker lifts its driver up to the shelves. The driver wears the fall "
        "protection the site requires, clipped to the truck's anchor point, and keeps the "
        "platform gates closed. If you're on foot, stay out of an aisle while a picker is up, "
        "and never stand under a raised platform. Boxes can fall from there.",
        [
            pic(
                "l1_4-p",
                "order_picker",
                "An order picker raised about fifteen feet in a narrow aisle, its driver in a harness clipped to the truck, taking a box from a shelf.",
            ),
            bul(
                "l1_4-b",
                [
                    "Driver tied off to the truck's anchor point.",
                    "Platform gates closed.",
                    "On foot: stay out of the aisle while it's up.",
                    "Never stand under a raised platform.",
                ],
            ),
        ],
    ),
    slide(
        "l1_5",
        "Robots on the floor",
        "media_right",
        "More warehouses now run robots that carry carts and totes. They're built to slow "
        "down and stop for people, but don't test that. Cross where the floor tells you to, "
        "let them pass, and never ride one, push one, or reach into one that's moving. If a "
        "robot doesn't stop when it should, tell your lead right away.",
        [
            pic(
                "l1_5-p",
                "amr",
                "A low mobile robot carrying a cart of totes across a striped crossing while a worker waits at the edge.",
            ),
            bul(
                "l1_5-b",
                [
                    "Built to stop for you. Don't test it.",
                    "Let it pass at the crossing.",
                    "Never ride, push or reach into one.",
                    "One that doesn't stop: report it.",
                ],
            ),
        ],
    ),
    slide(
        "l1_6",
        "You don't drive until you're trained",
        "media_left",
        "Nobody drives a powered truck until they've been trained and evaluated on that kind "
        "of truck, in this workplace. Not even to move it a few feet. This course teaches you "
        "to work around trucks. It does not qualify you to drive one. If your job needs it, "
        "your employer trains you, and the Forklift Operator program is where that starts.",
        [
            pic(
                "l1_6-p",
                "pit_certified",
                "A trainer with a clipboard evaluating a trainee driving a forklift through a cone course.",
            ),
            bul(
                "l1_6-b",
                [
                    "Trained and evaluated on that truck type, here.",
                    "Not even a few feet without it.",
                    "This course is awareness only.",
                    "Need to drive? Ask about the Forklift Operator program.",
                ],
            ),
            call("l1_6-c", "rule", "29 CFR 1910.178(l)."),
        ],
    ),
]

g1_calls = calls(
    "Lesson 1: two calls on the floor",
    [
        scen(
            "move",
            "A pallet jack is parked in front of your pick. The driver is on break. Your lead says, 'Just bump it over, the key's in it.' You've never been trained on one.",
            [
                (
                    "a",
                    "Drive it a few feet, slowly.",
                    False,
                    "Only trained and evaluated people drive a powered truck, even a few feet. [1910.178(l)]",
                ),
                (
                    "b",
                    "Leave it. Find a trained driver or pick the next order.",
                    True,
                    "Right. A few feet is all it takes to pin someone.",
                ),
                ("c", "Push it by hand in neutral.", False, "Leave it. Get a trained driver."),
            ],
        ),
        scen(
            "picker",
            "Your next pick is in aisle 14. An order picker is raised about halfway up the aisle, its driver loading a tote.",
            [
                (
                    "a",
                    "Walk under it quickly while the driver is busy.",
                    False,
                    "Things fall from raised platforms. Never stand or walk under one.",
                ),
                (
                    "b",
                    "Wait at the aisle end, or pick another aisle until it comes down and moves.",
                    True,
                    "Right. Stay out of the aisle while a picker is up.",
                ),
                (
                    "c",
                    "Shout up so the driver knows you're passing.",
                    False,
                    "Shouting doesn't stop a falling box. Wait it out.",
                ),
            ],
        ),
    ],
)

# --- Lesson 2: Docks and trailers -------------------------------------------------------

l2 = [
    slide(
        "l2_1",
        "Door four",
        "title",
        "Day one, door four. Tasha had a pallet jack, a pallet, and a trailer right in front "
        "of her. The light by the door was red. She stopped, because that's what Luis told "
        "her to do. Ten minutes later, the driver pulled out early, with the dock plate still "
        "on his trailer. Here's what keeps a trailer where it belongs.",
        [txt("l2_1-t", "Red light, nobody goes in.")],
        transition="fade",
        bg=picbg("story_redlight"),
        notes="Ask: who at our site decides when a trailer is safe to enter, and how do you know?",
    ),
    slide(
        "l2_2",
        "Chocked or locked before anyone goes in",
        "media_right",
        "Before any truck or person goes into a trailer, its brakes are set and its wheels "
        "are chocked, or a dock lock holds it to the building. At most docks a light by the "
        "door shows it: green when it's safe to go in, red when it isn't. Learn what your "
        "site's lights mean. Red means nobody goes in. No light, or not sure? Ask your lead "
        "before you go in.",
        [
            pic(
                "l2_2-p",
                "restraint_light",
                "A dock door with a trailer backed in, the dock plate flat on the trailer floor, and a green light lit on the signal beside the door.",
            ),
            bul(
                "l2_2-b",
                [
                    "Brakes set, wheels chocked or dock lock on.",
                    "Green: go. Red: nobody goes in.",
                    "No light, or not sure? Ask.",
                    "Learn your site's dock signals.",
                ],
            ),
            call("l2_2-c", "rule", "29 CFR 1910.178(k)(1)."),
        ],
    ),
    slide(
        "l2_3",
        "Trailers move",
        "media_left",
        "Trailers creep. Every time a forklift drives in and brakes, it nudges the trailer "
        "away from the dock, a little at a time. And drivers sometimes pull away early, "
        "before loading is done. Either way, the dock plate drops into a gap, and a truck or "
        "a person goes with it. If you see a gap, stop and get your lead.",
        [
            pic(
                "l2_3-p",
                "story_creep",
                "A trailer that has crept away from the dock, its dock plate hanging into the gap, a worker stepping back from a pallet jack at the edge.",
            ),
            bul(
                "l2_3-b",
                [
                    "Creep: each trip in pushes the trailer out.",
                    "Early pull-away: the driver leaves mid-load.",
                    "See a gap? Stop. Nobody goes in.",
                    "A driver's word isn't a lock.",
                ],
            ),
        ],
    ),
    slide(
        "l2_4",
        "Check the trailer and the plate",
        "media_right",
        "Before a truck drives in, someone checks the trailer floor for broken or soft "
        "boards and holes, and checks that there's light inside. The dock plate or leveler "
        "lip has to rest flat and secure on the trailer floor, and be rated for the load "
        "going over it. A plate that rocks, or sits on its edge, stops the job.",
        [
            pic(
                "l2_4-p",
                "trailer_inside",
                "A forklift driving into a trailer over a dock leveler resting flat on the trailer's wooden floor.",
            ),
            bul(
                "l2_4-b",
                [
                    "Trailer floor: no holes or soft boards.",
                    "Light inside the trailer.",
                    "Plate flat, secure and rated.",
                    "Rocks or sits on an edge? Stop.",
                ],
            ),
            call("l2_4-c", "rule", "29 CFR 1910.178(m)(7) and 1910.26."),
        ],
    ),
    slide(
        "l2_5",
        "A trailer with no tractor",
        "media_left",
        "A trailer parked without its tractor stands on its landing gear at the front. A "
        "forklift driving in near the nose puts a lot of weight on that gear, and it can "
        "fold. That's why sites put a trailer jack stand under the nose when the tractor's "
        "gone. No stand where your site requires one? Don't load it.",
        [
            pic(
                "l2_5-p",
                "jack_stand",
                "A trailer backed to the dock with no tractor, a yellow jack stand under its nose and a chock under a rear tire.",
            ),
            bul(
                "l2_5-b",
                [
                    "No tractor: the nose sits on landing gear.",
                    "Jack stand under the nose.",
                    "Missing where your site needs one? Don't load.",
                ],
            ),
            call("l2_5-c", "rule", "29 CFR 1910.178(k)(3)."),
        ],
    ),
    slide(
        "l2_6",
        "Open dock doors are edges",
        "media_right",
        "An open dock door with no trailer is a drop, often four feet, onto concrete. "
        "Keep those doors closed or the barrier across them, and stay back from the striped "
        "edge. Never jump down from a dock, and never stand between a trailer and the dock "
        "while it's backing in.",
        [
            pic(
                "l2_6-p",
                "ws_dock_edge",
                "An open dock door with no trailer, a striped dock edge and a worker standing well back.",
            ),
            bul(
                "l2_6-b",
                [
                    "No trailer: door closed or barrier up.",
                    "Stay behind the stripe.",
                    "Never jump down.",
                    "Never between a trailer and the dock.",
                ],
            ),
            call("l2_6-c", "rule", "29 CFR 1910.28(b)(1). Follow your site's dock rules."),
        ],
    ),
]

g2_hunt = {
    "title": "Walk the shipping dock",
    "config": {
        "kind": "inspect_hotspots",
        "title": "Tap each thing you see. Flag what's unsafe, and leave what's right.",
        "imageUrl": "picture:dock_hunt",
        "imageAlt": "A shipping dock seen from inside: an open dock door with no trailer and nothing across it, a trailer backed in with its dock plate down, a pallet left in the green walkway, a worker on break by a closed door, and a fire extinguisher with empty pallets stacked in front of it.",
        "removeLabel": "Flag it",
        "proceedLabel": "It's fine",
        "passMark": 80,
        "spots": [
            {
                "id": "open_door",
                "label": "Open door, no trailer",
                "x": 15,
                "y": 36,
                "defect": True,
                "finding": "An open dock door with nothing behind it and nothing across it is an unguarded edge. Close it or put the barrier across. [1910.28(b)(1)]",
            },
            {
                "id": "trailer",
                "label": "Trailer at the next door",
                "x": 42,
                "y": 28,
                "defect": False,
                "finding": "Trailer backed in, dock plate down on its floor. Still check the light before anyone goes in. Fine.",
            },
            {
                "id": "walkway_pallet",
                "label": "Pallet in the walkway",
                "x": 59,
                "y": 50,
                "defect": True,
                "finding": "A pallet left in the walkway pushes people into the truck lane. Move it to a marked staging spot. [1910.176(a)]",
            },
            {
                "id": "walkway",
                "label": "Green walkway",
                "x": 56,
                "y": 80,
                "defect": False,
                "finding": "Marked pedestrian walkway. This is where people on foot belong. Fine.",
            },
            {
                "id": "extinguisher",
                "label": "Fire extinguisher",
                "x": 95,
                "y": 39,
                "defect": True,
                "finding": "Empty pallets are stacked in front of the extinguisher. It has to be visible and reachable. Move them and tell your lead. [1910.157(c)(1)]",
            },
            {
                "id": "bollard",
                "label": "Yellow post by the door",
                "x": 87,
                "y": 48,
                "defect": False,
                "finding": "A guard post protects the door frame from trucks. Fine.",
            },
        ],
    },
}

g2_sort = {
    "title": "Go in, or stop?",
    "config": {
        "kind": "sort_buckets",
        "title": "Go into the trailer, or stop? Drag each photo.",
        "passMark": 75,
        "cards": [
            photo("green", "restraint_light", "Green light, plate flat"),
            photo("chocked", "wheel_chock", "Chocked, lead says go"),
            photo("red", "story_redlight", "Red light"),
            photo("gap", "story_creep", "Gap at the plate"),
            photo("soft", "trailer_hole", "Broken floor board"),
            photo("nostand", "trailer_nostand", "No tractor, no stand"),
            photo("dark", "trailer_dark", "Dark inside"),
        ],
        "buckets": [
            {"id": "go", "label": "✅ Go in", "correctCardIds": ["green", "chocked"]},
            {
                "id": "stop",
                "label": "🛑 Stop. Get your lead",
                "correctCardIds": ["red", "gap", "soft", "nostand", "dark"],
            },
        ],
    },
}

g2_calls = calls(
    "Lesson 2: two calls on the floor",
    [
        scen(
            "early",
            "You're staging pallets at door 9. The trailer's light just went from green to red, and you hear the truck's air brakes release.",
            [
                (
                    "a",
                    "Finish the last pallet fast before he leaves.",
                    False,
                    "Red plus air brakes releasing means the trailer may be leaving. Nobody goes in.",
                ),
                (
                    "b",
                    "Stay out, keep everyone back, and tell the dock lead.",
                    True,
                    "Right. A trailer can pull away with the plate and a truck still on it.",
                ),
                (
                    "c",
                    "Run out to the yard and wave at the driver.",
                    False,
                    "Never go into the yard behind a moving trailer. Stay out and tell your lead.",
                ),
            ],
        ),
        scen(
            "jump",
            "The ramp is 50 feet away. Your coworker hops down from the open dock edge to grab a strap in the yard and tells you to do the same.",
            [
                (
                    "a",
                    "Jump down. It's only four feet.",
                    False,
                    "Four feet onto concrete breaks ankles and wrists. Use the stairs or ramp.",
                ),
                (
                    "b",
                    "Use the stairs or ramp, and tell them it's not worth it.",
                    True,
                    "Right. Never jump from a dock.",
                ),
                (
                    "c",
                    "Sit on the edge and slide down.",
                    False,
                    "That's still a drop from the edge. Use the stairs or ramp.",
                ),
            ],
        ),
    ],
)

# --- Lesson 3: Racks and storage --------------------------------------------------------

l3 = [
    slide(
        "l3_1",
        "The bent upright",
        "media_right",
        "On Tuesday, Tasha noticed a rack upright at the end of aisle 6 that was bent near "
        "the floor. A truck had clipped it. A bent upright can let a whole bay of pallets "
        "come down. Don't load it, don't unload it, keep people out, and tell your lead right "
        "away. Rack damage gets fixed by the people your site trusts with it, not by a hammer.",
        [
            pic(
                "l3_1-p",
                "mh_rack_damage",
                "The bent, dented base of a rack upright with caution tape around it.",
            ),
            bul(
                "l3_1-b",
                [
                    "Bent, cracked or twisted? Stop.",
                    "Don't load or unload that bay.",
                    "Keep people out.",
                    "Report it right away.",
                ],
            ),
        ],
    ),
    slide(
        "l3_2",
        "Rated, square and stable",
        "media_left",
        "Every rack has a load rating, usually on a plate at the end. Never put more on a "
        "level than it's rated for. Pallets sit square on both beams with nothing hanging "
        "over. Boxes get cross-stacked like bricks, heavy on the bottom, and wrapped. "
        "Anything stored has to be stable, so it can't slide, tip or fall.",
        [
            pic(
                "l3_2-p",
                "mh_rack_label",
                "A worker pointing at a yellow load-capacity plaque on the end of a pallet rack.",
            ),
            bul(
                "l3_2-b",
                [
                    "Know the rated load.",
                    "Square on both beams, nothing overhanging.",
                    "Cross-stack, heavy on the bottom.",
                    "Wrapped and stable.",
                ],
            ),
            call("l3_2-c", "rule", "29 CFR 1910.176(b)."),
        ],
    ),
    slide(
        "l3_3",
        "Keep the flue spaces open",
        "media_right",
        "Look down a good rack aisle and you'll see gaps: between pallets side by side, and "
        "down the middle between back-to-back racks. Those are flue spaces. In a fire, heat "
        "rises through them to set off the sprinklers, and water comes down through them. "
        "Don't push loads back into the gap, and don't fill it with extra cartons.",
        [
            pic(
                "l3_3-p",
                "flue_space",
                "A rack aisle with pallets set square, open gaps between loads, and sprinkler heads well above the top level.",
            ),
            bul(
                "l3_3-b",
                [
                    "Gaps between loads let heat up and water down.",
                    "Don't push loads into the gap.",
                    "Don't stuff cartons in the gap.",
                ],
            ),
        ],
    ),
    slide(
        "l3_4",
        "Never climb the rack",
        "media_left",
        "When the box you need is two levels up, the beams look like a ladder. They aren't. "
        "Climbing a rack is how people fall, and how they pull loads down on top of "
        "themselves. Use a rolling ladder, a step stand, or ask for an order picker. And "
        "nobody rides the forks up to a shelf, ever.",
        [
            pic(
                "l3_4-p",
                "rack_climb",
                "A worker climbing the beams of a pallet rack to reach a carton, with a rolling ladder parked unused at the end of the aisle.",
            ),
            bul(
                "l3_4-b",
                [
                    "Beams aren't a ladder.",
                    "Use a rolling ladder or step stand.",
                    "Ask for an order picker.",
                    "Never ride the forks.",
                ],
            ),
        ],
    ),
]

g3_hunt = borrowed_game("mh", "hunt", "Walk the storage aisle")
g3_safe = borrowed_game("mh", "safe", "OK, or not OK?")
g3_calls = calls(
    "Lesson 3: two calls on the floor",
    [
        scen(
            "upright",
            "You're putting away a pallet and see the bottom of the upright next to it bent inward, with fresh paint scraped off. The pallet above it is full.",
            [
                (
                    "a",
                    "Put the pallet away, then tell someone at break.",
                    False,
                    "Loading a damaged bay can bring it down now. Stop first.",
                ),
                (
                    "b",
                    "Don't load it, keep people away, and tell your lead now.",
                    True,
                    "Right. Damaged rack: stop, keep clear, report.",
                ),
                (
                    "c",
                    "Hammer it back straight.",
                    False,
                    "Straightening hides the damage and weakens the steel. Report it.",
                ),
            ],
        ),
        scen(
            "climb",
            "Your scanner says the last tote is one level above your reach. The rolling ladder is three aisles away and your rate is behind.",
            [
                (
                    "a",
                    "Step up on the bottom beam for a second.",
                    False,
                    "That's climbing the rack. One slip, or one pulled carton, and you're hurt.",
                ),
                (
                    "b",
                    "Go get the rolling ladder.",
                    True,
                    "Right. The walk costs a minute. A fall costs much more.",
                ),
                (
                    "c",
                    "Pull the tote down with a broom handle.",
                    False,
                    "Pulling from above your head can bring the load down on you. Get the ladder.",
                ),
            ],
        ),
    ],
)

# --- Lesson 4: Floors, edges and ladders ------------------------------------------------

l4 = [
    slide(
        "l4_1",
        "Slips and trips",
        "media_right",
        "A lot of warehouse falls happen on the same level: stretch wrap, banding straps, a "
        "broken pallet board, spilled product. In peak week it piles up fast. Pick it up "
        "when you see it, bin the wrap and straps, and block off and report anything wet "
        "you can't clean right away.",
        [
            pic(
                "l4_1-p",
                "ws_housekeeping",
                "Two workers coiling an air hose and sweeping scrap beside a clear, marked aisle.",
            ),
            bul(
                "l4_1-b",
                [
                    "Wrap, straps, broken boards: bin them.",
                    "Wet floor: block it, clean it or report it.",
                    "Keep walkways and aisles clear.",
                ],
            ),
            call("l4_1-c", "rule", "29 CFR 1910.22(a)."),
        ],
    ),
    slide(
        "l4_2",
        "Mezzanines and pallet drop areas",
        "media_left",
        "Mezzanine edges have guardrails: a top rail, a midrail and a toeboard. Where pallets "
        "come up by forklift, a pallet gate keeps one side closed at all times. When the "
        "edge side is open for the forklift, the gate is closed on your side. Never lean "
        "over, never prop a gate open, and never stand in the drop zone.",
        [
            pic(
                "l4_2-p",
                "mezz_gate",
                "A worker on a mezzanine behind a closed yellow pallet gate while a forklift sets a pallet into the drop area on the open side.",
            ),
            bul(
                "l4_2-b",
                [
                    "Guardrail: top rail, midrail, toeboard.",
                    "Pallet gate: one side always closed.",
                    "Never prop it open.",
                    "Never stand in the drop zone.",
                ],
            ),
            call("l4_2-c", "rule", "29 CFR 1910.28(b)(1) and (b)(2), 1910.29(b)."),
        ],
    ),
    slide(
        "l4_3",
        "Rolling ladders",
        "media_right",
        "A rolling ladder is the right tool for a high pick. Push it into place, then lock it "
        "so it can't roll. Face it going up and down, keep a hand on the rail, and carry only "
        "what you can hold close in one hand. Don't lean out past the rails. Climb down and "
        "move the ladder instead.",
        [
            pic(
                "l4_3-p",
                "rolling_ladder",
                "A worker climbing a rolling warehouse ladder with handrails, facing the steps, holding a rail and a tote.",
            ),
            bul(
                "l4_3-b",
                [
                    "Lock it before you climb.",
                    "Face it, hand on the rail.",
                    "Carry small loads close.",
                    "Don't lean out. Move the ladder.",
                ],
            ),
            call("l4_3-c", "rule", "29 CFR 1910.23."),
        ],
    ),
    slide(
        "l4_4",
        "Check it, or tag it",
        "media_left",
        "Look at any ladder before you use it. Bent rails, loose or missing steps, broken "
        "locks or wheels, a missing foot, a cracked rail: it comes out of service. Tag it "
        "and tell your lead. Don't let someone else find the problem halfway up.",
        [
            pic(
                "l4_4-p",
                "ws_ladder_tagged",
                "A damaged step ladder with a bent rail and a red Danger Do Not Use tag, set aside by the maintenance cage.",
            ),
            bul("l4_4-b", ["Check before every use.", "Damaged? Tag it out.", "Tell your lead."]),
            call("l4_4-c", "rule", "29 CFR 1910.23(b)(9) and (b)(10)."),
        ],
    ),
]

g4_hunt = borrowed_game(
    "ws",
    "hunt",
    "Walk the aisle",
    imageAlt="A long warehouse aisle with yellow lines, showing a cord across the floor, a puddle, a pallet jack in the aisle, loose wrap and boxes, and a fire extinguisher partly blocked.",
)
g4_ladder = borrowed_game("ws", "ladder", "Use it, or tag it")
g4_calls = calls(
    "Lesson 4: two calls on the floor",
    [
        scen(
            "gate",
            "Up on the mezzanine, the pallet gate keeps swinging closed on the forklift side while you unload. A coworker wedges it open with a box so it stays that way.",
            [
                (
                    "a",
                    "Leave it. It makes unloading faster.",
                    False,
                    "Wedged open, the gate leaves the edge open on your side. That's a fall to the floor below.",
                ),
                (
                    "b",
                    "Pull the box out and tell your lead the gate is a problem.",
                    True,
                    "Right. One side is always closed. If the gate isn't working, it gets fixed.",
                ),
                (
                    "c",
                    "Work carefully near the open edge.",
                    False,
                    "Careful isn't a guardrail. Close it and report it.",
                ),
            ],
        ),
        scen(
            "wrap",
            "You're behind on rate. There's a pile of stretch wrap and two broken straps in the walkway by your station.",
            [
                (
                    "a",
                    "Step over it and clean up at the end of the shift.",
                    False,
                    "Someone carrying a box won't see it. Clean it as you go.",
                ),
                (
                    "b",
                    "Bin it now. It takes thirty seconds.",
                    True,
                    "Right. Housekeeping is fall protection.",
                ),
                (
                    "c",
                    "Kick it under the rack.",
                    False,
                    "It just moves the trip hazard and adds fuel under the rack. Bin it.",
                ),
            ],
        ),
    ],
)

# --- Lesson 5: Conveyors, balers and wrappers ---------------------------------------------

l5 = [
    slide(
        "l5_1",
        "Know where the stop is",
        "media_right",
        "Before you start work on a conveyor line, find the emergency stops: the red buttons, "
        "and the pull cord that runs along the side. Know where they are without looking. "
        "If someone gets caught, seconds count, and you're the one closest.",
        [
            pic(
                "l5_1-p",
                "mh_conveyor",
                "A worker reaching for the red emergency stop pull cord along a belt conveyor.",
            ),
            bul(
                "l5_1-b",
                [
                    "Find the e-stops and pull cord first.",
                    "Know them without looking.",
                    "Someone caught? Stop the line.",
                ],
            ),
        ],
    ),
    slide(
        "l5_2",
        "A jam is not a quick fix",
        "media_left",
        "When a box jams, the temptation is to reach in and flick it free. That's how hands "
        "get pulled into rollers and belts. Stop the line first. If clearing it means "
        "reaching into the machine or taking a guard off, it's a lockout job for someone "
        "trained and authorized. Your site's procedure says who.",
        [
            pic(
                "l5_2-p",
                "conveyor_jam",
                "A carton jammed at a conveyor merge while a worker keeps his hands back and presses the red emergency stop.",
            ),
            bul(
                "l5_2-b",
                [
                    "Stop the line first.",
                    "Never reach into a moving conveyor.",
                    "Reaching in or removing a guard? Lockout.",
                    "Only authorized people do lockout.",
                ],
            ),
            call("l5_2-c", "rule", "29 CFR 1910.147."),
        ],
    ),
    slide(
        "l5_3",
        "Guards stay on",
        "media_right",
        "Belts, pulleys, chains and rollers have guards so nothing can reach the point "
        "where they pinch. A missing or loose guard gets reported, and the line doesn't run "
        "until it's back on. Loose sleeves, hoodie strings, gloves near rollers and long hair "
        "get caught the same way fingers do.",
        [
            pic(
                "l5_3-p",
                "mg_nip",
                "A conveyor belt wrapping onto its tail pulley with the mesh guard removed and leaning on the frame.",
            ),
            bul(
                "l5_3-b",
                [
                    "Guard missing? Report it. The line stops.",
                    "No loose sleeves or strings near rollers.",
                    "Hands and gloves away from moving rollers.",
                    "Tie back long hair.",
                ],
            ),
            call("l5_3-c", "rule", "29 CFR 1910.212(a)(1)."),
        ],
    ),
    slide(
        "l5_4",
        "Balers and compactors",
        "media_left",
        "Cardboard balers crush with tons of force. Only trained, authorized people run "
        "them, and only with the gate closed and latched. Never climb in or reach in. "
        "Clearing a baler jam is a lockout job for authorized people, because a platen can "
        "drop even with the power off. Workers under 18 generally may not run or load "
        "balers or compactors. Ask your lead if you're not sure.",
        [
            pic(
                "l5_4-p",
                "baler",
                "A vertical cardboard baler with its gate closed and latched, a worker standing clear and pressing the start button.",
            ),
            bul(
                "l5_4-b",
                [
                    "Trained and authorized only.",
                    "Gate closed and latched.",
                    "Never reach or climb in. Jams: lockout.",
                    "Under 18: generally not allowed.",
                ],
            ),
        ],
    ),
]

g5_sort = {
    "title": "Stop and call, or go ahead?",
    "config": {
        "kind": "sort_buckets",
        "title": "On the conveyor line: safe, or stop? Drag each photo.",
        "passMark": 75,
        "cards": [
            photo("find", "mh_conveyor", "Find the e-stop"),
            photo("stop", "conveyor_jam", "Jam: hit the stop"),
            photo("tie", "hoodie_tucked", "Strings tucked in"),
            photo("flick", "jam_reach", "Hand in moving rollers"),
            photo("guard", "mg_nip", "Guard off, line running"),
            photo("baler", "baler_reach", "Reaching into the baler"),
            photo("climb", "conveyor_climb", "Climbing the conveyor"),
        ],
        "buckets": [
            {"id": "ok", "label": "✅ Safe", "correctCardIds": ["find", "stop", "tie"]},
            {
                "id": "no",
                "label": "🛑 Stop. Call for help",
                "correctCardIds": ["flick", "guard", "baler", "climb"],
            },
        ],
    },
}

g5_calls = calls(
    "Lesson 5: two calls on the floor",
    [
        scen(
            "jam",
            "A box jams under the side rail at the merge. Boxes are piling up. The fix looks easy: one push with your hand.",
            [
                (
                    "a",
                    "Give it a quick push while it runs.",
                    False,
                    "Rollers and belts pull hands in faster than you can let go.",
                ),
                (
                    "b",
                    "Hit the stop, then follow your site's procedure or call maintenance.",
                    True,
                    "Right. Stop first. If you'd have to reach in or remove a guard, it's a lockout job.",
                ),
                (
                    "c",
                    "Use your scanner to knock it loose.",
                    False,
                    "Still reaching into a running machine. Stop the line first.",
                ),
            ],
        ),
        scen(
            "baler",
            "Your lead asks you to finish a bale. You've watched it done but never been trained. 'It's just two buttons.'",
            [
                (
                    "a",
                    "Run it. You've seen how it works.",
                    False,
                    "Balers crush with tons of force. Only trained, authorized people run them.",
                ),
                (
                    "b",
                    "Say you're not trained on it and ask for someone who is.",
                    True,
                    "Right. Watching isn't training.",
                ),
                (
                    "c",
                    "Run it with the gate cracked so you can see.",
                    False,
                    "The gate stays closed and latched. Don't run it untrained.",
                ),
            ],
        ),
    ],
)

# --- Lesson 6: Exits, fire and charging -------------------------------------------------

l6 = [
    slide(
        "l6_1",
        "Exits stay clear and unlocked",
        "media_right",
        "Peak week is when exits get blocked: a pallet parked 'just for now', a stack of "
        "returns in front of a door. Exit routes stay clear the whole way out, and exit "
        "doors open from the inside without a key. If you hear the alarm, follow your "
        "site's plan: usually straight out, to the assembly point on your screen.",
        [
            pic(
                "l6_1-p",
                "ef_exit_sign",
                "A lit green exit sign above a steel exit door with a push bar and nothing in front of it.",
            ),
            bul(
                "l6_1-b",
                [
                    "Nothing in an exit route, not even for now.",
                    "Exit doors open from inside, no key.",
                    "Alarm: go straight out.",
                    "Meet at: {{site.assembly_point}}",
                ],
            ),
            call("l6_1-c", "rule", "29 CFR 1910.36(d)(1) and 1910.37(a)(3)."),
        ],
    ),
    slide(
        "l6_2",
        "Eighteen inches below the sprinklers",
        "media_left",
        "Sprinklers only work if their spray can spread. Keep at least 18 inches of open "
        "space below the sprinkler heads. Some storage needs more, and your site may mark "
        "the line on the rack. Never stack to the ceiling, and never hang anything from a "
        "sprinkler pipe.",
        [
            pic(
                "l6_2-p",
                "sprinkler_bad",
                "Cartons on a top rack level stacked so high they nearly touch the sprinkler heads above them.",
            ),
            bul(
                "l6_2-b",
                [
                    "At least 18 inches clear below sprinkler heads.",
                    "Your site may need more.",
                    "Never stack to the ceiling.",
                    "Nothing hung on sprinkler pipes.",
                ],
            ),
            call("l6_2-c", "rule", "29 CFR 1910.159(c)(10)."),
        ],
    ),
    slide(
        "l6_3",
        "Extinguishers: reach them, and know when to leave",
        "media_right",
        "Fire extinguishers stay visible and reachable, with nothing stacked in front of "
        "them. Use one only if your site lets you and you've been trained, the fire is small, "
        "the alarm is going, and your way out is behind you. Anything else: pull the alarm, get out, and call "
        "the emergency number on your screen.",
        [
            pic(
                "l6_3-p",
                "ef_extinguishers",
                "Four portable fire extinguishers in a row: water, dry chemical, carbon dioxide and wet chemical.",
            ),
            bul(
                "l6_3-b",
                [
                    "Never block an extinguisher.",
                    "Site allows it, trained, small fire, alarm on, exit behind you.",
                    "Otherwise: alarm, out, call.",
                    "Emergency: {{site.emergency_number}}",
                ],
            ),
            call("l6_3-c", "rule", "29 CFR 1910.157."),
        ],
    ),
    slide(
        "l6_4",
        "The charging area",
        "media_left",
        "Lead-acid truck batteries give off hydrogen when they charge, and they're full of "
        "acid. That's why the charging area has no smoking or open flames, good airflow, an "
        "eyewash close by, and a fire extinguisher. Only trained people change, water or "
        "charge batteries, wearing the face and hand protection the site requires.",
        [
            pic(
                "l6_4-p",
                "charging",
                "A battery charging area with chargers on the wall, two forklifts plugged in, an eyewash station and extinguisher nearby, and a worker in a face shield and apron checking a battery.",
            ),
            bul(
                "l6_4-b",
                [
                    "No smoking, flames or sparks.",
                    "Airflow, eyewash, extinguisher.",
                    "Trained people only.",
                    "Face shield, goggles, gloves, apron.",
                ],
            ),
            call("l6_4-c", "rule", "29 CFR 1910.178(g)."),
        ],
    ),
    slide(
        "l6_5",
        "Damaged lithium batteries",
        "media_right",
        "More trucks and pallet jacks now run on lithium batteries. A battery that's swollen, "
        "hot, smoking, hissing, or has been dropped or crushed can catch fire, and that kind "
        "of fire can flare up again after it looks out. Don't charge it, don't move it, and "
        "don't touch it. Keep people back and tell your lead. Your site's procedure decides the rest.",
        [
            pic(
                "l6_5-p",
                "lithium",
                "A swollen lithium battery pack with a red tag sitting alone on the floor while a worker stands well back on a radio.",
            ),
            bul(
                "l6_5-b",
                [
                    "Swollen, hot, smoking, hissing, dropped?",
                    "Don't charge, move or touch it.",
                    "Keep people back.",
                    "Tell your lead now.",
                ],
            ),
        ],
    ),
]

g6_hunt = borrowed_game(
    "ef",
    "hunt",
    "Walk the exit route",
    imageAlt="An exit corridor with a pull station, pallets in the path, a chained exit door, an unlit exit sign, a mounted extinguisher and a side door.",
)
g6_fight = borrowed_game("ef", "fight", "Fight it, or get out?")
g6_calls = calls(
    "Lesson 6: two calls on the floor",
    [
        scen(
            "top",
            "Receiving is out of space. Your lead asks you to put one more layer of cartons on the top level, which would bring them about 6 inches below the sprinkler heads.",
            [
                (
                    "a",
                    "Add the layer. It's only for peak week.",
                    False,
                    "Six inches blocks the spray when it's needed most. Keep at least 18 inches.",
                ),
                (
                    "b",
                    "Tell your lead it would put the load too close to the sprinklers.",
                    True,
                    "Right. At least 18 inches clear below sprinkler heads.",
                ),
                (
                    "c",
                    "Add the layer, but leave gaps between the cartons.",
                    False,
                    "Gaps don't fix height. Keep 18 inches clear.",
                ),
            ],
        ),
        scen(
            "swollen",
            "You're about to plug in your pallet jack and notice the battery case bulging and warm.",
            [
                (
                    "a",
                    "Plug it in. A full charge will fix it.",
                    False,
                    "Never charge a swollen battery. It can catch fire.",
                ),
                (
                    "b",
                    "Don't charge it, keep people back, and tell your lead.",
                    True,
                    "Right. Damaged lithium battery: don't charge, keep clear, report.",
                ),
                (
                    "c",
                    "Pull the battery out and carry it outside.",
                    False,
                    "Moving it yourself can start a fire in your hands. Follow your site's procedure.",
                ),
            ],
        ),
    ],
)

# --- Lesson 7: Pace, lifting and heat ---------------------------------------------------

l7 = [
    slide(
        "l7_1",
        "Rate, and your body",
        "media_right",
        "By Thursday, Tasha's shoulders ached. Warehouse work piles up force, awkward "
        "reaches and the same motion thousands of times a shift. Those injuries build "
        "slowly, so they're easy to ignore until they aren't. OSHA has no single ergonomics "
        "rule, but employers still have to deal with these hazards.",
        [
            pic(
                "l7_1-p",
                "er_repetition",
                "A packing-line worker making fast, repeated hand motions at a conveyor.",
            ),
            bul(
                "l7_1-b",
                [
                    "Force: heavy pushes, pulls and lifts.",
                    "Posture: reaching, bending, twisting.",
                    "Repetition: the same motion all shift.",
                ],
            ),
            call("l7_1-c", "rule", "OSH Act section 5(a)(1), the General Duty Clause."),
        ],
    ),
    slide(
        "l7_2",
        "Lift it right, or don't lift it alone",
        "media_left",
        "Size it up first: tip a corner to feel the weight. Get close, bend your knees, keep "
        "your back straight, and lift with your legs. Turn with your feet, not your back. "
        "If it's too heavy, too big, or an odd shape, get a second person or a pallet jack.",
        [
            pic(
                "l7_2-p",
                "mh_good_lift",
                "A worker lifting a box with knees bent, back straight and the box close to the body.",
            ),
            bul(
                "l7_2-b",
                [
                    "Size it up first.",
                    "Close, knees bent, back straight.",
                    "Turn with your feet.",
                    "Too heavy? Team lift or a jack.",
                ],
            ),
        ],
    ),
    slide(
        "l7_3",
        "Bring the work to waist height",
        "media_right",
        "The best lift is the one you don't have to make. Use carts, pallet jacks and lift "
        "tables. Keep heavy items between your knees and shoulders. When a pick slot or a "
        "workstation makes you reach or bend all day, say so. That's a job design problem "
        "your site can fix.",
        [
            pic(
                "l7_3-p",
                "er_lift_table",
                "A scissor lift table raising boxes to waist height beside a bench.",
            ),
            bul(
                "l7_3-b",
                [
                    "Carts, jacks and lift tables first.",
                    "Heavy items between knees and shoulders.",
                    "Bad slot or station? Say so.",
                ],
            ),
        ],
    ),
    slide(
        "l7_4",
        "Report early",
        "media_left",
        "Tingling, numbness, an ache that's there when you wake up: report it early, while "
        "it's easy to fix. Reporting an injury is your right, and your employer can't punish "
        "you for it. Your screen shows how to report at your site.",
        [
            pic(
                "l7_4-p",
                "er_report_early",
                "A worker pointing to their wrist while a supervisor listens and takes notes.",
            ),
            bul(
                "l7_4-b",
                [
                    "Tingling, numbness, morning aches: report.",
                    "Early is easier to fix.",
                    "No punishment for reporting.",
                    "At your site: {{site.report_method}}",
                ],
            ),
            call("l7_4-c", "rule", "29 CFR 1904.35(b)(1)(iv)."),
        ],
    ),
    slide(
        "l7_5",
        "Heat on the dock",
        "media_right",
        "In a Nevada summer, docks and trailers get dangerously hot. Drink water often, before "
        "you're thirsty. Take your rest breaks in the shade or the cool, and watch your "
        "coworkers. Dizzy, cramping or sick to your stomach? Stop, cool off and tell your "
        "lead. Confused, slurring or passed out is heat stroke, even if they're still "
        "sweating: call for help and start cooling them now. "
        "Nevada requires many employers to assess heat hazards and train their workers. The "
        "Heat Illness course covers this in full.",
        [
            pic(
                "l7_5-p",
                "heat_dock",
                "A worker with a cooling towel drinking water beside a fan in the shade of a hot loading dock.",
            ),
            bul(
                "l7_5-b",
                [
                    "Water often, before you're thirsty.",
                    "Rest in shade or cool.",
                    "Confused or collapsed? Call, and cool them now.",
                    "Emergency: {{site.emergency_number}}",
                ],
            ),
            call(
                "l7_5-c",
                "tip",
                "Nevada heat illness regulation (LCB File R131-24, in NAC 618). Take the Heat Illness course for the full picture.",
            ),
        ],
    ),
]

g7_sort = {
    "title": "Which risk factor is it?",
    "config": {
        "kind": "sort_buckets",
        "title": "What strains the body here? Drag each photo.",
        "passMark": 75,
        "cards": [
            photo("jack", "pull_jack", "Pulling a heavy load"),
            photo("case", "mh_good_lift", "Lifting a heavy box"),
            photo("scan", "er_repetition", "Same motion all shift"),
            photo("top", "reach_high", "Reaching up high"),
            photo("low", "bend_low", "Bending down low"),
        ],
        "buckets": [
            {"id": "force", "label": "💪 Force", "correctCardIds": ["jack", "case"]},
            {"id": "rep", "label": "🔁 Repetition", "correctCardIds": ["scan"]},
            {"id": "posture", "label": "↕️ Awkward posture", "correctCardIds": ["top", "low"]},
        ],
    },
}

g7_calls = calls(
    "Lesson 7: two calls on the floor",
    [
        scen(
            "wrist",
            "Your wrist has tingled at night for a week. You're worried that reporting it during peak week will look bad.",
            [
                (
                    "a",
                    "Wait until peak week is over.",
                    False,
                    "Early reports are easier to treat and easier to fix at the station.",
                ),
                (
                    "b",
                    "Report it now, the way your site says to.",
                    True,
                    "Right. Reporting is your right, and early is better.",
                ),
                (
                    "c",
                    "Wear a wrist brace from home and keep going.",
                    False,
                    "A brace can hide the problem. Report it.",
                ),
            ],
        ),
        scen(
            "heat",
            "It's 3 p.m. in July. A coworker loading a trailer is flushed, confused and slurring, though still sweating.",
            [
                (
                    "a",
                    "Tell them to sit for a minute and keep an eye on them.",
                    False,
                    "Confusion is a sign of heat stroke, sweating or not, and it can kill. Get help now.",
                ),
                (
                    "b",
                    "Call for emergency help, stay with them, and start cooling them in the shade.",
                    True,
                    "Right. Treat it as an emergency.",
                ),
                (
                    "c",
                    "Give them an energy drink and keep loading.",
                    False,
                    "This is an emergency. Get help and cool them down.",
                ),
            ],
        ),
    ],
)

# --- Lesson 8: Leaks, chemicals and PPE -------------------------------------------------

l8 = [
    slide(
        "l8_1",
        "Leaking freight",
        "media_right",
        "On Friday, a crushed carton on an inbound pallet was dripping. Tasha didn't touch it "
        "or sniff it. She stopped, kept people back, and called it in. Leaking freight can "
        "be a cleaner, a solvent, or acid. Only people trained for spills clean them up, with "
        "the right kit. Your screen shows where your site keeps them.",
        [
            pic(
                "l8_1-p",
                "leak",
                "A crushed carton on a pallet dripping clear liquid onto the floor while a worker stands back on a radio, keeping coworkers away.",
            ),
            bul(
                "l8_1-b",
                [
                    "Don't touch it or smell it.",
                    "Keep people back.",
                    "Report it right away.",
                    "Trained people clean up spills.",
                    "Spill kits: {{site.spill_kit}}",
                ],
            ),
        ],
    ),
    slide(
        "l8_2",
        "Labels and safety data sheets",
        "media_left",
        "Before you handle a chemical, read the label: what it is, the signal word, the "
        "pictograms, and what to do. The safety data sheet has the details, and you can see "
        "it on any shift. Your screen shows where they're kept. The Hazard Communication "
        "course goes deeper.",
        [
            pic(
                "l8_2-p",
                "hc_sds",
                "A worker in safety glasses reading a safety data sheet on a wall-mounted tablet next to a binder station.",
            ),
            bul(
                "l8_2-b",
                [
                    "Read the label first.",
                    "SDS: {{site.sds_location}}",
                    "You can see it on any shift.",
                ],
            ),
            call("l8_2-c", "rule", "29 CFR 1910.1200(g)(8) and (h)."),
        ],
    ),
    slide(
        "l8_3",
        "Your gear on the floor",
        "media_right",
        "Your site decides what protective gear each job needs, based on its hazard "
        "assessment. In most warehouses that means a hi-vis vest so drivers see you, "
        "safety-toe shoes where things can fall or roll onto your feet, and cut-resistant "
        "gloves for box cutters and banding. Wear what your job calls for, every time.",
        [
            pic(
                "l8_3-p",
                "ppe_feet",
                "Leather safety-toe boots on a warehouse floor near a pallet jack.",
            ),
            bul(
                "l8_3-b",
                [
                    "Hi-vis, so drivers see you.",
                    "Safety-toe shoes where things can crush.",
                    "Cut gloves for knives and banding.",
                    "Your site's assessment decides.",
                ],
            ),
            call("l8_3-c", "rule", "29 CFR 1910.132(d)."),
        ],
    ),
    slide(
        "l8_4",
        "Back to Tasha",
        "title",
        "Friday, end of peak week. Tasha stopped at a red light, walked the long way, reported "
        "a bent upright, and stayed back from a leak. Nothing dramatic happened to her, and "
        "that's the point. Make the same calls on your shift. Next, two last calls, then the "
        "final check.",
        [txt("l8_4-t", "Red light, walkway, report it, stay back.")],
        transition="zoom",
        bg=picbg("cover"),
    ),
]

g8_calls = calls(
    "Lesson 8: two calls on the floor",
    [
        scen(
            "leak",
            "You're breaking down a pallet and your gloves come away wet from a carton with a corrosive pictogram on its label.",
            [
                (
                    "a",
                    "Wipe your gloves on your pants and keep going.",
                    False,
                    "That puts the chemical on your skin. Stop and get help.",
                ),
                (
                    "b",
                    "Stop, take the gloves off carefully, rinse if it reached skin, and report it.",
                    True,
                    "Right. Then let trained people deal with the carton. Use the eyewash or shower if it got on you.",
                ),
                (
                    "c",
                    "Tape the carton up so it stops dripping.",
                    False,
                    "Don't handle leaking chemicals unless you're trained. Report it.",
                ),
            ],
        ),
        scen(
            "vest",
            "It's 105 degrees on the dock and your hi-vis vest is hot. A coworker says nobody wears them past noon.",
            [
                (
                    "a",
                    "Take it off for the afternoon.",
                    False,
                    "Drivers need to see you, especially in and out of bright sun. Keep it on.",
                ),
                (
                    "b",
                    "Keep it on, and ask your lead about a lighter mesh vest.",
                    True,
                    "Right. Keep the gear, fix the heat problem another way.",
                ),
                (
                    "c",
                    "Tie it around your waist.",
                    False,
                    "A vest around your waist isn't visible. Keep it on.",
                ),
            ],
        ),
    ],
)

# --- Final check --------------------------------------------------------------------------


def mcq(id, obj, prompt, opts, correct, feedback, critical=False):
    q = {
        "id": id,
        "objective": obj,
        "type": "mcq",
        "prompt": prompt,
        "points": 1,
        "options": [
            dict({"id": k, "text": t}, **({"isCorrect": True} if k == correct else {}))
            for k, t in opts
        ],
        "answerKey": [],
        "feedback": {"correct": feedback, "incorrect": feedback},
    }
    if critical:
        q["critical"] = True
    return q


# 40 scenario items, about five per lesson; each attempt draws 15. Critical items are the
# mistakes that kill people in warehouses: missing one fails the attempt.
FINAL = [
    mcq(
        "f01",
        "WH.1",
        "You need to get to the other side of a busy truck aisle. What's the right way?",
        [
            ("a", "Cross where there's a gap between trucks"),
            ("b", "Use the crosswalk, and get eye contact with any driver first"),
            ("c", "Walk along the rack edge until it's clear"),
            ("d", "Wave so drivers know you're there, then cross"),
        ],
        "b",
        "Cross at crosswalks, and stop for eye contact before you step in front of a truck. [1910.176(a)]",
        critical=True,
    ),
    mcq(
        "f02",
        "WH.1",
        "Why does a forklift's back end swing out when it turns?",
        [
            ("a", "It steers with its rear wheels"),
            ("b", "Its forks are longer than its body"),
            ("c", "Its load shifts on the turn"),
            ("d", "Its brakes lock on the back wheels"),
        ],
        "a",
        "Forklifts steer from the back, so the counterweight swings wide. Give turning trucks room.",
    ),
    mcq(
        "f03",
        "WH.1",
        "An order picker is raised halfway up the aisle you need. What do you do?",
        [
            ("a", "Walk through quickly while the driver works"),
            ("b", "Call up to the driver, then walk through"),
            ("c", "Wait or use another aisle until it's down and gone"),
            ("d", "Walk through along the far side"),
        ],
        "c",
        "Never stand or walk under a raised platform. Things fall from it.",
    ),
    mcq(
        "f04",
        "WH.1",
        "A powered pallet jack is in your way and you've never been trained on one. Your lead says to just move it a few feet.",
        [
            ("a", "Move it slowly"),
            ("b", "Push it by hand in neutral"),
            ("c", "Don't drive it, and get a trained driver"),
            ("d", "Move it if nobody is near"),
        ],
        "c",
        "Only trained and evaluated people drive powered trucks, even a few feet. [1910.178(l)]",
        critical=True,
    ),
    mcq(
        "f05",
        "WH.1",
        "A robot carrying totes is heading for the crossing you're about to use. What do you do?",
        [
            ("a", "Step in front of it so it stops"),
            ("b", "Let it pass, then cross"),
            ("c", "Push it aside"),
            ("d", "Cross at the same time beside it"),
        ],
        "b",
        "Robots are built to stop for people, but don't test it. Let it pass.",
    ),
    mcq(
        "f06",
        "WH.2",
        "The light by a dock door is red and the trailer door is open. The driver says he isn't leaving. What do you do?",
        [
            ("a", "Go in. The driver said it's fine"),
            ("b", "Go in quickly with a spotter"),
            ("c", "Stay out until it's chocked or locked and the light is green"),
            ("d", "Go in on foot, but not with a truck"),
        ],
        "c",
        "A driver's word isn't a lock. Red means nobody goes in. [1910.178(k)(1)]",
        critical=True,
    ),
    mcq(
        "f07",
        "WH.2",
        "What is trailer creep?",
        [
            ("a", "The trailer slowly moving away from the dock as trucks drive in and out"),
            ("b", "Rust under the trailer floor"),
            ("c", "A driver arriving late"),
            ("d", "Freight shifting toward the trailer door"),
        ],
        "a",
        "Each trip in nudges the trailer away. That's why it's chocked or locked.",
    ),
    mcq(
        "f08",
        "WH.2",
        "Before a forklift drives into a trailer, what gets checked inside?",
        [
            ("a", "The trailer's paperwork"),
            ("b", "The floor for holes and soft boards, and enough light"),
            ("c", "The trailer's tire pressure"),
            ("d", "That the driver is still in the cab"),
        ],
        "b",
        "Trailer floors get checked for breaks and weakness before a truck drives on. [1910.178(m)(7)]",
    ),
    mcq(
        "f09",
        "WH.2",
        "A trailer is at the dock with no tractor and no jack stand. Your site requires a stand. What do you do?",
        [
            ("a", "Load it, but stay away from the nose"),
            ("b", "Load only light pallets"),
            ("c", "Don't load it until the stand is in place"),
            ("d", "Load it if the landing gear looks fine"),
        ],
        "c",
        "Without a tractor, the nose sits on landing gear that can fold. [1910.178(k)(3)]",
    ),
    mcq(
        "f10",
        "WH.2",
        "A coworker hops down from the open dock edge to grab something in the yard. What's the safe way down?",
        [
            ("a", "Sit on the edge and slide down"),
            ("b", "Jump, landing with bent knees"),
            ("c", "Use the stairs or ramp"),
            ("d", "Climb down the dock bumper"),
        ],
        "c",
        "Never jump from a dock. Use the stairs or ramp.",
    ),
    mcq(
        "f11",
        "WH.2",
        "You see a dock plate rocking on the trailer lip, not resting flat. What happens next?",
        [
            ("a", "Drive over it slowly"),
            ("b", "Stop and get it fixed before anyone uses it"),
            ("c", "Put a board under it"),
            ("d", "Use it for light loads only"),
        ],
        "b",
        "A dock plate has to sit flat and secure, and be rated for the load. [1910.26]",
    ),
    mcq(
        "f12",
        "WH.3",
        "You notice a rack upright bent near the floor. What do you do first?",
        [
            ("a", "Finish your put-away, then report it"),
            ("b", "Don't load or unload it, keep people clear, report it now"),
            ("c", "Move the pallets off it yourself"),
            ("d", "Straighten it with a pallet jack"),
        ],
        "b",
        "A damaged upright can let the bay collapse. Stop, keep clear, report.",
    ),
    mcq(
        "f13",
        "WH.3",
        "Where do you find out how much a rack level can hold?",
        [
            ("a", "The load-rating plate on the rack"),
            ("b", "By how full the other levels are"),
            ("c", "The pallet's label"),
            ("d", "Ask the driver who brought it"),
        ],
        "a",
        "Racks carry a load rating. Never overload a level.",
    ),
    mcq(
        "f14",
        "WH.3",
        "What are flue spaces in a rack for?",
        [
            ("a", "Extra storage in peak season"),
            ("b", "Letting heat reach the sprinklers and water reach a fire"),
            ("c", "Making it easier to scan labels"),
            ("d", "Holding empty pallets"),
        ],
        "b",
        "Don't push loads into the flue space or fill it with cartons.",
    ),
    mcq(
        "f15",
        "WH.3",
        "The tote you need is one level above your reach, and the rolling ladder is three aisles away. What do you do?",
        [
            ("a", "Step on the bottom beam"),
            ("b", "Get the rolling ladder"),
            ("c", "Have a forklift lift you on a pallet"),
            ("d", "Pull it down with a broom handle"),
        ],
        "b",
        "Never climb a rack or ride the forks. Get the ladder.",
        critical=True,
    ),
    mcq(
        "f16",
        "WH.3",
        "Which pallet is stored right?",
        [
            ("a", "Square on both beams, wrapped, nothing hanging over"),
            ("b", "On one beam, pushed back to the flue"),
            ("c", "Boxes stacked straight up, heaviest on top"),
            ("d", "Hanging a few inches over the front beam"),
        ],
        "a",
        "Square, stable and secure. [1910.176(b)]",
    ),
    mcq(
        "f17",
        "WH.4",
        "There's stretch wrap and two broken straps in the walkway by your station. When do you clean it up?",
        [
            ("a", "At the end of the shift"),
            ("b", "Right away"),
            ("c", "When someone complains"),
            ("d", "When the cleaning crew comes"),
        ],
        "b",
        "Same-level slips and trips are common. Clean as you go. [1910.22(a)]",
    ),
    mcq(
        "f18",
        "WH.4",
        "On a mezzanine, the pallet gate keeps swinging shut. A coworker wedges it open. What's wrong?",
        [
            ("a", "Nothing, if people are careful"),
            ("b", "It leaves the edge open on the worker side"),
            ("c", "It slows down the forklift"),
            ("d", "It blocks the walkway"),
        ],
        "b",
        "One side of a pallet gate is always closed. Report a gate that doesn't work. [1910.28(b)(1)]",
    ),
    mcq(
        "f19",
        "WH.4",
        "Before you climb a rolling ladder, what do you do?",
        [
            ("a", "Lock it so it can't roll"),
            ("b", "Have someone push it while you climb"),
            ("c", "Face away from it"),
            ("d", "Load both hands with totes"),
        ],
        "a",
        "Lock it, face it, keep a hand on the rail. [1910.23]",
    ),
    mcq(
        "f20",
        "WH.4",
        "A rolling ladder has a cracked step. What do you do?",
        [
            ("a", "Skip that step"),
            ("b", "Use it for one quick pick"),
            ("c", "Tag it out and tell your lead"),
            ("d", "Tape over the crack"),
        ],
        "c",
        "Damaged ladders come out of service. [1910.23(b)(10)]",
    ),
    mcq(
        "f21",
        "WH.5",
        "A box jams at a conveyor merge. What do you do first?",
        [
            ("a", "Push it free with your hand"),
            ("b", "Stop the line"),
            ("c", "Hit it with your scanner"),
            ("d", "Shake the side rail"),
        ],
        "b",
        "Stop the line first. Never reach into a moving conveyor.",
        critical=True,
    ),
    mcq(
        "f22",
        "WH.5",
        "Clearing a jam would mean taking a guard off. Who does it?",
        [
            ("a", "Whoever is closest"),
            ("b", "Anyone, if the line is stopped"),
            ("c", "A trained, authorized person using lockout"),
            ("d", "The lead, while the line runs slowly"),
        ],
        "c",
        "Removing a guard or reaching in is a lockout job for authorized people. [1910.147]",
    ),
    mcq(
        "f23",
        "WH.5",
        "You find a conveyor guard lying on the floor beside the belt. What should happen?",
        [
            ("a", "Keep working, but stay away from that spot"),
            ("b", "Report it. The line doesn't run until it's back on"),
            ("c", "Lean it against the frame"),
            ("d", "Run the line slower"),
        ],
        "b",
        "Guards stay on. [1910.212(a)(1)]",
    ),
    mcq(
        "f24",
        "WH.5",
        "Who may run the cardboard baler?",
        [
            ("a", "Anyone who has watched it done"),
            ("b", "Trained, authorized workers, with the gate closed"),
            ("c", "Anyone over 16"),
            ("d", "Anyone on the closing shift"),
        ],
        "b",
        "Only trained, authorized people, gate closed and latched. Workers under 18 generally may not run or load balers.",
    ),
    mcq(
        "f25",
        "WH.5",
        "Before a shift on the conveyor line, what should you know?",
        [
            ("a", "Where the emergency stops and pull cord are"),
            ("b", "How fast the line can go"),
            ("c", "Who has the line's keys"),
            ("d", "How to restart it after a stop"),
        ],
        "a",
        "If someone gets caught, you need the stop without looking.",
    ),
    mcq(
        "f26",
        "WH.6",
        "A pallet is parked in front of an exit door 'just for an hour.' What do you do?",
        [
            ("a", "Leave it. It's only an hour"),
            ("b", "Get it moved now and report it"),
            ("c", "Leave a path just wide enough to squeeze by"),
            ("d", "Put a sign on it"),
        ],
        "b",
        "Exit routes stay clear the whole way out. [1910.37(a)(3)]",
        critical=True,
    ),
    mcq(
        "f27",
        "WH.6",
        "How much clear space must stay below sprinkler heads?",
        [
            ("a", "6 inches"),
            ("b", "12 inches"),
            ("c", "At least 18 inches"),
            ("d", "None if the boxes are cardboard"),
        ],
        "c",
        "At least 18 inches, more where your site requires it. [1910.159(c)(10)]",
        critical=True,
    ),
    mcq(
        "f28",
        "WH.6",
        "When is it OK to use a fire extinguisher?",
        [
            ("a", "Any time you see a fire"),
            (
                "b",
                "When your site allows it, you're trained, the fire is small, the alarm is on and your exit is behind you",
            ),
            ("c", "Only on fires bigger than a trash can"),
            ("d", "When the fire is between you and the exit"),
        ],
        "b",
        "Otherwise pull the alarm and get out. [1910.157]",
    ),
    mcq(
        "f29",
        "WH.6",
        "Why does a battery charging area ban smoking and open flames?",
        [
            ("a", "Charging batteries give off hydrogen, which can explode"),
            ("b", "Smoke sets off the chargers"),
            ("c", "It's a break-room rule"),
            ("d", "Flames damage the battery cables"),
        ],
        "a",
        "Lead-acid batteries give off hydrogen when charging. [1910.178(g)]",
    ),
    mcq(
        "f30",
        "WH.6",
        "Your pallet jack's lithium battery is swollen and warm. What do you do?",
        [
            ("a", "Charge it to see if it settles"),
            ("b", "Carry it outside yourself"),
            ("c", "Don't charge it, keep people back, tell your lead"),
            ("d", "Keep using it until the shift ends"),
        ],
        "c",
        "Damaged lithium batteries can catch fire and flare up again. Follow your site's procedure.",
    ),
    mcq(
        "f31",
        "WH.6",
        "What should be close to where lead-acid batteries are serviced?",
        [
            ("a", "A break table"),
            ("b", "An eyewash station"),
            ("c", "A space heater"),
            ("d", "Spare pallets"),
        ],
        "b",
        "Battery acid splashes need flushing right away. [1910.151(c)]",
    ),
    mcq(
        "f32",
        "WH.7",
        "Which is the safest way to lift a 40-pound case from the floor?",
        [
            ("a", "Bend at the waist, legs straight"),
            ("b", "Get close, bend your knees, back straight, lift with your legs"),
            ("c", "Lift and twist in one motion"),
            ("d", "Jerk it up fast"),
        ],
        "b",
        "Close, knees bent, back straight, and turn with your feet.",
    ),
    mcq(
        "f33",
        "WH.7",
        "A case is too big to see over and odd-shaped. What do you do?",
        [
            ("a", "Carry it anyway, slowly"),
            ("b", "Use a team lift or a cart or jack"),
            ("c", "Drag it across the floor"),
            ("d", "Carry it on your shoulder"),
        ],
        "b",
        "Get a second person or equipment.",
    ),
    mcq(
        "f34",
        "WH.7",
        "Your wrist has tingled at night for a week. When should you report it?",
        [
            ("a", "Now"),
            ("b", "After peak week"),
            ("c", "Only if it gets worse"),
            ("d", "Never, it's normal"),
        ],
        "a",
        "Report early. The law bars your employer from retaliating for a report. [1904.35(b)(1)(iv)]",
    ),
    mcq(
        "f35",
        "WH.7",
        "A coworker on a hot dock is confused and slurring, though still sweating. What do you do?",
        [
            ("a", "Let them sit for a bit"),
            ("b", "Call for emergency help and start cooling them right away"),
            ("c", "Give them a caffeinated drink"),
            ("d", "Send them home to rest"),
        ],
        "b",
        "Confusion in the heat is heat stroke until proven otherwise, even with sweat. [Heat Illness course]",
    ),
    mcq(
        "f36",
        "WH.7",
        "Which task is mostly a repetition hazard?",
        [
            ("a", "Pulling a loaded manual pallet jack"),
            ("b", "Taping the same carton size all shift"),
            ("c", "Reaching into a top pick slot"),
            ("d", "Lifting one heavy drum"),
        ],
        "b",
        "The same motion thousands of times a shift is repetition.",
    ),
    mcq(
        "f37",
        "WH.8",
        "A carton on an inbound pallet is dripping a clear liquid. What do you do?",
        [
            ("a", "Sniff it to see what it is"),
            ("b", "Keep people back and report it"),
            ("c", "Wipe it up with cardboard"),
            ("d", "Move the pallet outside"),
        ],
        "b",
        "Don't touch or smell it. Trained people clean up spills.",
    ),
    mcq(
        "f38",
        "WH.8",
        "Where do you find the details on a chemical's hazards and first aid?",
        [
            ("a", "The safety data sheet"),
            ("b", "The shipping invoice"),
            ("c", "The pallet tag"),
            ("d", "The truck driver"),
        ],
        "a",
        "The SDS has the details, and you can see it on any shift. [1910.1200(g)]",
    ),
    mcq(
        "f39",
        "WH.8",
        "Who decides what protective gear your job needs?",
        [
            ("a", "Each worker, by preference"),
            ("b", "Your employer, through a hazard assessment"),
            ("c", "The shoe store"),
            ("d", "Whoever trained you last"),
        ],
        "b",
        "PPE is chosen from a hazard assessment of the job. [1910.132(d)]",
    ),
    mcq(
        "f40",
        "WH.8",
        "It's hot and a coworker says nobody wears hi-vis vests after noon. What do you do?",
        [
            ("a", "Take yours off too"),
            ("b", "Keep it on, and ask about a lighter mesh vest"),
            ("c", "Wear it around your waist"),
            ("d", "Wear it only near docks"),
        ],
        "b",
        "Drivers need to see you. Fix the heat problem without losing the gear.",
    ),
]

quiz = {
    "title": "Warehouse Safety: final check",
    "passThreshold": 80,
    "drawCount": 15,
    "questions": FINAL,
}

# --- course -------------------------------------------------------------------------------


def lesson(type_, title, minutes, tags, **ref):
    xp = {"slides": 20, "game": 25, "quiz": 50}[type_]
    return {"type": type_, "title": title, **ref, "minutes": minutes, "tags": tags, "xp": xp}


decks = {"l0": l0, "l1": l1, "l2": l2, "l3": l3, "l4": l4, "l5": l5, "l6": l6, "l7": l7, "l8": l8}
# Every "what do you do?" game plays as a photo story: one scene at a time, picture first.
STORY_BEATS = {
    "story": (g_story, {
        "rate": ("pit_aisle_scan", "A busy warehouse aisle with forklifts and a marked walkway."),
        "buds": ("story_huddle", "Workers at the start-of-shift huddle on the warehouse floor."),
        "door4": ("story_redlight", "A dock door with its red light on and the trailer door open."),
    }),
    "calls1": (g1_calls, {
        "move": ("pallet_jack", "An electric pallet jack in a warehouse aisle."),
        "picker": ("order_picker", "An order picker raised high in a narrow aisle."),
    }),
    "calls2": (g2_calls, {
        "early": ("story_redlight", "A dock door with its red light on."),
        "jump": ("ws_dock_edge", "An open dock door with a striped edge and a drop to the yard."),
    }),
    "calls3": (g3_calls, {
        "upright": ("mh_rack_damage", "A rack upright bent near the floor."),
        "climb": ("rack_climb", "A worker climbing the beams of a pallet rack."),
    }),
    "calls4": (g4_calls, {
        "gate": ("mezz_gate", "A pallet gate at the edge of a mezzanine."),
        "wrap": ("ws_housekeeping", "Workers clearing scrap from a marked aisle."),
    }),
    "calls5": (g5_calls, {
        "jam": ("conveyor_jam", "A carton jammed at a conveyor merge."),
        "baler": ("baler", "A vertical cardboard baler."),
    }),
    "calls6": (g6_calls, {
        "top": ("sprinkler_bad", "Cartons stacked up close to the sprinkler heads."),
        "swollen": ("lithium", "A swollen lithium battery pack on the floor."),
    }),
    "calls7": (g7_calls, {
        "wrist": ("er_report_early", "A worker showing their wrist to a supervisor."),
        "heat": ("heat_dock", "A hot loading dock in summer."),
    }),
    "calls8": (g8_calls, {
        "leak": ("leak", "A crushed carton dripping liquid onto the floor."),
        "vest": ("heat_dock", "A worker in a hi-vis vest on a hot dock."),
    }),
}  # fmt: skip
for game, beats in STORY_BEATS.values():
    as_story(game, beats)

games = {
    "story": g_story,
    "pit_hunt": borrowed_game("pit", "hunt", "Scan the intersection"),
    "pit_dodont": borrowed_game("pit", "dodont", "Do or don't"),
    "calls1": g1_calls,
    "dock_hunt": g2_hunt, "dock_sort": g2_sort, "calls2": g2_calls,
    "rack_hunt": g3_hunt, "rack_safe": g3_safe, "calls3": g3_calls,
    "aisle_hunt": g4_hunt, "ladder": g4_ladder, "calls4": g4_calls,
    "line_sort": g5_sort, "calls5": g5_calls,
    "exit_hunt": g6_hunt, "fight": g6_fight, "calls6": g6_calls,
    "factors": g7_sort, "calls7": g7_calls,
    "calls8": g8_calls,
}  # fmt: skip

modules = [
    {"title": "Lesson 0 · Peak week", "lessons": [
        lesson("slides", "Peak week", 3, ["WH.0", NEP], deck="l0"),
        lesson("game", "Tasha's first shift", 3, ["WH.0"], game="story")]},
    {"title": "Lesson 1 · Trucks and people", "lessons": [
        lesson("slides", "Trucks and people", 7, ["WH.1", "29 CFR 1910.176(a)", "29 CFR 1910.178(l)"], deck="l1"),
        lesson("game", "Scan the intersection", 3, ["WH.1"], game="pit_hunt"),
        lesson("game", "Do or don't", 2, ["WH.1"], game="pit_dodont"),
        lesson("game", "Two calls on the floor", 3, ["WH.1"], game="calls1")]},
    {"title": "Lesson 2 · Docks and trailers", "lessons": [
        lesson("slides", "Docks and trailers", 7, ["WH.2", "29 CFR 1910.178(k)", "29 CFR 1910.178(m)(7)", "29 CFR 1910.26"], deck="l2"),
        lesson("game", "Walk the shipping dock", 3, ["WH.2"], game="dock_hunt"),
        lesson("game", "Go in, or stop?", 2, ["WH.2"], game="dock_sort"),
        lesson("game", "Two calls on the floor", 3, ["WH.2"], game="calls2")]},
    {"title": "Lesson 3 · Racks and storage", "lessons": [
        lesson("slides", "Racks and storage", 5, ["WH.3", "29 CFR 1910.176(b)"], deck="l3"),
        lesson("game", "Walk the storage aisle", 3, ["WH.3"], game="rack_hunt"),
        lesson("game", "OK, or not OK?", 2, ["WH.3"], game="rack_safe"),
        lesson("game", "Two calls on the floor", 3, ["WH.3"], game="calls3")]},
    {"title": "Lesson 4 · Floors, edges and ladders", "lessons": [
        lesson("slides", "Floors, edges and ladders", 5, ["WH.4", "29 CFR 1910.22", "29 CFR 1910.23", "29 CFR 1910.28"], deck="l4"),
        lesson("game", "Walk the aisle", 3, ["WH.4"], game="aisle_hunt"),
        lesson("game", "Use it, or tag it", 2, ["WH.4"], game="ladder"),
        lesson("game", "Two calls on the floor", 3, ["WH.4"], game="calls4")]},
    {"title": "Lesson 5 · Conveyors and balers", "lessons": [
        lesson("slides", "Conveyors and balers", 5, ["WH.5", "29 CFR 1910.212", "29 CFR 1910.147"], deck="l5"),
        lesson("game", "Stop and call, or go ahead?", 2, ["WH.5"], game="line_sort"),
        lesson("game", "Two calls on the floor", 3, ["WH.5"], game="calls5")]},
    {"title": "Lesson 6 · Exits, fire and charging", "lessons": [
        lesson("slides", "Exits, fire and charging", 7, ["WH.6", "29 CFR 1910.37", "29 CFR 1910.159(c)(10)", "29 CFR 1910.178(g)"], deck="l6"),
        lesson("game", "Walk the exit route", 3, ["WH.6"], game="exit_hunt"),
        lesson("game", "Fight it, or get out?", 2, ["WH.6"], game="fight"),
        lesson("game", "Two calls on the floor", 3, ["WH.6"], game="calls6")]},
    {"title": "Lesson 7 · Pace, lifting and heat", "lessons": [
        lesson("slides", "Pace, lifting and heat", 7, ["WH.7", "OSH Act 5(a)(1)", "29 CFR 1904.35"], deck="l7"),
        lesson("game", "Which risk factor is it?", 2, ["WH.7"], game="factors"),
        lesson("game", "Two calls on the floor", 3, ["WH.7"], game="calls7")]},
    {"title": "Lesson 8 · Leaks, chemicals and your gear", "lessons": [
        lesson("slides", "Leaks, chemicals and your gear", 5, ["WH.8", "29 CFR 1910.1200(h)", "29 CFR 1910.132(d)"], deck="l8"),
        lesson("game", "Two calls on the floor", 3, ["WH.8"], game="calls8"),
        lesson("quiz", "Warehouse Safety: final check", 12, ["WH"])]},
]  # fmt: skip

course = {
    "format": 1,
    "pack": "warehouse-safety",
    "version": "0.2.0",
    "category": "warehouse",
    "courseKey": "warehouse-safety/dock-to-rack",
    "assetPrefix": "warehouse-d2r-",
    "title": "Warehouse Safety: Dock to Rack",
    "description": (
        "Any-warehouse safety course taught by Coach Ray through one story, Tasha's first "
        "peak week at a Las Vegas distribution center. Covers the training topics in the "
        "hazard areas of OSHA's warehousing National Emphasis Program (CPL 03-00-026): "
        "sharing the floor with forklifts, pallet jacks, order pickers and robots; docks and "
        "trailers; racks and storage; floors, edges and ladders; conveyors and balers; exits, "
        "sprinkler clearance, extinguishers and battery charging; lifting, pace and heat; "
        "leaking freight, chemicals and PPE. It does not qualify anyone to drive a powered "
        "truck, and your employer still trains you on your site's equipment and procedures."
    ),
    "summary": "Red light, nobody goes in. Walkways, not shortcuts. Report damage, keep exits and sprinklers clear, and lift with help.",
    "tags": ["warehouse", "warehousing-nep", "cpl-03-00-026", "WH"],
    "cover": "cover",
    "voice": VOICE,
    "review": {
        "status": "draft",
        "reviewer": "",
        "credential": "",
        "reviewedOn": "",
        "notes": "Drafted by Claude for Jay's technical review (OSHA #501 trainer). Citations are drafts until signed off.",
    },
    "pictures": pictures(),
    "videos": {},
    "decks": decks,
    "games": games,
    "quiz": quiz,
    "modules": modules,
}


def check(c: dict) -> None:
    """Catch the easy mistakes before the loader does: unknown or unused pictures."""
    used = set()
    for deck in c["decks"].values():
        for s in deck:
            for b in s["blocks"]:
                if b.get("assetRef", "").startswith("picture:"):
                    used.add(b["assetRef"][8:])
            ref = s.get("background", {}).get("assetRef", "")
            if ref:
                used.add(ref[8:])
    for g in c["games"].values():
        # The hunt's own picture, plus every photo card and story scene.
        faces = [g["config"]] + g["config"].get("cards", []) + g["config"].get("scenarios", [])
        for face in faces:
            ref = face.get("imageUrl", "")
            if ref.startswith("picture:"):
                used.add(ref[8:])
    missing = used - set(c["pictures"])
    unused = set(c["pictures"]) - used - {"cover"}
    assert not missing, f"pictures used but not listed: {missing}"
    assert not unused, f"pictures listed but not used: {unused}"
    words = sum(len(s["narration"]["script"].split()) for d in c["decks"].values() for s in d)
    slides = sum(len(d) for d in c["decks"].values())
    print(f"{slides} slides, {words} words of narration (~{words / 150:.0f} min)")


if __name__ == "__main__":
    check(course)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(course, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("wrote", OUT.relative_to(LIBRARY.parent.parent.parent))
