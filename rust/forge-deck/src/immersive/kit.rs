//! Scene kits: the places lessons happen in.
//!
//! A kit is an environment (depth layers, a 360 photo or a looping clip) with **named
//! anchors** (regions of the scene: `forks`, `floor-left`) and **named camera framings**
//! (`wide`, `forks`). Kits are made once, by a person in the Mac studio; lessons only use
//! the names. Each anchor and camera has a plain description so Claude can pick the right
//! one through the MCP without seeing the picture.
//!
//! Coordinates are normalized to the kit's canvas: `0.0` is the left or top edge and `1.0`
//! the right or bottom. For a panorama, `x` wraps around (yaw / 360) and `y` is pitch from
//! straight up (0) to straight down (1). Values are stored as thousandths (0 to 1000) so
//! the format stays integer-only and `Eq`.

use std::collections::BTreeSet;

use serde::{Deserialize, Serialize};

use super::{check_id, check_len, is_slug};
use crate::deck::is_asset_ref;
use crate::{DeckError, MAX_TEXT_CHARS, MAX_TITLE_CHARS};

pub const MAX_ANCHORS: usize = 60;
pub const MAX_CAMERAS: usize = 20;
pub const MAX_LAYERS: usize = 8;
pub const MAX_KIT_BYTES: usize = 256 * 1024;
/// The camera every kit has: the whole scene.
pub const WIDE_CAMERA: &str = "wide";

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum KitKind {
    Layered,
    Panorama,
    Video,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields, rename_all = "camelCase")]
pub struct SceneKit {
    /// The slug in `kit:<slug>`.
    pub slug: String,
    pub title: String,
    pub kind: KitKind,
    /// Width over height, in thousandths (16:9 = 1778).
    pub aspect: u32,
    /// Back to front. A layered kit needs 2 or more; panorama and video kits use one.
    pub layers: Vec<Layer>,
    pub anchors: Vec<Anchor>,
    pub cameras: Vec<Camera>,
    /// What the place is, for Claude and for screen readers.
    #[serde(default)]
    pub description: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields, rename_all = "camelCase")]
pub struct Layer {
    pub id: String,
    /// `asset:<uuid>` (a picture or, for a video kit, a clip).
    pub asset_ref: String,
    /// 0 = far background (no parallax) to 1000 = nearest (most parallax).
    pub depth: u32,
}

/// A rectangle on the kit canvas, in thousandths.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Region {
    pub x: u32,
    pub y: u32,
    pub w: u32,
    pub h: u32,
}

impl Region {
    /// True when the point lies in the region grown by `slack` on every side.
    /// Panorama regions wrap around horizontally.
    pub fn contains(&self, px: u32, py: u32, slack: u32, wraps: bool) -> bool {
        let y0 = self.y.saturating_sub(slack);
        let y1 = self.y + self.h + slack;
        if py < y0 || py > y1 {
            return false;
        }
        let x0 = i64::from(self.x) - i64::from(slack);
        let x1 = i64::from(self.x + self.w + slack);
        let px = i64::from(px);
        if wraps {
            [px - 1000, px, px + 1000]
                .iter()
                .any(|p| *p >= x0 && *p <= x1)
        } else {
            px >= x0 && px <= x1
        }
    }

    pub fn center(&self) -> (u32, u32) {
        (self.x + self.w / 2, self.y + self.h / 2)
    }
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields, rename_all = "camelCase")]
pub struct Anchor {
    pub name: String,
    pub region: Region,
    /// "Fork heels where they meet the shank": what is there.
    pub description: String,
    /// The layer the anchor moves with (parallax), default the nearest layer under it.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub layer: Option<String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields, rename_all = "camelCase")]
pub struct Camera {
    pub name: String,
    /// The point the camera centres on, in thousandths.
    pub x: u32,
    pub y: u32,
    /// 1000 = the whole scene, 2000 = twice as close. At most 4000.
    pub zoom: u32,
    pub description: String,
}

impl SceneKit {
    pub fn anchor(&self, name: &str) -> Option<&Anchor> {
        self.anchors.iter().find(|a| a.name == name)
    }

