using UnityEngine;
using G = SoteriaForge.Games.ForgeGameUi;

namespace SoteriaForge.Games
{
    /// <summary>
    /// One build plays every Forge game: once the session has loaded the launch, this adds
    /// the screen for the game's template. Templates without a screen yet say so.
    /// </summary>
    public sealed class ForgeGameRouter : MonoBehaviour
    {
        private string _missing;

        private void Update()
        {
            var session = ForgeGameSession.Current;
            if (session == null || _missing != null) return;
            if (session.Run == null && string.IsNullOrEmpty(session.Problem)) return;
            switch (session.Template)
            {
                case "hazard_hunt": gameObject.AddComponent<HazardHuntView>(); break;
                case "procedure_bench": gameObject.AddComponent<ProcedureBenchView>(); break;
                default:
                    if (!string.IsNullOrEmpty(session.Problem)) gameObject.AddComponent<HazardHuntView>(); // shows the problem
                    else { _missing = session.Template; return; }
                    break;
            }
            enabled = false;
        }

        private void OnGUI()
        {
            if (_missing == null) return;
            var canvas = G.Begin();
            G.Backdrop(canvas, G.ArtTexture("plant-bay"), 0.7f);
            var inner = G.Panel(new Rect(240, 240, 800, 220), true);
            GUI.Label(inner, $"This game ({_missing}) is coming in the next update of the Forge games player.", G.Body);
        }
    }
}
