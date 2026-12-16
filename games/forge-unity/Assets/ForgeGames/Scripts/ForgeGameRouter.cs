using System.Collections;
using UnityEngine;
using UnityEngine.SceneManagement;
using G = SoteriaForge.Games.ForgeGameUi;

namespace SoteriaForge.Games
{
    /// <summary>
    /// One build plays every Forge game: once the session has loaded the launch, this adds
    /// the screen for the game's template. Templates without a screen yet say so.
    ///
    /// A view whose config names a 3D room (`config.scene`, for example
    /// "hazcom-storeroom") gets that room: its Unity scene (HazcomStoreroom) is loaded
    /// on top of this one, this scene's camera is switched off, and the 3D screen for the
    /// template is added. If the build doesn't have the room, the flat screen is used
    /// when the view has what it needs, otherwise the learner is told plainly.
    /// </summary>
    public sealed class ForgeGameRouter : MonoBehaviour
    {
        private string _missing;
        private bool _loading;

        private void Update()
        {
            var session = ForgeGameSession.Current;
            if (session == null || _missing != null || _loading) return;
            if (session.Run == null && string.IsNullOrEmpty(session.Problem)) return;
            var room = string.IsNullOrEmpty(session.Problem) ? (string)session.Config["scene"] : null;
            if (!string.IsNullOrEmpty(room))
            {
                var scene = SceneName(room);
                if (Application.CanStreamedLevelBeLoaded(scene))
                {
                    _loading = true;
                    StartCoroutine(LoadRoom(scene, session.Template));
                    return;
                }
                Debug.LogWarning($"[Forge] the 3D room {scene} isn't in this build");
                if (string.IsNullOrEmpty((string)session.Config["imageUrl"])) { _missing = session.Template + " in 3D"; return; }
            }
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

        /// <summary>"hazcom-glove-locker" is the scene HazcomGloveLocker.</summary>
        public static string SceneName(string key)
        {
            var parts = key.Split('-', '_', ' ');
            var name = "";
            foreach (var part in parts)
                if (part.Length > 0) name += char.ToUpperInvariant(part[0]) + part.Substring(1);
            return name;
        }

        private IEnumerator LoadRoom(string scene, string template)
        {
            var main = Camera.main;
            yield return SceneManager.LoadSceneAsync(scene, LoadSceneMode.Additive);
            if (ForgeWorld.Current != null && main != null && main != ForgeWorld.Current.Rig.Camera)
            {
                // The games scene's camera only clears to black for the flat screens;
                // the room's own camera draws from here on (and its audio listener hears).
                main.enabled = false;
                var ears = main.GetComponent<AudioListener>();
                if (ears != null) ears.enabled = false;
            }
            switch (template)
            {
                case "hazard_hunt": gameObject.AddComponent<StoreroomHuntView>(); break;
                case "switchboard": gameObject.AddComponent<GloveLockerView>(); break;
                // The bench finds the room itself (ForgeWorld.Current) and plays its beats.
                case "procedure_bench": gameObject.AddComponent<ProcedureBenchView>(); break;
                // Shift Call only plays in a room so far (HazCom Spill Bay 1). A view whose
                // config says "mode": "roleplay" is a story episode (Your Call: First Week):
                // the same rules in story order, played with photo cards and spoken lines.
                case "shift_call":
                    if (IsRolePlay()) gameObject.AddComponent<RolePlayView>();
                    else gameObject.AddComponent<ShiftCallRoomView>();
                    break;
                default: _missing = template + " in 3D"; _loading = false; yield break;
            }
            enabled = false;
        }

        private static bool IsRolePlay()
        {
            var session = ForgeGameSession.Current;
            return session != null && (string)session.Config["mode"] == "roleplay";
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