    /// A camera framing by name. `wide` always exists.
    pub fn camera(&self, name: &str) -> Option<Camera> {
        self.cameras
            .iter()
            .find(|c| c.name == name)
            .cloned()
            .or_else(|| {
                (name == WIDE_CAMERA).then(|| Camera {
                    name: WIDE_CAMERA.into(),
                    x: 500,
                    y: 500,
                    zoom: 1000,
                    description: "The whole scene.".into(),
                })
            })
    }

    pub(crate) fn validate(&self) -> Result<(), DeckError> {
        let at = format!("Kit {}", self.slug);
        let bad = |why: &str| DeckError::Invalid(format!("{at}: {why}"));
        if !is_slug(&self.slug) {
            return Err(bad("the slug must be lowercase letters, digits and '-'."));
        }
        check_len(&format!("{at}: the title"), &self.title, MAX_TITLE_CHARS)?;
        check_len(
            &format!("{at}: the description"),
            &self.description,
            MAX_TEXT_CHARS,
        )?;
        if !(250..=4000).contains(&self.aspect) {
            return Err(bad("the aspect ratio is out of range."));
        }
        let layers_ok = match self.kind {
            KitKind::Layered => (2..=MAX_LAYERS).contains(&self.layers.len()),
            KitKind::Panorama | KitKind::Video => self.layers.len() == 1,
        };
        if !layers_ok {
            return Err(bad(
                "a layered kit has 2 to 8 layers; panorama and video kits have one.",
            ));
        }
        let mut layer_ids = BTreeSet::new();
        for layer in &self.layers {
            check_id(&format!("{at}: a layer"), &layer.id)?;
            if !layer_ids.insert(layer.id.as_str()) {
                return Err(bad("a layer id is used twice."));
            }
            if !is_asset_ref(&layer.asset_ref) {
                return Err(bad(
                    "each layer must be one of your uploads (asset:<uuid>).",
                ));
            }
            if layer.depth > 1000 {
                return Err(bad("layer depth is 0 to 1000."));
            }
        }
        if self.anchors.len() > MAX_ANCHORS || self.cameras.len() > MAX_CAMERAS {
            return Err(bad(&format!(
                "a kit has at most {MAX_ANCHORS} anchors and {MAX_CAMERAS} cameras."
            )));
        }
        let mut names = BTreeSet::new();
        for a in &self.anchors {
            check_id(&format!("{at}: an anchor"), &a.name)?;
            if !names.insert(a.name.as_str()) {
                return Err(bad(&format!("anchor {:?} is named twice.", a.name)));
            }
            check_len(
                &format!("{at}: anchor {}", a.name),
                &a.description,
                MAX_TITLE_CHARS,
            )?;
            let r = a.region;
            let wraps = self.kind == KitKind::Panorama;
            if r.w == 0
                || r.h == 0
                || r.y + r.h > 1000
                || (!wraps && r.x + r.w > 1000)
                || r.x >= 1000
                || r.w > 1000
            {
                return Err(bad(&format!("anchor {:?} lies outside the scene.", a.name)));
            }
            if let Some(l) = &a.layer {
                if !layer_ids.contains(l.as_str()) {
                    return Err(bad(&format!("anchor {:?} names an unknown layer.", a.name)));
                }
            }
        }
        let mut cams = BTreeSet::new();
        for c in &self.cameras {
            check_id(&format!("{at}: a camera"), &c.name)?;
            if !cams.insert(c.name.as_str()) {
                return Err(bad(&format!("camera {:?} is named twice.", c.name)));
            }
            check_len(
                &format!("{at}: camera {}", c.name),
                &c.description,
                MAX_TITLE_CHARS,
            )?;
            if c.x > 1000 || c.y > 1000 || !(1000..=4000).contains(&c.zoom) {
                return Err(bad(&format!("camera {:?} is out of range.", c.name)));
            }
        }
        Ok(())
    }
}

/// Parse and validate a scene kit from JSON.
pub fn parse_kit(json: &str) -> Result<SceneKit, DeckError> {
    if json.len() > MAX_KIT_BYTES {
        return Err(DeckError::Invalid("The scene kit is too large.".into()));
    }
    let kit: SceneKit = serde_json::from_str(json)
        .map_err(|e| DeckError::Malformed(format!("The scene kit's shape is wrong: {e}")))?;
    kit.validate()?;
    Ok(kit)
}

/// [`parse_kit`], then canonical JSON.
pub fn normalize_kit_json(json: &str) -> Result<String, DeckError> {
    super::to_json(&parse_kit(json)?)
}
