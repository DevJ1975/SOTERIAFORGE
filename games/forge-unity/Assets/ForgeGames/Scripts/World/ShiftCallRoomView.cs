using System.Collections.Generic;
using Newtonsoft.Json.Linq;
using SoteriaForge.Core.Games;
using UnityEngine;
using G = SoteriaForge.Games.ForgeGameUi;

namespace SoteriaForge.Games
{
    /// <summary>
    /// Shift Call in a 3D room (HazCom Spill Bay 1). The run is a handful of short beats of
    /// plant life, in the order the seed shuffled them (Plan.Order). Each beat plays out in
    /// the room: the view sets the scene (layout beats `reset`, then `&lt;beat&gt;-setup`), then
    /// plays the beat's moments on its own clock (`&lt;beat&gt;-a`, `&lt;beat&gt;-b`: the puddle
    /// spreading, someone walking up). The learner hits STOP (or Space) the moment they see
    /// the problem, picks the call and bets 1 to 3 hard hats on it. A right call shows it
    /// carried out (`&lt;beat&gt;-done`) and Ray's lesson; a wrong one shows only the lesson.
    ///
    /// Why the clock matters: the rulebook gives one extra hat for a STOP inside the beat's
    /// stopWindow (ms after `start`), so spotting it early is rewarded, but a STOP before
    /// anything has happened earns nothing extra. Without a STOP the question comes up on
    /// its own at the beat's askAt, so nobody gets stuck watching.
    ///
    /// Actions: `start:beat`, `stop:beat`, `answer:beat:choice:hats` (docs/forge-games-rules.md).
    /// </summary>
    public sealed class ShiftCallRoomView : ForgeGameScreen
    {
        private enum Step { Intro, Watching, Asking, Answered }

        private sealed class Beat
        {
            public string Id, Name, Scene, Question, Lesson, Correct;
            public List<(string id, string text)> Choices = new List<(string, string)>();
            public List<(float at, string beat)> Moments = new List<(float, string)>();
            public float AskAt = 10f;
            public bool Critical;
        }

        private readonly Dictionary<string, Beat> _beats = new Dictionary<string, Beat>();
        private readonly List<string> _order = new List<string>();
        private ForgeWorld _world;
        private int _index;
        private Step _step;
        private float _startedAt;
        private int _nextMoment;
        private bool _stopped;
        private string _choice;
        private int _hats = 1;
        private bool _right;

        protected override bool ShowsWorld => _world != null;
        protected override string BriefingArt => "plant-bay";
        protected override string FinishLabel => "END SHIFT";

        protected override string HowToPlay =>
            "Each moment plays out in the room. Hit STOP (or the space bar) as soon as you see the problem, " +
            "then pick the call and bet 1 to 3 hard hats on it. Right calls win the hats, wrong ones lose them. " +
            "A wrong life-safety call fails the shift.";

        private Beat Current => _index < _order.Count && _beats.TryGetValue(_order[_index], out var b) ? b : null;

        protected override void Prepare()
        {
            _world = ForgeWorld.Current;
            foreach (JObject b in Session.Config["beats"] as JArray ?? new JArray())
            {
                var beat = new Beat
                {
                    Id = (string)b["id"],
                    Name = (string)b["name"] ?? (string)b["id"],
                    Scene = (string)b["scene"] ?? "",
                    Question = (string)b["question"] ?? "What's the call?",
                    Lesson = (string)b["lesson"] ?? "",
                    AskAt = ((float?)b["askAt"] ?? 10000f) / 1000f,
                };
                foreach (JObject c in b["choices"] as JArray ?? new JArray())
                    beat.Choices.Add(((string)c["id"], (string)c["text"]));
                foreach (JObject m in b["moments"] as JArray ?? new JArray())
                    beat.Moments.Add((((float?)m["at"] ?? 0f) / 1000f, (string)m["beat"]));
                _beats[beat.Id] = beat;
            }
            // The rulebook knows which choice is right and which beats are life-safety;
            // the view config only carries the words.
            foreach (JObject b in Session.Game["game"]?["beats"] as JArray ?? new JArray())
            {
                if (!_beats.TryGetValue((string)b["id"], out var beat)) continue;
                beat.Correct = (string)b["correct"];
                beat.Critical = (bool?)b["critical"] ?? false;
            }
            var plan = Session.Plan;
            if (plan != null && plan.Order.Count > 0) _order.AddRange(plan.Order);
            else _order.AddRange(_beats.Keys);
            _order.RemoveAll(id => !_beats.ContainsKey(id));
            SetScene();
        }

