using System.Collections.Generic;
using SoteriaForge.Core;
using SoteriaForge.Core.Games;
using UnityEngine;
using UnityEngine.SceneManagement;
using G = SoteriaForge.Games.ForgeGameUi;

namespace SoteriaForge.Games
{
    /// <summary>
    /// What every Forge game screen has in common: the briefing with Coach Ray, the HUD
    /// (score lamp, par gauge), the results scorecard and the "what you learned" debrief
    /// that walks back through each item with its finding. A template's view only draws
    /// the play area and calls <see cref="ForgeGameSession.Act"/>.
    ///
    /// The debrief is the learning half of the game: every item the learner missed or got
    /// wrong is shown with the reason, straight from the lesson's own feedback text.
    /// </summary>
    public abstract class ForgeGameScreen : MonoBehaviour
    {
        protected enum Phase { Loading, Briefing, Playing, Results, Problem }

        protected Phase Stage = Phase.Loading;
        protected ForgeGameSession Session;
        protected GameOutcome Final;
        protected Vector2 DebriefScroll;
        protected string Toast = "";
        protected float ToastUntil;
        protected Color ToastColor = ForgeGameUi.Paper;
        private float _flash;
        private Color _flashColor;

        /// <summary>
        /// True for a screen with a 3D world behind it (the HazCom storeroom, the glove
        /// locker): while playing, the canvas isn't painted black so the world shows.
        /// </summary>
        protected virtual bool ShowsWorld => false;

        /// <summary>The background art for this template's briefing.</summary>
        protected abstract string BriefingArt { get; }

        /// <summary>The short rule of the game, shown on the briefing under the intro.</summary>
        protected abstract string HowToPlay { get; }

        /// <summary>Called once the session has loaded the game and view.</summary>
        protected virtual void Prepare() { }

        /// <summary>Draw the play area (the whole canvas is yours, under the HUD).</summary>
        protected abstract void DrawPlay(Rect canvas);

        /// <summary>The learner-facing name of an item id in the outcome.</summary>
        protected abstract string ItemName(string id);

        /// <summary>Why the item is right or wrong: the lesson's finding or feedback.</summary>
        protected abstract string ItemLesson(string id, ItemVerdict verdict);

        /// <summary>The run's title (from the view), or the game id.</summary>
        protected string Title => (string)Session.View?["title"] ?? (string)Session.Game?["id"] ?? "Forge game";

        protected virtual void Start()
        {
            Session = ForgeGameSession.Current != null ? ForgeGameSession.Current : FindAnyObjectByType<ForgeGameSession>();
            Session.Ended += outcome => { Final = outcome; Stage = Phase.Results; OnEnded(outcome); };
            var lesson = ForgeLesson.Current;
            if (lesson != null) lesson.Relaunched += () => SceneManager.LoadScene(SceneManager.GetActiveScene().buildIndex);
        }

        protected virtual void Update()
        {
            if (Stage == Phase.Loading && Session != null)
            {
                if (!string.IsNullOrEmpty(Session.Problem)) Stage = Phase.Problem;
                else if (Session.Run != null)
                {
                    Prepare();
                    Stage = Phase.Briefing;
                    ForgeGameAudio.Instance.SetIntensity(0);
                }
            }
        }

        /// <summary>A short message over the play area (and an optional screen flash).</summary>
        protected void Say(string text, Color color, float seconds = 2.6f, bool flash = false)
        {
            Toast = text;
            ToastColor = color;
            ToastUntil = Time.time + seconds;
            if (flash) { _flash = 1f; _flashColor = color; }
        }

        private void OnGUI()
        {
            var canvas = G.Begin(!(ShowsWorld && Stage == Phase.Playing));
            switch (Stage)
            {
                case Phase.Loading:
                    G.Backdrop(canvas, G.ArtTexture("plant-bay"), 0.6f);
                    GUI.Label(new Rect(0, 330, G.W, 60), "Loading the shift…", G.Center);
                    break;
                case Phase.Problem:
                    G.Backdrop(canvas, G.ArtTexture("plant-bay"), 0.7f);
                    var inner = G.Panel(new Rect(240, 220, 800, 260), true);
                    GUI.Label(inner, Session != null ? Session.Problem : "This game didn't load.", G.Body);
                    break;
                case Phase.Briefing: DrawBriefing(canvas); break;
                case Phase.Playing:
                    DrawPlay(canvas);
                    DrawHud(canvas);
                    DrawToast(canvas);
                    break;
                case Phase.Results: DrawResults(canvas); break;
            }
            if (_flash > 0f)
            {
                G.Fill(canvas, new Color(_flashColor.r, _flashColor.g, _flashColor.b, 0.35f * _flash));
                _flash = Mathf.Max(0f, _flash - Time.deltaTime * 2.5f);
            }
        }

