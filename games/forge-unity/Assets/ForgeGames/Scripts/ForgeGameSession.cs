using System;
using System.Collections;
using Newtonsoft.Json.Linq;
using SoteriaForge.Core;
using SoteriaForge.Core.Games;
using UnityEngine;
using UnityEngine.Networking;

namespace SoteriaForge.Games
{
    /// <summary>
    /// The shared spine of every Forge game: reads the game file and seed from the cmi5
    /// launch, keeps the live run, logs each action to the lesson, and plays the sound
    /// that goes with it. A template's view (Hazard Hunt, Conveyor Sort, ...) only draws
    /// the scene and calls <see cref="Act"/>; the rules, scoring and reporting live here.
    ///
    /// In the Editor, or with no launch, it plays the preview game in Resources/ForgeGames.
    /// </summary>
    public sealed class ForgeGameSession : MonoBehaviour
    {
        [Tooltip("Resources/ForgeGames file played when there is no cmi5 launch.")]
        public string PreviewGame = "preview-hunt";

        public static ForgeGameSession Current { get; private set; }

        public JObject Game { get; private set; }
        /// <summary>What the screen shows: the lesson's own game config (labels, findings,
        /// feedback) and its pictures, in the learner's language (`<key>.view.json`).</summary>
        public JObject View { get; private set; }
        /// <summary>Where the lesson's pictures are served from (launch "media"), or "".</summary>
        public string MediaBase { get; private set; } = "";
        public GameRun Run { get; private set; }
        public GamePlan Plan => Run?.Plan;
        public GameOutcome Outcome => Run?.Outcome;
        public string Template => Plan?.Template ?? "";
        public bool Playing { get; private set; }
        public bool Finished { get; private set; }
        public string Problem { get; private set; } = "";

        /// <summary>After each accepted action: the action and the outcome so far.</summary>
        public event Action<string, GameOutcome> Acted;
        /// <summary>When the run ends: the final outcome (the server's will match it).</summary>
        public event Action<GameOutcome> Ended;

        private ForgeLesson _lesson;
        private float _previewStart;

        /// <summary>The games kit's id for Forge: every statement says it came from "forge-games".</summary>
        public const string AppId = "forge-games";

        /// <summary>"v0.5.0 (212)": show it on the title or results screen.</summary>
        public static string VersionLabel => ForgeVersion.Label;

        private void Awake()
        {
            Current = this;
            ForgeVersion.Set(AppId);
        }

        private void Start()
        {
            _lesson = ForgeLesson.Current;
            if (!Load(out var problem))
            {
                Problem = problem;
                Debug.LogWarning("[Forge] " + problem);
            }
        }

        private bool Load(out string problem)
        {
            problem = "";
            ulong seed;
            var launch = _lesson != null ? _lesson.LaunchParameters : "";
            try
            {
                if (!string.IsNullOrEmpty(launch))
                {
                    var root = JObject.Parse(launch);
                    Game = root["scenario"] as JObject;
                    View = root["view"] as JObject;
                    MediaBase = (string)root["media"] ?? "";
                    ulong.TryParse((string)root["seed"] ?? "0", out seed);
                }
                else
                {
                    var text = Resources.Load<TextAsset>("ForgeGames/" + PreviewGame);
                    Game = text != null ? JObject.Parse(text.text) : null;
                    var view = Resources.Load<TextAsset>("ForgeGames/" + PreviewGame + ".view");
                    View = view != null ? JObject.Parse(view.text) : null;
                    seed = (ulong)DateTime.UtcNow.Ticks;
                }
            }
            catch (Exception)
            {
                problem = "The game's launch data can't be read.";
                return false;
            }
            if (Game == null || (int?)Game["format"] != ForgeGame.Format)
            {
                problem = "This lesson isn't a Forge game, or needs a newer version of this game.";
                return false;
            }
            Run = new GameRun(Game, seed);
            return true;
        }

        /// <summary>The view's config (labels, findings), or an empty object.</summary>
        public JObject Config => View?["config"] as JObject ?? new JObject();

        /// <summary>Par time for the run, from the game file.</summary>
        public long ParMs => (long?)Game?["parTimeMs"] ?? 0;

        /// <summary>Milliseconds since <see cref="Begin"/>.</summary>
        public long ElapsedMs => Playing || Finished ? (Finished ? Outcome.DurationMs : Now) : 0;

