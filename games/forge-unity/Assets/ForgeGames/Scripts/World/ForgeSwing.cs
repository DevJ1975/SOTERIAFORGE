using UnityEngine;

namespace SoteriaForge.Games
{
    /// <summary>
    /// A hung tag or clipped card settling: it swings on its string and comes to rest
    /// in a second or so. Purely for feel; it removes itself when it stops.
    /// </summary>
    public sealed class ForgeSwing : MonoBehaviour
    {
        public float Degrees = 22f;
        public float Speed = 7f;
        public float Damping = 2.2f;

        private Quaternion _rest;
        private float _t;

        private void Start() => _rest = transform.localRotation;

        private void Update()
        {
            _t += Time.deltaTime;
            var angle = Degrees * Mathf.Sin(_t * Speed) * Mathf.Exp(-_t * Damping);
            transform.localRotation = _rest * Quaternion.Euler(0f, 0f, angle);
            if (_t > 3f)
            {
                transform.localRotation = _rest;
                Destroy(this);
            }
        }
    }
}