        private void DrawBriefing(Rect canvas)
        {
            G.Backdrop(canvas, G.ArtTexture(BriefingArt), 0.5f);
            var ray = G.ArtTexture("coach-ray");
            if (ray != null) GUI.DrawTexture(new Rect(40, 150, 360, 520), ray, ScaleMode.ScaleAndCrop);
            var inner = G.Panel(new Rect(430, 110, 800, 520), true);
            GUILayout.BeginArea(inner);
            GUILayout.Label(Title.ToUpperInvariant(), G.Title);
            GUILayout.Space(8);
            var intro = Intro();
            if (!string.IsNullOrEmpty(intro)) GUILayout.Label(intro, G.Body);
            GUILayout.Space(10);
            GUILayout.Label(HowToPlay, G.Small);
            GUILayout.Space(10);
            var par = Session.ParMs;
            if (par > 0) GUILayout.Label($"Par time {G.Clock(par)}. Beat it for a time bonus, but a pass comes first: every right call counts more than speed.", G.Small);
            GUILayout.EndArea();
            if (G.Button(new Rect(inner.xMax - 260, inner.yMax - 66, 260, 62), "START SHIFT"))
            {
                Stage = Phase.Playing;
                Session.Begin();
                OnBegin();
            }
            GUI.Label(new Rect(40, 112, 360, 36), "COACH RAY", G.Heading);
        }

        /// <summary>The briefing text: the game config's title or the procedure briefing.</summary>
        protected virtual string Intro() => (string)Session.Config["briefing"] ?? (string)Session.Config["title"] ?? "";

        /// <summary>Called when the learner starts the shift.</summary>
        protected virtual void OnBegin() { }

        /// <summary>Called once when the run ends (Coach Ray's verdict line goes here).</summary>
        protected virtual void OnEnded(GameOutcome outcome) { }

        private void DrawHud(Rect canvas)
        {
            var bar = new Rect(0, 0, G.W, 64);
            G.Fill(bar, new Color(0.05f, 0.06f, 0.07f, 0.88f));
            G.Fill(new Rect(0, 62, G.W, 2), G.Orange);
            GUI.Label(new Rect(20, 12, 520, 40), Title, G.Heading);
            var outcome = Session.Outcome;
            var lamp = outcome.Critical != null ? G.Red : outcome.Mistakes > 0 ? G.Yellow : G.Green;
            G.Lamp(new Vector2(600, 32), 11, lamp, 0.6f + 0.4f * Mathf.Sin(Time.time * 4f));
            GUI.Label(new Rect(620, 14, 160, 36), $"SCORE {outcome.Score}", G.Heading);
            var par = System.Math.Max(1L, Session.ParMs);
            G.Gauge(new Rect(800, 18, 300, 28), Session.ElapsedMs / (2f * par), G.Clock(Session.ElapsedMs) + " / par " + G.Clock(par));
            if (G.Button(new Rect(1120, 10, 145, 44), FinishLabel, true)) FinishRun();
        }

        /// <summary>The finish button's label for this template.</summary>
        protected virtual string FinishLabel => "DONE";

        /// <summary>End the run (the session reports it).</summary>
        protected void FinishRun()
        {
            if (Stage != Phase.Playing) return;
            Session.Finish();
        }

        private void DrawToast(Rect canvas)
        {
            if (Time.time > ToastUntil || string.IsNullOrEmpty(Toast)) return;
            var r = new Rect(240, G.H - 140, 800, 96);
            G.Fill(r, new Color(0.05f, 0.06f, 0.07f, 0.92f));
            G.Fill(new Rect(r.x, r.y, 8, r.height), ToastColor);
            GUI.Label(new Rect(r.x + 24, r.y + 8, r.width - 36, r.height - 16), Toast, G.Body);
        }

