using UnityEngine;

namespace SoteriaForge.Core
{
    /// <summary>
    /// Shows <see cref="ForgeVersion.Label"/> ("v1.4.0 (212)") small in a corner of the screen.
    /// Put it on any object in a title or results scene. It draws with IMGUI, so it needs no
    /// canvas and no UI package. Games that draw their own title screen can show
    /// ForgeVersion.Label there instead.
    /// </summary>
    [DisallowMultipleComponent]
    public sealed class ForgeVersionLabel : MonoBehaviour
    {
        [SerializeField] private TextAnchor corner = TextAnchor.LowerRight;
        [SerializeField] private int fontSize = 14;
        [SerializeField] private Color color = new Color(1f, 1f, 1f, 0.55f);

        private GUIStyle _style;
        private string _text;

        private void OnGUI()
        {
            if (_style == null)
            {
                _text = ForgeVersion.Label;
                _style = new GUIStyle(GUI.skin.label) { alignment = corner, fontSize = fontSize };
                _style.normal.textColor = color;
            }
            GUI.Label(new Rect(12, 8, Screen.width - 24, Screen.height - 16), _text, _style);
        }
    }
}
