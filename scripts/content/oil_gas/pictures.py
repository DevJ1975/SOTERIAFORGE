"""Picture prompts for Oil and Gas Safety: Offshore Core (ElevenLabs, gpt-image-2.5-sunburst).

Kept beside the builder so any picture can be remade the same way. Every prompt asks for
no text, because image models garble words; anything a learner must read is drawn in code.
The cast is mixed on purpose: offshore crews are, and learners should see themselves.
"""

STYLE = (" Photorealistic documentary photo, natural light, a real offshore oil and gas installation"
         " in the Gulf of Mexico, diverse adult workers in orange or navy coveralls, hard hats, safety glasses"
         " and gloves where the task needs them, no text, no words, no logos, no readable signs. Wide 16:9 frame.")

P = {
    "cover": "A semi-submersible drilling rig at golden hour on a calm sea, a crane boom swinging over a supply vessel alongside, a crew helicopter approaching in the distance.",
    "story_heliport": "A young Black woman in coveralls with a green hard hat clipped to her duffel bag, waiting at a coastal heliport, a crew helicopter on the pad behind her through the glass.",
    "story_crew": "On the deck of an offshore drilling rig at dusk, an experienced Latino derrickhand and a grey-bearded white crane operator talking with a new roustabout wearing a green hard hat.",
    "oim_bridge": "An offshore installation manager, a woman in her 50s, in the rig's control room speaking into a handheld radio, monitors and a framed station bill chart on the wall behind her.",
    "stop_hand": "A new roustabout in a green hard hat holding up an open palm and calling stop to a crew rigging a load on an offshore deck, the crew pausing and looking at her.",
    "report_toolpusher": "A roustabout pointing out a loose steel deck grating panel to a supervisor holding a tablet on an offshore rig deck.",
    "helideck_walk": "Offshore workers in survival suits walking in single file toward a helicopter with spinning rotors on an offshore helideck, a helideck crew member in a high-visibility vest signalling them forward from the front of the aircraft.",
    "basket_transfer": "Four workers in orange life jackets standing on the outside of a rope personnel transfer basket lifted by a platform crane above the deck of a supply vessel, open sea below.",
    "swing_rope": "A boat landing platform at the foot of an offshore platform leg, a supply vessel heaving up and down alongside in a moderate swell, a deckhand in a life jacket watching the water, a swing rope hanging.",
    "alarm_beacon": "A flashing red alarm beacon on a steel column on an offshore production deck, workers in coveralls turning and walking toward a marked escape route.",
    "muster_point": "Offshore workers in orange life jackets checking in at an indoor muster station, a supervisor counting heads beside a wall board of name tags.",
    "lifeboat_board": "Workers in orange life jackets boarding an enclosed orange totally enclosed lifeboat on an offshore installation davit, a coxswain at the hatch directing them inside.",
    "mob_point": "On the deck of an offshore platform, one worker at the railing pointing steadily at a person in the sea below while a second worker throws an orange life ring.",
    "grating_barricade": "An open hole where a steel deck grating has been lifted on the lower deck of an offshore platform, surrounded by a rigid barricade, a worker in a work vest standing back from it, sea visible far below.",
    "platform_night": "An offshore production platform at night lit by deck floodlights, seen from the deck of a supply vessel, dark sea.",
    "permit_board": "A worker and a supervisor reading a paper permit to work clipped to a board beside a pump on an offshore deck, a red lock and tag on a nearby valve handle.",
    "handover_face": "Two offshore process technicians at shift change talking face to face beside a valve and a permit board, one pointing at the valve, sunrise light.",
    "drop_zone": "A barricaded drop zone marked by red and white barrier tape on an offshore deck under workers on a scaffold, a worker walking around the outside of the barricade.",
    "tagline": "A roustabout standing well back guiding a suspended steel container with a long tag line on an offshore deck, the crane hook above.",
    "pinch_door": "A heavy steel watertight door on an offshore vessel, a worker holding it open by the handle with fingers clear of the door frame.",
    "pushpull": "A roughneck on a drill floor using a long push-pull stick to steer a stand of drill pipe, hands well clear of the pipe.",
    "h2s_detector": "A worker on an offshore production deck with a small yellow personal gas monitor clipped near his collar, a fixed gas detector head mounted on the steel structure beside him.",
    "windsock": "An orange wind sock streaming on a mast on an offshore installation, workers in the background walking crosswind toward a briefing area.",
    "flange_leak": "A worker on an offshore production deck stepping back from a pipe flange with a faint white vapour plume escaping, speaking urgently into a handheld radio.",
    "esd_button": "Close-up of a red emergency shutdown push button station with a hinged guard, mounted on a steel post on an offshore deck, no text.",
    "hot_deck": "A roustabout drinking from a water bottle in the shade of a container on a hot sunny offshore deck, a water cooler beside him.",
    "storm_clouds": "Dark storm clouds and a squall line building over the sea behind an offshore platform, a helicopter parked on the helideck.",
    "galley": "Offshore workers eating together at long tables in a rig galley, a hand-wash sink by the door.",
    "hot_work_near_flange": "A welder in a welding hood setting up equipment next to an opened pipe flange on an offshore deck while a new roustabout in a green hard hat watches with a worried look.",
}

# The lower-deck hazard hunt picture is not made yet; its spots must be set from the real picture.
HUNT = {
    "hunt_lowerdeck": None,
}

if __name__ == "__main__":
    for key, prompt in P.items():
        print(key, "\t", prompt + STYLE)