        /// <summary>
        /// Load a picture named in the view (`picture:key` or `key`): from Resources in the
        /// preview, else from the launch's media folder. Calls back with null if it can't.
        /// </summary>
        public void LoadPicture(string reference, Action<Texture2D> done)
        {
            var key = reference != null && reference.StartsWith("picture:") ? reference.Substring(8) : reference;
            var file = (string)View?["pictures"]?[key ?? ""];
            if (string.IsNullOrEmpty(file)) { done(null); return; }
            // A launch from Forge sends each picture as a short-lived URL.
            if (file.StartsWith("https://") || file.StartsWith("http://")) { StartCoroutine(Download(file, done)); return; }
            var local = Resources.Load<Texture2D>("ForgeGames/" + PreviewGame + "-" + System.IO.Path.GetFileNameWithoutExtension(file));
            if (local != null || string.IsNullOrEmpty(MediaBase)) { done(local); return; }
            StartCoroutine(Download(MediaBase.TrimEnd('/') + "/" + file, done));
        }

        private static IEnumerator Download(string url, Action<Texture2D> done)
        {
            using (var request = UnityWebRequestTexture.GetTexture(url))
            {
                yield return request.SendWebRequest();
                done(request.result == UnityWebRequest.Result.Success ? DownloadHandlerTexture.GetContent(request) : null);
            }
        }

        private long Now => _lesson != null ? _lesson.RunElapsedMs : (long)((Time.realtimeSinceStartup - _previewStart) * 1000);

        /// <summary>Start the clock and the music. Call when the briefing closes.</summary>
        public void Begin()
        {
            if (Run == null || Playing || Finished) return;
            _previewStart = Time.realtimeSinceStartup;
            if (_lesson != null) _lesson.BeginRun();
            Playing = true;
            ForgeGameAudio.Instance.Play(ForgeGameAudio.Cue.WaveStart, 0.8f, false);
            ForgeGameAudio.Instance.SetIntensity(0);
        }

        /// <summary>
        /// The learner did <paramref name="step"/> (`tag:spot:reason`, `sort:item:bin`, ...).
        /// False, with nothing logged or played, if the server would reject it; the view
        /// should not let that happen, but a stray tap can't spoil the run.
        /// </summary>
        public bool Act(string step)
        {
            if (!Playing || Run == null) return false;
            var before = Run.Outcome;
            if (!Run.Act(step, Now))
            {
                ForgeGameAudio.Instance.Play(ForgeGameAudio.Cue.Tap, 0.4f);
                return false;
            }
            if (_lesson != null) _lesson.Perform(step);
            var after = Run.Outcome;
            Feedback(before, after);
            Acted?.Invoke(step, after);
            return true;
        }

        private void Feedback(GameOutcome before, GameOutcome after)
        {
            var audio = ForgeGameAudio.Instance;
            if (after.Critical != null && before.Critical == null) audio.Play(ForgeGameAudio.Cue.Critical, 1f, false);
            else if (after.Mistakes > before.Mistakes) audio.Play(ForgeGameAudio.Cue.Wrong);
            else if (after.Score > before.Score) audio.Play(ForgeGameAudio.Cue.Correct, 0.7f);
            // The music climbs as the run nears its end.
            var done = after.Items.Count == 0 ? 0f : 1f - (float)Remaining(after) / after.Items.Count;
            audio.SetIntensity(done < 0.4f ? 0 : done < 0.8f ? 1 : 2);
        }

        /// <summary>Items the learner hasn't dealt with yet (a rough measure for pacing).</summary>
        private static int Remaining(GameOutcome outcome)
        {
            var n = 0;
            foreach (var item in outcome.Items) if (item.Verdict == "missed") n++;
            return n;
        }

        /// <summary>End the run and report it. The server replays the log and records its
        /// own score, which matches <see cref="Outcome"/>.</summary>
        public void Finish()
        {
            if (!Playing) return;
            Playing = false;
            Finished = true;
            var outcome = Run.Outcome;
            var audio = ForgeGameAudio.Instance;
            audio.StopMusic();
            audio.Play(outcome.Passed ? ForgeGameAudio.Cue.Win : ForgeGameAudio.Cue.Fail, 1f, false);
            if (_lesson != null)
            {
                if (outcome.Passed) _lesson.Passed(outcome.Score / 100f);
                else _lesson.Failed(outcome.Score / 100f);
            }
            Ended?.Invoke(outcome);
        }
    }
}
