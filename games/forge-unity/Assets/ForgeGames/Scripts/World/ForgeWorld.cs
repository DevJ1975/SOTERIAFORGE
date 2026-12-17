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

            [Tooltip("Pivots to turn or slide (Lockout Breakout: a handle thrown to OFF, a gauge needle falling to zero).")]
            public List<Move> Moves = new List<Move>();

            [Tooltip("A sound to play (Resources/ForgeAudio/Sfx name), or empty.")]
            public string Sfx = "";

            [Tooltip("A new looping room sound from here on (the line goes quiet at shutdown), or empty to keep it.")]
            public string Tone = "";
        }

        /// <summary>
        /// One pivot moving to a new pose. Rotation and position are absolute (world), so a
        /// beat played twice, or played instantly at the start of a run, lands in the same
        /// place: the layout says where the handle ends up, not how far it turns.
        /// </summary>
        [System.Serializable]
        public sealed class Move
        {
            public Transform Target;
            public bool Turn;
            public Vector3 Rotation;
            public bool Slide;
            public Vector3 Position;
            [Tooltip("0 snaps straight there (a run's starting condition).")]
            public float Seconds = 0.4f;
        }

        [Tooltip("What the room does when a step or trap happens, by step id.")]
        public List<Beat> Beats = new List<Beat>();

        [Tooltip("A looping room sound (Resources/ForgeAudio/Sfx name), or empty.")]
        public string RoomTone = "room-hum";

        private void Awake() => Current = this;

        private void OnDestroy()
        {
            if (Current == this) Current = null;
        }

        public ForgeStandPoint Stand(string id) => Stands.Find(s => s.Id == id);

        public ForgeSpot3D Spot(string id) => Spots.Find(s => s.Id == id);

        /// <summary>Play the room's beat for a step or trap id, if it has one.</summary>
        public void PlayBeat(string id)
        {
            foreach (var beat in Beats)
            {
                if (beat.Id != id) continue;
                foreach (var go in beat.Hide) if (go != null) go.SetActive(false);
                foreach (var go in beat.Show) if (go != null) go.SetActive(true);
                foreach (var move in beat.Moves)
                    if (move != null && move.Target != null) StartCoroutine(Run(move));
                if (!string.IsNullOrEmpty(beat.Sfx)) ForgeGameAudio.Instance.Play(beat.Sfx, 0.9f);
                if (!string.IsNullOrEmpty(beat.Tone))
                {
                    RoomTone = beat.Tone;
                    ForgeGameAudio.Instance.Loop(beat.Tone, 0.35f);
                }
                var stand = string.IsNullOrEmpty(beat.Stand) ? null : Stand(beat.Stand);
                if (stand != null && Rig != null) Rig.Stand(stand);
            }
        }

        /// <summary>True if the room has a beat for this id (the hands-on bench asks before it guesses a sound).</summary>
        public bool HasBeat(string id) => Beats.Exists(b => b.Id == id);

        /// <summary>
        /// Ease a pivot to its new pose. Smoothstep, not linear: a real handle or needle
        /// starts and stops softly, and a linear move reads as a video game.
        /// </summary>
        private System.Collections.IEnumerator Run(Move move)
        {
            var t = move.Target;
            Quaternion fromRot = t.rotation, toRot = Quaternion.Euler(move.Rotation);
            Vector3 fromPos = t.position, toPos = move.Position;
            for (var time = 0f; time < move.Seconds; time += Time.deltaTime)
            {
                var k = Mathf.SmoothStep(0f, 1f, time / move.Seconds);
                if (move.Turn) t.rotation = Quaternion.Slerp(fromRot, toRot, k);
                if (move.Slide) t.position = Vector3.Lerp(fromPos, toPos, k);
                yield return null;
            }
            if (move.Turn) t.rotation = toRot;
            if (move.Slide) t.position = toPos;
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
