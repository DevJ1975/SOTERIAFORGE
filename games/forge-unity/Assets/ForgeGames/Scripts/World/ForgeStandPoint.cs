using UnityEngine;

namespace SoteriaForge.Games
{
    /// <summary>
    /// A fixed place the learner stands in a 3D room (the doorway, an aisle). The
    /// learner can turn their head from here (the rig clamps it) but doesn't walk:
    /// fixed stands keep every spot findable and work the same on a phone.
    /// </summary>
    public sealed class ForgeStandPoint : MonoBehaviour
    {
        public string Id = "";
        public string Label = "";

        [Tooltip("Degrees: 0 looks along +Z (into the room from the door).")]
        public float Yaw;

        [Tooltip("Degrees: positive looks down.")]
        public float Pitch;

        public Quaternion Look => Quaternion.Euler(Pitch, Yaw, 0f);
    }
}
