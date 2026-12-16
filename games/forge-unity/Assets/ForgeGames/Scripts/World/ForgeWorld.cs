using System.Collections.Generic;
using UnityEngine;

namespace SoteriaForge.Games
{
    /// <summary>
    /// The root of a 3D game room (the HazCom storeroom, the glove locker). The editor
    /// builder (Soteria Forge > HazCom 3D) makes one from a layout JSON and fills these
    /// references in, so the game screens find everything here instead of searching.
    ///
    /// The room is loaded additively on top of the games scene by
    /// <see cref="ForgeGameRouter"/>; while it is loaded its camera is the one that draws.
    /// </summary>
    public sealed class ForgeWorld : MonoBehaviour
    {
        public static ForgeWorld Current { get; private set; }

        [Tooltip("The camera the learner looks through (it carries the ForgeCameraRig).")]
        public ForgeCameraRig Rig;

        [Tooltip("Where the learner can stand, in the order the stand buttons show them.")]
        public List<ForgeStandPoint> Stands = new List<ForgeStandPoint>();

        [Tooltip("Camera spots only a beat moves to (role-play scenes); never shown as stand buttons.")]
        public List<ForgeStandPoint> Shots = new List<ForgeStandPoint>();

        /// <summary>A named picture for the 2D screens (a role-play portrait or photo card).</summary>
        [System.Serializable]
        public sealed class Picture
        {
            public string Name = "";
            public Texture2D Texture;
        }

        [Tooltip("Pictures from the layout's \"pictures\" list, by art name (roleplay/dani).")]
        public List<Picture> Pictures = new List<Picture>();

        [Tooltip("Everything the learner can tap: hazard hunt spots, glove bins.")]
        public List<ForgeSpot3D> Spots = new List<ForgeSpot3D>();

        [Tooltip("The DANGER tag hung on a spot (a quad material with the tag art).")]
        public Material TagMaterial;

        [Tooltip("The paper job card clipped under a glove bin.")]
        public Material CardMaterial;

        /// <summary>
        /// Something the room does when a step happens (Eyewash Drill: push the paddle and
        /// the water comes on). The builder fills these from the layout's "beats".
        /// </summary>
        [System.Serializable]
        public sealed class Beat
        {
            public string Id = "";
            public List<GameObject> Show = new List<GameObject>();
            public List<GameObject> Hide = new List<GameObject>();
            [Tooltip("Stand to move the camera to, or empty to stay put.")]
            public string Stand = "";
            [Tooltip("A one-shot from Resources/ForgeAudio/Sfx (the carabiner click), or empty.")]
            public string Sfx = "";
            [Tooltip("A line from Resources/ForgeAudio (\"ray-x\" or \"RolePlay/fw-x\"), or empty.")]
            public string Voice = "";
        }

        [Tooltip("What the room does when a step or trap happens, by step id.")]
        public List<Beat> Beats = new List<Beat>();

        [Tooltip("Pictures for on-screen choices (hazard hunt reasons), found by file name.")]
        public List<Texture2D> Icons = new List<Texture2D>();

        [Tooltip("A looping room sound (Resources/ForgeAudio/Sfx name), or empty.")]
        public string RoomTone = "room-hum";

        private void Awake() => Current = this;

        private void OnDestroy()
        {
            if (Current == this) Current = null;
        }

        public ForgeStandPoint Stand(string id) => Stands.Find(s => s.Id == id) ?? Shots.Find(s => s.Id == id);

        /// <summary>A picture by its art name, or null if the build doesn't have it.</summary>
        public Texture2D PictureNamed(string name)
        {
            var picture = Pictures.Find(p => p.Name == name);
            return picture != null ? picture.Texture : null;
        }

        public ForgeSpot3D Spot(string id) => Spots.Find(s => s.Id == id);

        /// <summary>A choice picture by name ("reason-bad-footing"), or null if this room has none.</summary>
        public Texture2D Icon(string name) =>
            string.IsNullOrEmpty(name) ? null : Icons.Find(t => t != null && t.name == name);

        /// <summary>Play the room's beat for a step or trap id, if it has one.</summary>
        public void PlayBeat(string id)
        {
            foreach (var beat in Beats)
            {
                if (beat.Id != id) continue;
                foreach (var go in beat.Hide) if (go != null) go.SetActive(false);
                foreach (var go in beat.Show) if (go != null) go.SetActive(true);
                var stand = string.IsNullOrEmpty(beat.Stand) ? null : Stand(beat.Stand);
                if (stand != null && Rig != null) Rig.Stand(stand);
                // Sound goes with the moment it belongs to (the lanyard snaps taut, the
                // hammer hits the barricade), so a layout can say it without code.
                if (!string.IsNullOrEmpty(beat.Sfx)) ForgeGameAudio.Instance.Play(beat.Sfx);
                if (!string.IsNullOrEmpty(beat.Voice)) ForgeGameAudio.Instance.Voice(beat.Voice);
            }
        }

        /// <summary>
        /// The spot under a screen point (y up), or null. Spots carry box colliders on
        /// their own layer-less objects; props have no colliders, so nothing blocks them.
        /// </summary>
        public ForgeSpot3D Pick(Vector2 screen)
        {
            if (Rig == null) return null;
            var ray = Rig.Camera.ScreenPointToRay(screen);
            return Physics.Raycast(ray, out var hit, 30f) ? hit.collider.GetComponentInParent<ForgeSpot3D>() : null;
        }
    }
}
