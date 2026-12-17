using System.Collections.Generic;
using System.Linq;
using Newtonsoft.Json.Linq;
using SoteriaForge.Core.Games;
using UnityEngine;
using G = SoteriaForge.Games.ForgeGameUi;

namespace SoteriaForge.Games
{
    /// <summary>
    /// Procedure Bench: work a written procedure on a real job (Lockout Breakout in L7).
    /// The cards are every step, the steps that only apply on other days, and the
    /// shortcuts people really take. Pick them in a safe order. A step before what it
    /// depends on, a shortcut, or a step that doesn't apply today each cost a point; a
    /// life-safety shortcut fails the run; a critical step missed or out of order caps the
    /// score below a pass. Each run draws a site condition (an unlisted feed, a charged
    /// accumulator, or as documented), and sometimes a job the last shift left half done
    /// with one step wrong, which must be flagged before it's redone.
    ///
    /// Actions: `do:step`, `do:trap`, `flag:step` (docs/forge-games-rules.md).
    /// </summary>
    public sealed class ProcedureBenchView : ForgeGameScreen
    {
        private sealed class Card
        {
            public string Id, Label, Why;
            public bool Trap, Critical;
            public float Shake;
        }

        private readonly List<Card> _cards = new List<Card>();
        private readonly List<Card> _done = new List<Card>();
        private readonly HashSet<string> _flagged = new HashSet<string>();
        private readonly Dictionary<string, string> _labels = new Dictionary<string, string>();
        private readonly Dictionary<string, string> _why = new Dictionary<string, string>();
        private List<string> _inherited = new List<string>();
        private string _conditionText = "";
        private Vector2 _scroll, _doneScroll;

        // In a 3D room (the HazCom Eyewash Drill) the deck sits on the right and the room
        // shows what each step does (ForgeWorld beats). A view can also run a sped-up
        // clock on one step: config.timer = {step, minutes, seconds, prompts: [{at, text}],
        // stop}. At each prompt the learner chooses to keep going or to stop (the `stop`
        // trap, which is how "it feels better, can I stop?" gets scored).
        private ForgeWorld _world;
        private JObject _timer;
        private float _timerStart = -1f;
        private int _prompt;
        private string _asking;

        protected override bool ShowsWorld => _world != null;

        private float TimerSeconds => _timer != null ? (float?)_timer["seconds"] ?? 30f : 30f;
        private float TimerMinutes => _timer != null ? (float?)_timer["minutes"] ?? 15f : 15f;

        protected override string BriefingArt => "bench-bg";

        protected override string HowToPlay =>
            "Tap the steps in the order you'd really do them. Shortcuts are in the deck too: a deadly one fails the shift. " +
            "Read the site condition: every run is a little different, and some steps only apply on some days.";

        protected override string FinishLabel => "SIGN OFF";

