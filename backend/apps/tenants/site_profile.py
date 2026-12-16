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
    "rescue_number": (
        "Confined space rescue call",
        "your plant's emergency number",
        "e.g. Radio channel 1, then call the fire brigade at ext. 5911",
    ),
    # Added for the Heat Illness Prevention course. The heat lessons point workers to real
    # places and people at their site: where the water is, where to cool down, who runs the
    # heat plan (Nevada's rule wants a named person) and where the written plan is kept.
    "water_locations": (
        "Drinking water locations",
        "ask your supervisor where cool drinking water is kept",
        "e.g. Water coolers at docks 1 and 4, and the break room fountain",
    ),
    "cooldown_area": (
        "Cool-down / rest area",
        "ask your supervisor where the shaded or air-conditioned rest area is",
        "e.g. Air-conditioned break room by door 3, or the shade tent by the yard",
    ),
    "heat_designee": (
        "Heat plan coordinator",
        "your supervisor or your site's safety lead",
        "e.g. Luis Ortega, shift lead, radio channel 2",
    ),
    "heat_plan_location": (
        "Where the written heat plan is kept",
        "ask your supervisor where it's kept",
        "e.g. Safety board in the break room, or the EHS page on the intranet",
    ),
}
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
    return found


def clean(values: dict) -> dict[str, str]:
    """Known slots only, trimmed; a blank value removes the slot. Raises on `problems()`."""
    if found := problems(values):
        raise ValueError(found[0])
    tidy = {key: " ".join(value.split()) for key, value in values.items()}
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
