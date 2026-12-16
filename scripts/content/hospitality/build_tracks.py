"""The short courses that follow the hospitality core:

- Hospitality Safety: Housekeeping and Laundry  (room attendants, housepersons, laundry)
- Hospitality Safety: Kitchen and Stewarding     (cooks, prep, stewards, dishwashers)
- Hospitality Safety: Nevada                     (Nevada sites only, via followUps whenState NV)

Each is its own course with its own check, because one Forge quiz draws from one bank:
the plan's "10 core + 5 track" final became "core final + a short track check"
(same item count overall, cleaner records).

Run from the repo root:  python courses/hospitality/build_tracks.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from lib import (  # noqa: E402
    DARK, beat, bul, call, cap, card, course, lesson, pic, quiz_item, slide, spread, txt, write,
)

ROOT = Path(__file__).resolve().parents[3]
LIB = ROOT / "backend" / "data" / "library" / "hospitality"
CLAIM = (
    " Claim: covers hospitality-specific training topics under 29 CFR 1910.22, 1910.132, 1910.1200(h) and "
    "1910.1030 awareness, plus machine guarding and lockout awareness (1910.212, 1910.147) for laundry and kitchen machines; the employer remains responsible for its written programs and on-the-job checks. "
    "Never 'meets', 'certifies' or 'OSHA-approved'."
)


# =====================================================================================
# Housekeeping and Laundry
# =====================================================================================
HK_D = {"hk": [
    slide("hk_1", "Sixteen rooms, one back", "media_right",
        "This track is for room attendants, housepersons and laundry. Rosa's job is one of the "
        "hardest in the building: sixteen rooms, every bed lifted, every tub scrubbed, a cart "
        "that can weigh more than she does. The injuries here are mostly backs, shoulders and "
        "wrists, built up a room at a time. The fixes are small habits you repeat all day.",
        [pic("hk_1-p", "hk_cart", "A room attendant pushing a fully loaded housekeeping cart along a hotel corridor."),
         cap("hk_1-c", "Small habits, every room."),
         bul("hk_1-b", ["Backs, shoulders, wrists.", "Built up a room at a time.", "Small habits fix it."])],
        transition="fade"),
    slide("hk_2", "Make the bed, save the back", "media_left",
        "Make beds from the side, not by reaching across. Bend your knees and lift the mattress "
        "edge with both hands, or use a bed wedge. Walk around the bed rather than stretching. "
        "Use the long-handled tools for tubs, showers and floors, so you're not kneeling and "
        "reaching. And switch tasks between rooms: bed, bath, bed, bath, so the same muscles "
        "get a rest.",
        [pic("hk_2-p", "bed_wedge", "A room attendant using a bed wedge to lift a mattress edge, back straight."),
         cap("hk_2-c", "Walk around. Long handles."),
         bul("hk_2-b", ["Lift with both hands, or a wedge.", "Walk around, don't reach across.", "Long handles for tubs and floors.", "Switch tasks between rooms."])]),
    slide("hk_3", "Cart and linen", "media_right",
        "Load your cart so it's no higher than your eye line and the heavy stuff sits low. Push "
        "it, don't pull it. Report sticky wheels, because a bad wheel doubles the push. Don't "
        "overfill linen bags: two light bags beat one heavy one. And never push linen down into "
        "a bag or a chute with your hands. Needles and glass hide in linen.",
        [pic("hk_3-p", "linen_bag", "A room attendant tying off a half-full linen bag beside her cart."),
         cap("hk_3-c", "Push low. Never stuff linen."),
         bul("hk_3-b", ["Heavy low, not above eye line.", "Push, don't pull.", "Two light bags, not one heavy.", "Never push linen down by hand."])]),
    slide("hk_4", "In the laundry", "media_left",
        "Laundry adds heat, steam and moving machines. Before reaching into a washer, dryer or "
        "ironer, make sure it has fully stopped. Never reach into a moving ironer or around a "
        "guard. Jams get cleared by the person trained to lock out the machine. Watch for heat "
        "on the folding line and drink water often. Lint builds up fast and burns: clean the "
        "traps on schedule.",
        [pic("hk_4-p", "laundry", "Hotel laundry workers folding towels beside large industrial washers and a flatwork ironer."),
         cap("hk_4-c", "Stopped first. Guards on."),
         bul("hk_4-b", ["Fully stopped before you reach in.", "Never reach around a guard.", "Jams: trained person locks it out.", "Clean lint traps on schedule."]),
         call("hk_4-k", "rule", "Machine guarding 29 CFR 1910.212; lockout 1910.147")],
        notes="Trainer: flatwork ironers are a known amputation hazard; servicing and jam clearing need the site's lockout procedure (1910.147) and authorized employees. Dryer lint is a fire hazard; follow the manufacturer's cleaning schedule."),
    slide("hk_5", "Your chemicals, your gear", "media_right",
        "Housekeeping chemicals are the ones from the core course: bowl cleaners, glass cleaners, "
        "degreasers, disinfectants. In the laundry there are also concentrated detergents and "
        "bleach in the injection system. Goggles and gloves for anything with the corrosion "
        "picture, every refill. Never mix. Know your eyewash.",
        [pic("hk_5-p", "laundry_chem", "A laundry worker in goggles and gloves changing a concentrated detergent drum on a dosing system."),
         cap("hk_5-c", "Goggles and gloves, every refill."),
         bul("hk_5-b", ["Corrosion picture: goggles and gloves.", "Never mix.", "Know your eyewash."]),
         call("hk_5-k", "tip", "Eyewash: {{site.eyewash_location}}")]),
]}

HK_G = {
    "hk_habits": {"title": "Room by room", "config": {
        "kind": "sort_buckets",
        "title": "Drag each photo: a habit that saves your body, or one that wears it out?",
        "passMark": 80,
        "cards": [
            card("wedge", "Bed wedge", "bed_wedge", "A room attendant using a bed wedge."),
            card("reach", "Reaching across the bed", "hk_reach", "A room attendant stretching across a king bed to tuck the far side."),
            card("longhandle", "Long-handled scrubber", "long_handle", "A long-handled tub scrubber."),
            card("kneel", "Kneeling to scrub a tub", "hk_kneel", "A room attendant kneeling and reaching deep into a bathtub."),
            card("pull", "Pulling the cart backwards", "hk_pull", "A room attendant pulling a loaded cart behind her."),
            card("lowload", "Heavy items loaded low", "hk_lowload", "A housekeeping cart with heavy supplies on the bottom shelf."),
        ],
        "buckets": [
            {"id": "saves", "label": "Saves your body", "correctCardIds": ["wedge", "longhandle", "lowload"]},
            {"id": "wears", "label": "Wears it out", "correctCardIds": ["reach", "kneel", "pull"]},
        ]}},
    "hk_calls": {"title": "Housekeeping calls", "config": {
        "kind": "scenario_cards", "mode": "story", "passMark": 75,
        "title": "Rosa's floor. Make the right call. A wrong one rewinds the moment.",
        "scenarios": [
            beat("chute", "The linen bag is full and won't close. Rosa wants to press the linen down.", "linen_bag",
                 "A room attendant beside a full linen bag.", [
                ("a", "Press it down with her hands to fit more.", False, "A razor blade in a towel cuts through her glove.", "Hands in linen meet whatever's hiding there. Start a new bag."),
                ("b", "Tie it off and start a second bag.", True, "Two light bags, nothing hidden touched.", "Right. Two light bags, never stuff by hand.")]),
            beat("ironer", "A sheet wraps around the ironer roller.", "laundry",
                 "A flatwork ironer in a hotel laundry.", [
                ("a", "Reach in quickly while it's turning slowly.", False, "Her sleeve catches and pulls her hand toward the roll.", "Slow rollers still pull you in. Stop it and call the trained person."),
                ("b", "Hit the stop and call the person trained to lock it out.", True, "The lead locks it out and clears it.", "Right. Jams get cleared with the machine locked out.")]),
            beat("wheel", "Rosa's cart has a wheel that sticks and pulls left.", "hk_cart",
                 "A loaded housekeeping cart.", [
                ("a", "Report it and swap carts if one's free.", True, "Engineering fixes the wheel the same day.", "Right. A sticky wheel doubles the push."),
                ("b", "Muscle through until the end of the week.", False, "By Friday her shoulder aches every push.", "Small strain every push adds up. Report it.")]),
        ]}},
}

HK_Q = [
    quiz_item("hk01", "HK.1", "Which way should a room attendant make the far side of a king bed?",
              [("Reach across from the near side", None, ""),
               ("Walk around and make it from that side", None, ""),
               ("Kneel on the mattress and stretch over it", None, ""),
               ("Skip the far side tuck when rooms run late", None, "")], 1,
              "Walk around so your back stays straight.", "Reaching across saves steps, but it twists your back with the load at arm's length."),
    quiz_item("hk02", "HK.1", "Which tool cuts the strain of cleaning a shower floor?",
              [("A small hand sponge and a kneeling pad", "q_sponge", "A small yellow hand sponge."),
               ("A long-handled scrubber", "long_handle", "A long-handled scrubber."),
               ("A spray bottle", "prod_water", "A spray bottle."),
               ("A bucket of hot water", "q_bucket", "A bucket of hot water.")], 1,
              "Long handles cut the bending and reaching.", "A sponge works, but it puts you on your knees. The long handle does the reaching."),
    quiz_item("hk03", "HK.1", "Why switch between beds and bathrooms instead of doing all the beds first?",
              [("Guests like it better", None, ""),
               ("Different tasks give tired muscles a rest", None, ""),
               ("It is required by the cleaning chemicals' labels", None, ""),
               ("So the cart stays balanced and easier to steer", None, "")], 1,
              "Switching tasks rests the muscles you just used.", "A balanced cart helps, but the reason is your body: same motion over and over is what injures."),
    quiz_item("hk04", "HK.2", "How should a housekeeping cart be loaded?",
              [("Heaviest items on top so they're easy to reach", None, ""),
               ("Heavy items low, nothing above eye line", None, ""),
               ("Piled as high as it goes to save trips back", None, ""),
               ("Linen on top, chemicals hanging off the side rail", None, "")], 1,
              "Heavy low keeps it stable and keeps you seeing where you're going.", "Easy reach is tempting, but heavy items up top make the cart tip and block your view."),
    quiz_item("hk05", "HK.2", "The linen bag is full. What next?",
              [("Push the linen down with your hands", None, ""),
               ("Stand on the bag to pack it down", None, ""),
               ("Tie it off and start a new bag", None, ""),
               ("Keep adding and carry the overflow under one arm", None, "")], 2,
              "Two light bags, and hands never press linen.", "Packing it saves a trip, but needles and glass hide in linen.",
              critical=True),
    quiz_item("hk06", "HK.2", "Your cart pulls to one side and is hard to push. What do you do?",
              [("Pull it instead of pushing", None, ""),
               ("Report the wheel and swap carts if you can", None, ""),
               ("Unload half and make two trips all week long", None, ""),
               ("Put up with it, it'll loosen up", None, "")], 1,
              "Report it. A bad wheel doubles the force every push.", "Unloading helps a bit, but the wheel is the problem. Get it fixed."),
    quiz_item("hk07", "HK.3", "A towel is wrapped around a moving dryer drum seal. What's safe?",
              [("Grab it while the drum turns slowly", None, ""),
               ("Stop the dryer and wait until it fully stops", None, ""),
               ("Open the door a little and pull it free", None, ""),
               ("Use a broom handle to hook it out while it spins", None, "")], 1,
              "Fully stopped before any reach.", "Slow drums still catch hands and sleeves. Stop it first.",
              critical=True),
    quiz_item("hk08", "HK.3", "The ironer jams. Who clears it?",
              [("Whoever is closest", None, ""),
               ("The person trained to lock it out", None, ""),
               ("The fastest worker on the line, to keep it moving", None, ""),
               ("Anyone, as long as it's on low speed", None, "")], 1,
              "Jams get cleared by someone trained, with the ironer locked out.", "Being closest feels efficient, but ironers cause amputations. Locked out, trained person.",
              critical=True, image=("laundry", "A flatwork ironer in a hotel laundry."), cite="29 CFR 1910.147"),
    quiz_item("hk09", "HK.3", "Why do dryer lint traps get cleaned on schedule?",
              [("So towels come out softer", None, ""),
               ("Built-up lint can catch fire", None, ""),
               ("Guests can see the lint in the room", None, ""),
               ("It makes the dryer run quieter for the night shift", None, "")], 1,
              "Lint is fuel. Clean traps prevent laundry fires.", "Soft towels are a bonus. The reason is fire."),
    quiz_item("hk10", "HK.4", "You're changing a laundry detergent drum. The label shows the corrosion picture. What do you wear?",
              [("Nothing, since it goes straight into the machine", None, ""),
               ("Goggles and chemical gloves", None, ""),
               ("Just gloves, because the drum is closed", None, ""),
               ("A paper dust mask", None, "")], 1,
              "Corrosion: goggles and gloves, even for a closed swap.", "The drum is closed most of the time, but the swap is when splashes happen.",
              critical=True, image=("laundry_chem", "A laundry worker changing a detergent drum on a dosing system.")),
    quiz_item("hk11", "HK.4", "Detergent splashes on a laundry worker's arm and it starts to burn. What first?",
              [("Wipe it with a dry towel", None, ""),
               ("Rinse with lots of water, then report it", None, ""),
               ("Finish the load and then wash at break", None, ""),
               ("Put lotion on it to stop the sting and keep going", None, "")], 1,
              "Rinse with plenty of water right away, then report it.", "Wiping removes some, but the chemical keeps burning. Water, lots of it."),
    # Not the core course's "unlabeled bottle on the cart" again: here a coworker
    # hands over a bottle she just filled, which is the moment the habit really slips.
    quiz_item("hk12", "HK.4", "A coworker fills a spray bottle from the dilution station and hands it to you. It has no label yet.",
              [("Use it, since you watched her fill it", None, ""),
               ("Label it before it goes on your cart", None, ""),
               ("Write your initials on it so people know it's yours", None, ""),
               ("Smell it once to make sure it's the right one", None, "")], 1,
              "Every bottle is labeled before it leaves the closet.",
              "You know what's in it today, but the next person won't. Label it before it goes on the cart."),
]

# =====================================================================================
# Kitchen and Stewarding
# =====================================================================================
KT_D = {"kt": [
    slide("kt_1", "The hot line", "media_right",
        "This track is for cooks, prep and stewarding. Marcus's kitchen is fast, hot and "
        "crowded. Most kitchen injuries are cuts, burns and slips, and most happen when people "
        "rush. The habits here are about moving fast without the shortcut that hurts you.",
        [pic("kt_1-p", "kitchen_line", "Cooks working a busy hotel hot line with flames and steam."),
         cap("kt_1-c", "Fast, not rushed."),
         bul("kt_1-b", ["Cuts, burns, slips.", "Most happen in a rush.", "Fast without the shortcut."])],
        transition="fade"),
    slide("kt_2", "Knives and slicers", "media_left",
        "Keep knives sharp: a dull knife slips. Cut away from you on a board that doesn't slide, "
        "a damp towel underneath helps. Never leave a knife in the dish sink. Carry it point "
        "down, at your side, and say 'knife' or 'sharp' as you pass. A falling knife: let it "
        "fall. For the slicer, use the guard and the pusher, and turn it off and unplug it "
        "before you clean it. Workers under 18 don't run or clean slicers or big dough mixers at all.",
        [pic("kt_2-p", "knife_board", "A cook slicing vegetables on a cutting board with a damp towel underneath it."),
         cap("kt_2-c", "Sharp knife. Let it fall."),
         bul("kt_2-b", ["Sharp knife, steady board.", "Never in the dish sink.", "Carry point down: 'Sharp!'", "Slicer: guard on, unplug to clean.", "Under 18: no slicers or big mixers."]),
         call("kt_2-k", "rule", "29 CFR 1910.212; child labor 29 CFR 570.61, 570.62")],
        notes="Trainer: Hazardous Occupations Order 10 (29 CFR 570.61) bars under-18s from operating, feeding, setting up, cleaning or repairing power-driven meat slicers (including deli slicing of cheese and bread); Order 11 (570.62) covers power-driven bakery machines such as large dough mixers, with an exception for small countertop mixers. Ages 14-15 may only use deep fryers with automatic basket lifts and may not bake (570.34)."),
    slide("kt_3", "Burns, oil and steam", "media_right",
        "Say 'hot' or 'behind' every time. Use dry pads: a wet towel turns to steam in your hand. "
        "Open lids and steamers away from your face. Let fryer oil cool before you filter or "
        "move it, and use the filter cart. For a grease fire, cover it with a lid and turn off "
        "the heat. Never water. Pull the hood system or use the Class K if it spreads.",
        [pic("kt_3-p", "fryer_oil", "A cook filtering cooled fryer oil with a filter cart, wearing long gloves and an apron."),
         cap("kt_3-c", "Dry pads. Never water."),
         bul("kt_3-b", ["Call 'hot' and 'behind'.", "Dry pads, not wet towels.", "Lids away from your face.", "Cool oil before you move it.", "Grease fire: lid, heat off, never water."])]),
    slide("kt_4", "Stewarding and the dish room", "media_left",
        "The dish room is hot, wet and full of chemicals. Wear your slip-resistant shoes and "
        "keep the floor squeegeed. Dish machine chemicals are corrosive: goggles and gloves to "
        "change them, every time. Don't reach into soapy water for glass: drain the sink first. "
        "Broken glass goes in a marked box, not the trash bag.",
        [pic("kt_4-p", "dish_room", "A steward in an apron and gloves loading a dish rack at a commercial dish machine."),
         cap("kt_4-c", "Drain it. Then reach."),
         bul("kt_4-b", ["Squeegee the floor.", "Goggles and gloves for chemicals.", "Drain the sink before reaching.", "Broken glass: marked box."])]),
    slide("kt_5", "Walk-ins and lifting", "media_right",
        "Every walk-in cooler and freezer has an inside release. Know it works. Keep the floor "
        "clear of ice and boxes. Lift stockpots and cases close to your body, and use a cart for "
        "anything heavy. Two people for a full stockpot off the range, or ladle it down first.",
        [pic("kt_5-p", "walkin", "A cook pushing a loaded cart out of a walk-in cooler, the inside door release visible."),
         cap("kt_5-c", "Cart it. Ladle it down."),
         bul("kt_5-b", ["Inside release: know it works.", "Clear floors in the walk-in.", "Use a cart for heavy loads.", "Ladle down full stockpots."])]),
]}

KT_G = {
    "kt_fire": {"title": "Grease fire", "config": {
        "kind": "scenario_cards", "mode": "story", "passMark": 75,
        "title": "Friday rush. Marcus's sauté pan catches fire. Make the right call.",
        "scenarios": [
            beat("flare", "Oil in a sauté pan bursts into flame.", "grease_fire",
                 "A small grease fire in a sauté pan on a commercial range.", [
                ("a", "Throw a cup of water on it.", False, "The water flashes to steam and throws burning oil across the line.", "Water on grease explodes. Never water."),
                ("b", "Slide a lid on it and turn off the heat.", True, "The flame goes out under the lid.", "Right. Smother it and kill the heat."),
                ("c", "Carry the pan to the sink.", False, "Burning oil sloshes onto his hand.", "Moving a burning pan spreads it. Lid on, heat off.")]),
            beat("spread", "A second fire flares in the fryer and climbs toward the hood.", "extinguisher",
                 "A Class K extinguisher in a commercial kitchen.", [
                ("a", "Pull the hood system or use the Class K, and call out 'fire'.", True, "The hood system floods the line and the fire is out.", "Right. Hood system or Class K, and alert everyone."),
                ("b", "Use the red ABC extinguisher from the hall.", False, "It knocks the flame back but it reignites.", "Cooking oil fires need Class K or the hood system.")]),
        ]}},
    "kt_sort": {"title": "Kitchen sort", "config": {
        "kind": "sort_buckets",
        "title": "Drag each photo: safe kitchen habit, or a shortcut that hurts people?",
        "passMark": 80,
        "cards": [
            card("towel", "Damp towel under the board", "knife_board", "A cutting board on a damp towel."),
            card("sinkknife", "Knife left in the dish sink", "kt_sink_knife", "A chef's knife under soapy water in a dish sink."),
            card("wetpad", "Wet towel to grab a hot pan", "kt_wet_towel", "A cook grabbing a hot pan handle with a wet towel."),
            card("coolfilter", "Cooled oil, filter cart", "fryer_oil", "A cook filtering cooled fryer oil."),
            card("catch", "Catching a falling knife", "kt_catch", "A knife falling off a counter edge, a hand reaching for it."),
            card("glassbox", "Broken glass in a marked box", "kt_glass_box", "Broken glass going into a box marked broken glass."),
        ],
        "buckets": [
            {"id": "safe", "label": "Safe habit", "correctCardIds": ["towel", "coolfilter", "glassbox"]},
            {"id": "hurts", "label": "Shortcut that hurts", "correctCardIds": ["sinkknife", "wetpad", "catch"]},
        ]}},
}

KT_Q = [
    quiz_item("kt01", "KT.1", "A knife slips off the counter edge. What do you do?",
              [("Catch it before it hits the floor", None, ""),
               ("Step back and let it fall", None, ""),
               ("Trap it with your foot", None, ""),
               ("Grab for the handle as it turns in the air", None, "")], 1,
              "Let it fall. A knife is cheaper than a hand.", "Catching it is a reflex, but it's how deep hand cuts happen.", critical=True),
    quiz_item("kt02", "KT.1", "Where should a knife never be left?",
              [("On the magnetic strip", "kt_strip", "Knives on a magnetic wall strip."),
               ("Under water in the dish sink", "kt_sink_knife", "A knife under soapy water in a sink."),
               ("Rolled up in its canvas knife roll", "kt_roll", "A chef's knife roll."),
               ("Flat on the board", "knife_board", "A knife lying flat on a cutting board.")], 1,
              "A hidden knife in a sink cuts the next hand in.", "A knife on the board is fine for a moment. A knife you can't see is the danger."),
    quiz_item("kt03", "KT.1", "A 16-year-old prep cook is asked to clean the meat slicer. What's right?",
              [("Fine, if a manager watches", None, ""),
               ("No, under-18s don't run or clean slicers", None, ""),
               ("Fine, if it's unplugged first", None, ""),
               ("Fine, if they have done it before at another job", None, "")], 1,
              "Federal child labor rules bar under-18s from slicers, even cleaning.", "Unplugging is right for adults, but the rule for under-18s is no slicer at all.",
              cite="29 CFR 570.61"),
    quiz_item("kt04", "KT.1", "Before cleaning the slicer blade, you…",
              [("Turn it off and unplug it", None, ""),
               ("Set the thickness to zero and wipe while it slows", None, ""),
               ("Wipe it quickly from the back side while it is on", None, ""),
               ("Take the guard off so you can reach every part", None, "")], 0,
              "Off and unplugged, then clean with the guard on.", "Setting thickness to zero is part of it, but it must be off and unplugged first.",
              critical=True),
    # A new situation, not the game's sauté pan: the risk here is a helpful coworker.
    quiz_item("kt05", "KT.2", "Oil flares up in a pan on the next burner and a new dishwasher runs over with a pitcher of water.",
              [("Let him pour it, since water puts out fire", None, ""),
               ("Stop him, then lid on the pan and heat off", None, ""),
               ("Help him carry the pan to the sink first", None, ""),
               ("Tell him to pour slowly so it doesn't splash", None, "")], 1,
              "Water on burning oil explodes into steam. Stop him, smother it, kill the heat.",
              "Water puts out most fires, but on oil it flashes to steam and throws the fire. Lid on, heat off.",
              critical=True, image=("grease_fire", "A grease fire in a sauté pan.")),
    quiz_item("kt06", "KT.2", "Which do you grab a hot sheet pan with?",
              [("A wet side towel", "kt_wet_towel", "A wet towel on a hot pan."),
               ("A dry pad or dry towel", "kt_dry_pad", "A cook holding a hot pan with a dry folded pad."),
               ("Your apron", "q_apron", "A cook grabbing a pan with the corner of an apron."),
               ("Bare hands, if you move really quickly", "q_bare", "A bare hand reaching for a hot pan.")], 1,
              "Dry pads. Water turns to steam and burns.", "A wet towel feels protective, but heat turns the water to steam in your hand."),
    quiz_item("kt07", "KT.2", "When can fryer oil be filtered or moved?",
              [("Any time, if you wear gloves", None, ""),
               ("After it has cooled, with the filter cart", None, ""),
               ("Right after service while it's still easy to pour", None, ""),
               ("When the fryer light turns off, even if it still bubbles", None, "")], 1,
              "Cooled oil, filter cart, long gloves.", "Hot oil pours easier, but it causes the worst kitchen burns."),
    quiz_item("kt08", "KT.2", "You're walking behind a cook at the range carrying hot stock. What do you say?",
              [("Nothing, they'll see you", None, ""),
               ("'Behind, hot!'", None, ""),
               ("'Excuse me' once you've passed", None, ""),
               ("Tap their shoulder so they know to stay still", None, "")], 1,
              "Call it out before you pass.", "They usually do see you. The call covers the time they don't."),
    quiz_item("kt09", "KT.3", "A glass broke in the soapy dish sink. What next?",
              [("Feel around carefully to find the pieces", None, ""),
               ("Drain the sink, then pick it out", None, ""),
               ("Leave it for the next shift to deal with", None, ""),
               ("Scoop through the water with a strainer, hands in", None, "")], 1,
              "Drain first, then you can see the glass.", "Careful hands still can't see glass under suds. Drain it.", critical=True),
    quiz_item("kt10", "KT.3", "A steward is about to change the dish machine chemical. It shows the corrosion picture.",
              [("Gloves only, the jug has a spout", None, ""),
               ("Goggles and chemical gloves", None, ""),
               ("No gear, he's done it a hundred times", None, ""),
               ("Sunglasses and a pair of latex gloves", None, "")], 1,
              "Corrosive: goggles and chemical gloves.", "Experience helps, but one splash in an eye doesn't care how many times you've done it.",
              critical=True, image=("dish_concentrate", "A steward reaching for dish machine concentrate.")),
    quiz_item("kt11", "KT.3", "Where does broken glass go?",
              [("The regular trash bag", None, ""),
               ("A box marked for broken glass", None, ""),
               ("Down the floor drain with water", None, ""),
               ("Wrapped in a napkin on the dish table", None, "")], 1,
              "A marked box keeps the next person's hand safe.", "Bags rip and cut whoever lifts them. Use the marked box."),
    quiz_item("kt12", "KT.4", "You step into the walk-in freezer and the door closes behind you. What should be there?",
              [("A working inside release on the door", None, ""),
               ("A phone on the shelf", None, ""),
               ("Nothing; you knock until someone hears", None, ""),
               ("A wedge that props it open while you work", None, "")], 0,
              "Every walk-in has an inside release. Check it works.", "Propping doors is common, but it fails. The inside release is your way out.",
              image=("walkin", "A walk-in cooler door with an inside release.")),
]

# =====================================================================================
# Nevada add-on
# =====================================================================================
NV_D = {"nv": [
    slide("nv_1", "Working in Nevada", "media_right",
        "If you work in Nevada, a few more rules apply on top of federal OSHA. Nevada OSHA runs "
        "its own program and pays special attention to hotels and casino-hotels. Here's what "
        "that means for you, in about five minutes.",
        [pic("nv_1-p", "nv_strip", "A Las Vegas resort hotel at dusk seen from the employee entrance."),
         cap("nv_1-c", "Nevada adds a few rules."),
         bul("nv_1-b", ["Nevada OSHA runs its own program.", "Hotels and casinos get special attention.", "Five minutes."])],
        transition="fade",
        notes="Trainer: Nevada OSHA's programmed inspection plan (2025-11-18) lists hotels (NAICS 721110) and casino hotels (721120) as local emphasis industries. Inspectors ask for the written safety program, BBP exposure control plan, HazCom program and SDS, emergency plan, and three years of 300 logs."),
    slide("nv_2", "Training you understand, a program on paper", "media_left",
        "In Nevada, employers with more than ten employees must have a written safety program, "
        "and your training has to be in a language you understand. If something in this course "
        "wasn't clear, ask for it again in your language. That's your right, not a favor.",
        [pic("nv_2-p", "nv_training", "A trainer showing a Spanish-language safety slide to hotel housekeepers in a training room."),
         cap("nv_2-c", "Ask in your language."),
         bul("nv_2-b", ["Written safety program (over 10 employees).", "Training in a language you understand.", "Ask again if it wasn't clear."]),
         call("nv_2-k", "rule", "NRS 618.383")]),
    slide("nv_3", "Safety committee", "media_right",
        "Nevada employers with more than twenty-five employees must have a safety committee, "
        "with employee members, and the time they spend on it is paid. It's a real way to get a "
        "hazard fixed. Who is on your committee is on your screen.",
        [pic("nv_3-p", "committee", "A safety committee meeting in a hotel training room."),
         cap("nv_3-c", "Your committee. Use it."),
         bul("nv_3-b", ["Over 25 employees: a committee.", "Employees on it, paid time.", "Bring hazards to it."]),
         call("nv_3-k", "tip", "Your committee: {{site.safety_committee}}"),
         call("nv_3-r", "rule", "NRS 618.383")]),
    slide("nv_4", "Serious injuries: tell right away", "media_left",
        "If someone is killed, or is hospitalized, loses a limb or loses an eye at work, "
        "Nevada OSHA must be told fast: within eight hours for a death and twenty-four hours "
        "for the others. That's the company's job, so tell your supervisor the moment it "
        "happens. Don't wait for the end of shift.",
        [pic("nv_4-p", "emergency_call", "A supervisor on the phone while a security officer helps an injured worker."),
         cap("nv_4-c", "Serious injury? Tell now."),
         bul("nv_4-b", ["Death: reported within 8 hours.", "Hospital, amputation, eye loss: 24 hours.", "Tell your supervisor right away."]),
         call("nv_4-k", "rule", "NRS 618.378")]),
    slide("nv_5", "Heat and show work", "media_right",
        "Nevada has its own heat rule. Employers with more than ten employees must look at heat "
        "hazards in each job and have a plan, and Nevada OSHA checks hotel heat plans. And if "
        "you build or run shows, stages or rigging, you may need an OSHA 10 card within fifteen "
        "days of starting. Ask your supervisor if that's you.",
        [pic("nv_5-p", "nv_stage", "Stagehands rigging lights above a showroom stage."),
         cap("nv_5-c", "Heat plan. Show crew card."),
         bul("nv_5-b", ["Nevada heat rule: job hazard review and a plan.", "Show and stage crews: OSHA 10 card in 15 days.", "Ask if that's you."]),
         call("nv_5-k", "rule", "NAC 618 (R131-24); NRS 618 entertainment training (AB 190)")],
        notes="Trainer: R131-24 heat regulation applies to employers with more than 10 employees; Nevada OSHA adopted the heat NEP 2026-05-21. AB 190 entertainment-industry OSHA 10 GI card: due within 15 days of hire, expires after 5 years; conventions/trade shows are excluded. This course does NOT issue a DOL card; Jay (#501) can teach the card class separately."),
]}

NV_G = {
    "nv_calls": {"title": "Nevada calls", "config": {
        "kind": "scenario_cards", "mode": "story", "passMark": 75,
        "title": "Nevada calls. Make the right move.",
        "scenarios": [
            beat("lang", "A new houseperson didn't understand the English training video.", "nv_training",
                 "A trainer with housekeepers in a training room.", [
                ("a", "Ask for the training again in Spanish.", True, "His supervisor sets up a Spanish session that week.", "Right. Nevada requires training in a language you understand."),
                ("b", "Sign the sheet and figure it out on the job.", False, "On day two he mixes two cleaners he didn't understand.", "Signing without understanding helps nobody. Ask for it in your language.")]),
            beat("hospital", "A cook is taken to hospital after a bad burn on Saturday night.", "emergency_call",
                 "A supervisor on the phone beside an injured worker.", [
                ("a", "Tell the supervisor right away.", True, "The manager reports it to Nevada OSHA within the 24 hours.", "Right. The clock is short, so the company needs to know now."),
                ("b", "Mention it at Monday's huddle.", False, "By Monday the reporting deadline has passed.", "Hospitalizations must be reported within 24 hours. Tell right away.")]),
        ]}},
}

NV_Q = [
    quiz_item("nv01", "NV.1", "In Nevada, your safety training must be…",
              [("In English only", None, ""),
               ("In a language you understand", None, ""),
               ("Video only, so everyone gets the same", None, ""),
               ("Given once, the first day, and never again", None, "")], 1,
              "Nevada law: training in a language each employee understands.", "Video can help, but if you can't understand it, it isn't training.", cite="NRS 618.383"),
    quiz_item("nv02", "NV.1", "Who sits on a Nevada workplace safety committee?",
              [("Managers only", None, ""),
               ("Employees and management", None, ""),
               ("Only Nevada OSHA inspectors", None, ""),
               ("Only the insurance company and the owner", None, "")], 1,
              "Committees include employee members, on paid time.", "Managers are part of it, but employees must be too.", cite="NRS 618.383"),
    quiz_item("nv03", "NV.2", "A coworker is hospitalized after an injury at work. When should you tell your supervisor?",
              [("At the end of your shift", None, ""),
               ("Right away", None, ""),
               ("At the next safety committee meeting", None, ""),
               ("Only if Nevada OSHA calls and asks about it", None, "")], 1,
              "Right away: the company has 24 hours to report it.", "End of shift feels soon, but the clock may already be running.", cite="NRS 618.378", critical=True),
    quiz_item("nv04", "NV.2", "How fast must a work death be reported to Nevada OSHA?",
              [("Within 8 hours", None, ""),
               ("Within 3 days", None, ""),
               ("By the end of the month", None, ""),
               ("At the yearly 300A posting in February", None, "")], 0,
              "Eight hours for a death.", "Three days sounds quick, but a death must be reported within eight hours.", cite="NRS 618.378"),
    quiz_item("nv05", "NV.3", "Which Nevada hotel jobs does the heat rule care most about?",
              [("Air-conditioned front desk and offices", None, ""),
               ("Laundry, kitchen, pool and valet", None, ""),
               ("Only outdoor construction on the property", None, ""),
               ("Night shift jobs, after the sun goes down", None, "")], 1,
              "Hot indoor jobs count too: laundry, kitchen, dish room, plus outdoor pool and valet.", "Outdoor work matters, but Nevada's rule covers hot indoor jobs as well."),
    quiz_item("nv06", "NV.3", "A new stagehand starts building a showroom set. What may Nevada require?",
              [("Nothing extra", None, ""),
               ("An OSHA 10 card within 15 days", None, ""),
               ("A forklift license from the city", None, ""),
               ("A gaming license from the state control board", None, "")], 1,
              "Entertainment-industry workers need an OSHA 10 card within 15 days.", "A gaming license is a Nevada thing, but not for stage safety. The OSHA 10 card is."),
]


def build():
    spread(HK_Q, 5131)
    hk = course(
        "Hospitality Safety: Housekeeping and Laundry", "hosp-hk-",
        "Role track for room attendants, housepersons and laundry: beds and tubs without the strain, carts and linen, "
        "laundry machines and heat, and the chemicals you change every day. Take after the hospitality core.",
        "Walk around, use long handles, push low carts, never stuff linen, stop machines before you reach, and goggles and gloves for every refill.",
        ["hospitality", "housekeeping", "laundry", "hotel"],
        ["cover", "hk_cart", "bed_wedge", "linen_bag", "laundry", "laundry_chem", "hk_reach", "long_handle", "hk_kneel",
         "hk_pull", "hk_lowload", "q_sponge", "prod_water", "q_bucket"],
        HK_D, HK_G, {"title": "Track check", "passThreshold": 80, "drawCount": 6, "questions": HK_Q},
        [{"title": "Housekeeping and Laundry", "lessons": [
            lesson("slides", title="Housekeeping and laundry", deck="hk", minutes=6, tags=["HK.1", "HK.2", "HK.3", "HK.4", "29 CFR 1910.212", "29 CFR 1910.147"], xp=20),
            lesson("game", title="Room by room", game="hk_habits", minutes=2, tags=["HK.1", "HK.2"], xp=25),
            lesson("game", title="Housekeeping calls", game="hk_calls", minutes=2, tags=["HK.2", "HK.3"], xp=25),
            lesson("quiz", title="Track check", minutes=4, tags=["HK.1", "HK.2", "HK.3", "HK.4"], xp=60),
        ]}],
        validForMonths=12,
    )
    hk["review"]["notes"] += CLAIM
    write(hk, LIB / "housekeeping")

    spread(KT_Q, 6135)
    kt = course(
        "Hospitality Safety: Kitchen and Stewarding", "hosp-kt-",
        "Role track for cooks, prep and stewards: knives and slicers (including the under-18 rules), burns, oil and grease "
        "fires, the dish room, walk-ins and heavy pots. Take after the hospitality core.",
        "Sharp knives and let them fall, dry pads, lids on grease fires, drain before you reach, and know the walk-in release.",
        ["hospitality", "kitchen", "restaurant", "stewarding"],
        ["cover", "kitchen_line", "knife_board", "fryer_oil", "dish_room", "walkin", "grease_fire", "extinguisher",
         "kt_sink_knife", "kt_wet_towel", "kt_catch", "kt_glass_box", "kt_strip", "kt_roll", "kt_dry_pad", "q_apron",
         "q_bare", "dish_concentrate"],
        KT_D, KT_G, {"title": "Track check", "passThreshold": 80, "drawCount": 6, "questions": KT_Q},
        [{"title": "Kitchen and Stewarding", "lessons": [
            lesson("slides", title="Kitchen and stewarding", deck="kt", minutes=6, tags=["KT.1", "KT.2", "KT.3", "KT.4", "29 CFR 1910.212", "29 CFR 570.61"], xp=20),
            lesson("game", title="Grease fire", game="kt_fire", minutes=2, tags=["KT.2"], xp=25),
            lesson("game", title="Kitchen sort", game="kt_sort", minutes=2, tags=["KT.1", "KT.2", "KT.3"], xp=25),
            lesson("quiz", title="Track check", minutes=4, tags=["KT.1", "KT.2", "KT.3", "KT.4"], xp=60),
        ]}],
        validForMonths=12,
    )
    kt["review"]["notes"] += CLAIM
    write(kt, LIB / "kitchen")

    spread(NV_Q, 7102)
    nv = course(
        "Hospitality Safety: Nevada", "hosp-nv-",
        "Nevada add-on for hotel, casino and restaurant employees: training in your language, written programs and safety "
        "committees (NRS 618.383), fast reporting of serious injuries (NRS 618.378), the Nevada heat rule and the "
        "entertainment-industry OSHA 10 card. Assigned automatically at Nevada sites after the core.",
        "Ask for training in your language, use your safety committee, tell your supervisor about serious injuries right away.",
        ["hospitality", "nevada", "state:NV"],
        ["cover", "nv_strip", "nv_training", "committee", "emergency_call", "nv_stage"],
        NV_D, NV_G, {"title": "Nevada check", "passThreshold": 80, "drawCount": 5, "questions": NV_Q},
        [{"title": "Nevada", "lessons": [
            lesson("slides", title="Working in Nevada", deck="nv", minutes=5, tags=["NV.1", "NV.2", "NV.3", "NRS 618.383", "NRS 618.378"], xp=20),
            lesson("game", title="Nevada calls", game="nv_calls", minutes=2, tags=["NV.1", "NV.2"], xp=25),
            lesson("quiz", title="Nevada check", minutes=3, tags=["NV.1", "NV.2", "NV.3"], xp=40),
        ]}],
        validForMonths=12,
    )
    nv["review"]["notes"] += (
        " Nevada facts checked 2026-12-16 against NRS 618.383, 618.378, R131-24 and the Nevada OSHA programmed "
        "inspection plan of 2025-11-18. This course does not issue a DOL OSHA 10 card."
    )
    write(nv, LIB / "nevada")


if __name__ == "__main__":
    build()
