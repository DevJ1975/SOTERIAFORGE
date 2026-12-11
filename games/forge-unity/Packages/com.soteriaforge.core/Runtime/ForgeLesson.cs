using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using UnityEngine;

namespace SoteriaForge.Core
{
    /// <summary>
    /// Add one of these to the first scene. It connects the build to the Soteria Forge
    /// lesson that launched it and is the only object game code needs to talk to.
    /// Without launch parameters (the Editor) it runs in preview mode and only logs.
    /// </summary>
    [DisallowMultipleComponent]
    public sealed class ForgeLesson : MonoBehaviour
    {
        public static ForgeLesson Current { get; private set; }

        [Tooltip("Paste a full launch URL here to test against a real lesson from the Editor.")]
        [SerializeField] private string editorLaunchUrl = "";

        private Cmi5Session _session;
        private readonly List<SimAction> _actions = new List<SimAction>();
        private double _runStarted = -1;
        private int _armedRevision = -1;
        private SessionState _armedState;

        /// <summary>The URL this lesson was launched with (changes on a relaunch).</summary>
        public string LaunchUrl { get; private set; } = "";

        /// <summary>
        /// The host started a new attempt in place (`forge:relaunch`): a new session is
        /// starting. The game resets its run here instead of the page reloading.
        /// </summary>
        public event Action Relaunched;

        /// <summary>True when there is no lesson to report to.</summary>
        public bool Preview => _session == null;

        /// <summary>False once the lesson can no longer accept reports.</summary>
        public bool Connected => _session != null && _session.State == SessionState.Active;

        public SessionState State => _session?.State ?? SessionState.NotStarted;

        /// <summary>A message for the learner when the lesson ended early; empty otherwise.</summary>
        public string Problem => _session?.EndReason ?? "";

        public int Pending => _session?.Pending ?? 0;

        /// <summary>
        /// The lesson's own launch data as JSON text; empty in preview or when it has
        /// none. A simulator lesson gets its scenario, seed and rules version here.
        /// </summary>
        public string LaunchParameters => _session?.LaunchParameters ?? "";

        private void Awake()
        {
            if (Current != null && Current != this)
            {
                Destroy(gameObject);
                return;
            }
            Current = this;
            DontDestroyOnLoad(gameObject);

            var url = Application.isEditor ? editorLaunchUrl : Application.absoluteURL;
            if (!Cmi5LaunchParams.TryParse(url, out var launch))
            {
                Debug.Log("[Forge] No launch parameters: preview mode, nothing is reported.");
                return;
            }
            Begin(url, launch);
            ForgeHostBridge.Listen();
        }

        private void Begin(string url, Cmi5LaunchParams launch)
        {
            LaunchUrl = url;
            _actions.Clear();
            _runStarted = -1;
            _armedRevision = -1;
            _session = new Cmi5Session(
                launch,
                new UnityWebRequestTransport(),
                async seconds => await Awaitable.WaitForSecondsAsync(seconds),
                message => Debug.LogWarning("[Forge] " + message));
            _ = _session.StartAsync();
        }

        private void Update()
        {
            if (_session == null) return;
            // A relaunch from the host: same content, new session.
            var next = ForgeHostBridge.TakeRelaunch();
            if (next != null) Relaunch(next);
            // Keep the page holding what to send if it closes now.
            if (_session.Revision != _armedRevision || _session.State != _armedState)
            {
                _armedRevision = _session.Revision;
                _armedState = _session.State;
                ForgeHostBridge.ArmUnload(_session.StatementsUrl, _session.Headers, _session.UnloadBatch());
            }
        }

        /// <summary>
        /// Start a lesson from a launch URL the game got itself, for a native build with
        /// no page around it (a VR headset app that asked Forge to launch the lesson,
        /// docs/quest-headset.md). Any earlier session in this object is left behind.
        /// </summary>
        public bool Launch(string url)
        {
            if (!Cmi5LaunchParams.TryParse(url, out var launch))
            {
                Debug.LogWarning("[Forge] Launch refused: no cmi5 launch parameters in the URL.");
                return false;
            }
            Begin(url, launch);
            return true;
        }

        /// <summary>
        /// Start a new attempt in this page with a fresh launch from the course. Refused
        /// unless it is the same content (same page, only the launch parameters differ).
        /// </summary>
        public bool Relaunch(string url)
        {
            if (!SameContent(url, LaunchUrl) || !Cmi5LaunchParams.TryParse(url, out var launch))
            {
                Debug.LogWarning("[Forge] Relaunch refused: not this content's URL.");
                return false;
            }
            // The course revoked the old session when it launched the new one; whatever it
            // still had queued can't be delivered, so it is simply left behind.
            Begin(url, launch);
            Relaunched?.Invoke();
            return true;
        }

        /// <summary>Same origin and path, and the same `run` / `content` (a content-pack
        /// lesson on the shared player) if the content uses one.</summary>
        public static bool SameContent(string a, string b)
        {
            if (!Uri.TryCreate(a, UriKind.Absolute, out var ua) || !Uri.TryCreate(b, UriKind.Absolute, out var ub))
                return false;
            return ua.GetLeftPart(UriPartial.Path) == ub.GetLeftPart(UriPartial.Path)
                && Query(ua, "run") == Query(ub, "run")
                && Query(ua, "content") == Query(ub, "content");
        }

        private static string Query(Uri uri, string key)
        {
            foreach (var pair in uri.Query.TrimStart('?').Split('&'))
            {
                var eq = pair.IndexOf('=');
                var k = Uri.UnescapeDataString(eq < 0 ? pair : pair.Substring(0, eq));
                if (k == key) return eq < 0 ? "" : Uri.UnescapeDataString(pair.Substring(eq + 1));
            }
            return null;
        }

        public void Completed()
        {
            if (Preview) Debug.Log("[Forge] preview: completed");
            else _session.Completed();
        }

        /// <summary>
        /// A simulator run: the learner performed a scenario step, right or wrong. The
        /// log goes out with `Passed` / `Failed`, and the server scores the run from it.
        /// </summary>
        public void Perform(string step)
        {
            var now = Time.realtimeSinceStartupAsDouble;
            if (_runStarted < 0) _runStarted = now;
            _actions.Add(new SimAction((long)((now - _runStarted) * 1000), step));
        }

        public void Passed(float scaled)
        {
            if (Preview) Debug.Log($"[Forge] preview: passed {scaled:0.00}");
            else _session.Passed(scaled, _actions);
        }

        public void Failed(float scaled)
        {
            if (Preview) Debug.Log($"[Forge] preview: failed {scaled:0.00}");
            else _session.Failed(scaled, _actions);
        }

        public void Record(
            string verb,
            string display,
            string objectId = null,
            IDictionary<string, object> extensions = null)
        {
            if (Preview) Debug.Log($"[Forge] preview: {verb}");
            else _session.Record(verb, display, objectId, extensions);
        }

        /// <summary>Call when the learner finishes or leaves. Sends `terminated`.</summary>
        public Task EndAsync() => Preview ? Task.CompletedTask : _session.TerminateAsync();

        private void OnApplicationQuit()
        {
            // Best effort: a browser tab that closes may not let the request finish.
            if (!Preview) _ = _session.TerminateAsync();
        }

        private void OnDestroy()
        {
            if (Current == this) Current = null;
        }
    }
}
