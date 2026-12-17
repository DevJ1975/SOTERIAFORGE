"""Site profile: the few plant-specific facts a generic course fills in for a tenant.

A slide's text can carry `{{site.<slot>}}` (Forge Manufacturing does, in "At your site"
bullets). When a learner opens the deck, `fill` swaps each token for the tenant's value,
or for the slot's generic wording when the tenant hasn't set one, so a course reads well
before anyone fills the profile in. Tenant admins set the values in the admin app
(Site profile page); the slots are fixed here.
"""

import re
from typing import Any

# slot: (label, generic wording used until the tenant sets a value, hint for the admin)
SLOTS: dict[str, tuple[str, str, str]] = {
    "report_method": (
        "How to report a hazard or near miss",
        "use your plant's reporting system, or tell your supervisor",
        "e.g. Use the Forge app's report button, or tell your lead.",
    ),
    "safety_contact": (
        "Safety contact",
        "your supervisor or your plant's safety lead",
        "e.g. Maria Lopez, EHS manager, ext. 214",
    ),
    "emergency_number": (
        "Emergency number",
        "the emergency number posted by your phone",
        "e.g. Dial 911, then call the guard shack at ext. 5000",
    ),
    "assembly_point": (
        "Evacuation assembly point",
        "the spot marked on your posted evacuation map",
        "e.g. North parking lot, by the flagpole",
    ),
    "sds_location": (
        "Where to find safety data sheets",
        "ask your supervisor where they're kept",
        "e.g. The SDS binder in the maintenance office, or the SDS app",
    ),
    # Added for the standalone HazCom course: workers have a right to see the written
    # program (1910.1200(e)), so the course tells them where it is kept.
    "hazcom_program_location": (
        "Where the written HazCom program is kept",
        "ask your supervisor where it's kept",
        "e.g. Blue binder in the EHS office, or the HazCom page on the intranet",
    ),
    "spill_kit": (
        "Spill kit locations",
        "ask your supervisor where they're kept",
        "e.g. Yellow cabinets by docks 2 and 6",
    ),
    # Not shown in course text: it switches on state add-ons, e.g. a California site's
    # learners get "Hazard Communication: California" after Your Right to Know
    # (Course.follow_ups, apps/learning/progress.py).
    "site_state": (
        "US state of this site (two letters)",
        "",
        "e.g. CA. Turns on state add-on courses such as HazCom California.",
    ),
    "rescue_number": (
        "Confined space rescue call",
        "your plant's emergency number",
        "e.g. Radio channel 1, then call the fire brigade at ext. 5911",
    ),
    # Added for the hospitality courses (hotels, casinos, restaurants). Each one answers
    # a "who do I call / where is it" question that differs at every property, so the
    # course says the safe generic thing until an admin fills it in.
    "sharps_contact": (
        "Who picks up needles and cleans up blood",
        "your supervisor or security, and don't touch it yourself",
        "e.g. Security, radio channel 3, or ext. 4400",
    ),
    "panic_button": (
        "How to call for help when working alone",
        "ask your supervisor how to call for help when you're alone",
        "e.g. Press the safety button on your badge, or call security on ext. 4400",
    ),
    "safety_committee": (
        "Safety committee members",
        "ask your supervisor who is on the safety committee",
        "e.g. Ana (housekeeping), Ray (kitchen), Lee (engineering); meets 1st Tuesday",
    ),
    "eyewash_location": (
        "Nearest eyewash stations",
        "ask your supervisor where the nearest eyewash is",
        "e.g. Housekeeping closet on every floor, dish room, laundry by the dosing pumps",
    ),
    # Added for the oil and gas courses. The first two are switches, not course text:
    # `energy_paths` says which oil and gas paths this company trains on (a drilling
    # contractor turns on Upstream, a pipeline company Midstream, a refiner Downstream),
    # and `facility_type` lets a course pick the right scene, e.g. a surface BOP on a
    # jackup versus a subsea BOP on a drillship. The rest are installation facts the
    # Offshore Core fills in, because alarm sounds and muster points differ on every rig.
    "energy_paths": (
        "Oil and gas paths this company trains on",
        "",
        "Any of: upstream, midstream, downstream (comma separated). Blank shows every path.",
    ),
    "facility_type": (
        "Main type of oil and gas facility",
        "",
        "One of: fixed_platform, floating_production, drilling_floater, jackup, onshore.",
    ),
    "alarm_signals": (
        "What the alarms sound like on this installation",
        "the alarm signals on your installation's station bill, taught at your induction",
        "e.g. General alarm: steady bell. Gas/H2S: yelling siren + blue light. Abandon: long blasts.",
    ),
    "primary_muster": (
        "Primary muster station",
        "the muster station on your station bill or T-card",
        "e.g. Galley, main deck, port side",
    ),
    "lifeboat_station": (
        "Lifeboat station",
        "the lifeboat station on your station bill",
        "e.g. Lifeboat 2, starboard aft",
    ),
    "ptw_system": (
        "Name of the permit to work system",
        "your installation's permit to work system",
        "e.g. ePTW in the control room; permits displayed on the board at the job",
    ),
    "standing_orders_location": (
        "Where the driller's well control standing orders are posted",
        "the driller's standing orders posted in the driller's cabin",
        "e.g. Driller's cabin, left of the chair, and in the toolpusher's office",
    ),
    "stop_work_contact": (
        "Who to tell after you stop a job",
        "your supervisor or the person in charge",
        "e.g. Your toolpusher, or the OIM on radio channel 1",
    ),
}
# Allowed values for the two oil and gas switches (lower case, as stored).
ENERGY_PATHS = ("upstream", "midstream", "downstream")
FACILITY_TYPES = ("fixed_platform", "floating_production", "drilling_floater", "jackup", "onshore")
MAX_LENGTH = 200
TOKEN = re.compile(r"\{\{\s*site\.([a-z_]+)\s*\}\}")