        protected override void Prepare()
        {
            _world = ForgeWorld.Current;
            if (_world != null && _world.Rig != null && _world.Stands.Count > 0) _world.Rig.Stand(_world.Stands[0], true);
            var config = Session.Config;
            _timer = config["timer"] as JObject;
            foreach (JObject step in config["steps"] as JArray ?? new JArray())
            {
                _labels[(string)step["id"]] = (string)step["label"];
                _why[(string)step["id"]] = (string)step["why"] ?? "";
            }
            foreach (JObject hazard in config["hazards"] as JArray ?? new JArray())
            {
                _labels[(string)hazard["id"]] = (string)hazard["label"];
                _why[(string)hazard["id"]] = (string)hazard["feedback"] ?? "";
            }
            var game = (JObject)Session.Game["game"];
            foreach (JObject step in (JArray)game["steps"])
            {
                var id = (string)step["id"];
                _cards.Add(new Card { Id = id, Label = Label(id), Why = Why(id), Critical = (bool?)step["critical"] ?? false });
            }
            foreach (JObject trap in game["traps"] as JArray ?? new JArray())
            {
                var id = (string)trap["id"];
                _cards.Add(new Card { Id = id, Label = Label(id), Why = Why(id), Trap = true, Critical = (bool?)trap["critical"] ?? false });
            }
            var shuffle = new System.Random();
            var deck = _cards.OrderBy(_ => shuffle.Next()).ToList();
            _cards.Clear();
            _cards.AddRange(deck);

            var plan = Session.Plan;
            if (plan.Condition != null)
            {
                var fault = (config["faults"] as JArray ?? new JArray()).FirstOrDefault(f => (string)f["id"] == plan.Condition);
                _conditionText = (string)fault?["briefing"] ?? "";
            }
            if (plan.Inherited != null)
            {
                var job = (game["inherited"] as JArray ?? new JArray()).FirstOrDefault(j => (string)j["id"] == plan.Inherited);
                // What the last shift left: its finished steps and the one it got wrong,
                // all looking done. Which is wrong is for the learner to spot.
                _inherited = (job?["done"] as JArray ?? new JArray()).Select(x => (string)x).ToList();
                var wrong = (string)job?["wrong"];
                if (wrong != null && !_inherited.Contains(wrong)) _inherited.Add(wrong);
                var steps = ((JArray)game["steps"]).Select(x => (string)x["id"]).ToList();
                _inherited = _inherited.OrderBy(id => steps.IndexOf(id)).ToList();
                foreach (var id in _inherited)
                {
                    var card = _cards.FirstOrDefault(c => c.Id == id);
                    if (card != null) { _cards.Remove(card); _done.Add(card); }
                    // The room shows last shift's work as done (water on, and so on).
                    _world?.PlayBeat(id);
                }
            }
        }

        private string Label(string id) => _labels.TryGetValue(id, out var l) && !string.IsNullOrEmpty(l) ? l : id;
        private string Why(string id) => _why.TryGetValue(id, out var w) ? w : "";

        protected override string Intro()
        {
            var intro = (string)Session.Config["briefing"] ?? "";
            if (!string.IsNullOrEmpty(_conditionText)) intro += "\n\n<b>Today:</b> " + _conditionText;
            if (_inherited.Count > 0)
            {
                var handover = (string)Session.Config["handover"] ?? "the last shift started this job and left it.";
                intro += "\n\n<b>Handover:</b> " + handover + " Check their work: flag the step they got wrong before you redo it.";
            }
            return intro;
        }

        protected override void OnBegin()
        {
            ForgeGameAudio.Instance.Play(ForgeGameAudio.Cue.Whoosh, 0.6f);
            var line = Line("intro");
            if (line != null) ForgeGameAudio.Instance.Voice(line);
        }

        protected override void OnEnded(GameOutcome outcome)
        {
            var line = Line(outcome.Critical != null ? "critical" : outcome.Passed ? "pass" : "not-yet");
            if (line != null) ForgeGameAudio.Instance.Voice(line);
        }

        /// <summary>Ray's clip for a moment, if the view names one (config.voice).</summary>
        private string Line(string moment) => (string)(Session.Config["voice"] as JObject)?[moment];

