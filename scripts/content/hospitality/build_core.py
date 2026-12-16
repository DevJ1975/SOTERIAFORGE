"""Hospitality Safety: Front to Back of House, the core every hotel, casino and
restaurant employee takes. Coach Ray teaches it around one story, "Convention Weekend".

Plan doc (Claude Doc): https://claude.ai/artifact/QNGKpCndvhURoAK9i2amGx
Draft for Jay's technical review (OSHA #501 trainer).

Every rule a slide states is cited in a callout or the trainer notes. Anything a site
decides goes through a {{site.*}} slot, and narration never speaks a slot: it says
"on your screen" instead.

Run from the repo root:  python courses/hospitality/build_core.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from lib import (  # noqa: E402
    DARK, beat, bul, call, cap, card, course, lesson, pic, quiz_item, slide, spread, txt, write,
)

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "backend" / "data" / "library" / "hospitality" / "front_to_back"
TITLE = "Hospitality Safety: Front to Back of House"

D = {}

# --- C0 Convention Weekend ---------------------------------------------------------
D["c0"] = [
    slide("c0_1", "Convention Weekend", "media_right",
        "Meet Rosa. She's a room attendant at a big Las Vegas resort, and this weekend a trade "
        "show has every room sold. She has sixteen rooms on her board and the checkouts are "
        "running late. Downstairs, Marcus is on the hot line, two cooks short, with a banquet "
        "for eight hundred at seven. Over this course you'll follow their weekend, and every "
        "close call in it is one that happens in real hotels every week.",
        [pic("c0_1-p", "story_resort", "A room attendant pushing a loaded housekeeping cart down a long hotel corridor."),
         cap("c0_1-c", "Sold out. Short staffed. Busy."),
         bul("c0_1-b", ["Rosa: room attendant, 16 rooms.", "Marcus: line cook, two people short.", "A sold-out weekend."])],
        transition="fade",
        notes="Trainer: Rosa, Marcus, Dee and the resort are fictional. The close calls are typical of hotel and restaurant injury reports."),
    slide("c0_2", "Dee's two minutes", "media_left",
        "Their supervisor, Dee, starts every shift the same way. Two minutes, one photo, one "
        "hazard, one fix. Today it's wet floors by the service bar. Then she asks one question: "
        "what almost happened this week? That question matters. It's how a crew learns from "
        "the near miss instead of the injury. By the end of the weekend, you'll see why.",
        [pic("c0_2-p", "story_huddle", "A supervisor holding a short pre-shift huddle with housekeepers and cooks in a back-of-house corridor."),
         cap("c0_2-c", "One hazard. One fix."),
         bul("c0_2-b", ["Two-minute huddle every shift.", "One hazard, one fix.", "\"What almost happened this week?\""])]),
]

# --- C1 Speak up and report (LH.1) -------------------------------------------------
D["c1"] = [
    slide("c1_1", "Why people stay quiet", "media_right",
        "Let's be honest about why people don't report. You're busy and it feels small. You "
        "don't want to be the complainer. You worry it'll come back on you. And a sore back "
        "usually feels better by morning. Those are real reasons. But a hazard nobody reports "
        "stays there for the next person, and a strain you don't report today is a lot harder "
        "to get looked after next week.",
        [pic("c1_1-p", "busy_corridor", "A busy back-of-house corridor with room service carts and staff hurrying past."),
         cap("c1_1-c", "Small things become big things."),
         bul("c1_1-b", ["Too busy. Feels small.", "Don't want to complain.", "Worried it comes back on you."])],
        transition="fade"),
    slide("c1_2", "Tell it today", "media_left",
        "So here's the rule. Report it before your shift ends. That means injuries, even small "
        "ones. Near misses, the things that almost happened. And hazards, like a broken cart "
        "wheel or a leak. How you report at this property is on your screen. If you're not "
        "sure, tell your supervisor. That's always a right answer.",
        [pic("c1_2-p", "report_supervisor", "A housekeeper telling her supervisor about a problem in a hotel hallway, the supervisor writing it down."),
         cap("c1_2-c", "Report it before shift ends."),
         bul("c1_2-b", ["Injuries, even small.", "Near misses.", "Hazards."]),
         call("c1_2-k", "tip", "How to report here: {{site.report_method}}")]),
    slide("c1_3", "Your rights", "media_right",
        "You have rights at work. You have the right to training in a language you understand. "
        "You have the right to report injuries and hazards, and your employer can't punish you "
        "for it. And many properties have a safety committee with workers on it, so your crew "
        "has a voice. Your safety contact is on your screen.",
        [pic("c1_3-p", "committee", "A safety committee meeting in a hotel training room with housekeepers, cooks and engineers around a table."),
         cap("c1_3-c", "Speaking up is protected."),
         bul("c1_3-b", ["Training you understand.", "Report without being punished.", "A safety committee with workers on it."]),
         call("c1_3-k", "rule", "OSH Act 11(c); 29 CFR 1904.35. Safety contact: {{site.safety_contact}}")],
        notes="Trainer: 1904.35(b)(1)(iv) bars retaliation for reporting an injury; OSH Act 11(c) covers safety complaints. OSHA expects training in a language and vocabulary workers understand. Nevada adds NRS 618.383 (training in a language each employee understands; safety committee for employers with more than 25 employees): see the Nevada add-on."),
]

# --- C2 Slips, trips and falls (LH.2) ----------------------------------------------
D["c2"] = [
    slide("c2_1", "Why people step around it", "media_right",
        "Slips and trips are one of the most common ways people get hurt in hotels and kitchens. Most "
        "start the same way. Someone sees a spill, they're carrying a tray or pushing a cart, "
        "and they step around it because they're slammed. Then the next person comes around "
        "the corner and doesn't see it. Stepping around a spill doesn't remove it. It just "
        "passes it on.",
        [pic("c2_1-p", "spill_bar", "A puddle of ice water on the floor beside a busy casino service bar, a server carrying a tray nearby."),
         cap("c2_1-c", "Stepping around passes it on."),
         bul("c2_1-b", ["Slips and trips: a top cause of injuries.", "Busy people step around spills.", "The next person doesn't see it."])],
        transition="fade"),
    slide("c2_2", "Guard it, then call it in", "media_left",
        "When you see a spill, guard it first. Put a wet floor sign on it, or stand by it if you "
        "have to. Then clean it up, or call the person who does. A sign is the start, not the "
        "fix. Don't wipe it with your shoe or a bar towel and keep moving: that leaves a slick "
        "film. Wear your slip-resistant shoes every shift.",
        [pic("c2_2-p", "cone_spill", "A yellow wet-floor sign set over a spill in a hotel corridor while a houseperson mops it."),
         cap("c2_2-c", "Cone it. Call it in."),
         bul("c2_2-b", ["Guard it: sign, or stand by it.", "Clean it, or call who does.", "Slip-resistant shoes, every shift."]),
         call("c2_2-k", "rule", "Floors kept clean and dry where practicable. 29 CFR 1910.22(a)")]),
    slide("c2_3", "Trips: cords, mats, carts", "media_right",
        "Trips come from things in the walkway. Banquet cords run across a corridor. A mat with "
        "a curled edge. Boxes from the dock left in the hall. A cart parked across a service "
        "door. Fix what you can in a few seconds, like flattening a mat or moving your own cart. "
        "Report the rest. Keep exit doors and stairs clear, always.",
        [pic("c2_3-p", "trip_corridor", "A back-of-house hotel corridor with a curled floor mat edge, boxes and a cart partly blocking the way."),
         cap("c2_3-c", "Clear the path."),
         bul("c2_3-b", ["Cords, curled mats, boxes, carts.", "Fix it if it takes seconds.", "Report the rest.", "Exits and stairs: always clear."])]),
    slide("c2_4", "Ladders and step stools", "media_left",
        "Changing a bulb, reaching a high shelf, hanging a banner. Use a ladder or step stool, "
        "never a chair, a bucket or a stack of boxes. Look it over first: feet, rungs, locks. "
        "Set it on a dry, level floor, face it, and keep three points of contact. If it's "
        "broken, tag it and don't use it.",
        [pic("c2_4-p", "ladder_good", "A hotel engineer on a stepladder on a dry floor changing a lobby light, both feet and one hand on the ladder."),
         cap("c2_4-c", "Ladder, not a chair."),
         bul("c2_4-b", ["Never a chair or a box.", "Check feet, rungs and locks.", "Dry, level floor.", "Three points of contact."]),
         call("c2_4-k", "rule", "Ladder inspection and use. 29 CFR 1910.23")]),
]

# --- C3 Chemicals (LH.3, LH.9) ------------------------------------------------------
D["c3"] = [
    slide("c3_1", "Why people mix", "media_right",
        "Here's a close call that happens every week. Someone's scrubbing a stained tub and "
        "it's not coming clean, so they add a little of something else to make it stronger. It "
        "makes sense: two cleaners should clean twice as well. But some cleaners make a toxic "
        "gas together, and in a small bathroom you breathe it before you smell it.",
        [pic("c3_1-p", "bathroom_clean", "A room attendant in gloves cleaning a hotel bathtub, two spray bottles on the edge of the tub."),
         cap("c3_1-c", "Stronger can mean toxic."),
         bul("c3_1-b", ["It seems logical.", "Some mixes make toxic gas.", "Small rooms fill fast."])],
        transition="fade"),
    slide("c3_2", "Never mix these", "media_left",
        "Never mix bleach with anything but water. Bleach plus ammonia, like many glass "
        "cleaners, makes chloramine gas. Bleach plus an acid, like toilet bowl cleaner, lime "
        "remover or vinegar, makes chlorine gas. In the pool room the same goes for pool acid "
        "and chlorine. One product at a time, and rinse with water between.",
        [pic("c3_2-p", "never_mix", "Two cleaning bottles held apart by a gloved hand over a hotel bathroom counter."),
         cap("c3_2-c", "One product at a time."),
         bul("c3_2-b", ["Bleach + ammonia = toxic gas.", "Bleach + acid = chlorine gas.", "Acids: bowl cleaner, lime remover, vinegar.", "Rinse with water between."]),
         call("c3_2-k", "hazard", "Coughing, burning eyes or a sharp smell? Leave, close the door, report it.")],
        notes="Trainer: sodium hypochlorite + ammonia gives chloramines; + acids releases chlorine gas. The label's 'Do not mix' statement and SDS section 10 (incompatible materials) are the sources to point to."),
    slide("c3_3", "The label tells you what to wear", "media_right",
        "Every chemical you use has a label with pictures on it. The corrosion picture, a hand "
        "and a bar being eaten away, means it burns skin and eyes: goggles and gloves, even for "
        "a quick refill. The exclamation mark means it can irritate. The label and the safety "
        "data sheet say exactly what to wear. Where the data sheets are kept is on your screen.",
        [pic("c3_3-p", "label_corr", "A cleaning concentrate label showing the corrosion pictogram and the word Danger."),
         cap("c3_3-c", "Read the label. Wear it."),
         bul("c3_3-b", ["Corrosion picture: goggles and gloves.", "Exclamation mark: irritant.", "The SDS has the details."]),
         call("c3_3-k", "rule", "29 CFR 1910.1200(h), 1910.132. SDS: {{site.sds_location}}")]),
    slide("c3_4", "Label every bottle", "media_left",
        "Use the dilution station, not a guess. When you fill a spray bottle, it gets a label "
        "with the product name and its hazards before it leaves the closet. An unlabeled bottle "
        "is a mystery nobody should use. If you find one, set it aside and tell your supervisor. "
        "And if a new product shows up that nobody's trained you on, ask before you use it.",
        [pic("c3_4-p", "dilution_station", "A wall-mounted chemical dilution station in a hotel housekeeping closet filling a labeled spray bottle."),
         cap("c3_4-c", "No label? Don't use it."),
         bul("c3_4-b", ["Dilution station, not a guess.", "Every bottle labeled.", "Unlabeled? Set it aside.", "New product? Ask first."])]),
    slide("c3_5", "Splash in the eye", "media_right",
        "If a chemical splashes in an eye, every second counts. Get to the eyewash and flush for "
        "fifteen minutes, holding the eye open. Don't stop early because it feels better. Have "
        "someone call for help while you rinse. Find your nearest eyewash before you need it. "
        "Its location is on your screen.",
        [pic("c3_5-p", "eyewash", "A kitchen worker flushing her eyes at a plumbed eyewash station while a coworker calls for help."),
         cap("c3_5-c", "Flush 15 minutes."),
         bul("c3_5-b", ["Eyewash, right away.", "Flush 15 minutes, eye held open.", "Someone calls for help."]),
         call("c3_5-k", "rule", "29 CFR 1910.151(c). Eyewash: {{site.eyewash_location}}")]),
]

# --- C4 Needles and blood (LH.4) ---------------------------------------------------
D["c4"] = [
    slide("c4_1", "Rosa's close call", "media_right",
        "Back to Rosa. Room twelve of sixteen, she's three rooms behind, and as she strips the "
        "bed she feels something hard in the sheet. Her first instinct is to shake the sheet out "
        "and see what falls. Anyone would. She's in a hurry and it's probably a pen. But it "
        "could be a needle, and shaking it, or reaching for it, is how a needle stick happens.",
        [pic("c4_1-p", "needle_sheet", "A room attendant pausing over a stripped hotel bed, a capless syringe partly visible in the folds of a white sheet."),
         cap("c4_1-c", "Feel something hard? Stop."),
         bul("c4_1-b", ["Hard object in the sheet.", "Instinct: shake it out.", "That's how sticks happen."])],
        transition="fade"),
    slide("c4_2", "Hands off, hand off", "media_left",
        "So stop. Don't shake, don't reach, don't feel for it, not even in gloves: gloves don't "
        "stop a needle point. Step back, keep others away, and call the trained person who picks "
        "up sharps here. Who that is is on your screen. Never reach blind under a bed or into "
        "a trash bag. Look first, with a flashlight if you need one.",
        [pic("c4_2-p", "sharps_pickup", "A trained hotel security officer using tongs to place a syringe into a red sharps container."),
         cap("c4_2-c", "Step back. Call it in."),
         bul("c4_2-b", ["Don't shake, reach or feel for it.", "Gloves don't stop a needle.", "Keep people away.", "Call the trained person."]),
         call("c4_2-k", "tip", "Sharps and blood cleanup here: {{site.sharps_contact}}")]),
    slide("c4_3", "Blood and body fluids", "media_right",
        "Blood on linen, a bloody towel, a cut from broken glass. Treat all blood as if it could "
        "carry disease. If it's your job and you're trained, wear gloves and follow the cleanup "
        "kit. If it isn't, don't touch it: hand it off. And if you're ever stuck or splashed, "
        "wash right away with soap and water and report it immediately, so you can see a doctor "
        "fast. Hours matter.",
        [pic("c4_3-p", "blood_linen", "A housekeeping supervisor in gloves placing stained linen into a red biohazard bag."),
         cap("c4_3-c", "Stuck? Wash, report, now."),
         bul("c4_3-b", ["Treat all blood as infectious.", "Not trained? Hand it off.", "Stuck or splashed: wash, report now."]),
         call("c4_3-k", "rule", "29 CFR 1910.1030")],
        notes="Trainer: OSHA's 1993 letter says hotel housekeepers usually have no occupational exposure, but the employer must assess tasks; handling blood-soaked linen is exposure. Employees designated to clean blood or pick up sharps need the full bloodborne pathogens training, with live questions and answers, yearly (1910.1030(g)(2)). This lesson is awareness only."),
]

# --- C5 Alarms, fire and emergencies (LH.5) ---------------------------------------
D["c5"] = [
    slide("c5_1", "Every alarm is real", "media_right",
        "When the fire alarm sounds, treat it as real. Guests will say it's probably a drill. "
        "They'll want to finish their game or their dinner. They look at you, because you work "
        "here. If you move, they move. If you shrug, they stay. Your calm and your direction "
        "can get a whole room out.",
        [pic("c5_1-p", "alarm_floor", "A casino floor with a flashing fire alarm strobe as a cocktail server directs guests toward an exit."),
         cap("c5_1-c", "Treat it as real."),
         bul("c5_1-b", ["Guests watch staff.", "You move, they move.", "Calm, clear direction."])],
        transition="fade"),
    slide("c5_2", "Get you and your guests out", "media_left",
        "Stop work and leave your cart or your tray. Tell guests near you to leave with you, by "
        "the nearest exit. Take the stairs, never the elevator. Don't go back for anything. Go "
        "to your assembly point and check in, so nobody goes looking for you inside. Your "
        "assembly point is on your screen.",
        [pic("c5_2-p", "stairs_exit", "Hotel staff and guests walking down an exit stairwell, a room attendant guiding them."),
         cap("c5_2-c", "Stairs. Out. Check in."),
         bul("c5_2-b", ["Stop and leave the cart.", "Bring guests with you.", "Stairs, not the elevator.", "Check in at the assembly point."]),
         call("c5_2-k", "rule", "29 CFR 1910.38. Assembly point: {{site.assembly_point}}")]),
    slide("c5_3", "Fire extinguishers", "media_right",
        "Only use a fire extinguisher if you've been trained, the fire is small, the alarm is "
        "going, and you have a clear way out behind you. In a kitchen, a grease fire needs the "
        "Class K extinguisher or the hood system, never water. If in doubt, get out and let the "
        "fire department handle it.",
        [pic("c5_3-p", "extinguisher", "A wall-mounted red fire extinguisher and a silver Class K extinguisher in a commercial kitchen."),
         cap("c5_3-c", "Not trained? Get out."),
         bul("c5_3-b", ["Trained, small fire, way out behind you.", "Grease fire: Class K or hood, never water.", "In doubt? Get out."]),
         call("c5_3-k", "rule", "29 CFR 1910.39, 1910.157(g)")]),
    slide("c5_4", "Other emergencies", "media_left",
        "Not every emergency is a fire. For a guest or coworker who collapses, call for help "
        "first, using the emergency number on your screen. For someone with a weapon, get out "
        "if you can. If you can't, lock or block the door and stay out of sight. Call when it's "
        "safe. Your property's plan has the details, so ask your supervisor to walk you through it.",
        [pic("c5_4-p", "emergency_call", "A front desk agent calling for help on a phone while a security officer kneels beside a guest in the lobby."),
         cap("c5_4-c", "Get out. Lock in. Call."),
         bul("c5_4-b", ["Medical: call for help first.", "Weapon: get out if you can.", "Can't? Lock in, stay hidden.", "Call when it's safe."]),
         call("c5_4-k", "tip", "Emergency number: {{site.emergency_number}}")]),
]

# --- C6 Heat (LH.6) ---------------------------------------------------------------
D["c6"] = [
    slide("c6_1", "Hot spots at a resort", "media_right",
        "Resorts have hot jobs. The kitchen line, the dish room and the laundry, where steam and "
        "dryers push the heat way up. The pool deck and the valet stand in a Las Vegas summer. "
        "Heat illness starts with heavy sweating, headache, dizziness and feeling sick. If "
        "someone is confused, slurring or passes out, that's heat stroke, and it kills.",
        [pic("c6_1-p", "heat_valet", "A valet attendant in the summer sun at a resort entrance, sweating, holding car keys."),
         cap("c6_1-c", "Confused in the heat = 911."),
         bul("c6_1-b", ["Kitchen, dish room, laundry.", "Pool deck and valet.", "Sweat, headache, dizzy, sick.", "Confused or collapsed: heat stroke."])],
        transition="fade"),
    slide("c6_2", "First moves", "media_left",
        "For the early signs, get them to a cool spot, give them water, and stay with them. "
        "Rest is right, alone is not. For confusion or collapse, call nine one one, then cool "
        "them fast with water and ice while you wait. Drink water often on hot shifts, before "
        "you're thirsty. The full Heat Illness course goes deeper.",
        [pic("c6_2-p", "cooldown", "A coworker sitting with a pale pool attendant in a cool break room, handing her a cup of water."),
         cap("c6_2-c", "Cool spot. Water. Stay."),
         bul("c6_2-b", ["Early signs: cool spot, water, stay.", "Confused: call 911, cool fast.", "Drink before you're thirsty."]),
         call("c6_2-k", "tip", "Emergency number: {{site.emergency_number}}")],
        notes="Trainer: federal heat NEP CPL 03-00-024 (2026) and the General Duty Clause; Nevada R131-24 and its 2026-05-21 NEP adoption reach hotels and casino-hotels. Assign the Heat Illness Prevention course to hot-job staff."),
]

# --- C7 Threats and harassment (LH.7) ---------------------------------------------
D["c7"] = [
    slide("c7_1", "Rosa's other close call", "media_right",
        "Saturday afternoon. A guest is still in his room when Rosa knocks. He waves her in and "
        "asks her to close the door behind her. He's standing too close. She doesn't want to be "
        "rude, and a good review matters. That's exactly why it's hard. But her safety comes "
        "first, every time, and the property backs her on that.",
        [pic("c7_1-p", "guest_door", "A room attendant standing in an open hotel room doorway with her cart beside her, a guest inside the room."),
         cap("c7_1-c", "Your safety comes first."),
         bul("c7_1-b", ["Guest in the room.", "Asks her to close the door.", "Too close. Not right."])],
        transition="fade"),
    slide("c7_2", "Cart in the door, then go", "media_left",
        "When a guest is in the room, keep the door open and your cart across the doorway. If "
        "anything feels wrong, leave. You don't need a reason. If your property gives you a "
        "safety button, press it. Then tell your supervisor or security. Report every incident, "
        "even when nothing happened, so the next room attendant is protected too.",
        [pic("c7_2-p", "cart_doorway", "A housekeeping cart parked across an open hotel room door, the room attendant stepping back into the hallway."),
         cap("c7_2-c", "Door open. Leave if wrong."),
         bul("c7_2-b", ["Door open, cart across it.", "Feels wrong? Leave.", "Safety button, if you have one.", "Report every incident."]),
         call("c7_2-k", "tip", "Calling for help when alone: {{site.panic_button}}")]),
    slide("c7_3", "Angry guests, threats", "media_right",
        "At the desk, on the floor, at the bar, guests get angry. Stay calm, but once there's a "
        "threat, distance comes before explaining. Step back out of reach. Signal security or a "
        "manager. Never chase, block or grab someone. Afterwards, report it, even if they left. "
        "Threats from a coworker count too.",
        [pic("c7_3-p", "angry_guest", "A front desk agent stepping back from the counter as an angry guest leans over it, a security officer approaching."),
         cap("c7_3-c", "Step back. Signal. Report."),
         bul("c7_3-b", ["Threat? Distance first.", "Signal security or a manager.", "Never chase or grab.", "Report it, even after."]),
         call("c7_3-k", "rule", "OSH Act 5(a)(1). Report: {{site.report_method}}")],
        notes="Trainer: no federal workplace violence standard; OSHA uses the General Duty Clause. No Nevada statute requires housekeeper panic buttons; many Las Vegas union contracts do. Keep the 'get out, lock in, call' wording consistent with the California workplace violence course."),
]

# --- C8 Lift, push, carry (LH.8) --------------------------------------------------
D["c8"] = [
    slide("c8_1", "Why people lift wrong", "media_right",
        "Sixteen rooms, and every bed needs the mattress lifted to tuck a sheet. So people lift "
        "the corner with one arm, twisted, over and over. It saves a few seconds a bed. By "
        "Sunday it's a back injury. Housekeeping, banquet setup and kitchen work have some of "
        "the highest strain rates there are, and it's almost always the same few lifts.",
        [pic("c8_1-p", "one_arm_lift", "A room attendant twisting to lift a heavy mattress corner with one arm while tucking a sheet."),
         cap("c8_1-c", "Seconds saved, back hurt."),
         bul("c8_1-b", ["One arm, twisted, over and over.", "Saves seconds.", "Costs your back."])],
        transition="fade"),
    slide("c8_2", "Use the aid", "media_left",
        "Use the tool that does the lifting. A bed wedge or both hands and bent knees for the "
        "mattress. Long-handled tools for tubs, mirrors and floors. Push carts, don't pull them. "
        "A dolly for chairs, cases and kegs. And two people for banquet rounds and risers. If "
        "the aid's missing or broken, report it.",
        [pic("c8_2-p", "chair_dolly", "A banquet houseman rolling a tall stack of chairs on a chair dolly across a hotel ballroom."),
         cap("c8_2-c", "Let the tool lift."),
         bul("c8_2-b", ["Bed wedge or two hands, knees bent.", "Long handles for tubs and floors.", "Push, don't pull.", "Dolly or a second person."])]),
    slide("c8_3", "Report the twinge", "media_right",
        "If you feel a twinge, a pull or numbness, report it that day, even if it eases off. "
        "Strains often show up worse the next morning, and an early report means early care. "
        "Your supervisor will also check your lift and your cart push on the floor before you "
        "finish this course.",
        [pic("c8_3-p", "bed_wedge", "A room attendant using a bed wedge to lift a mattress edge, back straight, while tucking a sheet."),
         cap("c8_3-c", "Twinge? Report it today."),
         bul("c8_3-b", ["Twinge, pull, numbness: report it.", "Early report, early care.", "Your lift is checked on the floor."])]),
]

# --- C9 Floor check and wrap ------------------------------------------------------
D["c9"] = [
    slide("c9_1", "Back to Rosa and Marcus", "title",
        "Rosa stopped and called it in when she felt that needle. She kept her cart in the door "
        "and left a room that felt wrong. Marcus coned the spill by the bar, and when the alarm went "
        "he took his guests down the stairs and checked in outside. And on Monday, Dee's huddle question was answered three times. Guard "
        "it, call it in, use the aid, and speak up. That's front to back of house.",
        [txt("c9_1-t", "Guard it. Call it in. Use the aid. Speak up.")],
        transition="zoom", bg=DARK),
]

# --- Games (photo first: many learners read little) --------------------------------
G = {
    "floor": {"title": "Floor Patrol", "config": {
        "kind": "inspect_hotspots",
        "title": "Floor Patrol: tap each spot. Fix or report what could trip or slip someone, and leave what's fine.",
        "imageUrl": "picture:hunt_corridor",
        "imageAlt": "A back-of-house hotel corridor: a puddle by an ice machine, a floor mat with a curled corner, an orange cord taped flat across a doorway, boxes stacked against the wall leaving the walkway clear, a laundry cart parked in the corridor in front of the exit door, and a yellow wet-floor sign.",
        "removeLabel": "Fix or report",
        "proceedLabel": "It's fine",
        "passMark": 80,
        "spots": []}},  # filled in after the picture is checked (see SPOTS below)
    "nevermix": {"title": "Never Mix", "config": {
        "kind": "sort_buckets",
        "title": "You have bleach in your hand. Drag each product: safe right after bleach, or never with bleach?",
        "passMark": 80,
        "cards": [
            card("water", "Plain water rinse", "prod_water", "A clear spray bottle of plain water."),
            card("ammonia", "Glass cleaner with ammonia", "prod_ammonia", "A blue glass cleaner spray bottle."),
            card("acid", "Toilet bowl cleaner (acid)", "prod_bowl", "A toilet bowl cleaner bottle with an angled neck."),
            card("vinegar", "Vinegar descaler", "prod_vinegar", "A jug of vinegar descaler."),
            card("lime", "Lime and rust remover", "prod_lime", "A bottle of lime and rust remover."),
            card("towel", "A dry towel", "prod_towel", "A folded white hotel towel."),
        ],
        "buckets": [
            {"id": "ok", "label": "OK after bleach", "correctCardIds": ["water", "towel"]},
            {"id": "never", "label": "Never with bleach", "correctCardIds": ["ammonia", "acid", "vinegar", "lime"]},
        ]}},
    "labelppe": {"title": "Label to gear", "config": {
        "kind": "match_pairs",
        "title": "Match each label picture to what you do about it.",
        "passMark": 80,
        "pairs": [
            {"id": "corr", "question": {"id": "corr-q", "label": "Corrosion", "imageUrl": "picture:ghs_corr", "imageFit": "contain"},
             "answer": {"id": "corr-a", "label": "Goggles and gloves", "imageUrl": "picture:ppe_goggles", "imageAlt": "Splash goggles and chemical gloves."}},
            {"id": "excl", "question": {"id": "excl-q", "label": "Exclamation mark", "imageUrl": "picture:ghs_excl", "imageFit": "contain"},
             "answer": {"id": "excl-a", "label": "Gloves; follow the label", "imageUrl": "picture:ppe_gloves", "imageAlt": "Nitrile gloves."}},
            {"id": "flame", "question": {"id": "flame-q", "label": "Flame", "imageUrl": "picture:ghs_flame", "imageFit": "contain"},
             "answer": {"id": "flame-a", "label": "Keep away from heat and flames", "imageUrl": "picture:keep_away_heat", "imageAlt": "An aerosol can stored away from a hot stove."}},
            {"id": "gas", "question": {"id": "gas-q", "label": "Gas cylinder", "imageUrl": "picture:ghs_gas", "imageFit": "contain"},
             "answer": {"id": "gas-a", "label": "Chain it upright", "imageUrl": "picture:co2_chained", "imageAlt": "CO2 cylinders chained upright to a wall."}},
        ]}},
    "handsoff": {"title": "Hands Off", "config": {
        "kind": "sort_buckets",
        "title": "You're not trained for sharps or blood cleanup. Drag each find: I can handle it, or stop and call.",
        "passMark": 80,
        "cards": [
            card("needle", "Needle on the nightstand", "find_needle", "A syringe on a hotel nightstand."),
            card("bloodtowel", "Blood-soaked towel", "find_bloodtowel", "A towel with large blood stains on a bathroom floor."),
            card("bottle", "Empty water bottle", "find_bottle", "An empty plastic water bottle on a desk."),
            card("linen", "Linen with a coffee stain", "find_coffee", "A pillowcase with a brown coffee stain."),
            card("roomtray", "Room service tray", "find_tray", "A room service tray with dirty dishes in a hallway."),
        ],
        "buckets": [
            {"id": "mine", "label": "I can handle it", "correctCardIds": ["bottle", "linen", "roomtray"]},
            {"id": "call", "label": "Stop and call", "correctCardIds": ["needle", "bloodtowel"]},
        ]}},
    "alarm": {"title": "Alarm on the Floor", "config": {
        "kind": "scenario_cards", "mode": "story", "passMark": 75,
        "title": "Alarm on the Floor: Marcus is covering a banquet on the 3rd floor when the alarm sounds. A wrong call rewinds the moment.",
        "scenarios": [
            beat("drill", "The alarm sounds. A guest at the banquet says, 'It's just a drill.'", "alarm_floor",
                 "A flashing fire alarm strobe on a casino floor.", [
                ("a", "Treat it as real and tell guests to leave with you.", True, "Guests stand up and follow you. The room starts to empty.", "Right. Guests follow staff. Treat every alarm as real."),
                ("b", "Finish clearing the table first.", False, "Guests see you keep working and sit back down.", "If you keep working, guests stay. Stop and lead them out."),
                ("c", "Wait for a manager to say it's real.", False, "Two minutes pass and smoke shows in the hallway.", "Every alarm is real until you're told otherwise. Go now.")]),
            beat("elevator", "In the hallway, a guest heads for the elevator.", "stairs_exit",
                 "Staff and guests on an exit stairwell.", [
                ("a", "Let him. It's faster.", False, "The elevator recalls to the lobby and stops. He's stuck between floors.", "Elevators can stop or open onto the fire floor. Use the stairs."),
                ("b", "Point him to the stairs and go with him.", True, "You both take the stairs and reach the exit.", "Right. Stairs, never the elevator.")]),
            beat("back", "Outside, Marcus realizes his phone is still in the kitchen.", "assembly",
                 "Hotel staff gathered at an outdoor assembly point.", [
                ("a", "Run back in for it.", False, "Security stops him at the door.", "Never go back in. A phone isn't worth it."),
                ("b", "Go to the assembly point and check in.", True, "His supervisor ticks his name. Nobody goes looking for him inside.", "Right. Checking in stops someone searching for you inside.")]),
        ]}},
    "close": {"title": "Close Call", "config": {
        "kind": "scenario_cards", "mode": "story", "passMark": 75,
        "title": "Close Call: Rosa's Saturday. Make the right call. A wrong one rewinds the moment.",
        "scenarios": [
            beat("knock", "A guest is still in the room and waves Rosa in.", "guest_door",
                 "A room attendant at an open hotel room door with her cart.", [
                ("a", "Park the cart across the open door and work from there.", True, "The door stays open and the hallway can see in.", "Right. Door open, cart across it, when a guest is in."),
                ("b", "Go in and close the door for his privacy.", False, "The door clicks shut behind her.", "A closed door cuts you off from help. Keep it open.")]),
            beat("close", "He steps close and asks her to shut the door.", "cart_doorway",
                 "A room attendant stepping back into the hallway from a doorway.", [
                ("a", "Say no and finish the bathroom quickly.", False, "He moves between her and the door.", "Staying feels polite, but once it feels wrong, you leave. You don't need a reason."),
                ("b", "Step out to the hallway and leave the room.", True, "She's in the hallway with other people around.", "Right. Leave first. The room can wait."),
                ("c", "Laugh it off so he isn't offended.", False, "He takes it as a yes.", "His feelings come second to your safety. Leave.")]),
            beat("after", "In the hallway Rosa is shaken but fine. Nothing happened.", "report_supervisor",
                 "A housekeeper telling her supervisor about a problem.", [
                ("a", "Tell her supervisor and security now.", True, "Security notes the room. The next attendant goes in with a partner.", "Right. Report every incident, even when nothing happened."),
                ("b", "Let it go, since nothing happened.", False, "On Sunday the same guest corners another attendant.", "Reporting protects the next person. Tell your supervisor.")]),
        ]}},
    "lift": {"title": "Lift It Smart", "config": {
        "kind": "match_pairs",
        "title": "Match each load to the way to move it.",
        "passMark": 80,
        "pairs": [
            {"id": "mattress", "question": {"id": "m-q", "label": "Mattress corner", "imageUrl": "picture:load_mattress"},
             "answer": {"id": "m-a", "label": "Bed wedge, or both hands with knees bent", "imageUrl": "picture:bed_wedge"}},
            {"id": "chairs", "question": {"id": "c-q", "label": "Stack of banquet chairs", "imageUrl": "picture:load_chairs"},
             "answer": {"id": "c-a", "label": "Chair dolly", "imageUrl": "picture:chair_dolly"}},
            {"id": "round", "question": {"id": "r-q", "label": "Banquet round table", "imageUrl": "picture:load_round"},
             "answer": {"id": "r-a", "label": "Two people, then roll it", "imageUrl": "picture:team_round"}},
            {"id": "keg", "question": {"id": "k-q", "label": "Full beer keg", "imageUrl": "picture:load_keg"},
             "answer": {"id": "k-a", "label": "Keg dolly", "imageUrl": "picture:keg_dolly"}},
            {"id": "tub", "question": {"id": "t-q", "label": "Scrubbing a tub", "imageUrl": "picture:load_tub"},
             "answer": {"id": "t-a", "label": "Long-handled scrubber", "imageUrl": "picture:long_handle"}},
        ]}},
    # Practice calls: a story-mode set per lesson, photos on every beat. None of these
    # situations reappears in the final check (adult-learning review).
    "calls_report": {"title": "Report it?", "config": {
        "kind": "scenario_cards", "mode": "story", "passMark": 75,
        "title": "Report it? Make the call.",
        "scenarios": [
            beat("twist", "Marcus twists his back lifting a stockpot, but finishes the shift.", "kitchen_lift",
                 "A line cook lifting a heavy stockpot off a range.", [
                ("a", "Tell Dee before he leaves.", True, "Dee logs it and sets him up with a lighter station tomorrow.", "Right. Report strains the same day."),
                ("b", "Sleep on it and see how it feels.", False, "He wakes up and can't bend.", "Waiting feels reasonable, but strains often get worse overnight. Report today.")]),
            beat("almost", "A dish rack almost falls off a high shelf onto a busser. Nobody's hurt.", "dish_shelf",
                 "A dish rack hanging off the edge of a high shelf in a dish room.", [
                ("a", "It didn't hit anyone, so move on.", False, "The next day it falls on a steward's shoulder.", "A near miss is a free warning. Report it."),
                ("b", "Report it as a near miss and push the rack back.", True, "Engineering adds a lip to the shelf that week.", "Right. Near misses get reported too.")]),
        ]}},
    "calls_slip": {"title": "Slip or trip?", "config": {
        "kind": "scenario_cards", "mode": "story", "passMark": 75,
        "title": "Floor calls. Make the right move.",
        "scenarios": [
            beat("bar", "Ice water is pooling under the service bar during the rush.", "spill_bar",
                 "A puddle of ice water beside a casino service bar.", [
                ("a", "Set a wet-floor sign on it and call the porter.", True, "The porter mops it before anyone slips.", "Right. Guard it, then call it in."),
                ("b", "Wipe it with a bar towel under your shoe.", False, "The film left behind sends a server sliding.", "A shoe-wipe leaves a slick film. Guard it and get it cleaned.")]),
            beat("ladder", "A coworker sets a ladder on a wet lobby floor to change a bulb.", "ladder_wet",
                 "A stepladder standing on a freshly mopped marble lobby floor.", [
                ("a", "Hold the ladder for him.", False, "The feet skid on the wet marble anyway.", "Holding it doesn't stop the feet sliding. Dry, level floor first."),
                ("b", "Ask him to wait until the floor is dry.", True, "Ten minutes later he changes it on a dry floor.", "Right. Ladders go on dry, level floors.")]),
            beat("cord", "A banquet cord runs across the service corridor.", "cord_corridor",
                 "An extension cord lying loose across a hotel service corridor.", [
                ("a", "Report it so banquets can route or cover it.", True, "Banquets reroutes it along the wall.", "Right. Loose cords in walkways get rerouted or covered."),
                ("b", "Step over it; banquets will pick it up later.", False, "A server with a full tray catches it with her toe.", "Stepping over it passes it on. Report it.")]),
        ]}},
    "calls_chem": {"title": "Chemical calls", "config": {
        "kind": "scenario_cards", "mode": "story", "passMark": 75,
        "title": "Chemical calls. Make the right move.",
        "scenarios": [
            beat("mix", "A coworker wants to add bleach to the tub cleaner to make it stronger.", "bathroom_clean",
                 "A room attendant cleaning a hotel bathtub with two spray bottles nearby.", [
                ("a", "Stop her: one product at a time, rinse between.", True, "She rinses and uses the tub cleaner alone.", "Right. Never mix cleaners."),
                ("b", "Fine, if the bathroom fan is on.", False, "Her eyes burn and she starts coughing.", "A fan doesn't make a toxic gas safe. Never mix.")]),
            beat("unlabeled", "There's a clear spray bottle on the cart with no label.", "unlabeled_bottle",
                 "A clear spray bottle with no label among color-coded bottles on a housekeeping cart.", [
                ("a", "Sniff it to work out what it is.", False, "It's a strong acid. Her nose burns.", "Never smell to identify. Set it aside and tell your supervisor."),
                ("b", "Set it aside and tell your supervisor.", True, "It turns out to be leftover degreaser. It's labeled and returned.", "Right. No label, no use.")]),
            beat("splash", "Dish machine chemical splashes in a steward's eye.", "eyewash",
                 "A kitchen worker flushing her eyes at an eyewash station.", [
                ("a", "Wipe it with a clean towel and keep working.", False, "Her eye gets more red and painful.", "Wiping doesn't remove it. Flush 15 minutes."),
                ("b", "Get her to the eyewash for 15 minutes and call for help.", True, "She flushes the full 15 minutes and gets checked.", "Right. Eyewash first, and keep going.")]),
            beat("new", "A new floor stripper arrives. Nobody has trained you on it.", "new_chemical",
                 "A new jug of floor stripper on a housekeeping closet shelf.", [
                ("a", "Ask for the SDS and a quick briefing first.", True, "Your supervisor walks you through the label and the gloves.", "Right. New chemical, training first."),
                ("b", "Use it like the old one.", False, "It's twice as strong and lifts the finish and your skin.", "New products can be very different. Ask first.")]),
        ]}},
    "calls_blood": {"title": "Sharps calls", "config": {
        "kind": "scenario_cards", "mode": "story", "passMark": 75,
        "title": "Rosa's rooms. Make the right move.",
        "scenarios": [
            beat("nightstand", "A used syringe is lying on the nightstand.", "find_needle",
                 "A syringe on a hotel nightstand.", [
                ("a", "Pick it up carefully by the barrel.", False, "Rosa's hand slips. The needle grazes her finger.", "Carefully still means hands on a needle. Leave it for the trained person."),
                ("b", "Leave it, keep people out, call the trained person.", True, "Security bags it in a sharps box.", "Right. Hands off, hand off.")]),
            beat("bloodlinen", "The linen in her cart is soaked with blood.", "blood_linen",
                 "Bloody linen being bagged by a supervisor in gloves.", [
                ("a", "Push it down in the bag with her hands.", False, "Blood soaks through her glove.", "Don't touch it. Hand it off to the trained person."),
                ("b", "Stop and call her supervisor to handle it.", True, "Her supervisor bags it in a red biohazard bag.", "Right. Blood-soaked linen gets handed off.")]),
        ]}},
    "calls_heat": {"title": "Heat call", "config": {
        "kind": "scenario_cards", "mode": "story", "passMark": 75,
        "title": "Valet stand, August. Make the right move.",
        "scenarios": [
            beat("valet", "A valet attendant is confused and has stopped making sense.", "heat_valet",
                 "A sweating valet attendant at a resort entrance in summer sun.", [
                ("a", "Call 911, then cool him fast and stay.", True, "The ambulance arrives as he starts to come round.", "Right. Confusion in the heat is heat stroke."),
                ("b", "Sit him in a hot car with the windows down.", False, "He gets worse.", "He needs cooling now and a 911 call."),
                ("c", "Send him to the break room on his own.", False, "He collapses in the hallway.", "Someone stays with him, and confusion means call 911.")]),
        ]}},
    "calls_threat": {"title": "Threat calls", "config": {
        "kind": "scenario_cards", "mode": "story", "passMark": 75,
        "title": "Threat calls. Make the right move.",
        "scenarios": [
            beat("locker", "A coworker threatens you in the locker room after an argument.", "locker_room",
                 "Two employees in a hotel locker room, one standing tense.", [
                ("a", "Leave and report it to your supervisor or security.", True, "Security talks to both of you. HR follows up.", "Right. Threats from coworkers count too."),
                ("b", "Ignore it. It's just talk.", False, "The next day he waits for you after shift.", "Threats get reported, whoever makes them.")]),
        ]}},
    "calls_lift": {"title": "Lift calls", "config": {
        "kind": "scenario_cards", "mode": "story", "passMark": 75,
        "title": "Lift calls. Make the right move.",
        "scenarios": [
            beat("wedge", "The bed wedge is missing from Rosa's cart.", "one_arm_lift",
                 "A room attendant lifting a mattress corner with one arm.", [
                ("a", "Use both hands, knees bent, and report the missing wedge.", True, "A new wedge is on her cart by lunch.", "Right. Use a safe lift and report the missing aid."),
                ("b", "Lift one-handed just for today.", False, "By room nine her back is spasming.", "Today is when backs get hurt. Two hands, then report it.")]),
            beat("round", "A banquet round needs flipping and rolling, and you're alone.", "load_round",
                 "A large round banquet table on its side.", [
                ("a", "Get a second person.", True, "Two of you roll it in a minute.", "Right. Rounds are a two-person job."),
                ("b", "Flip it yourself. It's quicker.", False, "It tips and catches your foot.", "Rounds are heavy and awkward. Get help.")]),
        ]}},
}

# Floor Patrol spots: set from the checked picture (x, y in percent). Every spot was
# compared against the rendered photo before it went in.
SPOTS = [
    ("puddle", "Puddle by the ice machine", 25, 86, True,
     "A spill in a walkway. Guard it with a sign and get it cleaned up. [1910.22(a)(2)]"),
    ("mat", "Curled mat corner", 41, 68, True,
     "A curled edge catches toes. Flatten it if it's quick, or report it. [1910.22(a)]"),
    ("cord", "Cord taped flat across the doorway", 47, 53, False,
     "Taped flat and short-term is acceptable. Report it if the tape starts to lift."),
    ("boxes", "Boxes along the wall", 76, 42, False,
     "Stacked against the wall with the walkway clear. Fine."),
    ("exit", "Cart in the path to the exit door", 53, 26, True,
     "Exit routes stay clear at all times. Move the cart. [1910.37(a)(3)]"),
    ("sign", "Wet-floor sign", 90, 68, False,
     "The sign is doing its job. It's the fix, not the problem."),
]

# --- Final check bank: 36 items, 4 per objective. New situations only. -------------
Q = [
    # LH.1 report
    quiz_item("f01", "LH.1", "A room attendant feels a sharp twinge in her back lifting a mattress, then feels fine. What should she do?",
              [("Wait and see if it still hurts tomorrow before saying anything", None, ""),
               ("Tell her supervisor before the shift ends so it is on record", None, ""),
               ("Bring it up at next month's safety committee meeting", None, ""),
               ("Ask a coworker to cover her heavy rooms and keep it quiet", None, "")], 1,
              "Report injuries the same shift, even small ones.",
              "Waiting feels reasonable, and many twinges do go away. But strains often show up the next day, and a report today protects you.",
              image=("load_mattress", "A room attendant lifting a mattress corner."), cite="29 CFR 1904.35"),
    quiz_item("f02", "LH.1", "A cook almost slips on a leaking dish machine hose. Nobody is hurt. What is the right move?",
              [("Nothing, because nobody got hurt", None, ""),
               ("Report it as a near miss so the hose gets fixed", None, ""),
               ("Lay a towel over the leak and tell the dish team to step around it", None, ""),
               ("Tell the next shift to watch their step", None, "")], 1,
              "Near misses get reported so the hazard gets fixed.",
              "Warning the next shift is kind, but the leak is still there. Report it so it gets fixed.",
              image=("dish_leak", "Water leaking from a hose under a commercial dish machine.")),
    quiz_item("f03", "LH.1", "A server reports a broken step at the loading dock. The next week her manager cuts her hours for 'complaining'. Is that allowed?",
              [("Yes, managers can set anyone's hours however they choose", None, ""),
               ("No, reporting a hazard is protected", None, ""),
               ("Yes, if she reported it twice", None, ""),
               ("Only if she is in a union", None, "")], 1,
              "Punishing a worker for a safety report is against the law.",
              "Managers do set hours, but not as punishment for a safety report. That's retaliation.",
              cite="OSH Act 11(c)"),
    quiz_item("f04", "LH.1", "A new houseperson speaks Spanish and the training was only in English. What should happen?",
              [("He should watch the others and copy them", None, ""),
               ("Train him in a language he understands", None, ""),
               ("Nothing; English training is enough", None, ""),
               ("He signs the sheet and learns on the job", None, "")], 1,
              "Training has to be in a language and words the worker understands.",
              "Watching others helps, but it isn't training he can understand. Ask for it in Spanish."),
    # LH.2 slips and trips
    quiz_item("f05", "LH.2", "Here is the employee corridor. Which one should be fixed now?",
              [("The curled edge of the floor mat", "q_mat_curl", "A rubber floor mat with one corner curled up."),
               ("The yellow wet-floor sign", "q_wet_sign", "A yellow wet-floor sign standing on a dry floor next to a mopped area."),
               ("The extension cord taped flat across the doorway", "q_cord_taped", "An extension cord taped flat across a doorway."),
               ("The handrail on the stairs", "q_handrail", "A metal handrail beside service stairs.")], 0,
              "The curled mat edge is the trip hazard.",
              "The sign is the fix, not the problem, and a cord taped flat short-term is acceptable. The curled mat is the one that catches a toe."),
    quiz_item("f06", "LH.2", "A bus tub of ice spills by the pool bar. You have a full tray. What do you do first?",
              [("Keep going and come back for it once the tray is delivered", None, ""),
               ("Set the tray down, guard it, call it in", None, ""),
               ("Kick the ice under the bar", None, ""),
               ("Shout a warning and keep walking", None, "")], 1,
              "Guard it first, then get it cleaned up.",
              "A warning helps the people who hear it. Guarding it protects the ones who don't.",
              image=("pool_bar_ice", "Spilled ice on the deck beside an outdoor pool bar.")),
    quiz_item("f07", "LH.2", "You need to reach a high shelf in the linen room. What do you stand on?",
              [("A sturdy banquet chair pushed against the shelf", None, ""),
               ("A step stool that you've checked", None, ""),
               ("A stack of linen boxes", None, ""),
               ("The bottom shelf", None, "")], 1,
              "A ladder or step stool, checked, on a level floor.",
              "A chair seems sturdy, but it isn't built to climb. Use a step stool.",
              cite="29 CFR 1910.23"),
    quiz_item("f08", "LH.2", "Which shoes cut slips most in a kitchen?",
              [("Canvas sneakers", "q_shoe_canvas", "Canvas sneakers."),
               ("Slip-resistant work shoes", "q_shoe_slip", "Black slip-resistant work shoes with a deep tread."),
               ("Smooth-soled leather dress shoes", "q_shoe_dress", "Smooth leather dress shoes."),
               ("Open-toe clogs", "q_shoe_clog", "Open-back clogs.")], 1,
              "Slip-resistant soles grip wet, greasy floors.",
              "Sneakers are comfortable, but their soles slide on grease. Slip-resistant soles grip."),
    # LH.3 label -> PPE
    quiz_item("f09", "LH.3", "A houseperson is refilling a toilet bowl cleaner. What does this label tell her to wear?",
              [("Gloves are optional once the product is diluted", None, ""),
               ("Nothing, because a bathroom cleaner is mild", None, ""),
               ("Goggles and gloves, even for a quick refill", None, ""),
               ("Any spray bottle works as long as she remembers what is in it", None, "")], 2,
              "The corrosion picture means it burns skin and eyes: goggles and gloves.",
              "Many bowl cleaners are acids that burn eyes and skin. The corrosion picture on the label is the warning.",
              critical=True, image=("label_corr", "A cleaner label with the corrosion pictogram and the word Danger."), cite="29 CFR 1910.1200, 1910.132"),
    quiz_item("f10", "LH.3", "Which picture on a label means 'this burns skin and eyes'?",
              [("Corrosion", "ghs_corr", "GHS corrosion pictogram: liquid eating a hand and a bar."),
               ("Flame", "ghs_flame", "GHS flame pictogram."),
               ("Exclamation mark", "ghs_excl", "GHS exclamation mark pictogram."),
               ("Gas cylinder", "ghs_gas", "GHS gas cylinder pictogram.")], 0,
              "The corrosion pictogram warns of burns to skin and eyes.",
              "The exclamation mark warns of irritation, which is milder. Corrosion means burns."),
    quiz_item("f11", "LH.3", "Where do you find which gloves to wear for a new oven cleaner?",
              [("On the label and the safety data sheet", None, ""),
               ("By asking the guest services desk to look it up", None, ""),
               ("On the price sticker", None, ""),
               ("You don't need gloves for oven cleaner", None, "")], 0,
              "The label and SDS say what protection to use.",
              "Oven cleaners are often strong caustics. The label and SDS say what to wear."),
    quiz_item("f12", "LH.3", "A steward is about to pour dish machine concentrate with bare hands and no goggles. The label shows the corrosion picture. What should he do?",
              [("Pour slowly so it doesn't splash", None, ""),
               ("Put on goggles and gloves first", None, ""),
               ("Wear his sunglasses", None, ""),
               ("Rinse his hands after", None, "")], 1,
              "Corrosive concentrate: goggles and chemical gloves, every time.",
              "Pouring slowly helps, but one splash can still burn an eye. Goggles and gloves first.",
              critical=True, image=("dish_concentrate", "A steward reaching for a jug of dish machine concentrate.")),
    # LH.4 needles and blood
    quiz_item("f13", "LH.4", "A security officer finds a needle on the parking garage stairs. He is not trained to pick up sharps.",
              [("Pick it up by the barrel with gloved fingers and bin it", None, ""),
               ("Kick it to the side of the stairs so nobody steps on it", None, ""),
               ("Cover it with a cup and leave it for the next patrol", None, ""),
               ("Keep people back and call the trained person to it", None, "")], 3,
              "Hands off, hand off: keep people back and call the trained person.",
              "Gloves help with blood but not with a needle point. Leave the pickup to the person trained and equipped for it.",
              critical=True, image=("garage_needle", "A syringe lying on concrete parking garage stairs.")),
    quiz_item("f14", "LH.4", "A room attendant gets stuck by a needle hidden in a trash bag. What first?",
              [("Wash it, then report it right away", None, ""),
               ("Finish the room first, then report it to her supervisor", None, ""),
               ("Squeeze it and put a bandage on", None, ""),
               ("Wait to see if it gets red", None, "")], 0,
              "Wash, then report immediately so a doctor can see you fast.",
              "Finishing the room feels responsible, but treatment after a stick works best in the first hours.",
              critical=True, cite="29 CFR 1910.1030(f)"),
    quiz_item("f15", "LH.4", "A banquet server finds a broken glass with blood on it after a guest cut their hand. She isn't trained for blood cleanup.",
              [("Sweep it up with her hands in a napkin", None, ""),
               ("Keep guests away and call the trained person", None, ""),
               ("Throw a tablecloth over it so guests don't see it", None, ""),
               ("Ask the guest to clean it up", None, "")], 1,
              "Not trained? Keep people away and hand it off.",
              "Covering it hides it from guests but leaves a trap for the next person. Get it handed off."),
    quiz_item("f16", "LH.4", "Why shouldn't you reach under a hotel bed without looking?",
              [("Needles and razors can be hidden there", None, ""),
               ("Kneeling and reaching that far is hard on your knees", None, ""),
               ("Guests don't like it", None, ""),
               ("It wastes time", None, "")], 0,
              "Look first, with a flashlight: sharps hide under beds.",
              "Knees matter too, but the real danger is a hidden needle or razor."),
    # LH.5 emergencies
    quiz_item("f17", "LH.5", "A room attendant on the 14th floor hears the fire alarm. What does she do first?",
              [("Finish the room she's in", None, ""),
               ("Stop work, leave the cart and head for the stairs", None, ""),
               ("Take the elevator down to the lobby", None, ""),
               ("Call the front desk first to ask whether the alarm is real", None, "")], 1,
              "Stop, leave the cart, warn guests on the way, take the stairs.",
              "Checking feels careful, but it costs minutes. Treat every alarm as real.",
              critical=True),
    quiz_item("f18", "LH.5", "On the way out, which way do you go down?",
              [("The elevator, it's faster", "q_elevator", "Hotel elevator doors."),
               ("The exit stairs", "stairs_exit", "Guests and staff on an exit stairwell."),
               ("The service elevator", "q_service_elev", "A service elevator with a laundry cart inside."),
               ("Wait in the room for help", "q_room_wait", "A worker waiting inside a hotel room.")], 1,
              "Stairs. Elevators can stop or open onto the fire floor.",
              "Elevators feel faster, but in a fire they can stop or open onto smoke. Stairs every time.",
              critical=True),
    quiz_item("f19", "LH.5", "Outside, you realize your phone is still in the locker room. What now?",
              [("Go back for it quickly", None, ""),
               ("Ask a coworker who is faster to run back in for it", None, ""),
               ("Check in at the assembly point and leave it", None, ""),
               ("Wait by the door and dash in later", None, "")], 2,
              "Check in at the assembly point. Never go back in.",
              "A quick dash feels harmless, but people die going back in. Check in instead."),
    quiz_item("f20", "LH.5", "A small fire starts in a trash can in the back office. You've never been trained on extinguishers. What do you do?",
              [("Grab the extinguisher and try it anyway, since the fire is small", None, ""),
               ("Pull the alarm, get out and close the door", None, ""),
               ("Throw a drink on it", None, ""),
               ("Carry the trash can outside", None, "")], 1,
              "Not trained: alarm, get out, close the door.",
              "Trying feels brave, but an untrained try can turn a small fire into a big one. Alarm and out.",
              cite="29 CFR 1910.157(g)"),
    # LH.6 heat
    quiz_item("f21", "LH.6", "A pool attendant is red-faced, dizzy and has a headache. She is still sweating.",
              [("Let her keep working, since sweating means she is still OK", None, ""),
               ("Move her to the cool-down area, give water, stay with her", None, ""),
               ("Give her an energy drink and a five-minute break", None, ""),
               ("Send her to the break room to rest on her own", None, "")], 1,
              "Early heat illness: cool spot, water, and someone stays.",
              "Rest is right, alone is not. Heat illness can get worse fast, so someone stays with her.",
              critical=True, image=("pool_attendant", "A red-faced pool attendant holding her head on a sunny pool deck.")),
    quiz_item("f22", "LH.6", "A dishwasher in a hot dish room is slurring and confused. What first?",
              [("Call 911, then cool him fast", None, ""),
               ("Give him a big glass of water", None, ""),
               ("Let him sit until it passes", None, ""),
               ("Send him home to rest", None, "")], 0,
              "Confusion in the heat is heat stroke: call 911, then cool fast.",
              "Water seems right, but someone confused can choke. Call 911 and cool him.",
              critical=True),
    quiz_item("f23", "LH.6", "When should you drink water on a hot shift?",
              [("Only when you start to feel thirsty", None, ""),
               ("Often, before you're thirsty", None, ""),
               ("Only at lunch", None, ""),
               ("After the shift ends", None, "")], 1,
              "About a cup every 15 to 20 minutes, before thirst.",
              "Thirst shows up late. Drink before it."),
    quiz_item("f24", "LH.6", "Which job at a resort is most likely to cause heat illness in summer?",
              [("Front desk in the air-conditioned lobby", None, ""),
               ("Valet parking outside at 3 p.m.", None, ""),
               ("Night audit", None, ""),
               ("Reservations call center", None, "")], 1,
              "Outdoor jobs in summer sun, plus kitchens, dish rooms and laundries, run hottest.",
              "The lobby has A/C. The valet stand in the afternoon sun is the hot job."),
    # LH.7 threats
    quiz_item("f25", "LH.7", "An angry guest leans over the front desk, shouting and threatening the agent.",
              [("Keep explaining the bill calmly until the guest accepts it", None, ""),
               ("Walk around the desk to calm the guest face to face", None, ""),
               ("Step back out of reach and signal security or a manager", None, ""),
               ("Ignore the guest and start helping the next person in line", None, "")], 2,
              "Once there's a threat: distance first, then help.",
              "Staying calm is good. But once there is a threat, distance and help come before the explanation.",
              critical=True, image=("angry_guest", "An angry guest leaning over a hotel front desk.")),
    quiz_item("f26", "LH.7", "A guest blocks the door while a room attendant is cleaning. She feels unsafe. What should she do?",
              [("Keep cleaning so he doesn't get upset", None, ""),
               ("Get out, get help, and report it", None, ""),
               ("Ask him nicely to leave the room", None, ""),
               ("Lock herself in the bathroom and wait", None, "")], 1,
              "Get out and get help. Report every incident.",
              "Asking politely can work, but once she feels unsafe, getting out comes first.",
              critical=True),
    quiz_item("f27", "LH.7", "A guest steals a bottle from the bar and runs. What does the bartender do?",
              [("Chase him into the parking lot", None, ""),
               ("Let him go and call security", None, ""),
               ("Grab his arm as he passes", None, ""),
               ("Throw something at him", None, "")], 1,
              "Never chase or grab. Let security handle it.",
              "Wanting to stop a thief is natural, but a bottle isn't worth getting hurt over."),
    quiz_item("f28", "LH.7", "A cook says he'll 'get' a dishwasher after work. Nobody else heard. What should the dishwasher do?",
              [("Ignore it, since he's just angry and will cool off", None, ""),
               ("Report it to a supervisor or security", None, ""),
               ("Threaten him back", None, ""),
               ("Wait for him after work", None, "")], 1,
              "Threats from coworkers get reported too.",
              "It may be just anger, but a report lets the property step in before it goes further."),
    # LH.8 lift, push, carry
    quiz_item("f29", "LH.8", "A banquet houseman has to move a stack of ten chairs across the ballroom.",
              [("On his shoulder", "q_chairs_shoulder", "A worker carrying stacked chairs on his shoulder."),
               ("Dragged across the carpet", "q_chairs_drag", "A worker dragging stacked chairs across a carpet."),
               ("Carried as a full stack by two people", "q_chairs_two", "Two workers carrying a stack of chairs between them."),
               ("Rolled on a chair dolly", "chair_dolly", "A stack of chairs on a chair dolly.")], 3,
              "Let the dolly do the lifting.",
              "Two people beats one, but when the dolly is right there, roll it."),
    quiz_item("f30", "LH.8", "A room attendant's cart is heavy and hard to steer. How should she move it?",
              [("Pull it behind her", None, ""),
               ("Push it, and report the sticky wheel", None, ""),
               ("Carry the heaviest items separately by hand", None, ""),
               ("Ask a guest to help", None, "")], 1,
              "Push, don't pull. A sticky wheel gets reported.",
              "Unloading helps a little, but pushing uses your legs and keeps your back straight."),
    quiz_item("f31", "LH.8", "What is the safest way to scrub the far side of a deep bathtub?",
              [("Kneel and reach across with a short sponge", None, ""),
               ("Climb into the wet tub", None, ""),
               ("Use a long-handled scrubber", None, ""),
               ("Skip the far side", None, "")], 2,
              "Long handles cut the reach and the bend.",
              "Kneeling feels steady, but the long reach strains your back and shoulder. Use the long handle.",
              image=("load_tub", "A deep hotel bathtub.")),
    # A new situation on purpose: the lift game already pairs the keg with its dolly,
    # so the exam asks about a load the game never showed.
    quiz_item("f32", "LH.8", "Six cases of wine are stacked on the dock and need to go to the bar storeroom down the hall.",
              [("Carry two cases at a time, stacked up past your chin", None, ""),
               ("Load them on a hand truck or cart and push it", None, ""),
               ("Slide them along the floor with your foot", None, ""),
               ("Carry one case at a time, six trips, at a run to save time", None, "")], 1,
              "Let the hand truck carry the weight, and push it.",
              "Fewer trips feels efficient, but a stack past your chin blocks your view and loads your back. Use a hand truck."),
    # LH.9 never mix
    quiz_item("f33", "LH.9", "A public-area attendant just used bleach on a counter. Which can she use right after without risk?",
              [("Ammonia glass cleaner", "prod_ammonia", "A blue glass cleaner spray bottle."),
               ("Acid toilet bowl cleaner", "prod_bowl", "A toilet bowl cleaner bottle."),
               ("A plain water rinse", "prod_water", "A clear spray bottle of water."),
               ("Vinegar descaler", "prod_vinegar", "A jug of vinegar descaler.")], 2,
              "Bleach is only ever followed by water.",
              "Vinegar seems harmless, but it's an acid, and acid plus bleach makes chlorine gas.",
              critical=True),
    quiz_item("f34", "LH.9", "Two cleaners mixed in a toilet and now there's a sharp smell and your eyes sting. What do you do?",
              [("Open the window and keep cleaning while it clears", None, ""),
               ("Flush it away quickly", None, ""),
               ("Leave, close the door, and report it", None, ""),
               ("Spray air freshener", None, "")], 2,
              "Get out of the gas, close it in, report it.",
              "Opening a window feels right, but staying in means breathing the gas. Get out first.",
              critical=True),
    quiz_item("f35", "LH.9", "Which pair makes chlorine gas?",
              [("Bleach and water", None, ""),
               ("Bleach and an acid bowl cleaner", None, ""),
               ("Glass cleaner and a plain water rinse", None, ""),
               ("Dish soap and water", None, "")], 1,
              "Bleach plus acid gives chlorine gas.",
              "Bleach and water is how bleach is meant to be used. Acid is the dangerous partner."),
    quiz_item("f36", "LH.9", "In the pool room, an engineer is about to pour acid into the same bucket he used for chlorine. What should happen?",
              [("Pour slowly so it doesn't react", None, ""),
               ("Stop: never let pool acid and chlorine touch", None, ""),
               ("Add plenty of water to the bucket first, then the acid", None, ""),
               ("Do it outside instead", None, "")], 1,
              "Pool acid and chlorine release chlorine gas. Separate buckets, separate storage.",
              "Water first is a rule for diluting acid, but it doesn't make acid and chlorine safe together.",
              critical=True, image=("pool_room", "A hotel pool equipment room with chemical drums and pumps.")),
]

QUIZ = {"title": "Final check", "passThreshold": 80, "drawCount": 10, "questions": Q}

M = [
    {"title": "Lesson 0 · Convention Weekend", "lessons": [
        lesson("slides", title="Convention Weekend", deck="c0", minutes=3, tags=["LH.STORY"], xp=20)]},
    {"title": "Lesson 1 · Speak up and report", "lessons": [
        lesson("slides", title="Speak up and report", deck="c1", minutes=4, tags=["LH.1", "29 CFR 1904.35", "OSH Act 11(c)"], xp=20),
        lesson("game", title="Report it?", game="calls_report", minutes=2, tags=["LH.1"], xp=25)]},
    {"title": "Lesson 2 · Slips, trips and falls", "lessons": [
        lesson("slides", title="Slips, trips and falls", deck="c2", minutes=4, tags=["LH.2", "29 CFR 1910.22", "29 CFR 1910.23"], xp=20),
        lesson("game", title="Floor Patrol", game="floor", minutes=2, tags=["LH.2"], xp=25),
        lesson("game", title="Slip or trip?", game="calls_slip", minutes=2, tags=["LH.2"], xp=25)]},
    {"title": "Lesson 3 · Chemicals you use every day", "lessons": [
        lesson("slides", title="Chemicals you use every day", deck="c3", minutes=5, tags=["LH.3", "LH.9", "29 CFR 1910.1200(h)", "29 CFR 1910.151(c)"], xp=20),
        lesson("game", title="Never Mix", game="nevermix", minutes=2, tags=["LH.9"], xp=25),
        lesson("game", title="Label to gear", game="labelppe", minutes=2, tags=["LH.3"], xp=25),
        lesson("game", title="Chemical calls", game="calls_chem", minutes=3, tags=["LH.3", "LH.9"], xp=25)]},
    {"title": "Lesson 4 · Needles and blood", "lessons": [
        lesson("slides", title="Needles and blood", deck="c4", minutes=4, tags=["LH.4", "29 CFR 1910.1030"], xp=20),
        lesson("game", title="Hands Off", game="handsoff", minutes=2, tags=["LH.4"], xp=25),
        lesson("game", title="Rosa's rooms", game="calls_blood", minutes=2, tags=["LH.4"], xp=25)]},
    {"title": "Lesson 5 · Alarms, fire and emergencies", "lessons": [
        lesson("slides", title="Alarms, fire and emergencies", deck="c5", minutes=4, tags=["LH.5", "29 CFR 1910.38", "29 CFR 1910.39", "29 CFR 1910.157"], xp=20),
        lesson("game", title="Alarm on the Floor", game="alarm", minutes=2, tags=["LH.5"], xp=25)]},
    {"title": "Lesson 6 · Heat", "lessons": [
        lesson("slides", title="Heat", deck="c6", minutes=2, tags=["LH.6", "OSH Act 5(a)(1)"], xp=20),
        lesson("game", title="Heat call", game="calls_heat", minutes=1, tags=["LH.6"], xp=25)]},
    {"title": "Lesson 7 · Threats and harassment", "lessons": [
        lesson("slides", title="Threats and harassment", deck="c7", minutes=4, tags=["LH.7", "OSH Act 5(a)(1)"], xp=20),
        lesson("game", title="Close Call", game="close", minutes=2, tags=["LH.7"], xp=25),
        lesson("game", title="Threat calls", game="calls_threat", minutes=1, tags=["LH.7"], xp=25)]},
    {"title": "Lesson 8 · Lift, push, carry", "lessons": [
        lesson("slides", title="Lift, push, carry", deck="c8", minutes=3, tags=["LH.8", "OSH Act 5(a)(1)"], xp=20),
        lesson("game", title="Lift It Smart", game="lift", minutes=2, tags=["LH.8"], xp=25),
        lesson("game", title="Lift calls", game="calls_lift", minutes=2, tags=["LH.8"], xp=25)]},
    {"title": "Lesson 9 · At your property", "lessons": [
        lesson("slides", title="Back to Rosa and Marcus", deck="c9", minutes=1, tags=["LH.STORY"], xp=20),
        lesson("signoff", title="Floor check with your supervisor", minutes=10, tags=["LH.3", "LH.5", "LH.8", "29 CFR 1910.132(f)(2)"], xp=50,
               keyPoints=[
                   {"title": "Lift and push", "body": "Shows a mattress lift with a bed wedge or two hands and bent knees (or the lift their job uses), and pushes their cart rather than pulling it."},
                   {"title": "Chemical gear", "body": "Reads the label of one chemical they use, says what it requires, and puts on the goggles and gloves correctly."},
                   {"title": "Eyewash and SDS", "body": "Walks to the nearest eyewash and shows where the safety data sheets are kept."},
                   {"title": "Way out", "body": "Walks to the nearest exit stairs from their work area and names the assembly point."},
                   {"title": "Who to call", "body": "Names who picks up needles and blood here, how to report a hazard, and how to call for help when working alone."},
               ]),
        lesson("quiz", title="Final check", minutes=8, tags=["LH.1", "LH.2", "LH.3", "LH.4", "LH.5", "LH.6", "LH.7", "LH.8", "LH.9"], xp=100)]},
]

PICTURES = [
    "cover", "story_resort", "story_huddle", "busy_corridor", "report_supervisor", "committee",
    "spill_bar", "cone_spill", "trip_corridor", "ladder_good", "ladder_wet", "cord_corridor", "hunt_corridor",
    "bathroom_clean", "never_mix", "label_corr", "dilution_station", "eyewash", "unlabeled_bottle", "new_chemical",
    "prod_water", "prod_ammonia", "prod_bowl", "prod_vinegar", "prod_lime", "prod_towel",
    "ghs_corr", "ghs_excl", "ghs_flame", "ghs_gas", "ppe_goggles", "ppe_gloves", "keep_away_heat", "co2_chained",
    "needle_sheet", "sharps_pickup", "blood_linen", "find_needle", "find_bloodtowel", "find_bottle",
    "find_coffee", "find_tray",
    "alarm_floor", "stairs_exit", "extinguisher", "emergency_call", "assembly",
    "heat_valet", "cooldown",
    "guest_door", "cart_doorway", "angry_guest", "locker_room",
    "one_arm_lift", "chair_dolly", "bed_wedge", "load_mattress", "load_chairs", "load_round", "team_round",
    "load_keg", "keg_dolly", "load_tub", "long_handle",
    "kitchen_lift", "dish_shelf",
    # final-check pictures
    "dish_leak", "q_mat_curl", "q_wet_sign", "q_cord_taped", "q_handrail", "pool_bar_ice",
    "q_shoe_canvas", "q_shoe_slip", "q_shoe_dress", "q_shoe_clog", "dish_concentrate", "garage_needle",
    "q_elevator", "q_service_elev", "q_room_wait", "pool_attendant", "q_chairs_shoulder", "q_chairs_drag",
    "q_chairs_two", "pool_room",
]


def build(spots=None):
    floor = G["floor"]["config"]
    floor["spots"] = [
        {"id": i, "label": label, "x": x, "y": y, "defect": d, "finding": f}
        for (i, label, x, y, d, f) in (spots or SPOTS)
    ]
    if any(s["x"] is None for s in floor["spots"]):
        print("WARNING: Floor Patrol spots have no x/y yet; set them from the checked picture.")
    spread(Q, 5532)
    c = course(
        TITLE, "hosp-core-",
        "Coach Ray's core safety course for hotel, casino, resort and restaurant employees, around one sold-out "
        "Las Vegas weekend: reporting and your rights, slips and trips, everyday cleaning chemicals, needles and blood, "
        "alarms and emergencies, heat, threats and harassment, and lifting. Ends with a supervisor floor check. "
        "Role tracks (Housekeeping and Laundry, Kitchen and Stewarding) and a Nevada add-on follow.",
        "Guard it, call it in, use the aid, and speak up. Report the same shift, never mix cleaners, hands off needles, "
        "treat every alarm as real, and leave any room that feels wrong.",
        ["hospitality", "hotel", "casino", "restaurant", "general-industry"],
        PICTURES, D, G, QUIZ, M,
        validForMonths=12,
        # Nevada sites get the Nevada add-on; everyone who handles cleaning chemicals needs
        # the full HazCom course, since this one is only a refresher (adult-learning MUST 3).
        followUps=[
            {"course": "Hospitality Safety: Nevada", "whenState": "NV"},
            {"course": "Hazard Communication: Your Right to Know"},
        ],
    )
    c["review"]["notes"] += (
        " Claim: covers training topics for hospitality roles in 29 CFR 1910.22 (walking surfaces), 1910.38 and 1910.39 "
        "(emergency action and fire prevention plans), with awareness of PPE (1910.132), extinguisher use "
        "(1910.157(g)), a hazard communication refresher and bloodborne pathogen awareness. It does not replace "
        "1910.132(f) training on the gear the employer issues or hands-on extinguisher training where employees "
        "are expected to use them. Full HazCom training is the "
        "separate Your Right to Know course. The employer remains responsible for its written programs, the floor "
        "check, and full bloodborne pathogen training for employees with occupational exposure. Never 'meets', "
        "'certifies' or 'OSHA-approved'; no DOL OSHA 10 card."
    )
    write(c, OUT)


if __name__ == "__main__":
    build()
