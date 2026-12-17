//! Filling breakout rooms.
//!
//! A trainer opens breakouts in one of two ways:
//!
//! - **By crew** (the default): every crew gets its own room, because crews already sit
//!   together on the floor and compete as a team in Forge games.
//! - **Random**: N rooms of even size, for mixing people up.
//!
//! (Drag-and-drop placement is the trainer choosing by hand, so it needs no rule here;
//! the trainer's screen starts from one of these plans and edits it.)
//!
//! The awkward cases this module settles, so every device agrees:
//!
//! - A crew with only **one person present** would sit alone in a room. That person
//!   joins the smallest other crew's room instead, and the plan lists the crew in
//!   [`BreakoutPlan::merged_crews`] so the trainer gets a heads-up.
//! - People with **no crew** go one by one into whichever room is smallest.
//! - No room may hold more than [`crate::MAX_ROOM_SIZE`]; a crew that big is split
//!   into even parts that keep the crew's name.
//!
//! The plan is deterministic: the same people and the same seed always give the same
//! rooms, whatever order the caller listed them in. That matters because the plan is
//! stored by the server and a device that drops Wi-Fi mid-move must land in the same
//! room when it comes back.

use std::collections::BTreeMap;

use serde::{Deserialize, Serialize};

use crate::MAX_ROOM_SIZE;

/// Someone present in the class when breakouts open.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct Present {
    /// The member id (a UUID string on the server).
    pub id: String,
    /// Their crew in this class's cohort, if they have one.
    #[serde(default)]
    pub crew: Option<String>,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "mode", rename_all = "snake_case")]
pub enum BreakoutMode {
    ByCrew,
    /// `rooms` is what the trainer asked for. It is raised if that would overfill a
    /// room, and lowered if there are fewer people than rooms.
    Random {
        rooms: usize,
        seed: u64,
    },
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct BreakoutRoom {
    /// The crew this room belongs to; `None` for random rooms and for a room made only
    /// of people with no crew.
    pub crew: Option<String>,
    /// Member ids, sorted.
    pub members: Vec<String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Default, Serialize, Deserialize)]
pub struct BreakoutPlan {
    pub rooms: Vec<BreakoutRoom>,
    /// Crews whose lone member present was moved into another crew's room.
    pub merged_crews: Vec<String>,
}

/// Plan the breakout rooms for the people present. Trainers should not be in `people`:
/// they visit rooms rather than sit in one.
pub fn plan_breakouts(people: &[Present], mode: BreakoutMode) -> BreakoutPlan {
    // Work on a copy sorted by id (and without repeats), so input order never matters.
    let mut people: Vec<Present> = people.to_vec();
    people.sort_by(|a, b| a.id.cmp(&b.id));
    people.dedup_by(|a, b| a.id == b.id);

    if people.is_empty() {
        return BreakoutPlan::default();
    }
    let plan = match mode {
        BreakoutMode::ByCrew => by_crew(people),
        BreakoutMode::Random { rooms, seed } => random(people, rooms, seed),
    };
    finish(plan)
}

fn by_crew(people: Vec<Present>) -> BreakoutPlan {
    // BTreeMap keeps crews in id order, which keeps the plan deterministic.
    let mut crews: BTreeMap<String, Vec<String>> = BTreeMap::new();
    let mut no_crew: Vec<String> = Vec::new();
    for person in people {
        match person.crew {
            Some(crew) => crews.entry(crew).or_default().push(person.id),
            None => no_crew.push(person.id),
        }
    }

    let mut rooms: Vec<BreakoutRoom> = Vec::new();
    let mut lone: Vec<(String, String)> = Vec::new(); // (crew, member)
    for (crew, members) in crews {
        if members.len() == 1 {
            lone.push((crew, members.into_iter().next().unwrap_or_default()));
        } else {
            rooms.push(BreakoutRoom {
                crew: Some(crew),
                members,
            });
        }
    }

    let mut merged_crews = Vec::new();
    if rooms.is_empty() {
        // Every crew has at most one person here (a tiny class). Nobody should sit
        // alone, so everyone shares one room (split later only if it is too big).
        let mut members: Vec<String> = lone.into_iter().map(|(_, id)| id).collect();
        members.append(&mut no_crew);
        rooms.push(BreakoutRoom {
            crew: None,
            members,
        });
    } else {
        for (crew, id) in lone {
            smallest(&mut rooms).members.push(id);
            merged_crews.push(crew);
        }
        for id in no_crew {
            smallest(&mut rooms).members.push(id);
        }
    }

    BreakoutPlan {
        rooms: split_oversized(rooms),
        merged_crews,
    }
}

fn random(people: Vec<Present>, asked_rooms: usize, seed: u64) -> BreakoutPlan {
    let mut ids: Vec<String> = people.into_iter().map(|p| p.id).collect();
    shuffle(&mut ids, seed);

    let needed_for_size = ids.len().div_ceil(MAX_ROOM_SIZE);
    let rooms = asked_rooms.max(needed_for_size).clamp(1, ids.len());

    let mut out: Vec<BreakoutRoom> = (0..rooms)
        .map(|_| BreakoutRoom {
            crew: None,
            members: Vec::new(),
        })
        .collect();
    // Deal like cards so room sizes differ by at most one.
    for (i, id) in ids.into_iter().enumerate() {
        out[i % rooms].members.push(id);
    }
    BreakoutPlan {
        rooms: out,
        merged_crews: Vec::new(),
    }
}

/// The room with the fewest people; ties go to the earliest room, so results are stable.
fn smallest(rooms: &mut [BreakoutRoom]) -> &mut BreakoutRoom {
    let index = rooms
        .iter()
        .enumerate()
        .min_by_key(|(i, room)| (room.members.len(), *i))
        .map(|(i, _)| i)
        .unwrap_or(0);
    &mut rooms[index]
}

/// Split any room over the size limit into even parts that keep the crew name.
fn split_oversized(rooms: Vec<BreakoutRoom>) -> Vec<BreakoutRoom> {
    let mut out = Vec::with_capacity(rooms.len());
    for room in rooms {
        if room.members.len() <= MAX_ROOM_SIZE {
            out.push(room);
            continue;
        }
        let parts = room.members.len().div_ceil(MAX_ROOM_SIZE);
        let mut split: Vec<Vec<String>> = vec![Vec::new(); parts];
        for (i, id) in room.members.into_iter().enumerate() {
            split[i % parts].push(id);
        }
        out.extend(split.into_iter().map(|members| BreakoutRoom {
            crew: room.crew.clone(),
            members,
        }));
    }
    out
}

/// Sort every room's members, so the stored plan reads the same on every device.
fn finish(mut plan: BreakoutPlan) -> BreakoutPlan {
    for room in &mut plan.rooms {
        room.members.sort();
    }
    plan.merged_crews.sort();
    plan
}

/// Fisher-Yates with a small xorshift generator. Not for security: only to mix people
/// up the same way on every device for the same seed, without pulling in a crate.
fn shuffle(items: &mut [String], seed: u64) {
    // xorshift must not start at zero, or it stays at zero forever.
    let mut state = seed ^ 0x9E37_79B9_7F4A_7C15;
    if state == 0 {
        state = 0x9E37_79B9_7F4A_7C15;
    }
    for i in (1..items.len()).rev() {
        state ^= state << 13;
        state ^= state >> 7;
        state ^= state << 17;
        let j = (state % (i as u64 + 1)) as usize;
        items.swap(i, j);
    }
}
