"""What the sales demo tenant holds: a made-up distribution company, its people, the
positions in its training matrix and two short courses of its own.

Used by `manage.py seed_showcase`. Everything here is fiction: the company, the people
and the email domain (`.example` is reserved and never delivers mail).

Each person's `story` says how far they are in each course, so the dashboards, matrix and
compliance report have something true to show: finished, part way, overdue, a quiz failed
then passed, a practical evaluation that needs practice, a new hire who starts next week.
"""

COMPANY = "Granite Peak Distribution"
EMAIL_DOMAIN = "granitepeak.example"
BRAND_COLORS = {"primary": "#B45309", "accent": "#0F766E"}

# Course keys used below -> the course title the loaders create.
FORKLIFT = "forklift"  # seed_forklift_demo: Coach Ray, slides, activities, quiz
CLASSROOM = "classroom"  # seed_forklift_classroom: instructor-led SCORM course
HAZCOM = "hazcom"
LOTO = "loto"
SPRINT = "sprint"  # the short, gamified one for showing XP, levels and badges

POSITIONS = [
    {
        "code": "FLO",
        "name": "Forklift Operator",
        "description": "Sit-down counterbalance trucks in the receiving and shipping docks.",
        "requires": [
            # course, onboarding, start offset days, due within days, refresher months
            (HAZCOM, True, 0, 7, 12),
            (FORKLIFT, True, 0, 14, 36),
            (CLASSROOM, False, 7, 30, 36),
            (SPRINT, False, 0, 14, None),
        ],
    },
    {
        "code": "WHA",
        "name": "Warehouse Associate",
        "description": "Picking, packing and staging on the warehouse floor.",
        "requires": [
            (HAZCOM, True, 0, 7, 12),
            (LOTO, False, 0, 30, 12),
            (SPRINT, False, 0, 14, None),
        ],
    },
    {
        "code": "MNT",
        "name": "Maintenance Technician",
        "description": "Conveyors, dock levelers and battery room upkeep.",
        "requires": [
            (LOTO, True, 0, 7, 12),
            (HAZCOM, True, 0, 7, 12),
            (SPRINT, False, 0, 14, None),
        ],
    },
    {
        "code": "SUP",
        "name": "Shift Supervisor",
        "description": "Runs a shift and signs off practical evaluations.",
        "requires": [
            (HAZCOM, False, 0, 14, 12),
            (LOTO, False, 0, 30, 12),
            (FORKLIFT, False, 0, 30, 36),
        ],
    },
]

# Staff. `login` marks the accounts the person giving the demo signs in with.
STAFF = [
    {
        "key": "admin",
        "name": "Dana Whitfield",
        "email": "dana.whitfield",
        "role": "tenant_admin",
        "avatar": "safety-lead",
        "login": "Admin (safety and training manager)",
    },
    {
        "key": "marcus",
        "name": "Marcus Reyes",
        "email": "marcus.reyes",
        "role": "instructor",
        "avatar": "crew-lead",
        "position": "SUP",
        "hired_days_ago": 900,
        "login": "Supervisor / instructor",
        "story": {HAZCOM: "done", LOTO: "done", FORKLIFT: "done"},
    },
    {
        "key": "priya",
        "name": "Priya Natarajan",
        "email": "priya.natarajan",
        "role": "instructor",
        "avatar": "mechanic",
        "position": "SUP",
        "hired_days_ago": 640,
        "story": {HAZCOM: "done", LOTO: "done", FORKLIFT: "done"},
    },
]