        protected override void DrawPlay(Rect canvas)
        {
            if (_world != null) { DrawRoom(canvas); return; }
            G.Backdrop(canvas, G.ArtTexture("bench-bg"), 0.62f);

            // Left: the job so far, in the order it was done.
            var left = G.Panel(new Rect(16, 76, 430, canvas.height - 92), true);
            GUI.Label(new Rect(left.x, left.y, left.width, 34), "THE JOB SO FAR", G.Heading);
            var listArea = new Rect(left.x, left.y + 40, left.width, left.height - 40);
            var rowH = 58f;
            _doneScroll = GUI.BeginScrollView(listArea, _doneScroll, new Rect(0, 0, listArea.width - 20, Mathf.Max(listArea.height, _done.Count * rowH)));
            for (var i = 0; i < _done.Count; i++)
            {
                var card = _done[i];
                var y = i * rowH;
                var inherited = _inherited.Contains(card.Id) && !_flagged.Contains(card.Id);
                G.Fill(new Rect(0, y, listArea.width - 20, rowH - 6), new Color(0.1f, 0.12f, 0.1f, 0.9f));
                G.Lamp(new Vector2(16, y + (rowH - 6) / 2), 8, inherited ? G.Yellow : G.Green);
                GUI.Label(new Rect(34, y + 4, listArea.width - (inherited ? 150 : 60), rowH - 10), $"{i + 1}. {card.Label}", G.Small);
                if (inherited && G.Button(new Rect(listArea.width - 112, y + 8, 86, rowH - 22), "FLAG", false))
                    Flag(card);
            }
            GUI.EndScrollView();

            // Right: the deck.
            var right = G.Panel(new Rect(462, 76, canvas.width - 478, canvas.height - 92), false);
            var header = string.IsNullOrEmpty(_conditionText) ? "WHAT DO YOU DO NEXT?" : "WHAT DO YOU DO NEXT?   <size=15><color=#f5c518>Today: " + G.FirstSentence(_conditionText) + "</color></size>";
            GUI.Label(new Rect(right.x, right.y, right.width, 34), header, new GUIStyle(G.Heading) { richText = true });
            var deckArea = new Rect(right.x, right.y + 42, right.width, right.height - 42);
            var cardH = 64f;
            _scroll = GUI.BeginScrollView(deckArea, _scroll, new Rect(0, 0, deckArea.width - 20, _cards.Count * (cardH + 8)));
            for (var i = 0; i < _cards.Count; i++)
            {
                var card = _cards[i];
                var shake = card.Shake > 0 ? Mathf.Sin(Time.time * 60f) * 8f * card.Shake : 0f;
                if (card.Shake > 0) card.Shake = Mathf.Max(0, card.Shake - Time.deltaTime * 2f);
                var r = new Rect(shake, i * (cardH + 8), deckArea.width - 20, cardH);
                if (G.Card(r, card.Label, card.Shake > 0 ? G.Red : G.Orange)) { Do(card); break; }
            }
            GUI.EndScrollView();
        }

        /// <summary>
        /// The room layout: the job so far as a short strip at the bottom left, the deck
        /// on the right, the clock at the top when it runs, and the room in between.
        /// </summary>
        private void DrawRoom(Rect canvas)
        {
            var left = G.Panel(new Rect(16, canvas.height - 236, 420, 220), true);
            GUI.Label(new Rect(left.x, left.y, left.width, 30), "THE JOB SO FAR", G.Heading);
            var listArea = new Rect(left.x, left.y + 34, left.width, left.height - 34);
            var rowH = 40f;
            _doneScroll = GUI.BeginScrollView(listArea, _doneScroll, new Rect(0, 0, listArea.width - 20, Mathf.Max(listArea.height, _done.Count * rowH)));
            for (var i = 0; i < _done.Count; i++)
            {
                var card = _done[i];
                var y = i * rowH;
                var inherited = _inherited.Contains(card.Id) && !_flagged.Contains(card.Id);
                G.Fill(new Rect(0, y, listArea.width - 20, rowH - 4), new Color(0.1f, 0.12f, 0.1f, 0.9f));
                G.Lamp(new Vector2(14, y + (rowH - 4) / 2), 7, inherited ? G.Yellow : G.Green);
                GUI.Label(new Rect(30, y + 2, listArea.width - (inherited ? 140 : 56), rowH - 6), $"{i + 1}. {card.Label}", G.Small);
                if (inherited && G.Button(new Rect(listArea.width - 104, y + 4, 80, rowH - 12), "FLAG", false))
                    Flag(card);
            }
            GUI.EndScrollView();

            var right = G.Panel(new Rect(canvas.width - 476, 76, 460, canvas.height - 92), false);
            GUI.Label(new Rect(right.x, right.y, right.width, 30), "WHAT DO YOU DO NEXT?", G.Heading);
            if (!string.IsNullOrEmpty(_conditionText))
                GUI.Label(new Rect(right.x, right.y + 30, right.width, 40), "<color=#f5c518>Today: " + G.FirstSentence(_conditionText) + "</color>", new GUIStyle(G.Small) { richText = true, wordWrap = true });
            var top = string.IsNullOrEmpty(_conditionText) ? 38f : 76f;
            var deckArea = new Rect(right.x, right.y + top, right.width, right.height - top);
            var cardH = 58f;
            _scroll = GUI.BeginScrollView(deckArea, _scroll, new Rect(0, 0, deckArea.width - 20, _cards.Count * (cardH + 6)));
            for (var i = 0; i < _cards.Count; i++)
            {
                var card = _cards[i];
                var shake = card.Shake > 0 ? Mathf.Sin(Time.time * 60f) * 8f * card.Shake : 0f;
                if (card.Shake > 0) card.Shake = Mathf.Max(0, card.Shake - Time.deltaTime * 2f);
                var r = new Rect(shake, i * (cardH + 6), deckArea.width - 20, cardH);
                if (G.Card(r, card.Label, card.Shake > 0 ? G.Red : G.Orange, _asking == null)) { Do(card); break; }
            }
            GUI.EndScrollView();

            DrawTimer(canvas);
        }

