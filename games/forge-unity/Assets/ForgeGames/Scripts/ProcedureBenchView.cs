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

        protected override string BriefingArt => "bench-bg";

        protected override string HowToPlay =>
            "Tap the steps in the order you'd really do them. Shortcuts are in the deck too: a deadly one fails the shift. " +
            "Read the site condition: every run is a little different, and some steps only apply on some days.";

        protected override string FinishLabel => "SIGN OFF";

        protected override void Prepare()
        {
            var config = Session.Config;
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
                }
            }
        }

        private string Label(string id) => _labels.TryGetValue(id, out var l) && !string.IsNullOrEmpty(l) ? l : id;
        private string Why(string id) => _why.TryGetValue(id, out var w) ? w : "";

        protected override string Intro()
        {
            var intro = (string)Session.Config["briefing"] ?? "";
            if (!string.IsNullOrEmpty(_conditionText)) intro += "\n\n<b>Today:</b> " + _conditionText;
            if (_inherited.Count > 0) intro += "\n\n<b>Handover:</b> the last shift started this job and left it. Check their work: flag the step they got wrong before you redo it.";
            return intro;
        }

        protected override void OnBegin() => ForgeGameAudio.Instance.Play(ForgeGameAudio.Cue.Whoosh, 0.6f);

        protected override void DrawPlay(Rect canvas)
        {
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

        private void Do(Card card)
        {
            var before = Session.Outcome;
            if (!Session.Act("do:" + card.Id)) return;
            var after = Session.Outcome;
            var audio = ForgeGameAudio.Instance;
            if (card.Trap)
            {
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
