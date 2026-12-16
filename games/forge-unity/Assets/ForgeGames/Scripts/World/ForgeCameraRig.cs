using UnityEngine;

namespace SoteriaForge.Games
{
    /// <summary>
    /// The learner's eyes in a 3D room. They stand at a <see cref="ForgeStandPoint"/>
    /// and drag to look around, clamped so they can't end up staring at the ceiling
    /// (60 degrees either side, 20 up or down). Tapping a spot eases the camera in to a
    /// close-up over 0.4 s; Back eases it out again. Every move is eased because a
    /// cut in a small room is disorienting, and slow because the learner is reading.
    ///
    /// Input comes from the game screen (IMGUI events), not from here: the project uses
    /// the Input System package only, and IMGUI events work on mouse and touch alike.
    /// </summary>
    [RequireComponent(typeof(Camera))]
    public sealed class ForgeCameraRig : MonoBehaviour
    {
        public float YawLimit = 60f, PitchLimit = 20f;
        public float MoveSeconds = 0.4f;
        [Tooltip("Degrees of turn per canvas pixel dragged.")]
        public float DragSpeed = 0.12f;

        public Camera Camera { get; private set; }
        public ForgeStandPoint At { get; private set; }
        public ForgeSpot3D Focus { get; private set; }

        /// <summary>True while easing between places (taps are ignored meanwhile).</summary>
        public bool Moving => _t < 1f;

        private float _yaw, _pitch; // the learner's head turn, relative to the stand
        private Vector3 _fromPos, _toPos;
        private Quaternion _fromRot, _toRot;
        private float _t = 1f;

        private void Awake() => Camera = GetComponent<Camera>();

        /// <summary>Go and stand somewhere (instantly at the start of a run).</summary>
        public void Stand(ForgeStandPoint stand, bool instant = false)
        {
            if (stand == null) return;
            At = stand;
            Focus = null;
            _yaw = _pitch = 0f;
            Ease(stand.transform.position, stand.Look, instant);
        }

        /// <summary>Lean in to look at a spot closely (from the stand it belongs to).</summary>
        public void Lean(ForgeSpot3D spot, ForgeStandPoint from)
        {
            if (spot == null) return;
            if (from != null) At = from;
            Focus = spot;
            var close = spot.CloseUp(At != null ? At.transform.position : transform.position);
            Ease(close.position, close.rotation, false);
        }

        /// <summary>Step back from a close-up to where the learner was standing.</summary>
        public void Back()
        {
            Focus = null;
            if (At != null) Ease(At.transform.position, Head, false);
        }

        /// <summary>Turn the head by a drag (canvas pixels). Only when standing, not leaning in.</summary>
        public void Look(Vector2 drag)
        {
            if (At == null || Focus != null || Moving) return;
            _yaw = Mathf.Clamp(_yaw + drag.x * DragSpeed, -YawLimit, YawLimit);
            _pitch = Mathf.Clamp(_pitch + drag.y * DragSpeed, -PitchLimit, PitchLimit);
            transform.rotation = Head;
        }

        private Quaternion Head => Quaternion.Euler(At.Pitch + _pitch, At.Yaw + _yaw, 0f);

        private void Ease(Vector3 position, Quaternion rotation, bool instant)
        {
            _fromPos = transform.position;
            _fromRot = transform.rotation;
            _toPos = position;
            _toRot = rotation;
            _t = instant ? 1f : 0f;
            if (instant)
            {
                transform.SetPositionAndRotation(position, rotation);
            }
        }

        private void LateUpdate()
        {
            if (_t >= 1f) return;
            _t = Mathf.Min(1f, _t + Time.deltaTime / Mathf.Max(0.01f, MoveSeconds));
            var k = Mathf.SmoothStep(0f, 1f, _t);
            transform.SetPositionAndRotation(Vector3.Lerp(_fromPos, _toPos, k), Quaternion.Slerp(_fromRot, _toRot, k));
        }
    }
}