        protected override void OnBegin()
        {
            var voice = Session.Config["voice"] as JObject;
            ForgeGameAudio.Instance.Voice((string)voice?["intro"] ?? "ray-spill-intro");
            if (_world != null && !string.IsNullOrEmpty(_world.RoomTone)) ForgeGameAudio.Instance.Loop(_world.RoomTone, 0.3f);
        }

        protected override void OnEnded(GameOutcome outcome)
        {
            ForgeGameAudio.Instance.Loop(null);
            var voice = Session.Config["voice"] as JObject;
            var moment = outcome.Critical != null ? "critical" : outcome.Passed ? "pass" : "not-yet";
            ForgeGameAudio.Instance.Voice((string)voice?[moment] ?? "ray-spill-" + moment);
        }

        /// <summary>Put the room back to its start, then set up the current beat.</summary>
        private void SetScene()
        {
            var beat = Current;
            if (_world == null || beat == null) return;
            _world.PlayBeat("reset");
            _world.PlayBeat(beat.Id + "-setup");
            _step = Step.Intro;
            _stopped = false;
            _choice = null;
            _hats = 1;
        }

        private void Watch()
        {
            var beat = Current;
            if (beat == null || !Session.Act("start:" + beat.Id)) return;
            _startedAt = Time.time;
            _nextMoment = 0;
            _step = Step.Watching;
        }

        private void Stop()
        {
            var beat = Current;
            if (beat == null || _step != Step.Watching) return;
            if (Session.Act("stop:" + beat.Id))
            {
                _stopped = true;
                ForgeGameAudio.Instance.Play(ForgeGameAudio.Cue.Stop, 0.9f, false);
            }
            Ask();
        }

        /// <summary>Show the rest of the beat at once (so a quick STOP still sees the whole
        /// problem) and bring up the question.</summary>
        private void Ask()
        {
            var beat = Current;
            while (beat != null && _nextMoment < beat.Moments.Count) _world.PlayBeat(beat.Moments[_nextMoment++].beat);
            _step = Step.Asking;
        }

        private void Answer()
        {
            var beat = Current;
            if (beat == null || _choice == null) return;
            if (!Session.Act($"answer:{beat.Id}:{_choice}:{_hats}")) return;
            _right = _choice == beat.Correct;
            ForgeGameAudio.Instance.Play(ForgeGameAudio.Cue.Hats, 0.7f);
            if (_right) _world.PlayBeat(beat.Id + "-done");
            _step = Step.Answered;
        }

        private void Next()
        {
            _index++;
            if (_index >= _order.Count) { FinishRun(); return; }
            SetScene();
        }

        protected override void DrawPlay(Rect canvas)
        {
            var beat = Current;
            if (_world == null || beat == null)
            {
                G.Fill(canvas, G.Ink);
                GUI.Label(new Rect(240, 320, 800, 80), "The spill bay didn't load. Close the lesson and open it again.", G.Center);
                return;
            }
            // The beat's clock: moments play on time, and the question comes up on its own.
            if (_step == Step.Watching)
            {
                var t = Time.time - _startedAt;
                while (_nextMoment < beat.Moments.Count && t >= beat.Moments[_nextMoment].at)
                {
                    _world.PlayBeat(beat.Moments[_nextMoment++].beat);
                    ForgeGameAudio.Instance.Play(ForgeGameAudio.Cue.Whoosh, 0.35f);
                }
                if (t >= beat.AskAt) Ask();
            }
            var e = Event.current;
            if (e.type == EventType.KeyDown && e.keyCode == KeyCode.Space)
            {
                if (_step == Step.Watching) Stop();
                else if (_step == Step.Intro) Watch();
                e.Use();
            }

            var progress = $"MOMENT {_index + 1} OF {_order.Count}";
            switch (_step)
            {
                case Step.Intro:
                    {
                        var p = G.Panel(new Rect(240, G.H - 250, 800, 220), true);
                        GUI.Label(new Rect(p.x, p.y, p.width, 30), progress, G.Small);
                        GUI.Label(new Rect(p.x, p.y + 30, p.width, 110), beat.Scene, G.Body);
                        if (G.Button(new Rect(p.xMax - 240, p.yMax - 58, 240, 56), "WATCH")) Watch();
                        break;
                    }
                case Step.Watching:
                    {
                        GUI.Label(new Rect(24, 80, 800, 30), progress, G.Small);
                        var s = new Rect(G.W / 2f - 130, G.H - 130, 260, 96);
                        var pulse = 0.85f + 0.15f * Mathf.Sin(Time.time * 6f);
                        G.Fill(s, new Color(G.Red.r * pulse, G.Red.g, G.Red.b, 0.95f));
                        if (GUI.Button(s, GUIContent.none, GUIStyle.none)) Stop();
                        GUI.Label(s, "<b>STOP</b>", G.Big);
                        GUI.Label(new Rect(s.x - 100, s.yMax + 2, s.width + 200, 30), "or press the space bar", G.Center);
                        break;
                    }
                case Step.Asking: DrawQuestion(beat, progress); break;
                case Step.Answered: DrawAnswer(beat); break;
            }
        }