        private void DrawTimer(Rect canvas)
        {
            if (_timer == null || _timerStart < 0f) return;
            var now = _asking != null ? _askedAt : Time.time;
            var elapsed = Mathf.Clamp01((now - _timerStart) / TimerSeconds);
            var minutes = elapsed * TimerMinutes;
            var done = elapsed >= 1f;
            var box = G.Panel(new Rect(460, 12, 330, 74), false);
            var clock = $"{Mathf.FloorToInt(minutes):00}:{Mathf.FloorToInt(minutes * 60f % 60f):00}";
            GUI.Label(new Rect(box.x, box.y - 4, box.width, 40), done ? "DONE  " + clock : ((string)_timer["label"] ?? "TIME") + "  " + clock, G.Heading);
            G.Fill(new Rect(box.x, box.y + 36, box.width, 10), new Color(1, 1, 1, 0.15f));
            G.Fill(new Rect(box.x, box.y + 36, box.width * elapsed, 10), done ? G.Green : G.Yellow);

            // The "can I stop?" moments. While one is up the clock holds.
            var prompts = _timer["prompts"] as JArray ?? new JArray();
            if (_asking == null && _prompt < prompts.Count && minutes >= ((float?)prompts[_prompt]["at"] ?? 99f))
            {
                _asking = (string)prompts[_prompt]["text"] ?? "";
                _askedAt = Time.time;
                ForgeGameAudio.Instance.Play("ui-tap", 0.8f);
            }
            if (_asking == null) return;
            var ask = G.Panel(new Rect(canvas.width / 2 - 340, canvas.height / 2 - 110, 560, 200), true);
            GUI.Label(new Rect(ask.x, ask.y, ask.width, 90), "\"" + _asking + "\"", new GUIStyle(G.Body) { wordWrap = true });
            if (G.Button(new Rect(ask.x, ask.yMax - 56, 260, 52), (string)_timer["keepLabel"] ?? "KEEP GOING", true)) Resume();
            if (G.Button(new Rect(ask.xMax - 260, ask.yMax - 56, 260, 52), (string)_timer["stopLabel"] ?? "STOP NOW", false))
            {
                Resume();
                var stop = _cards.FirstOrDefault(c => c.Id == (string)_timer["stop"]);
                if (stop != null) Do(stop);
                _timerStart = -1f;
            }
        }

        private float _askedAt;

        private void Resume()
        {
            _prompt++;
            _asking = null;
            // The clock didn't run while she was asking.
            _timerStart += Time.time - _askedAt;
        }

