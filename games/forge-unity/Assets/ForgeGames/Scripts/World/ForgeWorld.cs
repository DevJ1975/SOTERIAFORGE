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

        [Tooltip("Everything the learner can tap: hazard hunt spots, glove bins.")]
        public List<ForgeSpot3D> Spots = new List<ForgeSpot3D>();

        [Tooltip("The DANGER tag hung on a spot (a quad material with the tag art).")]
        public Material TagMaterial;

        [Tooltip("The paper job card clipped under a glove bin.")]
        public Material CardMaterial;

        [Tooltip("A looping room sound (Resources/ForgeAudio/Sfx name), or empty.")]
        public string RoomTone = "room-hum";

        private void Awake() => Current = this;

        private void OnDestroy()
        {
            if (Current == this) Current = null;
        }

        public ForgeStandPoint Stand(string id) => Stands.Find(s => s.Id == id);

        public ForgeSpot3D Spot(string id) => Spots.Find(s => s.Id == id);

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