# Learners. `story` per course: "done", a number of lessons done, or absent (not started).
# `quiz`: scores of each attempt at the course's graded quiz, oldest first.
# `practical`: forklift practical evaluation ("pass" or the ids of skills that need practice).
LEARNERS = [
    {
        "key": "alex",
        "name": "Alex Rivera",
        "email": "alex.rivera",
        "avatar": "forklift-operator",
        "position": "FLO",
        "supervisor": "marcus",
        "hired_days_ago": 12,
        "login": "Learner, part way through the forklift course",
        "story": {HAZCOM: "done", FORKLIFT: 3},
    },
    {
        "key": "jordan",
        "name": "Jordan Lee",
        "email": "jordan.lee",
        "avatar": "",
        "position": "FLO",
        "supervisor": "marcus",
        "hired_days_ago": 1,
        "login": "Learner, brand-new hire with nothing started",
        "story": {},
    },
    {
        "key": "tasha",
        "name": "Tasha Brooks",
        "email": "tasha.brooks",
        "avatar": "welder",
        "position": "FLO",
        "supervisor": "marcus",
        "hired_days_ago": 75,
        "story": {HAZCOM: "done", FORKLIFT: "done", CLASSROOM: "done", SPRINT: "recent"},
        "quiz": {FORKLIFT: [90]},
        "practical": "pass",
    },
    {
        "key": "omar",
        "name": "Omar Haddad",
        "email": "omar.haddad",
        "avatar": "ironworker",
        "position": "FLO",
        "supervisor": "marcus",
        "hired_days_ago": 60,
        "story": {HAZCOM: "done", FORKLIFT: "done", CLASSROOM: 6},
        "quiz": {FORKLIFT: [70, 90]},
        "practical": ["05", "07"],
    },
    {
        "key": "kim",
        "name": "Kimberly Nguyen",
        "email": "kim.nguyen",
        "avatar": "hard-hat",
        "position": "FLO",
        "supervisor": "marcus",
        "hired_days_ago": 48,
        "story": {HAZCOM: "done", FORKLIFT: 8, SPRINT: "recent"},
        "quiz": {FORKLIFT: [60]},
    },
    {
        "key": "ray",
        "name": "Raymond Ortiz",
        "email": "raymond.ortiz",
        "avatar": "",
        "position": "FLO",
        "supervisor": "marcus",
        "hired_days_ago": 41,
        "story": {HAZCOM: 1},
    },
    {
        "key": "ellie",
        "name": "Ellie Carter",
        "email": "ellie.carter",
        "avatar": "lineman",
        "position": "FLO",
        "supervisor": "marcus",
        "hired_days_ago": 120,
        "story": {HAZCOM: "done", FORKLIFT: "done", CLASSROOM: "done", SPRINT: "recent"},
        "quiz": {FORKLIFT: [100], HAZCOM: [100]},
        "practical": "pass",
    },
    {
        "key": "dev",
        "name": "Devon Price",
        "email": "devon.price",
        "avatar": "gear-works",
        "position": "WHA",
        "supervisor": "marcus",
        "hired_days_ago": 30,
        "story": {HAZCOM: "done", LOTO: 1},
    },
    {
        "key": "sofia",
        "name": "Sofia Morales",
        "email": "sofia.morales",
        "avatar": "hazmat-tech",
        "position": "WHA",
        "supervisor": "marcus",
        "hired_days_ago": 95,
        "story": {HAZCOM: "done", LOTO: "done", SPRINT: "recent"},
        "quiz": {HAZCOM: [80], LOTO: [100]},
    },
    {
        "key": "ben",
        "name": "Ben Okafor",
        "email": "ben.okafor",
        "avatar": "",
        "position": "WHA",
        "supervisor": "marcus",
        "hired_days_ago": 55,
        "story": {},
    },
    {
        "key": "grace",
        "name": "Grace Kowalski",
        "email": "grace.kowalski",
        "avatar": "electrician",
        "position": "MNT",
        "supervisor": "priya",
        "hired_days_ago": 210,
        "story": {LOTO: "done", HAZCOM: "done", SPRINT: "recent"},
        "quiz": {LOTO: [60, 100], HAZCOM: [100]},
    },
    {
        "key": "luis",
        "name": "Luis Fernandez",
        "email": "luis.fernandez",
        "avatar": "high-voltage",
        "position": "MNT",
        "supervisor": "priya",
        "hired_days_ago": 26,
        "story": {LOTO: "done", HAZCOM: 1},
        "quiz": {LOTO: [80]},
    },
    {
        "key": "hana",
        "name": "Hana Sato",
        "email": "hana.sato",
        "avatar": "wrench-shield",
        "position": "MNT",
        "supervisor": "priya",
        "starts_in_days": 6,
        "story": {},
    },
    # Dock crew on shared tablets: no company email, they sign in with a username and PIN.
    {
        "key": "tj",
        "name": "T.J. Wallace",
        "username": "tj.wallace",
        "avatar": "miner",
        "position": "WHA",
        "supervisor": "marcus",
        "hired_days_ago": 33,
        "login": "Dock worker on a shared tablet (username and PIN)",
        "story": {HAZCOM: "done", LOTO: 1},
    },
    {
        "key": "rosa",
        "name": "Rosa Delgado",
        "username": "rosa.delgado",
        "avatar": "fire-extinguisher",
        "position": "WHA",
        "supervisor": "marcus",
        "hired_days_ago": 18,
        "story": {HAZCOM: 1},
    },
]