def problems(values: dict) -> list[str]:
    """What is wrong with `values`, in words a tenant admin can act on (empty when fine)."""
    found = []
    for key, value in values.items():
        if key not in SLOTS:
            found.append(f"Unknown site profile field '{key}'.")
        elif not isinstance(value, str):
            found.append(f"'{key}' must be text.")
        elif len(" ".join(value.split())) > MAX_LENGTH:
            found.append(f"'{key}' is longer than {MAX_LENGTH} characters.")
        elif (
            key == "site_state"
            and value.strip()
            and not re.fullmatch(r"[A-Za-z]{2}", value.strip())
        ):
            found.append("Write the state as two letters, for example CA.")
        elif key == "energy_paths" and value.strip():
            wrong = [p for p in _paths(value) if p not in ENERGY_PATHS]
            if wrong:
                found.append(
                    f"Unknown oil and gas path '{wrong[0]}'. Use upstream, midstream or downstream."
                )
        elif (
            key == "facility_type"
            and value.strip()
            and value.strip().lower() not in FACILITY_TYPES
        ):
            found.append("Facility type must be one of: " + ", ".join(FACILITY_TYPES) + ".")
    return found


def _paths(raw: str) -> list[str]:
    """'Upstream, midstream' -> ['upstream', 'midstream'] (commas or spaces both work)."""
    return [p for p in re.split(r"[\s,]+", raw.lower()) if p]


def clean(values: dict) -> dict[str, str]:
    """Known slots only, trimmed; a blank value removes the slot. Raises on `problems()`."""
    if found := problems(values):
        raise ValueError(found[0])
    tidy = {key: " ".join(value.split()) for key, value in values.items()}
    if "site_state" in tidy:
        tidy["site_state"] = tidy["site_state"].upper()
    if "energy_paths" in tidy:
        # Stored in a fixed order without repeats, so "midstream,upstream,upstream" and
        # "upstream, midstream" save the same and the admin page shows it tidily.
        chosen = set(_paths(tidy["energy_paths"]))
        tidy["energy_paths"] = ", ".join(p for p in ENERGY_PATHS if p in chosen)
    if "facility_type" in tidy:
        tidy["facility_type"] = tidy["facility_type"].lower()
    return {key: value for key, value in tidy.items() if value}


def value(profile: dict | None, key: str) -> str:
    """The tenant's value for a slot, else its generic wording ('' for unknown slots)."""
    if key not in SLOTS:
        return ""
    custom = (profile or {}).get(key)
    return custom if isinstance(custom, str) and custom.strip() else SLOTS[key][1]


def fill(data: Any, profile: dict | None) -> Any:
    """`data` with every `{{site.<slot>}}` in its strings filled in (a new object)."""
    if isinstance(data, str):
        return TOKEN.sub(lambda m: value(profile, m.group(1)), data) if "{{" in data else data
    if isinstance(data, list):
        return [fill(item, profile) for item in data]
    if isinstance(data, dict):
        return {key: fill(item, profile) for key, item in data.items()}
    return data


def describe(profile: dict | None) -> list[dict]:
    """Every slot with its label, generic wording, hint and the tenant's value."""
    profile = profile or {}
    return [
        {
            "key": key,
            "label": label,
            "default": default,
            "hint": hint,
            "value": profile.get(key, ""),
        }
        for key, (label, default, hint) in SLOTS.items()
    ]


def energy_paths(profile: dict | None) -> set[str] | None:
    """The oil and gas paths a tenant turned on, or None when they haven't chosen.

    None means "show every path": a company that hasn't set this yet (or isn't in oil and
    gas at all) keeps seeing whatever its admins published, exactly as before.
    """
    raw = (profile or {}).get("energy_paths")
    if not isinstance(raw, str) or not raw.strip():
        return None
    return {p for p in _paths(raw) if p in ENERGY_PATHS}