        private void DrawQuestion(Beat beat, string progress)
        {
            var p = G.Panel(new Rect(G.W - 620, 80, 600, 600), true);
            GUI.Label(new Rect(p.x, p.y, p.width, 28), progress + (_stopped ? "  ·  STOPPED" : ""), G.Small);
            var qh = G.Body.CalcHeight(new GUIContent(beat.Question), p.width);
            GUI.Label(new Rect(p.x, p.y + 30, p.width, qh), "<b>" + beat.Question + "</b>", G.Body);
            var y = p.y + 40 + qh;
            foreach (var (id, text) in beat.Choices)
            {
                var h = Mathf.Max(64f, G.Body.CalcHeight(new GUIContent(text), p.width - 40) + 20);
                var edge = _choice == id ? G.Orange : G.Muted;
                if (G.Card(new Rect(p.x, y, p.width, h), text, edge)) { _choice = id; ForgeGameAudio.Instance.Play(ForgeGameAudio.Cue.Tap, 0.5f); }
                y += h + 10;
            }
            GUI.Label(new Rect(p.x, p.yMax - 120, 200, 30), "BET HARD HATS", G.Small);
            for (var n = 1; n <= 3; n++)
            {
                if (G.Button(new Rect(p.x + (n - 1) * 70, p.yMax - 88, 60, 56), n.ToString(), _hats == n)) _hats = n;
            }
            if (G.Button(new Rect(p.xMax - 260, p.yMax - 88, 260, 56), "MAKE THE CALL", true, _choice != null)) Answer();
        }

        private void DrawAnswer(Beat beat)
        {
            var p = G.Panel(new Rect(G.W - 620, 80, 600, 600), true);
            var color = _right ? G.Green : G.Red;
            var head = _right ? $"RIGHT CALL  +{_hats} HATS" : beat.Critical ? "LIFE-SAFETY CALL MISSED" : $"NOT THE CALL  -{_hats} HATS";
            G.Fill(new Rect(p.x - 4, p.y, 6, 40), color);
            GUI.Label(new Rect(p.x + 12, p.y, p.width, 40), head, G.Heading);
            var right = beat.Choices.Find(c => c.id == beat.Correct).text ?? "";
            var y = p.y + 54;
            if (!_right)
            {
                var rh = G.Body.CalcHeight(new GUIContent("The call: " + right), p.width);
                GUI.Label(new Rect(p.x, y, p.width, rh), "<b>The call:</b> " + right, G.Body);
                y += rh + 12;
            }
            GUI.Label(new Rect(p.x, y, p.width, p.yMax - y - 80), beat.Lesson, G.Body);
            var last = _index + 1 >= _order.Count;
            if (G.Button(new Rect(p.xMax - 260, p.yMax - 64, 260, 58), last ? "END SHIFT" : "NEXT")) Next();
        }

        protected override string ItemName(string id) => _beats.TryGetValue(id, out var b) ? b.Name : id;

        protected override string ItemLesson(string id, ItemVerdict verdict)
        {
            if (!_beats.TryGetValue(id, out var b)) return "";
            if (verdict.Verdict == "correct") return b.Lesson;
            var right = b.Choices.Find(c => c.id == b.Correct).text ?? "";
            return $"The call: {right}. {b.Lesson}";
        }
    }
}