# Crews for the leaderboard.
COHORT = "Q4 2026 Dock Crews"
CREWS = {
    "Day Shift": ["marcus", "tasha", "omar", "ellie", "sofia", "tj", "alex"],
    "Night Shift": ["priya", "kim", "ray", "dev", "grace", "luis", "rosa", "ben"],
}


def _slide(sid, title, bullets=None, callout=None, *, layout="content", text=None):
    blocks = []
    if text:
        blocks.append({"type": "text", "id": f"{sid}-t", "text": text})
    if bullets:
        blocks.append({"type": "bullets", "id": f"{sid}-b", "items": bullets})
    if callout:
        tone, words = callout
        blocks.append({"type": "callout", "id": f"{sid}-c", "tone": tone, "text": words})
    slide = {"id": sid, "title": title, "layout": layout, "transition": "fade", "blocks": blocks}
    if layout == "title":
        slide["background"] = {"kind": "color", "color": "#0F172A"}
    return slide


def _mcq(qid, prompt, options, correct, why):
    return {
        "id": qid,
        "type": "mcq",
        "prompt": prompt,
        "points": 1,
        "options": [
            {"id": chr(97 + n), "text": text, **({"isCorrect": True} if n == correct else {})}
            for n, text in enumerate(options)
        ],
        "answerKey": [],
        "feedback": {"correct": why, "incorrect": why},
    }


def _tf(qid, prompt, answer, why):
    return {
        "id": qid,
        "type": "true_false",
        "prompt": prompt,
        "points": 1,
        "options": [
            {"id": "true", "text": "True", **({"isCorrect": True} if answer else {})},
            {"id": "false", "text": "False", **({} if answer else {"isCorrect": True})},
        ],
        "answerKey": [],
        "feedback": {"correct": why, "incorrect": why},
    }


