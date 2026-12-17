"""Oil and Gas Safety: Offshore Core, the course everyone who goes offshore takes before
the Upstream, Midstream or Downstream path. Coach Ray teaches it around one story,
"Hitch One": Tasha's first 14-day hitch on a semi-submersible.

Plan doc (Claude Doc): https://claude.ai/artifact/UEouYqoJBVWkVhTh3AejQ6
Draft for Jay's technical review (OSHA #501 trainer). Most of this course sits under BSEE
(30 CFR 250) and the Coast Guard (33 CFR 140-147, 46 CFR), not OSHA, so slides name the
right agency and never say "OSHA requires" about work in federal waters (CSP review MUST 7).

Rules this builder keeps:
- Every rule a slide states is cited in a callout or the trainer notes.
- Anything an installation decides (alarm sounds, muster points, permit system) goes
  through a {{site.*}} slot. Narration never speaks a slot: it says "on your screen".
- No figures in narration except the dated, sourced ones in the trainer notes.
- Practice games never reuse a final-check situation (adult-learning rule).

Run from the repo root:  python scripts/content/oil_gas/build_core.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from lib import (  # noqa: E402
    beat, bul, call, cap, course, lesson, pic, quiz_item, slide, spread, write,
)

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "backend" / "data" / "library" / "oil-gas" / "offshore_core"
TITLE = "Oil and Gas Safety: Offshore Core"

D = {}

# --- C0 Hitch One (story) -----------------------------------------------------------
D["c0"] = [
    slide("c0_1", "Hitch One", "media_right",
        "Meet Tasha. She's twenty-four, she's never been offshore, and tomorrow she flies out to "
        "the Iron Pelican, a drilling rig floating in deep water in the Gulf. She'll be there "
        "fourteen days, working twelve-hour shifts as a roustabout. She's got a green hard hat, "
        "which tells everyone on board she's new. Over this course you'll live her first hitch "
        "with her, and every close call in it is one that happens offshore.",
        [pic("c0_1-p", "story_heliport", "A young woman in coveralls with a green hard hat and a duffel bag waiting at a heliport, a helicopter on the pad behind her."),
         cap("c0_1-c", "New hand. First hitch."),
         bul("c0_1-b", ["Tasha: roustabout, first hitch.", "14 days on, 12-hour shifts.", "Green hard hat: new on board."])],
        transition="fade",
        notes="Trainer: Tasha, Luis, Marcus, Grace and the Iron Pelican are fictional. The close calls are typical of BSEE safety alerts and industry incident reports. Green hard hats mark short service employees on many Gulf operations; colours vary by company."),
    slide("c0_2", "Luis and Marcus", "media_left",
        "On board, two people take her under their wing. Luis is the derrickhand, eleven years "
        "offshore. Marcus runs the crane. On her first night Luis tells her something she "
        "doesn't forget: out here, the nearest hospital is a helicopter ride away, and the fire "
        "department is us. So we stop things before they start. You'll see what he means.",
        [pic("c0_2-p", "story_crew", "An experienced derrickhand and a crane operator talking with a new roustabout on the deck of an offshore rig at dusk."),
         cap("c0_2-c", "The fire department is us."),
         bul("c0_2-b", ["Luis: derrickhand, 11 years.", "Marcus: crane operator.", "Help is far away. Prevention is the job."])]),
]

# --- C1 Who's in charge out here (OG.1) ---------------------------------------------
D["c1"] = [
    slide("c1_1", "Who's in charge out here", "media_right",
        "On land you might think of OSHA. Offshore, in federal waters, the main safety agency is "
        "BSEE, the Bureau of Safety and Environmental Enforcement. The Coast Guard covers the "
        "rig as a vessel: lifeboats, muster, fire gear. On board, one person has the final say "
        "in an emergency: the offshore installation manager, the OIM. On the Iron Pelican that's "
        "Grace. When she gives an order in an emergency, you follow it.",
        [pic("c1_1-p", "oim_bridge", "An offshore installation manager in a control room speaking on a radio, screens and a station bill on the wall behind her."),
         cap("c1_1-c", "Know who's in charge."),
         bul("c1_1-b", ["BSEE: oil and gas safety in federal waters.", "Coast Guard: the vessel, lifesaving, muster.", "OIM: the final say in an emergency."]),
         call("c1_1-k", "rule", "SEMS, 30 CFR 250 Subpart S. Ultimate work authority: 30 CFR 250.1931")],
        transition="fade",
        notes="Trainer: OSHA authority on the OCS is limited to hazards BSEE and the Coast Guard don't regulate, and OSHA has no authority over vessels on the OCS (OSHA directive CPL 02-01-066, 13 Nov 2024). In state waters and onshore, OSHA or the state plan applies. Some facilities call the OIM the person in charge (PIC)."),
    slide("c1_2", "Stop Work is your job", "media_left",
        "Here's the rule that matters most. Every person on board has the authority, and the "
        "responsibility, to stop work when they see a danger. A green hat. A cook. A contractor "
        "on day one. You don't need to be sure, and you don't need permission. Say it in plain "
        "words: Stop. Hold the job. Then tell the supervisor what you saw. Who to tell here is "
        "on your screen.",
        [pic("c1_2-p", "stop_hand", "A new roustabout holding up a hand and calling stop to a crew on an offshore deck."),
         cap("c1_2-c", "Stop. Hold the job."),
         bul("c1_2-b", ["Anyone can stop work.", "You don't need to be sure.", "Then tell the supervisor what you saw."]),
         call("c1_2-k", "rule", "Stop Work Authority: 30 CFR 250.1930. Stop Work contact: {{site.stop_work_contact}}")],
        notes="Trainer: 250.1930 requires the operator's SEMS to give all personnel the responsibility and authority to stop work when they witness an imminent risk or danger. Teach the urgent case first: when something is about to happen, skip the polite wording and say stop."),
    slide("c1_3", "Report it before your shift ends", "media_right",
        "Injuries, even small ones. Near misses, the things that almost happened. Hazards, like "
        "a loose grating or a leak. Report them before your shift ends. Offshore, a small thing "
        "left for tomorrow can be a big thing by tonight, and the person who finds it next may "
        "be on night shift with fewer people around. How to report here is on your screen.",
        [pic("c1_3-p", "report_toolpusher", "A roustabout reporting a loose deck grating to a supervisor holding a tablet on an offshore rig."),
         cap("c1_3-c", "Report it this shift."),
         bul("c1_3-b", ["Injuries, even small.", "Near misses.", "Hazards."]),
         call("c1_3-k", "tip", "How to report here: {{site.report_method}}")]),
]

# --- C2 Getting there (OG.2) --------------------------------------------------------
D["c2"] = [
    slide("c2_1", "The helicopter", "media_right",
        "Most people fly out. Before you board, you'll get a safety briefing and the survival "
        "gear the operator issues. Listen and wear it right. On the helideck, wait for the "
        "helideck crew to wave you forward. Walk where the pilot can see you, and never go "
        "near the tail rotor. Carry bags low, hold on to anything loose, and nothing above your "
        "shoulders.",
        [pic("c2_1-p", "helideck_walk", "Workers walking toward a helicopter on an offshore helideck, a helideck crew member signalling them forward."),
         cap("c2_1-c", "Wait for the wave."),
         bul("c2_1-b", ["Listen to the briefing. Wear the gear.", "Wait for the helideck crew's signal.", "Stay in the pilot's view. Never near the tail."])],
        transition="fade",
        notes="Trainer: helicopter underwater escape training (HUET) and BOSIET/T-BOSIET are hands-on courses at an approved training centre. This lesson prepares workers for them and does not replace them. Many US Gulf operators require the OPITO Gulf of Mexico BOSIET; check your operator. BSEE Safety Alert 491 (helideck vigilance)."),
    slide("c2_2", "The personnel basket", "media_left",
        "Some days you'll go between the boat and the rig in a personnel basket on the crane. "
        "Life jacket on and buckled. Follow the transfer brief: where to stand, where your bag "
        "goes, how to hold on. Both hands, knees soft. And here's the part people forget: if "
        "the basket drops, jerks or slips, say stop. Nobody rides again until the crane is "
        "inspected.",
        [pic("c2_2-p", "basket_transfer", "Workers in life jackets riding a personnel transfer basket lifted by a platform crane above a supply vessel."),
         cap("c2_2-c", "Any drop: stop the transfer."),
         bul("c2_2-b", ["Life jacket on and buckled.", "Follow the transfer brief.", "Any drop, jerk or slip: stop."]),
         call("c2_2-k", "hazard", "BSEE Safety Alert 517 (2026): a basket dropped once and the lowering went on. On the second drop, three people were hurt.")],
        notes="Trainer: BSEE Safety Alert 517 (6 Jun 2026): an auxiliary brake band let the drum turn under load; the operator kept lowering after an uncontrolled descent and the basket dropped 6 to 7 ft onto the vessel deck, injuring three. Stop Work was not used and the crane was not taken out of service. Basket designs differ (rope baskets, rigid capsules): the transfer brief decides where people and bags go."),
    slide("c2_3", "You can say no", "media_right",
        "Swing ropes and basket rides happen only when the sea and the wind allow. If the boat "
        "is pitching hard, if the brief didn't happen, if you're feeling sick or hurt, you can "
        "refuse the transfer. On a swing rope, go only on the deckhand's call, never on your "
        "own timing. Waiting an hour for the sea to settle is a normal offshore day.",
        [pic("c2_3-p", "swing_rope", "A boat landing on an offshore platform leg, a supply vessel heaving alongside in a swell, a deckhand watching the water."),
         cap("c2_3-c", "Bad sea? Wait."),
         bul("c2_3-b", ["Rough water: wait.", "No brief: no ride.", "Swing only on the deckhand's call."]),
         call("c2_3-k", "rule", "Use Stop Work Authority for transfers. BSEE Safety Alerts 331, 392, 456")]),
]

# --- C3 Alarms, muster and abandon (OG.3) -------------------------------------------
D["c3"] = [
    slide("c3_1", "Know your alarms", "media_right",
        "Every installation has its own alarm sounds and lights. Learn yours on day one, and "
        "they're on your screen. In general: the general alarm means go to your muster "
        "station. The prepare-to-abandon alarm means life jacket on and go to your lifeboat "
        "station. A gas or H2S alarm means get out of the gas, upwind or crosswind. When the "
        "public address speaks, stop and listen.",
        [pic("c3_1-p", "alarm_beacon", "A flashing alarm beacon on an offshore deck, workers turning toward the muster route."),
         cap("c3_1-c", "Learn your alarms on day one."),
         bul("c3_1-b", ["General alarm: muster station.", "Prepare to abandon: lifeboat station.", "Gas alarm: out of the gas, upwind or crosswind."]),
         call("c3_1-k", "tip", "Alarms on this installation: {{site.alarm_signals}}")],
        transition="fade",
        notes="Trainer: alarm signals, muster and abandonment duties are set by the installation's emergency plan and station bill under Coast Guard rules (33 CFR 146; 46 CFR for MODUs). Teach the site's actual signals at induction; the slot carries them."),
    slide("c3_2", "Muster: go, don't gather", "media_left",
        "When the alarm goes, stop what you're doing and make it safe in seconds, then go. "
        "Don't go back to your room for your phone or your boots. Walk fast, one hand on the "
        "rail on stairs. If your route is blocked by smoke or gas, take your second route. At "
        "muster, check in the way your installation does it, so nobody is sent looking for you.",
        [pic("c3_2-p", "muster_point", "Offshore workers in life jackets checking in at a muster station, a supervisor counting heads with a board of name tags."),
         cap("c3_2-c", "Go now. Take nothing."),
         bul("c3_2-b", ["Make it safe in seconds, then go.", "Nothing from your room.", "Route blocked? Second route.", "Check in at muster."]),
         call("c3_2-k", "tip", "Your muster station: {{site.primary_muster}}. Lifeboat station: {{site.lifeboat_station}}")]),
    slide("c3_3", "Abandon only on the order", "media_right",
        "Abandoning the installation is the OIM's call, and you'll hear it. Board the lifeboat "
        "only when the coxswain tells you, sit where you're told and strap in. Never jump into "
        "the sea unless you're ordered to, or it's the only way left. Your hands-on sea "
        "survival course teaches the rest. This is why you take it seriously.",
        [pic("c3_3-p", "lifeboat_board", "Workers in life jackets boarding an enclosed orange lifeboat on an offshore installation, a coxswain directing them."),
         cap("c3_3-c", "Board on the order."),
         bul("c3_3-b", ["The OIM orders abandon.", "Board when the coxswain says.", "Sit, strap in, listen."])]),
]

# --- C4 Man overboard and working over water (OG.4) ---------------------------------
D["c4"] = [
    slide("c4_1", "Man overboard", "media_right",
        "If someone goes in the water, three things, at once. Shout: man overboard. Throw a "
        "life ring close to them, not at them. And keep pointing at them. Don't take your eyes "
        "off them, even for a second: in a swell a head disappears fast. Get the next person to "
        "raise the alarm. And don't jump in after them. You'll be the second person to rescue.",
        [pic("c4_1-p", "mob_point", "A worker on an offshore deck pointing at a person in the water while another throws a life ring."),
         cap("c4_1-c", "Shout. Throw. Point."),
         bul("c4_1-b", ["Shout: man overboard.", "Throw a life ring near them.", "Point and never look away.", "Never jump in."])],
        transition="fade"),
    slide("c4_2", "Working over water", "media_left",
        "Lots of offshore work happens near an open edge: boat landings, lower decks, grating "
        "pulled up for a job. Wear the life jacket or work vest your installation requires "
        "where you could fall in. Where there's an edge with a drop, use fall protection. And "
        "if you lift a grating, barricade the hole before you walk away, even for a minute.",
        [pic("c4_2-p", "grating_barricade", "An open deck grating hole surrounded by a barricade and a worker in a work vest near the edge of a lower deck."),
         cap("c4_2-c", "Open hole? Barricade it."),
         bul("c4_2-b", ["Work vest where you could fall in.", "Fall protection at open edges.", "Barricade every open grating."]),
         call("c4_2-k", "rule", "Personal flotation and fall protection: your installation's rules under 33 CFR 142 and 30 CFR 250.107")],
        notes="Trainer: Coast Guard rules (33 CFR 142) require work vests or life preservers for personnel working over water where there's a risk of falling in; check the operator's rule for exact locations. BSEE Safety Alert 505 (Aug 2025) reported rising slip, trip and fall hazards found on inspections."),
]

# --- C5 Permit to work and isolations (OG.5) ----------------------------------------
D["c5"] = [
    slide("c5_1", "Piper Alpha", "media_right",
        "July 1988, the North Sea. On the Piper Alpha platform, the day shift took a relief "
        "valve off a pump under a permit. The night shift didn't know. They started that pump, "
        "gas escaped and the platform burned. One hundred and sixty-seven people died. Most of "
        "what we do with permits today was learned that night.",
        [pic("c5_1-p", "platform_night", "An offshore production platform at night lit by deck floodlights, seen from a supply vessel."),
         cap("c5_1-c", "Permits exist because of nights like this."),
         bul("c5_1-b", ["A valve was off under a permit.", "The next shift didn't know.", "167 people died."])],
        transition="fade",
        notes="Trainer: Piper Alpha, 6 July 1988, 167 deaths (Cullen Inquiry, 1990). Teach the permit and shift-handover failure only; no named workers. Picture is a generic platform, not Piper Alpha."),
    slide("c5_2", "Read the permit before you start", "media_left",
        "A permit to work says what the job is, where, the hazards, the isolations and who "
        "signed it. Before you start: is the permit at the job? Does the job in front of you "
        "match it? Have the isolations been proved, not just tagged? That means a gauge at zero "
        "after a bleed, or a try at the start button. If any answer is no, don't start. Your "
        "permit system's name is on your screen.",
        [pic("c5_2-p", "permit_board", "A worker and a supervisor reading a permit to work clipped to a board at a pump on an offshore deck, lock and tag on a valve beside them."),
         cap("c5_2-c", "No match? Don't start."),
         bul("c5_2-b", ["Permit at the job.", "Job matches the permit.", "Isolations proved: gauge at zero, try the start."]),
         call("c5_2-k", "rule", "Safe work practices and lockout/tagout under SEMS: 30 CFR 250.1914. Permit system here: {{site.ptw_system}}")],
        notes="Trainer: 250.1914 requires written safe work practices including lockout/tagout, hot work and confined space entry. 'Proved' isolation: a gauge reading zero after a bleed, a voltage test by a qualified person, or a try at the local start. Trapped pressure can hide behind a closed valve (BSEE Safety Alert 356)."),
    slide("c5_3", "When the job changes, stop", "media_right",
        "Jobs change. The bolt won't come off, so someone wants to cut it. The leak is bigger "
        "than the permit said. Another crew starts work right above you. Each of those is a new "
        "job. Stop, make it safe and get the permit changed. And at shift change, hand over face "
        "to face at the job, never by a note on a desk.",
        [pic("c5_3-p", "handover_face", "Two offshore technicians at shift change talking face to face beside an open valve with a permit board."),
         cap("c5_3-c", "New job, new permit."),
         bul("c5_3-b", ["Job changed? Stop.", "Get the permit changed.", "Hand over face to face."])]),
]

# --- C6 Dropped objects and line of fire (OG.6) -------------------------------------
D["c6"] = [
    slide("c6_1", "Things fall", "media_right",
        "On a rig, people work above other people all day: in the derrick, on the pipe rack, "
        "on scaffolds, on the crane. A small tool falling a long way can kill. So look up before "
        "you walk under work. Stay out of a barricaded drop zone. Tie your tools off when you "
        "work at height. And never walk under a load on a crane.",
        [pic("c6_1-p", "drop_zone", "A barricaded drop zone on an offshore deck under workers on a scaffold, a worker walking around the barricade."),
         cap("c6_1-c", "Look up. Stay out."),
         bul("c6_1-b", ["Look up before you walk under.", "Barricade means stay out.", "Tools tied off at height.", "Never under a load."])],
        transition="fade",
        notes="Trainer: BSEE receives about five lifting incident reports a week, about 90% on routine lifts (BSEE Lifting Safety page, checked 2026-12-17). The industry DROPS initiative publishes dropped-object guidance. Avoid quoting impact-energy tables unless sourced."),
    slide("c6_2", "Stand where it can't reach you", "media_left",
        "Here's how to think about line of fire. Don't guess where a load or a line will go. A "
        "snapped sling, a swinging load or a parted rope doesn't go where anyone predicted. "
        "Stand where it can't reach you if it drops, swings or snaps. Hands off a load in the "
        "air. Guide it with a tag line, and step in only once it's landed.",
        [pic("c6_2-p", "tagline", "A roustabout guiding a suspended load with a tag line from a safe distance on an offshore deck."),
         cap("c6_2-c", "Out of reach, not just out of the way."),
         bul("c6_2-b", ["Don't guess where it goes.", "Stand where it can't reach you.", "Tag line, hands off.", "Step in only once it's landed."]),
         call("c6_2-k", "hazard", "Never stand under a suspended load or in the bight of a line.")]),
]

# --- C7 Hands and pinch points (OG.7) -----------------------------------------------
D["c7"] = [
    slide("c7_1", "Your hands are in the way", "media_right",
        "Hand and finger injuries are some of the most common offshore. Watertight doors that "
        "slam in a roll. Hatches. Pipe and tubulars rolling on a rack. A load landing on deck. "
        "Before you put a hand anywhere, ask: if this moves, where does my hand go? If the "
        "answer is crushed, move your hand. Gloves don't make a pinch point safe.",
        [pic("c7_1-p", "pinch_door", "A heavy watertight door on an offshore vessel, a worker holding it by the handle with fingers clear of the frame."),
         cap("c7_1-c", "If it moves, where does my hand go?"),
         bul("c7_1-b", ["Doors, hatches, pipe, landing loads.", "Ask: if it moves, where's my hand?", "Gloves don't fix a pinch point."])],
        transition="fade"),
    slide("c7_2", "Use the tool, not your hand", "media_left",
        "Use push-pull sticks and hand tools to steer loads and pipe. Hold doors by the handle, "
        "not the edge. Keep your hands off a load until it's landed and the crane has slacked "
        "off. If a job needs your hands in a pinch point, stop and ask for a better way. There "
        "usually is one.",
        [pic("c7_2-p", "pushpull", "A roughneck using a push-pull stick to steer a stand of pipe, hands well clear of the pipe."),
         cap("c7_2-c", "Tool in, hands out."),
         bul("c7_2-b", ["Push-pull sticks for loads and pipe.", "Doors by the handle.", "No better way? Stop and ask."])]),
]

# --- C8 H2S and gas (OG.8) ----------------------------------------------------------
D["c8"] = [
    slide("c8_1", "H2S: don't trust your nose", "media_right",
        "Hydrogen sulfide, H2S, comes up with oil and gas in some fields. At low levels it smells "
        "like rotten eggs. At higher levels it knocks out your sense of smell, so the smell going "
        "away can mean it's getting worse. It's heavier than air and collects in low spots: "
        "cellar decks, pits, tanks. Trust the detectors and the alarm, never your nose.",
        [pic("c8_1-p", "h2s_detector", "A worker on an offshore deck wearing a personal gas monitor clipped near his collar, a fixed gas detector on the structure beside him."),
         cap("c8_1-c", "Trust the detector, not your nose."),
         bul("c8_1-b", ["Rotten eggs at low levels.", "High levels kill your sense of smell.", "Collects in low spots.", "Trust the detector and alarm."]),
         call("c8_1-k", "rule", "H2S training, detection and safe briefing areas: 30 CFR 250.490")],
        transition="fade",
        notes="Trainer: alarm and action levels come from the operator's H2S contingency plan under 250.490; don't teach numbers until checked against that plan (CSP review SHOULD 1). Personal monitors, escape sets and briefing areas vary by installation."),
    slide("c8_2", "Gas alarm: out, upwind", "media_left",
        "When the gas alarm sounds, put on your escape breathing set if you've been issued one "
        "and trained on it. Look at the nearest wind sock, and move upwind or crosswind to your "
        "safe briefing area. Never down into a low spot. And if someone is down, don't go in "
        "after them. Raise the alarm. Rescue is for people with breathing air and a backup.",
        [pic("c8_2-p", "windsock", "An orange wind sock on an offshore installation, workers in the background moving crosswind toward a briefing area."),
         cap("c8_2-c", "Upwind. Never in after them."),
         bul("c8_2-b", ["Escape set on, if issued.", "Check the wind sock.", "Upwind or crosswind to the briefing area.", "Someone down? Alarm, don't go in."]),
         call("c8_2-k", "hazard", "Would-be rescuers without breathing air become the next victims.")]),
]

# --- C9 Fire, ESD and leaks (OG.9) --------------------------------------------------
D["c9"] = [
    slide("c9_1", "Leaks: report the first sign", "media_right",
        "Most offshore fires start as a leak someone noticed. A hiss. A smell of gas or "
        "condensate. A drip or a sheen under a flange. A gas detector going off on its own. "
        "Report it straight away, on the radio if you can, and keep away from it. Don't try to "
        "find the leak with your hand, and don't make sparks near it.",
        [pic("c9_1-p", "flange_leak", "A worker on an offshore production deck backing away from a hissing flange with a faint vapour plume, speaking into a radio."),
         cap("c9_1-c", "Hiss, smell, sheen: report it."),
         bul("c9_1-b", ["Hiss, smell, drip or sheen.", "Report it straight away.", "Keep away. No hands, no sparks."])],
        transition="fade",
        notes="Trainer: Center for Offshore Safety 2025 report: equipment failure contributed to 12 of 22 serious (SPI 1 and 2) events, most often process equipment, pressure vessels or piping."),
    slide("c9_2", "Raise the alarm, let the system work", "media_left",
        "If there's fire or a big release, raise the alarm first, with the nearest manual alarm "
        "point or the radio. Emergency shutdown, ESD, closes valves and makes the process safe, "
        "and the control room or the ESD push buttons start it. Offshore fires are fought by the "
        "trained fire team. Everyone else goes to muster. A gas fire isn't put out until the gas "
        "is shut off: unburnt gas can build up and explode.",
        [pic("c9_2-p", "esd_button", "A red emergency shutdown push button station on an offshore deck."),
         cap("c9_2-c", "Alarm first. Then muster."),
         bul("c9_2-b", ["Raise the alarm first.", "ESD makes the process safe.", "Fire team fights the fire.", "Everyone else: muster."])]),
]

# --- C10 Living offshore (OG.10) ----------------------------------------------------
D["c10"] = [
    slide("c10_1", "Fatigue and heat", "media_right",
        "Twelve-hour shifts for two or three weeks wear you down, and the first few nights after "
        "a crew change are the worst. Sleep when you're off, and tell your supervisor if you're "
        "too tired to work safely. In the Gulf summer, the deck gets very hot. Drink water "
        "often, before you're thirsty, cool down in the shade or AC, and watch your buddy.",
        [pic("c10_1-p", "hot_deck", "A roustabout drinking water in the shade on a sunny offshore deck, a cooler of water beside him."),
         cap("c10_1-c", "Tired or hot? Say so."),
         bul("c10_1-b", ["Sleep on your off hours.", "Too tired? Tell your supervisor.", "Water often, before thirst.", "Shade and cool-down breaks."])],
        transition="fade"),
    slide("c10_2", "Weather and hurricanes", "media_left",
        "Weather changes fast offshore. Wind can stop crane work and transfers, and squalls come "
        "up in minutes. In hurricane season, from June to November, your company has a plan to "
        "shut in wells and fly people off in stages. Follow it, keep your bag ready when a storm "
        "is coming, and go when your name is called.",
        [pic("c10_2-p", "storm_clouds", "Dark storm clouds building over the sea behind an offshore platform, a helicopter on the helideck."),
         cap("c10_2-c", "Storm coming? Bag ready."),
         bul("c10_2-b", ["Weather can stop lifts and transfers.", "Hurricane season: June to November.", "Follow the evacuation plan."]),
         call("c10_2-k", "tip", "BSEE Safety Alert 497 (2025): weather creates sudden and unpredictable risks.")]),
    slide("c10_3", "Living close together", "media_right",
        "You live with the same people for weeks. Wash your hands before you eat: a stomach bug "
        "can take out half a crew. Keep the galley and cabins tidy. And look after your head as "
        "well as your hands. Being far from home is hard. If you're struggling, tell the medic or "
        "someone you trust. In the US you can call or text 988 at any hour.",
        [pic("c10_3-p", "galley", "Offshore workers eating together in a rig galley, a hand-wash station by the door."),
         cap("c10_3-c", "Look after each other."),
         bul("c10_3-b", ["Wash hands before meals.", "Keep shared spaces clean.", "Struggling? Talk to the medic.", "Call or text 988, any hour."])],
        notes="Trainer: 988 is the US Suicide and Crisis Lifeline (call or text). Add the company's employee assistance programme in the site briefing."),
]

# --- C11 Stop Work, out loud (OG.1) -------------------------------------------------
D["c11"] = [
    slide("c11_1", "Back to Tasha", "media_right",
        "Day twelve. Tasha is tagging a load for Marcus when she sees a welder setting up right "
        "next to where the mechanics have a flange opened up. Nobody else seems worried. She's "
        "the new one. This is the moment the whole course has been building to. You'll make the "
        "call with her next.",
        [pic("c11_1-p", "hot_work_near_flange", "A welder setting up near an opened flange on an offshore deck while a new roustabout watches."),
         cap("c11_1-c", "Day twelve. Make the call."),
         bul("c11_1-b", ["Hot work starting.", "An open flange nearby.", "Tasha is the new one."])],
        transition="fade",
        notes="Trainer: the follow-on role-play has learners say the words out loud. Hot work near an opened hydrocarbon flange needs a gas test and a permit that knows about the other job (SIMOPS)."),
]

# --- Games: practice only. None of these situations is reused in the final check. ----
G = {
    "c1_sort": {"title": "Who covers it?", "config": {
        "kind": "sort_buckets", "passMark": 75,
        "title": "Federal waters, oil and gas platform. Who covers it?",
        "cards": [
            {"id": "bop", "label": "Blowout preventer testing"},
            {"id": "crane", "label": "Platform crane inspections"},
            {"id": "sems", "label": "The safety and environmental management system"},
            {"id": "lifeboat", "label": "Lifeboats and life rafts"},
            {"id": "muster", "label": "Muster drills and the station bill"},
            {"id": "supply", "label": "Crew safety on the supply vessel"},
            {"id": "oim", "label": "Final say in an emergency on board"},
        ],
        "buckets": [
            {"id": "bsee", "label": "BSEE", "correctCardIds": ["bop", "crane", "sems"]},
            {"id": "uscg", "label": "Coast Guard", "correctCardIds": ["lifeboat", "muster", "supply"]},
            {"id": "oimb", "label": "The OIM", "correctCardIds": ["oim"]},
        ]}},
    "c2_calls": {"title": "Transfer calls", "config": {
        "kind": "scenario_cards", "mode": "story", "passMark": 75,
        "title": "Crew change day. Make the call. A wrong one rewinds the moment.",
        "scenarios": [
            beat("tail", "Tasha's bag strap comes loose on the helideck and her bag slides toward the back of the helicopter.", "helideck_walk",
                 "Workers walking toward a helicopter on an offshore helideck.", [
                ("a", "Let it go and signal the helideck crew.", True, "A helideck crew member picks it up once the rotors are safe.", "Right. A bag is never worth going near the tail rotor."),
                ("b", "Run after it before it reaches the edge.", False, "She ends up close to the tail rotor. The pilot holds the aircraft.", "Chasing anything toward the tail is how people get killed. Let it go and signal.")]),
            beat("jerk", "Halfway up in the basket, it jerks and drops a foot, then stops.", "basket_transfer",
                 "Workers riding a personnel basket above a supply vessel.", [
                ("a", "Hold on and keep going. It stopped on its own.", False, "Thirty seconds later it drops again, harder.", "A drop that stops on its own is still a failing brake. Stop the transfer."),
                ("b", "Signal and shout stop. Ask to be landed slowly.", True, "Marcus lands the basket on the boat deck and tags the crane out.", "Right. Any drop is the stop signal. The crane gets inspected before anyone rides.")]),
            beat("sea", "The boat is pitching hard and the deckhand says, 'Your call.'", "swing_rope",
                 "A supply vessel heaving in a swell beside a platform boat landing.", [
                ("a", "Wait for the sea to settle.", True, "An hour later the swell drops and she swings across on the deckhand's call.", "Right. Waiting is normal. Rough water means wait."),
                ("b", "Go now. Everyone's watching.", False, "She mistimes the swing and lands hard on the landing.", "Pressure from watchers isn't a reason. You can wait or refuse.")]),
        ]}},
    "c3_muster": {"title": "Muster Run", "config": {
        "kind": "scenario_cards", "mode": "story", "passMark": 75,
        "title": "Muster Run: 03:10, the general alarm sounds. Make each call.",
        "scenarios": [
            beat("bunk", "Tasha is asleep. The general alarm wakes her.", "alarm_beacon",
                 "A flashing alarm beacon on an offshore installation.", [
                ("a", "Boots, coveralls, and go to her muster station.", True, "She's at muster in four minutes.", "Right. Dress fast, take nothing else, go."),
                ("b", "Check her phone for a message about it first.", False, "She's last to muster and they were about to send a search.", "Every alarm is real. Go first, ask later.")]),
            beat("smoke", "Her usual stairway has smoke coming up it.", "muster_point",
                 "Workers checking in at a muster station.", [
                ("a", "Hold her breath and go through fast.", False, "She chokes halfway and has to turn back.", "Never go through smoke. Take your second route."),
                ("b", "Turn round and take her second route.", True, "She reaches muster by the other stairway.", "Right. Know two ways to your station.")]),
            beat("count", "At muster she realises Luis isn't there.", "muster_point",
                 "A supervisor counting heads at a muster station.", [
                ("a", "Go back to his cabin to wake him.", False, "Now two people are missing.", "Never search on your own. Tell the muster checker."),
                ("b", "Tell the person checking names.", True, "The search team goes. Luis was already at the lifeboat station.", "Right. Report, don't search.")]),
        ]}},
    "c4_mob": {"title": "Man overboard", "config": {
        "kind": "scenario_cards", "mode": "story", "passMark": 75,
        "title": "Man overboard: a deckhand slips off the boat landing. Make each call.",
        "scenarios": [
            beat("first", "Tasha sees him go in. He's already drifting away from the leg.", "mob_point",
                 "A worker pointing at a person in the water while another throws a life ring.", [
                ("a", "Shout 'Man overboard!' and throw the life ring close to him.", True, "He grabs the ring a few metres away.", "Right. Shout and throw, at once."),
                ("b", "Run inside to find a radio.", False, "When she comes back she can't see him in the swell.", "Shout first and stay at the rail. Someone else gets the radio."),
                ("c", "Jump in to hold him up.", False, "Now there are two people in the water.", "Never jump in. You become the second person to rescue.")]),
            beat("eyes", "A coworker asks her to help get the rescue boat ready.", "mob_point",
                 "A worker on deck pointing at a person in the sea.", [
                ("a", "Keep pointing at him and tell the coworker to raise the alarm.", True, "The rescue boat crew follow her arm straight to him.", "Right. Eyes on him and point until the rescue crew has him."),
                ("b", "Go and help with the boat.", False, "Nobody is watching him and he drifts out of sight.", "In a swell a head vanishes in seconds. Keep pointing.")]),
        ]}},
    "c4_hunt": {"title": "Lower deck walk", "config": {
        "kind": "inspect_hotspots", "passMark": 80,
        "title": "Lower deck walk: tap each spot. Fix or report what could put someone in the water or on the deck.",
        "imageUrl": "picture:hunt_lowerdeck",
        "imageAlt": "A lower offshore deck by a boat landing: an open grating hole with no barricade, a worker at the edge without a work vest, a life ring in its holder, a coiled hose across the walkway, a handrail chain left unhooked at a gap, and a yellow barricade around a second open hole.",
        "removeLabel": "Fix or report", "proceedLabel": "It's fine",
        "spots": [],
    }},
    "c5_permit": {"title": "Permit or stop?", "config": {
        "kind": "sort_buckets", "passMark": 75,
        "title": "You're about to start a pump repair. Go, or stop and sort it out?",
        "cards": [
            {"id": "match", "label": "Permit is at the pump and names this pump"},
            {"id": "zero", "label": "Gauge reads zero after the bleed"},
            {"id": "brief", "label": "You were briefed at the job by the permit holder"},
            {"id": "other", "label": "Permit was signed for yesterday's shift"},
            {"id": "noproof", "label": "One valve on the isolation list isn't ticked"},
            {"id": "note", "label": "The permit holder isn't here and nobody briefed you"},
            {"id": "cut", "label": "A second crew starts welding right above you"},
        ],
        "buckets": [
            {"id": "go", "label": "OK to start", "correctCardIds": ["match", "zero", "brief"]},
            {"id": "stop", "label": "Stop and get it fixed", "correctCardIds": ["other", "noproof", "note", "cut"]},
        ]}},
    "c6_calls": {"title": "Line of fire", "config": {
        "kind": "scenario_cards", "mode": "story", "passMark": 75,
        "title": "On deck with Marcus. Make the call.",
        "scenarios": [
            beat("swing", "A container is coming down to the deck and starts to spin.", "tagline",
                 "A roustabout with a tag line guiding a load.", [
                ("a", "Grab the corner of the container to stop it spinning.", False, "It swings and pins her arm against a rail.", "Hands off a load in the air. Let the tag line do it, or let it spin and land."),
                ("b", "Hold the tag line from a safe spot and let it settle.", True, "It settles and lands. She steps in only after slack is called.", "Right. Tag line, out of reach, step in after it lands.")]),
            beat("shortcut", "The fastest way to the stores is under the crane's load path.", "drop_zone",
                 "A barricaded drop zone on an offshore deck.", [
                ("a", "Walk round the long way.", True, "Two minutes longer. Nothing above her head.", "Right. Never walk under a load."),
                ("b", "Duck through quickly while the load is still high.", False, "A strap slips and a pipe joint drops behind her.", "Quick is still under. Go round.")]),
        ]}},
    "c7_sort": {"title": "Hands safe?", "config": {
        "kind": "sort_buckets", "passMark": 75,
        "title": "Hands safe, or hands in the line of fire?",
        "cards": [
            {"id": "handle", "label": "Holding a watertight door by the handle"},
            {"id": "stick", "label": "Steering pipe with a push-pull stick"},
            {"id": "slack", "label": "Unhooking a sling after the crane slacks off"},
            {"id": "edge", "label": "Holding a door by its edge in a swell"},
            {"id": "landing", "label": "Steadying a load with your palm as it lands"},
            {"id": "roll", "label": "Fingers on the rim of a closing hatch"},
        ],
        "buckets": [
            {"id": "safe", "label": "Hands safe", "correctCardIds": ["handle", "stick", "slack"]},
            {"id": "fire", "label": "Line of fire", "correctCardIds": ["edge", "landing", "roll"]},
        ]}},
    "c8_gas": {"title": "Gas Call", "config": {
        "kind": "scenario_cards", "mode": "story", "passMark": 75,
        "title": "Gas Call: the H2S alarm sounds while Tasha is on the cellar deck.",
        "scenarios": [
            beat("smell", "She noticed a rotten egg smell earlier, but now she can't smell anything.", "h2s_detector",
                 "A worker with a personal gas monitor on an offshore deck.", [
                ("a", "Good, it's cleared. Carry on.", False, "Her personal monitor goes into high alarm.", "Losing the smell can mean the gas is stronger. Trust the detector."),
                ("b", "Treat it as worse, not better, and leave.", True, "Her monitor confirms gas. She's already moving.", "Right. Don't trust your nose with H2S.")]),
            beat("wind", "The wind sock is blowing from the east, toward her.", "windsock",
                 "An orange wind sock on an offshore installation.", [
                ("a", "Head crosswind, then upwind, to the briefing area.", True, "She reaches the briefing area clear of the gas.", "Right. Upwind or crosswind, never downwind."),
                ("b", "Go down the stairs to the lower deck, away from it.", False, "Gas has collected on the lower deck.", "H2S is heavier than air. Never go down into low spots.")]),
            beat("down", "A mechanic is down by the pump skid.", "windsock",
                 "Workers moving crosswind on an offshore installation.", [
                ("a", "Raise the alarm and tell the briefing area where he is.", True, "The rescue team goes in on breathing air with a backup.", "Right. Report, don't go in without breathing air."),
                ("b", "Hold her breath and drag him out.", False, "She collapses two steps from him.", "Without breathing air you become the second casualty.")]),
        ]}},
    "c9_match": {"title": "First move", "config": {
        "kind": "match_pairs", "passMark": 80,
        "title": "Match each moment to your first move.",
        "pairs": [
            {"id": "hiss", "question": {"id": "hiss-q", "label": "Your gas detector beeps near a compressor"},
             "answer": {"id": "hiss-a", "label": "Back away and report it"}},
            {"id": "fire", "question": {"id": "fire-q", "label": "Smoke pouring from a switch room door"},
             "answer": {"id": "fire-a", "label": "Raise the alarm, then go to muster"}},
            {"id": "sheen", "question": {"id": "sheen-q", "label": "Oil dripping from a valve onto the deck"},
             "answer": {"id": "sheen-a", "label": "Report it to the control room"}},
            {"id": "gasfire", "question": {"id": "gasfire-q", "label": "A gas jet fire still burning"},
             "answer": {"id": "gasfire-a", "label": "Leave it to the fire team until the gas is shut off"}},
        ]}},
    "c10_calls": {"title": "Hitch life", "config": {
        "kind": "scenario_cards", "mode": "story", "passMark": 75,
        "title": "Week two. Make the call.",
        "scenarios": [
            beat("tired", "First night shift after the swap. Tasha nods off on a break and she's on a crane lift next.", "hot_deck",
                 "A roustabout resting in the shade on a deck.", [
                ("a", "Tell her supervisor she's too tired for the lift.", True, "He swaps her to a deck job for an hour and the lift goes ahead with a fresh hand.", "Right. Saying you're too tired is a safety call."),
                ("b", "Drink an energy drink and push through.", False, "She misses a signal during the lift.", "Caffeine hides fatigue, it doesn't fix it. Say so.")]),
            beat("storm", "A hurricane is three days out and crew change has been brought forward.", "storm_clouds",
                 "Storm clouds over an offshore platform.", [
                ("a", "Pack her bag now and listen for her name.", True, "She's on the second flight out.", "Right. Follow the evacuation plan."),
                ("b", "Finish her laundry first. There's plenty of time.", False, "Her flight is called early and she holds it up.", "Storm plans move fast. Bag ready.")]),
        ]}},
    "c11_call": {"title": "Your Call", "config": {
        "kind": "scenario_cards", "mode": "story", "passMark": 75,
        "title": "Your Call: hot work is about to start next to an opened flange. You're Tasha.",
        "scenarios": [
            beat("speak", "The welder strikes up his torch.", "hot_work_near_flange",
                 "A welder setting up near an opened flange on an offshore deck.", [
                ("a", "\"Stop. Hold the job. There's an open flange right there.\"", True, "The welder shuts the torch. The supervisor comes over.", "Right. Plain words, said early."),
                ("b", "Say nothing. He must have a permit.", False, "A flash fire starts at the flange.", "A permit doesn't always know about the job next door. Stop it."),
                ("c", "Go and find the supervisor first, then come back.", False, "By the time she's back, he's already welding.", "When something is about to happen, stop it first. Then get the supervisor.")]),
            beat("explain", "The supervisor asks what's wrong.", "handover_face",
                 "Two offshore workers talking beside an open valve.", [
                ("a", "Say what she saw: hot work, open flange, no gas test she could see.", True, "He checks: the hot work permit didn't know about the flange job. Both jobs pause.", "Right. Say what you saw, plainly."),
                ("b", "Apologise for slowing things down.", False, "He nods and lets the welder carry on.", "You don't apologise for stopping danger. Say what you saw.")]),
        ]}},
}

# Lower deck walk spots: set from the checked picture (x, y in percent) once it is made.
# Until then the x/y are None and the builder warns.
SPOTS = [
    ("hole", "Open grating hole, no barricade", None, None, True,
     "An open hole with no barricade. Barricade it or put the grating back before you leave. [33 CFR 142; 30 CFR 250.107]"),
    ("vest", "Worker at the edge without a work vest", None, None, True,
     "Near an edge where he could fall in, he needs the work vest the installation requires. [33 CFR 142]"),
    ("ring", "Life ring in its holder", None, None, False, "Ready to throw. Fine."),
    ("hose", "Hose coiled across the walkway", None, None, True,
     "A trip in the walkway on a moving deck. Coil it out of the way or report it."),
    ("chain", "Handrail chain left unhooked at a gap", None, None, True,
     "An unhooked chain is an open edge. Hook it back up."),
    ("barricade", "Second hole with a barricade round it", None, None, False,
     "Barricaded while the work goes on. Fine."),
]

# --- Final check bank (draw 15, pass 80, critical items fail the attempt) -----------
Q = [
    # OG.1 who's in charge, Stop Work, reporting
    quiz_item("f01", "OG.1", "On an oil and gas platform in federal waters, which agency enforces most of the safety rules for the oil and gas work?",
              [("OSHA", None, ""), ("BSEE", None, ""), ("The EPA", None, ""), ("The state", None, "")], 1,
              "BSEE enforces 30 CFR 250 offshore. The Coast Guard covers the vessel side.",
              "OSHA is the answer on land. In federal waters BSEE covers the oil and gas work, and OSHA only fills gaps.",
              cite="30 CFR 250; OSHA CPL 02-01-066"),
    quiz_item("f02", "OG.1", "A contractor on his first day sees a sling with a cut in it about to be used. What can he do?",
              [("Nothing until he has been on board longer", None, ""),
               ("Stop the lift. Anyone can stop work.", None, ""),
               ("Mention it at tomorrow's meeting", None, ""),
               ("Ask his own company's office", None, "")], 1,
              "Every person on board has Stop Work Authority, from day one.",
              "Waiting feels respectful, but the sling is about to be used now. Anyone can stop work.",
              critical=True, cite="30 CFR 250.1930"),
    quiz_item("f03", "OG.1", "During an emergency on board, who has the final say?",
              [("The most senior driller", None, ""),
               ("The OIM, the person in charge", None, ""),
               ("Whoever got to muster first", None, ""),
               ("The company's operations office onshore", None, "")], 1,
              "The OIM, or person in charge, has ultimate work authority in an emergency.",
              "Experienced crew advise, but one person has the final say on board: the OIM.",
              cite="30 CFR 250.1931"),
    quiz_item("f04", "OG.1", "You catch your hand on a hatch. It hurts but you can keep working. When do you report it?",
              [("Only if it's still sore tomorrow", None, ""),
               ("At the end of the hitch", None, ""),
               ("Before your shift ends", None, ""),
               ("Only if it needs stitches", None, "")], 2,
              "Report injuries, even small ones, before your shift ends.",
              "It might feel better tomorrow, but report it this shift so it's on record and checked."),
    quiz_item("f05", "OG.1", "Something is about to go wrong right in front of you. What do you say?",
              [("\"Sorry, would you mind checking something?\"", None, ""),
               ("\"Stop. Hold the job.\"", None, ""),
               ("Nothing, and find the supervisor", None, ""),
               ("\"Be careful.\"", None, "")], 1,
              "When it's about to happen, plain words first: stop.",
              "Polite wording costs seconds you may not have. Say stop, then explain.",
              critical=True),
    # OG.2 getting there
    quiz_item("f06", "OG.2", "On the helideck, when do you walk to the helicopter?",
              [("As soon as the doors open", None, ""),
               ("When the helideck crew signals you forward", None, ""),
               ("When the rotors stop completely, whatever the crew says", None, ""),
               ("When the person in front of you goes", None, "")], 1,
              "Only on the helideck crew's signal.",
              "Following the person in front feels natural, but only the helideck crew's signal means go.",
              critical=True),
    quiz_item("f07", "OG.2", "Which way should you never walk on the helideck?",
              [("Toward the tail rotor", None, ""),
               ("Where the pilot can see you", None, ""),
               ("Along the marked walkway", None, ""),
               ("Behind the helideck crew member", None, "")], 0,
              "Never go near the tail rotor.",
              "The other options keep you in view and on the marked route. The tail rotor is the deadly one.",
              critical=True),
    quiz_item("f08", "OG.2", "From the deck you see a personnel basket with two people drop about a foot. The crane keeps lowering. What do you do?",
              [("Nothing: the operator has it under control", None, ""),
               ("Call stop on the radio right away", None, ""),
               ("Wait and report it after they land", None, ""),
               ("Run to the boat to help them climb out", None, "")], 1,
              "Any drop is the stop signal, and anyone who sees it can call it.",
              "The operator may not have felt it. Waiting is how the second, bigger drop happens: call stop now.",
              critical=True, cite="BSEE Safety Alert 517; 30 CFR 250.1930"),
    quiz_item("f09", "OG.2", "The sea is rough and the swing rope transfer looks risky to you. What are your options?",
              [("You have to go when the boat is there", None, ""),
               ("Wait for better conditions, or refuse", None, ""),
               ("Only the boat captain can decide that for you", None, ""),
               ("Go, but hold on tighter", None, "")], 1,
              "You can wait or refuse a transfer. Use Stop Work.",
              "Holding tighter doesn't fix the timing problem in a swell. You can wait or refuse.",
              cite="BSEE Safety Alert 331"),
    quiz_item("f10", "OG.2", "What does online training like this course replace?",
              [("HUET and sea survival, if you pass the final check", None, ""),
               ("None of the hands-on courses", None, ""),
               ("The helicopter safety briefing", None, ""),
               ("The transfer brief", None, "")], 1,
              "Escape and survival skills are hands-on training. This course prepares you for them.",
              "This course prepares you, but escaping a helicopter underwater is learned in a pool, not on a screen."),
    # OG.3 alarms, muster, abandon
    quiz_item("f11", "OG.3", "The general alarm sounds while you're in the shower. What do you do?",
              [("Finish quickly, dress and go to your muster station", None, ""),
               ("Dress fast and go straight to muster", None, ""),
               ("Wait to hear on the PA whether it's real", None, ""),
               ("Call the control room to ask", None, "")], 1,
              "Dress fast, take nothing, go. Every alarm is real.",
              "Finishing feels harmless, but every minute you're missing, someone may be sent to look for you.",
              critical=True),
    quiz_item("f12", "OG.3", "On the way to muster you pass your cabin, where your phone is charging. What do you do?",
              [("Grab it: you'll need it to contact family", None, ""),
               ("Leave it and keep going", None, ""),
               ("Grab it only if the door is open", None, ""),
               ("Ask someone else to get it", None, "")], 1,
              "Take nothing. Go to muster.",
              "Phones feel essential, but seconds count and the route behind you can close."),
    quiz_item("f13", "OG.3", "The general alarm sounds while you're halfway through bolting a flange. What first?",
              [("Finish the bolts so the job is done", None, ""),
               ("Make it safe in seconds, then go to muster", None, ""),
               ("Wait to see if others leave", None, ""),
               ("Drop the tools where they are and run for the stairs", None, "")], 1,
              "Make it safe in seconds, then go. Seconds, not minutes.",
              "Finishing feels responsible, but muster can't count you while you're bolting. Make it safe and go.",
              critical=True),
    quiz_item("f14", "OG.3", "At the lifeboat station, when do you board?",
              [("As soon as you get there", None, ""),
               ("On the coxswain's order", None, ""),
               ("When you see fire", None, ""),
               ("Once most of the others have boarded", None, "")], 1,
              "Board on the coxswain's order. The OIM decides to abandon.",
              "Getting in early feels safe, but boarding is ordered so everyone is counted and strapped in."),
    quiz_item("f15", "OG.3", "On the way to muster, the PA says your muster station is unsafe and to use the alternate. What do you do?",
              [("Go to your usual station anyway: that's where you'll be counted", None, ""),
               ("Go to the alternate station and check in there", None, ""),
               ("Wait in the corridor for more news", None, ""),
               ("Go back to your cabin until it's clear", None, "")], 1,
              "Follow the PA to the alternate station and check in there.",
              "Your usual station is where you're expected, but the PA just told you it's unsafe. Go to the alternate.",
              critical=True),
    # OG.4 man overboard, over water
    quiz_item("f16", "OG.4", "At night a coworker falls from the lower deck. You can still see him in the floodlights. What's your first move?",
              [("Run inside to find a radio", None, ""),
               ("Shout 'Man overboard!' and throw a ring", None, ""),
               ("Jump in to keep him afloat", None, ""),
               ("Go below and find the rescue boat crew to launch", None, "")], 1,
              "Shout, throw, point. Never jump in.",
              "Help is needed, but leaving the rail means nobody is watching him. Shout and throw, and keep him in sight.",
              critical=True),
    quiz_item("f17", "OG.4", "Why do you keep pointing at a person in the water?",
              [("So the cameras can record it", None, ""),
               ("So rescuers can find them", None, ""),
               ("To show them which way to swim to the platform leg", None, ""),
               ("It's a hand signal for the crane", None, "")], 1,
              "In a swell a head vanishes in seconds. Your pointing arm guides the rescue.",
              "They may not see you at all. The point is for the rescuers."),
    quiz_item("f18", "OG.4", "You lift a deck grating to reach a valve, then you're called away for a minute. What first?",
              [("Leave it. You'll only be a minute.", None, ""),
               ("Close or barricade the hole", None, ""),
               ("Ask a coworker nearby to keep an eye on it for you", None, ""),
               ("Put a cone in the middle of the hole", None, "")], 1,
              "Barricade it or close it, even for a minute.",
              "A cone in a hole isn't a barrier and a watcher can get called away too.",
              critical=True),
    quiz_item("f19", "OG.4", "You're sent to work on the boat landing, right by the water. What do you wear?",
              [("The required work vest", None, ""),
               ("Your usual coveralls are enough", None, ""),
               ("A harness clipped to the boat's mooring line", None, ""),
               ("Only a hard hat", None, "")], 0,
              "Where you could fall in, wear the flotation your installation requires.",
              "Coveralls get heavy in water. Wear the work vest.",
              cite="33 CFR 142"),
    # OG.5 permits and isolation
    quiz_item("f20", "OG.5", "The permit at the job names Compressor 2. You've been sent to Compressor 1. What do you do?",
              [("Start, since it's the same job", None, ""),
               ("Stop and get the permit sorted out", None, ""),
               ("Change the number on the permit yourself", None, ""),
               ("Work on both compressors", None, "")], 1,
              "The permit must match the job in front of you.",
              "It may be the same job, but the isolations on the permit are for the other machine.",
              critical=True),
    quiz_item("f21", "OG.5", "What proves a line is isolated before you open it?",
              [("A tag on the valve", None, ""),
               ("The valve handle is turned to the closed position", None, ""),
               ("A bleed, then zero on the gauge", None, ""),
               ("Someone tells you it's done", None, "")], 2,
              "Proved, not just tagged: bleed it and see zero.",
              "A tag or a closed handle tells you someone meant to isolate it. Only a bleed and a zero gauge prove it.",
              critical=True, cite="30 CFR 250.1914"),
    quiz_item("f22", "OG.5", "Halfway through a job, the seized bolt needs grinding. Your permit is a cold work permit. What now?",
              [("Grind it quickly while the area is quiet and nobody is near", None, ""),
               ("Stop and get a hot work permit", None, ""),
               ("Use a smaller grinder", None, ""),
               ("Ask a coworker to grind it", None, "")], 1,
              "A new hazard means a new or changed permit.",
              "A small grinder still makes sparks. Grinding is hot work, and hot work needs its own permit and gas test."),
    quiz_item("f23", "OG.5", "It's shift change and your job isn't finished. How do you hand over?",
              [("Leave a clear written note clipped to the permit", None, ""),
               ("Face to face, at the job", None, ""),
               ("Tell the cook to pass it on", None, ""),
               ("Text the next shift", None, "")], 1,
              "Face to face at the job. That's the Piper Alpha lesson.",
              "Notes get missed. Piper Alpha's night shift never learned a valve was off."),
    # OG.6 dropped objects and line of fire
    quiz_item("f24", "OG.6", "A cargo basket is being landed on deck. When can you put your hands on it?",
              [("As it comes within reach", None, ""),
               ("Once it's landed and slack is called", None, ""),
               ("When it stops swinging in the air", None, ""),
               ("Whenever the crane operator looks at you", None, "")], 1,
              "Hands on only once it's landed and the crane has slacked off.",
              "A load that looks still in the air can still swing or drop. Wait until it's landed and slack is called.",
              critical=True),
    quiz_item("f25", "OG.6", "How should you think about where a snapping line or sling will go?",
              [("Work out where it will go and stand just outside that", None, ""),
               ("Out of its reach, whichever way", None, ""),
               ("Lines only snap toward the load", None, ""),
               ("Stand behind the crane operator", None, "")], 1,
              "Don't predict. Stand out of reach.",
              "Guessing the path is the trap: a parted line doesn't go where anyone predicted.",
              critical=True),
    quiz_item("f26", "OG.6", "You're working on a scaffold three levels up. What about your tools?",
              [("Tie them off", None, ""),
               ("Keep them in your pockets", None, ""),
               ("Lay them on the plank by your feet", None, ""),
               ("Use only small tools", None, "")], 0,
              "Tools at height get tethered.",
              "Small tools still kill from height, and planks and pockets spill. Tie them off."),
    quiz_item("f27", "OG.6", "There's a barricaded drop zone between you and the tool room. What do you do?",
              [("Duck under the tape quickly", None, ""),
               ("Go round, or wait", None, ""),
               ("Walk through with your hard hat on", None, ""),
               ("Shout up before walking through", None, "")], 1,
              "Barricade means stay out.",
              "A hard hat doesn't stop a falling wrench from height. Go round."),
    # OG.7 hands
    quiz_item("f28", "OG.7", "A heavy hatch cover is being lowered shut. Where do your hands go?",
              [("On the handles, clear of the rim", None, ""),
               ("Under the edge to guide it down", None, ""),
               ("Flat on top, pushing it down", None, ""),
               ("On the rim, to feel when it seats", None, "")], 0,
              "Handles only, fingers clear of the rim.",
              "Feeling for the seat or guiding the edge puts fingers where the cover lands."),
    quiz_item("f29", "OG.7", "A pipe joint starts rolling on the rack. What do you do?",
              [("Stop it with your hand", None, ""),
               ("Step clear and let it stop", None, ""),
               ("Stop it with your boot", None, ""),
               ("Catch it with your gloves on", None, "")], 1,
              "Step clear. Gloves and boots don't stop a pipe.",
              "Gloves don't fix a pinch point and a boot can be crushed. Step clear.",
              critical=True),
    quiz_item("f30", "OG.7", "Which tool keeps your hands out when steering a load into place?",
              [("A push-pull stick", None, ""),
               ("Thicker gloves", None, ""),
               ("A hammer to tap it across", None, ""),
               ("Your knee", None, "")], 0,
              "Push-pull sticks and tag lines keep hands out.",
              "Thicker gloves still put your hand in the pinch point."),
    # OG.8 H2S
    quiz_item("f31", "OG.8", "Why can't you rely on your nose to warn you about H2S?",
              [("H2S has no smell at all", None, ""),
               ("Stronger gas knocks out your sense of smell", None, ""),
               ("It only smells when it is mixed in with crude oil or mud", None, ""),
               ("Ear protection blocks the smell", None, "")], 1,
              "It smells at low levels, then knocks out your sense of smell as it gets stronger. Trust the detector.",
              "It does smell at low levels, which is the trap: as it gets stronger, the smell goes.",
              critical=True, cite="30 CFR 250.490"),
    quiz_item("f32", "OG.8", "The H2S alarm sounds. Which way do you go?",
              [("Down to the lowest deck", None, ""),
               ("Upwind or crosswind", None, ""),
               ("Downwind, away from the source", None, ""),
               ("Into your cabin and shut the door", None, "")], 1,
              "Check the wind sock. Upwind or crosswind to the briefing area.",
              "Downwind carries the gas with you, and H2S sinks into low decks.",
              critical=True),
    quiz_item("f33", "OG.8", "Your personal H2S monitor goes into alarm in a pump room. The fixed alarm hasn't sounded. What do you do?",
              [("Wait for the fixed alarm before leaving", None, ""),
               ("Leave upwind or crosswind and report it", None, ""),
               ("Tap the monitor to see if it's faulty", None, ""),
               ("Finish the step you are on, then walk out and report", None, "")], 1,
              "Your own monitor is a warning in its own right. Get out, then report.",
              "The fixed alarm may not have reached that level yet where its sensor is. Your monitor says leave.",
              critical=True),
    quiz_item("f34", "OG.8", "Where does H2S tend to collect?",
              [("High up in the derrick", None, ""),
               ("In low spots", None, ""),
               ("Only near the flare", None, ""),
               ("It spreads evenly everywhere", None, "")], 1,
              "It's heavier than air, so it collects low.",
              "It can be anywhere there's a release, but it settles into low spots."),
    # OG.9 fire, ESD, leaks
    quiz_item("f35", "OG.9", "You hear a hiss and smell gas near a flange. First move?",
              [("Feel around the flange to find the leak", None, ""),
               ("Back away and report it straight away", None, ""),
               ("Tighten the bolts", None, ""),
               ("Finish your task, then report it", None, "")], 1,
              "Back away and report it. No hands, no sparks.",
              "Finding the leak feels helpful, but high-pressure gas can cut skin and ignite. Report it.",
              critical=True),
    quiz_item("f36", "OG.9", "Fire breaks out at a pump skid. You're not on the fire team. What do you do?",
              [("Alarm, then muster", None, ""),
               ("Grab the nearest hose and fight it", None, ""),
               ("Take photos for the report", None, ""),
               ("Go back to your cabin", None, "")], 0,
              "Alarm first, then muster. The trained fire team fights it.",
              "Grabbing a hose feels brave, but offshore fires are fought by the trained, equipped team."),
    quiz_item("f37", "OG.9", "Why isn't a gas fire put out before the gas is shut off?",
              [("It's far too hot for anyone to get close enough", None, ""),
               ("Unburnt gas can explode", None, ""),
               ("It wastes extinguisher", None, ""),
               ("The fire team needs permission", None, "")], 1,
              "Put it out with the gas still flowing and you build an explosive cloud.",
              "Heat matters, but the real danger is gas building up once the flame is out."),
    # OG.10 living offshore
    quiz_item("f38", "OG.10", "Noise near your cabin means you've slept four hours in two days. What do you do?",
              [("Push through and say nothing: the hitch is nearly over", None, ""),
               ("Tell your supervisor and ask for a quieter cabin", None, ""),
               ("Drink extra coffee on shift", None, ""),
               ("Nap in the crane cab on a break", None, "")], 1,
              "Fatigue is a safety issue. Tell your supervisor so it can be fixed.",
              "Coffee and pushing through hide fatigue for a while, they don't fix it. Tell your supervisor."),
    quiz_item("f39", "OG.10", "It's August on an open deck. When do you drink water?",
              [("Only when you start to feel thirsty", None, ""),
               ("Often, before thirst", None, ""),
               ("Only at meal breaks", None, ""),
               ("After the shift", None, "")], 1,
              "Drink often, before thirst.",
              "Thirst shows up late in the heat. Drink before it."),
    quiz_item("f40", "OG.10", "A squall line is coming in fast while a crane lift is under way. What should happen?",
              [("Speed up and finish before it hits", None, ""),
               ("Stop, land the load and wait it out", None, ""),
               ("Keep going, but add a second tag line to the load", None, ""),
               ("Only stop if it starts raining", None, "")], 1,
              "Weather stops lifts. Land the load and wait.",
              "Rushing to beat the wind is how loads swing out of control. Stop and wait it out.",
              cite="BSEE Safety Alert 497"),
]

QUIZ = {"title": "Final check", "passThreshold": 80, "drawCount": 15, "questions": Q}

M = [
    {"title": "Lesson 0 · Hitch One", "lessons": [
        lesson("slides", title="Hitch One", deck="c0", minutes=3, tags=["OG.STORY"], xp=20)]},
    {"title": "Lesson 1 · Who's in charge out here", "lessons": [
        lesson("slides", title="Who's in charge out here", deck="c1", minutes=4, tags=["OG.1", "30 CFR 250.1930", "30 CFR 250.1931"], xp=20),
        lesson("game", title="Who covers it?", game="c1_sort", minutes=2, tags=["OG.1"], xp=25)]},
    {"title": "Lesson 2 · Getting there", "lessons": [
        lesson("slides", title="Getting there", deck="c2", minutes=5, tags=["OG.2", "BSEE SA 517", "BSEE SA 331"], xp=20),
        lesson("game", title="Transfer calls", game="c2_calls", minutes=3, tags=["OG.2"], xp=25)]},
    {"title": "Lesson 3 · Alarms, muster and abandon", "lessons": [
        lesson("slides", title="Alarms, muster and abandon", deck="c3", minutes=5, tags=["OG.3", "33 CFR 146"], xp=20),
        lesson("game", title="Muster Run", game="c3_muster", minutes=3, tags=["OG.3"], xp=25)]},
    {"title": "Lesson 4 · Man overboard and working over water", "lessons": [
        lesson("slides", title="Man overboard and working over water", deck="c4", minutes=3, tags=["OG.4", "33 CFR 142"], xp=20),
        lesson("game", title="Man overboard", game="c4_mob", minutes=2, tags=["OG.4"], xp=25),
        lesson("game", title="Lower deck walk", game="c4_hunt", minutes=2, tags=["OG.4"], xp=25)]},
    {"title": "Lesson 5 · Permit to work and isolations", "lessons": [
        lesson("slides", title="Permit to work and isolations", deck="c5", minutes=5, tags=["OG.5", "30 CFR 250.1914"], xp=20),
        lesson("game", title="Permit or stop?", game="c5_permit", minutes=2, tags=["OG.5"], xp=25)]},
    {"title": "Lesson 6 · Dropped objects and line of fire", "lessons": [
        lesson("slides", title="Dropped objects and line of fire", deck="c6", minutes=3, tags=["OG.6", "30 CFR 250.108"], xp=20),
        lesson("game", title="Line of fire", game="c6_calls", minutes=2, tags=["OG.6"], xp=25)]},
    {"title": "Lesson 7 · Hands and pinch points", "lessons": [
        lesson("slides", title="Hands and pinch points", deck="c7", minutes=3, tags=["OG.7"], xp=20),
        lesson("game", title="Hands safe?", game="c7_sort", minutes=2, tags=["OG.7"], xp=25)]},
    {"title": "Lesson 8 · H2S and gas", "lessons": [
        lesson("slides", title="H2S and gas", deck="c8", minutes=4, tags=["OG.8", "30 CFR 250.490"], xp=20),
        lesson("game", title="Gas Call", game="c8_gas", minutes=3, tags=["OG.8"], xp=25)]},
    {"title": "Lesson 9 · Leaks, fire and shutdown", "lessons": [
        lesson("slides", title="Leaks, fire and shutdown", deck="c9", minutes=3, tags=["OG.9"], xp=20),
        lesson("game", title="First move", game="c9_match", minutes=2, tags=["OG.9"], xp=25)]},
    {"title": "Lesson 10 · Living offshore", "lessons": [
        lesson("slides", title="Living offshore", deck="c10", minutes=4, tags=["OG.10"], xp=20),
        lesson("game", title="Hitch life", game="c10_calls", minutes=2, tags=["OG.10"], xp=25)]},
    {"title": "Lesson 11 · Your call", "lessons": [
        lesson("slides", title="Back to Tasha", deck="c11", minutes=1, tags=["OG.1", "OG.STORY"], xp=20),
        lesson("game", title="Your Call", game="c11_call", minutes=3, tags=["OG.1", "OG.5"], xp=25),
        lesson("signoff", title="First-hitch check with your supervisor", minutes=15, tags=["OG.2", "OG.3", "OG.5", "OG.8"], xp=50,
               keyPoints=[
                   {"title": "Alarms", "body": "Names each alarm on this installation and what to do for each one."},
                   {"title": "Muster routes", "body": "Walks the primary and secondary routes from their cabin and work area to their muster and lifeboat stations, and checks in the way this installation does it."},
                   {"title": "Life jacket and escape set", "body": "Puts on the life jacket correctly, and the escape breathing set if one is issued, within the time the installation sets."},
                   {"title": "A live permit", "body": "Reads a live permit at a job and says what it covers, which isolations were proved and how, and when it would have to stop."},
                   {"title": "Stop Work and reporting", "body": "Names who to call for Stop Work and how to report a hazard here, and says the Stop Work words out loud."},
               ]),
        lesson("quiz", title="Final check", minutes=10, tags=["OG.1", "OG.2", "OG.3", "OG.4", "OG.5", "OG.6", "OG.7", "OG.8", "OG.9", "OG.10"], xp=100)]},
]

PICTURES = [
    "cover", "story_heliport", "story_crew",
    "oim_bridge", "stop_hand", "report_toolpusher",
    "helideck_walk", "basket_transfer", "swing_rope",
    "alarm_beacon", "muster_point", "lifeboat_board",
    "mob_point", "grating_barricade", "hunt_lowerdeck",
    "platform_night", "permit_board", "handover_face",
    "drop_zone", "tagline",
    "pinch_door", "pushpull",
    "h2s_detector", "windsock",
    "flange_leak", "esd_button",
    "hot_deck", "storm_clouds", "galley",
    "hot_work_near_flange",
]


def build(spots=None):
    hunt = G["c4_hunt"]["config"]
    hunt["spots"] = [
        {"id": i, "label": label, "x": x, "y": y, "defect": d, "finding": f}
        for (i, label, x, y, d, f) in (spots or SPOTS)
    ]
    if any(s["x"] is None for s in hunt["spots"]):
        # No checked picture yet: leave the hunt out rather than ship spots that point at
        # nothing. It comes back when media/hunt_lowerdeck.jpg is made and the x/y are set.
        print("WARNING: Lower deck walk left out until its picture is made and spots are set.")
        del G["c4_hunt"]
        for module in M:
            module["lessons"] = [x for x in module["lessons"] if x.get("game") != "c4_hunt"]
        PICTURES.remove("hunt_lowerdeck")
    spread(Q, 7311)
    c = course(
        TITLE, "og-core-",
        "Coach Ray's core safety course for everyone who works offshore in oil and gas, around Tasha's first 14-day "
        "hitch on a semi-submersible rig: who's in charge and Stop Work, getting there by helicopter and basket, "
        "alarms and muster, man overboard, permits and isolations, dropped objects and line of fire, hands, H2S, "
        "leaks and fire, and living offshore. Ends with a supervisor's first-hitch check. Upstream, Midstream and "
        "Downstream paths follow.",
        "Stop it early, know your alarms, go to muster with nothing, prove the isolation, stand where it can't reach "
        "you, trust the gas detector, and report it this shift.",
        ["oil-gas", "offshore", "energy-core"],
        PICTURES, D, G, QUIZ, M,
        validForMonths=12,
    )
    c["review"]["notes"] += (
        " Claim: covers offshore safety awareness topics from BSEE's SEMS rule (30 CFR 250 Subpart S, incl. "
        "250.1914, 250.1930, 250.1931), H2S (250.490), and Coast Guard muster, lifesaving and over-water rules "
        "(33 CFR 142, 146). It does not replace HUET, BOSIET or sea survival (hands-on), the installation's "
        "induction and station bill, H2S training on the site's equipment, or the operator's SEMS training. The "
        "employer remains responsible for the first-hitch check. Never 'meets', 'certifies' or 'BSEE-approved'."
    )
    write(c, OUT)


if __name__ == "__main__":
    build()