        private void Do(Card card)
        {
            var before = Session.Outcome;
            if (!Session.Act("do:" + card.Id)) return;
            var after = Session.Outcome;
            var audio = ForgeGameAudio.Instance;
            if (card.Trap)
            {
                _world?.PlayBeat(card.Id);
                _cards.Remove(card);
                Say((card.Critical ? "<b>That shortcut kills people.</b> " : "<b>Shortcut.</b> ") + card.Why, card.Critical ? G.Red : G.Yellow, 6f, card.Critical);
                return;
            }
            if (after.Mistakes > before.Mistakes)
            {
                if (!InPlay(card.Id))
                {
                    _cards.Remove(card);
                    Say("That doesn't apply to this machine today. Read the site condition.", G.Yellow, 4f);
                }
                else
                {
                    card.Shake = 1f;
                    Say(_inherited.Count > 0 && !_flagged.Any() && IsInheritedWrong(card.Id)
                        ? "The last shift did this one wrong. Flag it on the job list before you redo it."
                        : "Not yet. Something has to happen before this step.", G.Yellow, 3.5f);
                }
                return;
            }
            _cards.Remove(card);
            var existing = _done.FirstOrDefault(c => c.Id == card.Id);
            if (existing != null) _done.Remove(existing);
            _done.Add(card);
            var id = card.Id;
            _world?.PlayBeat(id);
            if (_timer != null && id == (string)_timer["step"]) { _timerStart = Time.time; _prompt = 0; }
            if (id.Contains("bleed") || id.Contains("accumulator")) audio.Play(ForgeGameAudio.Cue.Bleed, 0.8f);
            else if (id.Contains("lock") || id.Contains("tag")) audio.Play(ForgeGameAudio.Cue.Lock, 0.9f);
            else if (id.Contains("isolate") || id.Contains("valve")) audio.Play(ForgeGameAudio.Cue.Valve, 0.8f);
            if (_cards.All(c => c.Trap || !InPlay(c.Id))) Say("Every step is done. Sign off when you're sure.", G.Green, 4f);
        }

        private void Flag(Card card)
        {
            var before = Session.Outcome;
            if (!Session.Act("flag:" + card.Id)) return;
            var after = Session.Outcome;
            if (after.Mistakes > before.Mistakes)
            {
                Say("That step was done right. Only flag what's wrong.", G.Yellow, 3.5f);
                _inherited.Remove(card.Id);
                return;
            }
            _flagged.Add(card.Id);
            _done.Remove(card);
            _cards.Insert(0, card);
            ForgeGameAudio.Instance.Play(ForgeGameAudio.Cue.TagPlace, 0.8f);
            Say("Good catch. Now redo it properly.", G.Green, 3f);
        }

        private bool InPlay(string id)
        {
            var step = ((JArray)Session.Game["game"]["steps"]).FirstOrDefault(s => (string)s["id"] == id);
            var onlyWhen = (string)step?["onlyWhen"];
            return onlyWhen == null || onlyWhen == Session.Plan.Condition;
        }

        private bool IsInheritedWrong(string id)
        {
            var job = (Session.Game["game"]["inherited"] as JArray ?? new JArray()).FirstOrDefault(j => (string)j["id"] == Session.Plan.Inherited);
            return (string)job?["wrong"] == id;
        }

        protected override string ItemName(string id) =>
            id.StartsWith("flag:") ? "Flag the last shift's mistake: " + Label(id.Substring(5)) : Label(id);

        protected override string ItemLesson(string id, ItemVerdict verdict)
        {
            if (id.StartsWith("flag:")) return "A job someone else started isn't safe until you've checked their work.";
            var why = Why(id);
            if (verdict.Verdict == "partial") return "Done, but out of order. " + why;
            if (verdict.Verdict == "wrong") return "Shortcut taken. " + why;
            return why;
        }
    }
}