COURSES = {
    HAZCOM: {
        "title": "Hazard Communication: Read the Label",
        "summary": "Labels, pictograms and safety data sheets, in 10 minutes.",
        "description": (
            "What the label and the safety data sheet tell you before you open a container, "
            "and what to do with a secondary container. Based on OSHA's Hazard Communication "
            "Standard (29 CFR 1910.1200). Your site's written program and chemical list "
            "still apply."
        ),
        "tags": ["HazCom", "GHS", "29 CFR 1910.1200"],
        "modules": [
            {
                "title": "1. Labels and safety data sheets",
                "slides": {
                    "title": "Read the label",
                    "minutes": 6,
                    "xp": 30,
                    "tags": ["29 CFR 1910.1200(f)", "29 CFR 1910.1200(g)"],
                    "slides": [
                        _slide(
                            "h1",
                            "Read the label",
                            layout="title",
                            text="Every container tells you how it can hurt you. Read it first.",
                        ),
                        _slide(
                            "h2",
                            "What's on a shipped container's label",
                            [
                                "Product identifier: what's in the container.",
                                "Signal word: Danger (more severe) or Warning.",
                                "Hazard statements: what it can do to you.",
                                "Pictograms: red-bordered diamonds.",
                                "Precautionary statements: how to stay safe.",
                                "Supplier name, address and phone number.",
                            ],
                            ("rule", "29 CFR 1910.1200(f)(1)"),
                        ),
                        _slide(
                            "h3",
                            "The safety data sheet",
                            [
                                "Sixteen sections, in the same order on every SDS.",
                                "Section 2: the hazards.",
                                "Section 4: first aid.",
                                "Section 8: exposure limits and the PPE to wear.",
                                "SDSs must be easy to reach on every shift.",
                            ],
                            ("tip", "Know where your area's SDS binder or station is."),
                        ),
                        _slide(
                            "h4",
                            "Secondary containers",
                            [
                                "Pour it into a spray bottle or a pail? Label that too.",
                                "The label names the product and its hazards.",
                                "The exception: you fill it and use it all yourself, right away.",
                            ],
                            ("hazard", "An unlabeled bottle is a mystery to the next person."),
                        ),
                        _slide(
                            "h5",
                            "Up next",
                            layout="title",
                            text="Five questions. You need four right to pass.",
                        ),
                    ],
                },
                "quiz": {
                    "title": "HazCom check",
                    "pass": 80,
                    "questions": [
                        _mcq(
                            "hq1",
                            "Which signal word means the more severe hazard?",
                            ["Warning", "Danger", "Caution", "Notice"],
                            1,
                            "Danger is for the more severe hazards, Warning for the less "
                            "severe. [29 CFR 1910.1200(c)]",
                        ),
                        _mcq(
                            "hq2",
                            "Which SDS section tells you the PPE to wear?",
                            ["Section 2", "Section 4", "Section 8", "Section 16"],
                            2,
                            "Section 8 covers exposure controls and personal protection. "
                            "[29 CFR 1910.1200 App. D]",
                        ),
                        _tf(
                            "hq3",
                            "Safety data sheets must be readily accessible to you during "
                            "your shift.",
                            True,
                            "The employer keeps them readily accessible in your work area on "
                            "every shift. [29 CFR 1910.1200(g)(8)]",
                        ),
                        _tf(
                            "hq4",
                            "A spray bottle you fill for the next shift doesn't need a label.",
                            False,
                            "Only a container you fill and use up yourself, right away, can "
                            "skip the label. [29 CFR 1910.1200(f)(6), (f)(8)]",
                        ),
                        _mcq(
                            "hq5",
                            "What shape and color is a GHS pictogram's border?",
                            [
                                "A red diamond",
                                "A yellow triangle",
                                "A blue circle",
                                "A black square",
                            ],
                            0,
                            "GHS pictograms are black symbols in a red-bordered diamond. "
                            "[29 CFR 1910.1200 App. C]",
                        ),
                    ],
                },
            }
        ],
    },
    LOTO: {
        "title": "Lockout/Tagout Awareness",
        "summary": "What a lock and tag mean, and why only the person who put it on takes it off.",
        "description": (
            "For employees who work near machines that are serviced under lockout. Covers "
            "what lockout is for, what a lock and tag mean and what you must never do. "
            "Based on OSHA's Control of Hazardous Energy standard (29 CFR 1910.147). This "
            "course does not qualify you to perform lockout: authorized employees get "
            "machine-specific training."
        ),
        "tags": ["LOTO", "29 CFR 1910.147"],
        "modules": [
            {
                "title": "1. Hazardous energy",
                "slides": {
                    "title": "Locks, tags and you",
                    "minutes": 7,
                    "xp": 30,
                    "tags": ["29 CFR 1910.147(c)", "29 CFR 1910.147(e)"],
                    "slides": [
                        _slide(
                            "l1",
                            "Locks, tags and you",
                            layout="title",
                            text="A lock on a machine means someone's hands are inside it.",
                        ),
                        _slide(
                            "l2",
                            "Why we lock out",
                            [
                                "Machines store energy: electrical, hydraulic, pneumatic, "
                                "gravity, springs.",
                                "A start-up during service can crush, cut or shock.",
                                "Lockout keeps the energy off until the work is done.",
                            ],
                        ),
                        _slide(
                            "l3",
                            "How an authorized employee locks out",
                            [
                                "Tell the people affected.",
                                "Shut the machine down the normal way.",
                                "Isolate every energy source.",
                                "Put on their own lock and tag.",
                                "Release or block stored energy.",
                                "Verify: try to start it.",
                            ],
                            ("rule", "29 CFR 1910.147(d)"),
                        ),
                        _slide(
                            "l4",
                            "What you must never do",
                            [
                                "Never remove or bypass someone else's lock or tag.",
                                "Never try to start a machine that's locked or tagged out.",
                                "A tag is a warning only: it doesn't physically stop anyone.",
                            ],
                            ("hazard", "Only the person who put the lock on takes it off."),
                        ),
                        _slide(
                            "l5",
                            "Up next",
                            layout="title",
                            text="Five questions. You need four right to pass.",
                        ),
                    ],
                },
                "quiz": {
                    "title": "LOTO awareness check",
                    "pass": 80,
                    "questions": [
                        _mcq(
                            "lq1",
                            "Who may remove a lockout lock?",
                            [
                                "Any supervisor",
                                "The employee who applied it",
                                "The next shift's operator",
                                "Anyone with a key",
                            ],
                            1,
                            "Each lock is removed by the employee who applied it (a special "
                            "supervised procedure covers the rare exception). "
                            "[29 CFR 1910.147(e)(3)]",
                        ),
                        _tf(
                            "lq2",
                            "A tag alone physically keeps a machine from starting.",
                            False,
                            "Tags are warning devices only; they don't restrain anything. "
                            "[29 CFR 1910.147(c)(7)(ii)]",
                        ),
                        _mcq(
                            "lq3",
                            "You see a conveyor with a lock and tag on its disconnect. "
                            "What do you do?",
                            [
                                "Press start to check if it's fixed",
                                "Leave it alone and keep clear",
                                "Remove the tag if it looks old",
                                "Ask a coworker to restart it",
                            ],
                            1,
                            "Never try to start equipment that is locked or tagged out. "
                            "[29 CFR 1910.147(c)(7)(i)(B)]",
                        ),
                        _mcq(
                            "lq4",
                            "What's the last step before work begins on a locked-out machine?",
                            [
                                "Tell the supervisor",
                                "Verify it won't start",
                                "Remove the guard",
                                "Turn the power back on",
                            ],
                            1,
                            "Verify isolation: try to start it, then return controls to off. "
                            "[29 CFR 1910.147(d)(6)]",
                        ),
                        _tf(
                            "lq5",
                            "Gravity and compressed springs can be hazardous energy.",
                            True,
                            "Stored energy includes gravity, springs, hydraulics and air "
                            "pressure, not just electricity. [29 CFR 1910.147(b)]",
                        ),
                    ],
                },
            }
        ],
    },
    SPRINT: {
        "title": "Safety Sprint: 5-Minute Challenge",
        "summary": "Three quick rounds. Earn XP, level up and grab a badge.",
        "description": (
            "A short, game-style refresher on everyday warehouse calls: spills, blocked "
            "exits, damaged cords, near misses and safety sign colors. Three quick rounds, "
            "about five minutes. Each round pays XP, and finishing the course earns a badge."
        ),
        "tags": ["Gamified", "Refresher", "General safety"],
        "modules": [
            {
                "title": "1. The challenge",
                "games": [
                    {
                        "title": "Round 1: Quick calls",
                        "minutes": 2,
                        "xp": 100,
                        "tags": ["29 CFR 1910.22", "29 CFR 1910.37"],
                        "config": {
                            "kind": "scenario_cards",
                            "title": "Quick calls: what do you do?",
                            "passMark": 60,
                            "showImmediateFeedback": True,
                            "scenarios": [
                                {
                                    "id": "spill",
                                    "prompt": "There's a puddle of hydraulic oil in a busy aisle.",
                                    "choices": [
                                        {
                                            "id": "a",
                                            "text": "Step around it and keep going",
                                            "isCorrect": False,
                                            "feedback": "The next person might not see it.",
                                        },
                                        {
                                            "id": "b",
                                            "text": "Guard it, warn people and report it",
                                            "isCorrect": True,
                                            "feedback": "Right: floors are kept clean and dry. "
                                            "[29 CFR 1910.22(a)]",
                                        },
                                        {
                                            "id": "c",
                                            "text": "Cover it with cardboard",
                                            "isCorrect": False,
                                            "feedback": "Cardboard hides it and slides.",
                                        },
                                    ],
                                },
                                {
                                    "id": "exit",
                                    "prompt": "Pallets are parked in front of a fire exit.",
                                    "choices": [
                                        {
                                            "id": "a",
                                            "text": "Leave them, it's only for the shift",
                                            "isCorrect": False,
                                            "feedback": "A fire doesn't wait for the shift to end.",
                                        },
                                        {
                                            "id": "b",
                                            "text": "Get them moved now and tell your supervisor",
                                            "isCorrect": True,
                                            "feedback": "Exit routes stay clear at all times. "
                                            "[29 CFR 1910.37(a)(3)]",
                                        },
                                    ],
                                },
                                {
                                    "id": "cord",
                                    "prompt": "An extension cord has a cut with copper showing.",
                                    "choices": [
                                        {
                                            "id": "a",
                                            "text": "Wrap it with tape and use it",
                                            "isCorrect": False,
                                            "feedback": "A taped cord is still a damaged cord.",
                                        },
                                        {
                                            "id": "b",
                                            "text": "Unplug it, tag it out and report it",
                                            "isCorrect": True,
                                            "feedback": "Damaged cords come out of service. "
                                            "[29 CFR 1910.334(a)(2)]",
                                        },
                                    ],
                                },
                                {
                                    "id": "conveyor",
                                    "prompt": "A coworker reaches toward a running conveyor to "
                                    "clear a jammed box.",
                                    "choices": [
                                        {
                                            "id": "a",
                                            "text": "Tell them to stop: jams are cleared with it "
                                            "shut down and locked out",
                                            "isCorrect": True,
                                            "feedback": "Hands stay out of running machines. "
                                            "[29 CFR 1910.147]",
                                        },
                                        {
                                            "id": "b",
                                            "text": "Hold the box steady for them",
                                            "isCorrect": False,
                                            "feedback": "Now two people are at risk.",
                                        },
                                    ],
                                },
                                {
                                    "id": "nearmiss",
                                    "prompt": "A carton falls off a rack and lands where you "
                                    "were standing a second ago. Nobody is hurt.",
                                    "choices": [
                                        {
                                            "id": "a",
                                            "text": "Shrug it off, nobody got hurt",
                                            "isCorrect": False,
                                            "feedback": "Next time someone may be standing there.",
                                        },
                                        {
                                            "id": "b",
                                            "text": "Report the near miss",
                                            "isCorrect": True,
                                            "feedback": "Near misses are free lessons.",
                                        },
                                    ],
                                },
                            ],
                        },
                    },
                    {
                        "title": "Round 2: Match the sign",
                        "minutes": 2,
                        "xp": 100,
                        "tags": ["ANSI Z535.2"],
                        "config": {
                            "kind": "match_pairs",
                            "title": "Match each signal word to its color",
                            "shuffle": True,
                            "pairs": [
                                {
                                    "id": "danger",
                                    "question": {"id": "danger-q", "label": "DANGER"},
                                    "answer": {"id": "danger-a", "label": "Red"},
                                },
                                {
                                    "id": "warning",
                                    "question": {"id": "warning-q", "label": "WARNING"},
                                    "answer": {"id": "warning-a", "label": "Orange"},
                                },
                                {
                                    "id": "caution",
                                    "question": {"id": "caution-q", "label": "CAUTION"},
                                    "answer": {"id": "caution-a", "label": "Yellow"},
                                },
                                {
                                    "id": "notice",
                                    "question": {"id": "notice-q", "label": "NOTICE"},
                                    "answer": {"id": "notice-a", "label": "Blue"},
                                },
                                {
                                    "id": "safety",
                                    "question": {"id": "safety-q", "label": "Safety instructions"},
                                    "answer": {"id": "safety-a", "label": "Green"},
                                },
                            ],
                        },
                    },
                ],
                "quiz": {
                    "title": "Round 3: Lightning round",
                    "pass": 75,
                    "xp": 60,
                    "questions": [
                        _mcq(
                            "sq1",
                            "What color is the header on a DANGER sign?",
                            ["Yellow", "Red", "Blue", "Green"],
                            1,
                            "DANGER signs use a red header. [ANSI Z535.2]",
                        ),
                        _tf(
                            "sq2",
                            "A near miss where nobody was hurt should still be reported.",
                            True,
                            "Reporting near misses fixes hazards before someone gets hurt.",
                        ),
                        _mcq(
                            "sq3",
                            "Exit routes must be kept...",
                            [
                                "Clear when the building is busy",
                                "Free and unobstructed at all times",
                                "Locked after hours",
                                "Clear only during drills",
                            ],
                            1,
                            "Exit routes stay free and unobstructed. [29 CFR 1910.37(a)(3)]",
                        ),
                        _tf(
                            "sq4",
                            "It's OK to clear a conveyor jam while it runs if you're quick.",
                            False,
                            "Shut it down and lock it out first. [29 CFR 1910.147]",
                        ),
                    ],
                },
            }
        ],
    },
}
