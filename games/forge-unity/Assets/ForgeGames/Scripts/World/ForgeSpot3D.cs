using UnityEngine;

namespace SoteriaForge.Games
{
    /// <summary>
    /// Something in a 3D room the learner can tap: a hazard hunt spot or a glove bin.
    /// The id matches the game file (spot id or socket id). The builder sizes a box
    /// collider around the spot's props and records where the camera stands to see it.
    /// </summary>
    public sealed class ForgeSpot3D : MonoBehaviour
    {
        public string Id = "";

        [Tooltip("The stand point the learner sees this spot from.")]
        public string Stand = "";

        [Tooltip("The middle of the spot's props, world space (the camera looks here).")]
        public Vector3 Center;

        [Tooltip("Half the spot's size, so a close-up frames all of it.")]
        public float Radius = 0.3f;

        [Tooltip("Close-up distance in meters; 0 uses the default (0.9 m or more for big spots). Label Check sets about 0.35 m so a bottle label is readable.")]
        public float Close = 0f;

        [Tooltip("Turn the close-up this many degrees around the spot (about y) from the line to the stand. Guard Check sets it so a grinder's work rest gap is seen from the side, where the gap shows.")]
        public float Angle = 0f;

        /// <summary>
        /// The close-up: from the spot, 0.9 m back toward its stand (on the level) and a
        /// little up, looking at the middle. Far enough to read a label, near enough
        /// that the spot fills the view.
        /// </summary>
        public Pose CloseUp(Vector3 standPosition)
        {
            var back = standPosition - Center;
            back.y = 0f;
            if (back.sqrMagnitude < 0.0001f) back = Vector3.back;
            if (Angle != 0f) back = Quaternion.Euler(0f, Angle, 0f) * back;
            var distance = Close > 0f ? Close : Mathf.Max(0.9f, Radius * 2.4f);
            var eye = Center + back.normalized * distance + Vector3.up * 0.15f;
            return new Pose(eye, Quaternion.LookRotation(Center - eye, Vector3.up));
        }

        /// <summary>Where to hang a tag or clip a card: the front of the spot, facing the stand.</summary>
        public Pose Front(Vector3 standPosition)
        {
            var toward = standPosition - Center;
            toward.y = 0f;
            toward = toward.sqrMagnitude < 0.0001f ? Vector3.back : toward.normalized;
            var at = Center + toward * Radius;
            // A quad shows its face along -Z, so it looks back at the stand.
            return new Pose(at, Quaternion.LookRotation(-toward, Vector3.up));
        }
    }
}