        private void DrawResults(Rect canvas)
        {
            G.Backdrop(canvas, G.ArtTexture(BriefingArt), 0.72f);
            var outcome = Final ?? Session.Outcome;
            var card = G.Panel(new Rect(60, 40, 520, 640), true);
            GUILayout.BeginArea(card);
            GUILayout.Label(outcome.Passed ? "SHIFT COMPLETE" : "SHIFT NOT PASSED", G.Title);
            GUILayout.EndArea();
            G.Stars(new Rect(card.x + 40, card.y + 60, card.width - 80, 90), outcome.Score);
            GUI.Label(new Rect(card.x, card.y + 150, card.width, 90), outcome.Score.ToString(), G.Big);
            var y = card.y + 250;
            Row(card, ref y, "Result", outcome.Passed ? "Pass" : "Not yet");
            Row(card, ref y, "Right calls", $"{Count(outcome, "correct")} of {outcome.Items.Count}");
            Row(card, ref y, "Time", G.Clock(outcome.DurationMs) + (outcome.TimeBonus > 0 ? $"  (+{outcome.TimeBonus} bonus)" : ""));
            Row(card, ref y, "Arcade points", outcome.ArcadePoints.ToString());
            if (outcome.Critical != null)
            {
                GUI.Label(new Rect(card.x, y + 6, card.width, 80),
                    $"<color=#ff6b5a><b>Life-safety call missed:</b></color> {ItemName(outcome.Critical)}. That one fails the run on its own, whatever the score.", G.Body);
                y += 84;
            }
            else if (outcome.TooFast)
            {
                GUI.Label(new Rect(card.x, y + 6, card.width, 60), "That was faster than anyone can really check. Slow down and look.", G.Body);
                y += 64;
            }
            var preview = ForgeLesson.Current == null || ForgeLesson.Current.Preview;
            if (preview && G.Button(new Rect(card.x, card.yMax - 62, 230, 58), "PLAY AGAIN"))
                SceneManager.LoadScene(SceneManager.GetActiveScene().buildIndex);
            if (!preview && G.Button(new Rect(card.x, card.yMax - 62, 230, 58), "FINISH"))
                _ = ForgeLesson.Current.EndAsync();

            var debrief = G.Panel(new Rect(610, 40, 610, 640), true);
            GUI.Label(new Rect(debrief.x, debrief.y, debrief.width, 34), "WHAT YOU LEARNED", G.Heading);
            var area = new Rect(debrief.x, debrief.y + 44, debrief.width, debrief.height - 44);
            var items = Ordered(outcome.Items);
            var heights = new List<float>();
            var total = 0f;
            var width = area.width - 24;
            foreach (var item in items)
            {
                var h = 34 + G.Small.CalcHeight(new GUIContent(ItemLesson(item.Id, item)), width - 30) + 14;
                heights.Add(h);
                total += h;
            }
            DebriefScroll = GUI.BeginScrollView(area, DebriefScroll, new Rect(0, 0, width, total));
            var top = 0f;
            for (var i = 0; i < items.Count; i++)
            {
                var item = items[i];
                var color = item.Verdict == "correct" ? G.Green : item.Verdict == "partial" ? G.Yellow : G.Red;
                G.Lamp(new Vector2(12, top + 16), 8, color);
                var name = ItemName(item.Id) + (item.Critical ? "  <color=#ff6b5a>LIFE-SAFETY</color>" : "");
                GUI.Label(new Rect(30, top + 2, width - 30, 30), $"<b>{name}</b>  <color=#9aa0a6>{VerdictWord(item.Verdict)}</color>", G.Body);
                GUI.Label(new Rect(30, top + 32, width - 30, heights[i] - 34), ItemLesson(item.Id, item), G.Small);
                top += heights[i];
            }
            GUI.EndScrollView();
        }

        private static void Row(Rect card, ref float y, string label, string value)
        {
            GUI.Label(new Rect(card.x, y, card.width * 0.55f, 30), label, G.Body);
            var s = new GUIStyle(G.Body) { alignment = TextAnchor.MiddleRight, fontStyle = FontStyle.Bold };
            GUI.Label(new Rect(card.x + card.width * 0.4f, y, card.width * 0.6f, 30), value, s);
            G.Fill(new Rect(card.x, y + 32, card.width, 1), new Color(1, 1, 1, 0.12f));
            y += 38;
        }

        private static int Count(GameOutcome outcome, string verdict)
        {
            var n = 0;
            foreach (var i in outcome.Items) if (i.Verdict == verdict) n++;
            return n;
        }

        /// <summary>Misses and wrong calls first (they are the lesson), then the rest.</summary>
        private static List<ItemVerdict> Ordered(List<ItemVerdict> items)
        {
            var list = new List<ItemVerdict>(items);
            list.Sort((a, b) => Rank(a).CompareTo(Rank(b)));
            return list;
        }

        private static int Rank(ItemVerdict v) =>
            (v.Verdict == "correct" ? 2 : v.Verdict == "partial" ? 1 : 0) * 2 + (v.Critical ? 0 : 1);

        protected virtual string VerdictWord(string verdict) =>
            verdict == "correct" ? "right call" : verdict == "partial" ? "half right" : verdict == "missed" ? "missed" : "wrong call";
    }
}
