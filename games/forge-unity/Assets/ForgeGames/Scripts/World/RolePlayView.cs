using System.Collections.Generic;
using Newtonsoft.Json.Linq;
using SoteriaForge.Core.Games;
using UnityEngine;
using G = SoteriaForge.Games.ForgeGameUi;

namespace SoteriaForge.Games
{
    /// <summary>
    /// "Your Call" role-play episodes (Construction Focus Four, First Week): the learner is
    /// a person on the site, people talk to them, and they answer by picking up a photo of
    /// what they would do and dropping it on YOUR CALL.
    ///
    /// Jay's rule shapes every part of this screen: some of our learners can't read or
    /// write well. So:
    /// - Nobody has to read to play. Every line is spoken (the cast and Coach Ray), and the
    ///   words on screen are captions for people who can't hear it. CC hides them.
    /// - Answers are photos, not sentences. The label under a photo is 1 to 4 words and is
    ///   only there to back the picture up.
    /// - Feedback is a picture too: the photo you chose with a big tick or cross, and the
    ///   right photo beside it when you got it wrong, while Ray says why.
    /// - A speaker button replays the line, as often as the learner likes. Hearing it twice
    ///   is how a lot of people learn on a real site.
    ///
    /// The rules are the ordered Shift Call (docs/forge-games-rules.md): beats play in
    /// story order and a beat with `after` only plays on the path that leads to it, so the
    /// story branches while the answer key doesn't. A wrong life-safety call doesn't stop
    /// the episode: its consequence plays out first (a near miss, never an injury), and the
    /// run fails at the end. There is no hard-hat bet here (it is one more thing to read),
    /// so every answer logs a wager of 1.
    ///
    /// Actions: `start:beat`, `answer:beat:choice:1`. The view config ("mode": "roleplay")
    /// carries the words, voices and pictures; the game file carries the answer key.
    /// </summary>
    public sealed class RolePlayView : ForgeGameScreen
    {
        private enum Step { Talking, Choosing, Placed, Reacting }

        private sealed class Choice
        {
            public string Id, Label, Picture, Feedback, SayWho, SayVoice, SayText;
        }

        private sealed class Beat
        {
            public string Id, Name, Speaker, Line, Voice, Set, RuleVoice, RuleText, Correct;
            public bool Critical;
            public readonly List<Choice> Choices = new List<Choice>();
        }

        private sealed class Person
        {
            public string Name, Role, Picture, Art;
        }

        /// <summary>One spoken line with its caption, waiting its turn on the voice channel.</summary>
        private struct Line
        {
            public string Who, Voice, Caption;
        }

        private readonly Dictionary<string, Beat> _beats = new Dictionary<string, Beat>();
        private readonly Dictionary<string, Person> _cast = new Dictionary<string, Person>();
        private readonly Dictionary<string, string> _answered = new Dictionary<string, string>();
        private readonly List<string> _order = new List<string>();
        private readonly Queue<Line> _lines = new Queue<Line>();
        private JObject _rules;
        private JObject _voice;
        private JObject _captionsFor;  // captions for Ray's fixed lines (intro, right, wrong), from config "voiceText"
        private ForgeWorld _world;
        private string _you = "dani";
        private string _reset = "fw-reset";
        private int _index = -1;
        private Step _step;
        private Line _speaking;
        private float _lineEnds;     // when the current line is over (its clip, or a caption's reading time)
        private bool _captions = true;
        private bool _right;
        private string _placed;      // the card sitting on YOUR CALL, waiting for the tick
        private string _dragging;    // the card under the finger
        private Vector2 _dragAt, _dragGrab;
        private float _react;        // time the answer went in, for the speaker's reaction
        private Rect _zone;

        protected override bool ShowsWorld => _world != null;
        protected override string BriefingArt => "plant-bay";
        protected override string FinishLabel => "END SHIFT";

        // Kept short on purpose: Ray says it aloud on the first beat as well.
        protected override string HowToPlay =>
            "Listen. Then drag the photo of what you would do onto YOUR CALL, or tap it. " +
            "Press the speaker to hear a line again.";

        private Beat Current => _index >= 0 && _index < _order.Count && _beats.TryGetValue(_order[_index], out var b) ? b : null;

        // ------------------------------------------------------------------ setup

        protected override void Prepare()
        {
            _world = ForgeWorld.Current;
            var config = Session.Config;
            _voice = config["voice"] as JObject ?? new JObject();
            _captionsFor = config["voiceText"] as JObject ?? new JObject();
            _you = (string)config["you"] ?? _you;
            _reset = (string)config["reset"] ?? _reset;
            foreach (var p in config["cast"] as JObject ?? new JObject())
            {
                var c = p.Value as JObject ?? new JObject();
                _cast[p.Key] = new Person
                {
                    Name = (string)c["name"] ?? p.Key,
                    Role = (string)c["role"] ?? "",
                    Picture = (string)c["picture"],
                    Art = (string)c["art"],
                };
            }
            foreach (JObject b in config["beats"] as JArray ?? new JArray())
            {
                var rule = b["rule"] as JObject ?? new JObject();
                var beat = new Beat
                {
                    Id = (string)b["id"],
                    Name = (string)b["name"] ?? (string)b["id"],
                    Speaker = (string)b["speaker"] ?? "ray",
                    Line = (string)b["line"] ?? "",
                    Voice = (string)b["voice"],
                    Set = (string)b["set"] ?? (string)b["id"],
                    RuleVoice = (string)rule["voice"],
                    RuleText = (string)rule["text"] ?? "",
                };
                foreach (JObject c in b["choices"] as JArray ?? new JArray())
                {
                    var say = c["say"] as JObject;
                    beat.Choices.Add(new Choice
                    {
                        Id = (string)c["id"],
                        Label = (string)c["label"] ?? (string)c["id"],
                        Picture = (string)c["picture"],
                        Feedback = (string)c["feedback"] ?? "",
                        SayWho = (string)say?["who"],
                        SayVoice = (string)say?["voice"],
                        SayText = (string)say?["text"],
                    });
                }
                _beats[beat.Id] = beat;
            }
            // The answer key and the life-safety flags live in the game file, not the view.
            _rules = Session.Game["game"] as JObject ?? new JObject();
            foreach (JObject b in _rules["beats"] as JArray ?? new JArray())
            {
                if (!_beats.TryGetValue((string)b["id"], out var beat)) continue;
                beat.Correct = (string)b["correct"];
                beat.Critical = (bool?)b["critical"] ?? false;
            }
            // Story order from the plan (an ordered game isn't shuffled). Which of these
            // beats actually play is decided as the learner answers (Advance).
            var plan = Session.Plan;
            if (plan != null && plan.Order.Count > 0) _order.AddRange(plan.Order);
            else _order.AddRange(_beats.Keys);
            _order.RemoveAll(id => !_beats.ContainsKey(id));
            if (_world != null) _world.PlayBeat(_reset);
        }

        protected override void OnBegin()
        {
            if (_world != null && !string.IsNullOrEmpty(_world.RoomTone)) ForgeGameAudio.Instance.Loop(_world.RoomTone, 0.3f);
            // Ray's intro is the briefing, spoken, so it queues ahead of the first beat.
            Say("ray", (string)_voice["intro"], (string)_captionsFor["intro"] ?? "");
            Advance();
        }

        protected override void OnEnded(GameOutcome outcome)
        {
            ForgeGameAudio.Instance.Loop(null);
            _lines.Clear();
            var moment = outcome.Critical != null ? "critical" : outcome.Passed ? "pass" : "not-yet";
            ForgeGameAudio.Instance.Voice((string)_voice[moment]);
        }

        // ------------------------------------------------------------------ the story

        /// <summary>
        /// Move to the next beat on the learner's path. A beat whose `after` gate isn't met
        /// (the learner didn't make the choice that leads there) is passed over: the rules
        /// skip it too, so it isn't scored.
        /// </summary>
        private void Advance()
        {
            while (true)
            {
                _index++;
                if (_index >= _order.Count) { FinishRun(); return; }
                if (ForgeGame.BeatLive(_rules, _order[_index], _answered) == true) break;
            }
            var beat = Current;
            if (_world != null)
            {
                _world.PlayBeat(_reset);
                _world.PlayBeat(beat.Set);
            }
            Session.Act("start:" + beat.Id);
            _placed = null;
            _dragging = null;
            _step = Step.Talking;
            Say(beat.Speaker, beat.Voice, beat.Line);
        }

        private void Commit(string choiceId)
        {
            var beat = Current;
            if (beat == null || _step == Step.Reacting) return;
            if (!Session.Act($"answer:{beat.Id}:{choiceId}:1")) return;
            _answered[beat.Id] = choiceId;
            _right = choiceId == beat.Correct;
            _placed = choiceId;
            _dragging = null;
            _react = Time.time;
            _step = Step.Reacting;
            var choice = beat.Choices.Find(c => c.Id == choiceId);
            _lines.Clear();
            ForgeGameAudio.Instance.Voice(null);
            _speaking = default;
            // The speaker reacts first (a nod or a head shake, about a second), then the
            // voices: Dani says her line when she makes the right call (she's the one
            // speaking up), then Ray, a short "good call" or "not that one" so the learner
            // knows at once, then why. The choice's own feedback, with its rule number,
            // stays on screen beside the photos, so a right and a wrong pick never read
            // the same.
            _lineEnds = Time.time + 1.2f;
            if (_right && !string.IsNullOrEmpty(choice?.SayVoice)) Say(choice.SayWho ?? _you, choice.SayVoice, choice.SayText);
            var key = _right ? "right" : "wrong";
            Say("ray", (string)_voice[key], (string)_captionsFor[key] ?? "");
            Say("ray", beat.RuleVoice, beat.RuleText);
        }

        // ------------------------------------------------------------------ voices

        private void Say(string who, string voice, string caption)
        {
            if (string.IsNullOrEmpty(voice) && string.IsNullOrEmpty(caption)) return;
            _lines.Enqueue(new Line { Who = who, Voice = voice, Caption = caption ?? "" });
        }

        /// <summary>One line at a time on the voice channel: the next starts when the last
        /// one ends, so two people never talk over each other.</summary>
        private void PumpLines()
        {
            if (!LineOver || _lines.Count == 0) return;
            var audio = ForgeGameAudio.Instance;
            _speaking = _lines.Dequeue();
            if (!string.IsNullOrEmpty(_speaking.Voice)) audio.Voice(_speaking.Voice);
            // A line whose clip is missing still holds its caption long enough to read.
            _lineEnds = Time.time + (audio.VoiceLeft > 0.05f ? 0.3f : 2.5f);
        }

        private bool LineOver => Time.time >= _lineEnds && ForgeGameAudio.Instance.VoiceLeft <= 0.05f;

        private bool Quiet => _lines.Count == 0 && LineOver;

        // ------------------------------------------------------------------ drawing

        protected override void DrawPlay(Rect canvas)
        {
            var beat = Current;
            if (beat == null)
            {
                if (_world == null) G.Fill(canvas, G.Ink);
                return;
            }
            PumpLines();
            // The cards come up once the speaker has finished, so the learner hears the
            // whole situation before deciding. Tapping the scene skips the wait.
            if (_step == Step.Talking && Quiet) _step = Step.Choosing;

            DrawSpeaker(canvas, beat);
            DrawCaption(canvas);
            DrawProgress(canvas);
            if (_step == Step.Choosing || _step == Step.Placed) DrawChoices(canvas, beat);
            if (_step == Step.Reacting) DrawReaction(canvas, beat);
            DrawControls(canvas, beat);
            Keys(beat);
        }

        private Texture2D Picture(string name)
        {
            if (string.IsNullOrEmpty(name)) return null;
            var tex = _world != null ? _world.PictureNamed(name) : null;
            return tex != null ? tex : G.ArtTexture(name);
        }

        private Texture2D Portrait(string who)
        {
            if (who == null || !_cast.TryGetValue(who, out var p)) return G.ArtTexture("coach-ray");
            return Picture(p.Picture) ?? G.ArtTexture(p.Art ?? "coach-ray");
        }

        /// <summary>
        /// The person talking, as a big cut-out on the left with their name and role. When
        /// the learner answers, the speaker reacts: a nod (a small bob) for a right call, a
        /// head shake (a small sway) and a red edge for a wrong one. People read faces
        /// before words, so the reaction is the first feedback they get.
        /// </summary>
        private void DrawSpeaker(Rect canvas, Beat beat)
        {
            // Whoever is talking is on screen; between lines, and while the speaker reacts
            // to the answer, it's the person who asked.
            var reacting = _step == Step.Reacting && Time.time - _react < 1.2f;
            var who = !reacting && !LineOver && !string.IsNullOrEmpty(_speaking.Who) ? _speaking.Who : beat.Speaker;
            var box = new Rect(24, 90, 300, 470);
            var offset = Vector2.zero;
            if (_step == Step.Reacting && who == beat.Speaker)
            {
                var t = Time.time - _react;
                if (t < 1.2f)
                {
                    offset = _right
                        ? new Vector2(0, Mathf.Sin(t * 14f) * 8f * (1.2f - t))
                        : new Vector2(Mathf.Sin(t * 18f) * 10f * (1.2f - t), 0);
                }
            }
            var talking = !LineOver;
            // A soft glow behind whoever is speaking, so it's clear who said the line.
            if (talking) G.Fill(new Rect(box.x - 6, box.y + box.height - 40, box.width + 12, 46), new Color(G.Yellow.r, G.Yellow.g, G.Yellow.b, 0.25f));
            var tex = Portrait(who);
            if (tex != null) GUI.DrawTexture(new Rect(box.x + offset.x, box.y + offset.y, box.width, box.height), tex, ScaleMode.ScaleToFit);
            if (_step == Step.Reacting && who == beat.Speaker && Time.time - _react < 1.5f)
                G.Fill(new Rect(box.x, box.yMax + 2, box.width, 6), _right ? G.Green : G.Red);
            if (_cast.TryGetValue(who ?? "", out var p))
            {
                var tag = new Rect(box.x, box.yMax + 10, box.width, 52);
                G.Fill(tag, new Color(0.05f, 0.06f, 0.07f, 0.88f));
                GUI.Label(new Rect(tag.x + 12, tag.y + 2, tag.width - 24, 30), "<b>" + p.Name + "</b>", G.Heading);
                GUI.Label(new Rect(tag.x + 12, tag.y + 28, tag.width - 24, 24), p.Role, G.Small);
            }
        }

        /// <summary>Captions: what is being said right now, nothing more.</summary>
        private void DrawCaption(Rect canvas)
        {
            if (!_captions || LineOver || string.IsNullOrEmpty(_speaking.Caption)) return;
            var r = new Rect(340, 76, 600, 0);
            var text = _speaking.Caption;
            r.height = G.Body.CalcHeight(new GUIContent(text), r.width - 36) + 20;
            G.Fill(r, new Color(0.03f, 0.03f, 0.04f, 0.82f));
            GUI.Label(new Rect(r.x + 18, r.y + 10, r.width - 36, r.height - 20), text, G.Body);
        }

        /// <summary>A dot per call made, green or red: progress without numbers to read.</summary>
        private void DrawProgress(Rect canvas)
        {
            var x = G.W - 40f;
            foreach (var id in _order)
            {
                if (!_answered.TryGetValue(id, out var chose)) continue;
                var ok = _beats.TryGetValue(id, out var b) && chose == b.Correct;
                G.Lamp(new Vector2(x, 90), 9, ok ? G.Green : G.Red);
                x -= 26;
            }
        }

        /// <summary>
        /// The photo cards along the bottom and the YOUR CALL drop zone on the right. A card
        /// can be dragged onto the zone (that commits it: a drag is a deliberate act), or
        /// tapped (it jumps onto the zone and waits for the big tick, so a stray tap on a
        /// phone never answers by accident).
        /// </summary>
        private void DrawChoices(Rect canvas, Beat beat)
        {
            _zone = new Rect(G.W - 330, 300, 300, 300);
            var hot = _dragging != null && _zone.Contains(_dragAt);
            G.Fill(_zone, new Color(0.05f, 0.06f, 0.07f, hot ? 0.95f : 0.75f));
            var edge = hot ? G.Green : G.Yellow;
            G.Fill(new Rect(_zone.x, _zone.y, _zone.width, 5), edge);
            G.Fill(new Rect(_zone.x, _zone.yMax - 5, _zone.width, 5), edge);
            G.Fill(new Rect(_zone.x, _zone.y, 5, _zone.height), edge);
            G.Fill(new Rect(_zone.xMax - 5, _zone.y, 5, _zone.height), edge);
            var you = Portrait(_you);
            if (_placed == null && you != null)
            {
                var old = GUI.color;
                GUI.color = new Color(1, 1, 1, 0.35f);
                GUI.DrawTexture(new Rect(_zone.x + 20, _zone.y + 20, _zone.width - 40, _zone.height - 70), you, ScaleMode.ScaleToFit);
                GUI.color = old;
            }
            GUI.Label(new Rect(_zone.x, _zone.yMax - 48, _zone.width, 40), "<b>YOUR CALL</b>", G.Center);

            var n = beat.Choices.Count;
            var w = Mathf.Min(300f, (G.W - 400f - 20f * (n - 1)) / Mathf.Max(1, n));
            var x0 = 360f;
            for (var i = 0; i < n; i++)
            {
                var c = beat.Choices[i];
                var home = new Rect(x0 + i * (w + 20), G.H - 300, w, 270);
                if (c.Id == _dragging) continue;
                if (c.Id == _placed) { DrawCard(Inset(_zone, 16), c, G.Orange); continue; }
                DrawCard(home, c, G.Muted);
                Press(home, c.Id);
            }
            if (_dragging != null)
            {
                var c = beat.Choices.Find(x => x.Id == _dragging);
                var r = new Rect(_dragAt.x - _dragGrab.x, _dragAt.y - _dragGrab.y, w, 270);
                if (c != null) DrawCard(r, c, G.Yellow);
            }
            if (_placed != null)
            {
                // The big tick confirms; the cross puts the card back. Icons, not words.
                var tick = new Rect(_zone.x + 20, _zone.yMax + 14, 160, 70);
                var back = new Rect(_zone.x + 196, _zone.yMax + 14, 84, 70);
                G.Fill(tick, G.Green);
                if (GUI.Button(tick, "<b>✓</b>", G.Big)) Commit(_placed);
                G.Fill(back, new Color(0.36f, 0.38f, 0.41f));
                if (GUI.Button(back, "<b>X</b>", G.Big)) { _placed = null; _step = Step.Choosing; }
            }
            Drag();
        }

        private static Rect Inset(Rect r, float by) => new Rect(r.x + by, r.y + by, r.width - by * 2, r.height - by * 2 - 40);

        private void DrawCard(Rect r, Choice c, Color edge)
        {
            G.Fill(new Rect(r.x + 4, r.y + 6, r.width, r.height), new Color(0, 0, 0, 0.45f));
            G.Fill(r, G.Paper);
            G.Fill(new Rect(r.x, r.y, r.width, 6), edge);
            var tex = Picture(c.Picture);
            var label = new Rect(r.x + 8, r.yMax - 46, r.width - 16, 40);
            if (tex != null) GUI.DrawTexture(new Rect(r.x + 10, r.y + 14, r.width - 20, label.y - r.y - 18), tex, ScaleMode.ScaleToFit);
            G.Fill(label, G.Ink);
            GUI.Label(label, "<b>" + c.Label + "</b>", G.Center);
        }

        // ------------------------------------------------------------------ input

        /// <summary>Press on a card: start a drag. Release without much movement: a tap.</summary>
        private void Press(Rect home, string id)
        {
            var e = Event.current;
            if (e.type == EventType.MouseDown && home.Contains(e.mousePosition) && _dragging == null)
            {
                _dragging = id;
                _dragAt = e.mousePosition;
                _dragGrab = e.mousePosition - home.position;
                _pressAt = e.mousePosition;
                ForgeGameAudio.Instance.Play(ForgeGameAudio.Cue.Tap, 0.5f);
                e.Use();
            }
        }

        private Vector2 _pressAt;

        private void Drag()
        {
            if (_dragging == null) return;
            var e = Event.current;
            if (e.type == EventType.MouseDrag) { _dragAt = e.mousePosition; e.Use(); }
            else if (e.type == EventType.MouseUp)
            {
                var id = _dragging;
                _dragging = null;
                var tapped = (e.mousePosition - _pressAt).magnitude < 12f;
                if (tapped)
                {
                    _placed = id;
                    _step = Step.Placed;
                    ForgeGameAudio.Instance.Play(ForgeGameAudio.Cue.Whoosh, 0.4f);
                }
                else if (_zone.Contains(e.mousePosition)) Commit(id);
                e.Use();
            }
        }

        private void Keys(Beat beat)
        {
            var e = Event.current;
            if (e.type != EventType.KeyDown) return;
            // Keyboard play for people who can't drag: 1-9 picks a card, Enter confirms,
            // R repeats the line, C toggles captions.
            if (_step == Step.Choosing || _step == Step.Placed)
            {
                var n = e.keyCode - KeyCode.Alpha1;
                if (n >= 0 && n < beat.Choices.Count) { _placed = beat.Choices[n].Id; _step = Step.Placed; e.Use(); }
                else if ((e.keyCode == KeyCode.Return || e.keyCode == KeyCode.KeypadEnter) && _placed != null) { Commit(_placed); e.Use(); }
            }
            else if (_step == Step.Reacting && Quiet && (e.keyCode == KeyCode.Return || e.keyCode == KeyCode.Space)) { Advance(); e.Use(); }
            if (e.keyCode == KeyCode.R) { Replay(beat); e.Use(); }
            else if (e.keyCode == KeyCode.C) { _captions = !_captions; e.Use(); }
        }

        private void Replay(Beat beat)
        {
            if (_step == Step.Reacting) return;
            _lines.Clear();
            ForgeGameAudio.Instance.Voice(null);
            _speaking = default;
            Say(beat.Speaker, beat.Voice, beat.Line);
        }

        /// <summary>
        /// After an answer: the chosen photo with a big tick or cross, and for a wrong
        /// call the right photo beside it, while Ray explains. NEXT is an arrow.
        /// </summary>
        private void DrawReaction(Rect canvas, Beat beat)
        {
            var chose = beat.Choices.Find(c => c.Id == _placed);
            var right = beat.Choices.Find(c => c.Id == beat.Correct);
            var r = new Rect(360, G.H - 320, 300, 280);
            if (chose != null)
            {
                DrawCard(r, chose, _right ? G.Green : G.Red);
                Mark(r, _right);
            }
            if (!_right && right != null)
            {
                var rr = new Rect(r.xMax + 40, r.y, 300, 280);
                DrawCard(rr, right, G.Green);
                Mark(rr, true);
                if (beat.Critical)
                {
                    // Life-safety calls are announced in the briefing; flag one here too,
                    // with the red band people know from DANGER signs.
                    var band = new Rect(r.x, r.y - 44, rr.xMax - r.x, 36);
                    G.Fill(band, G.Red);
                    GUI.Label(band, "<b>LIFE-SAFETY</b>", G.Center);
                }
            }
            // The choice's own "why", with its rule number. Ray has just said the gist.
            if (chose != null && _captions)
            {
                var f = new Rect(r.x, r.y - 150 - (beat.Critical && !_right ? 44 : 0), 640, 0);
                f.height = G.Small.CalcHeight(new GUIContent(chose.Feedback), f.width - 28) + 20;
                f.y = r.y - f.height - 14 - (beat.Critical && !_right ? 44 : 0);
                G.Fill(f, new Color(0.03f, 0.03f, 0.04f, 0.85f));
                G.Fill(new Rect(f.x, f.y, 6, f.height), _right ? G.Green : G.Red);
                GUI.Label(new Rect(f.x + 18, f.y + 10, f.width - 28, f.height - 20), chose.Feedback, G.Small);
            }
            // NEXT is an arrow-ish ">>" so it needs no reading; it wakes up once Ray is done
            // (or after a few seconds, for anyone with the sound off).
            var next = new Rect(G.W - 230, G.H - 110, 200, 80);
            var ready = Quiet || Time.time - _react > 4f;
            if (G.Button(next, ">>", true, ready)) Advance();
        }

        private static void Mark(Rect card, bool ok)
        {
            var m = new Rect(card.xMax - 70, card.y - 20, 80, 80);
            G.Fill(m, ok ? G.Green : G.Red);
            GUI.Label(m, ok ? "<b>✓</b>" : "<b>X</b>", G.Big);
        }

        /// <summary>Speaker (hear it again) and CC (captions on or off), top left.</summary>
        private void DrawControls(Rect canvas, Beat beat)
        {
            var hear = new Rect(24, G.H - 92, 80, 70);
            if (_step != Step.Reacting)
            {
                if (G.Button(hear, "", false)) Replay(beat);
                Speaker(hear);
            }
            var cc = new Rect(116, G.H - 92, 80, 70);
            if (G.Button(cc, "CC", _captions)) _captions = !_captions;
            // Tap the scene while someone is still talking to bring the cards up now.
            var e = Event.current;
            if (_step == Step.Talking && e.type == EventType.MouseUp && e.mousePosition.y > 64 && !hear.Contains(e.mousePosition) && !cc.Contains(e.mousePosition))
            {
                _step = Step.Choosing;
                e.Use();
            }
        }

        /// <summary>A loudspeaker drawn from boxes (a cone and three sound bars), so the
        /// button needs no word and no emoji the font may not have.</summary>
        private static void Speaker(Rect r)
        {
            var c = G.Paper;
            var cx = r.x + 18;
            var cy = r.center.y;
            G.Fill(new Rect(cx, cy - 8, 10, 16), c);
            for (var i = 0; i < 6; i++) G.Fill(new Rect(cx + 10 + i * 2, cy - 8 - i * 2, 2, 16 + i * 4), c);
            for (var i = 0; i < 3; i++) G.Fill(new Rect(cx + 30 + i * 8, cy - 6 - i * 5, 3, 12 + i * 10), c);
        }

        // ------------------------------------------------------------------ debrief

        protected override string ItemName(string id) => _beats.TryGetValue(id, out var b) ? b.Name : id;

        protected override string ItemLesson(string id, ItemVerdict verdict)
        {
            if (!_beats.TryGetValue(id, out var b)) return "";
            var chose = b.Choices.Find(c => c.Id == verdict.Chose);
            if (chose != null) return chose.Feedback;
            var right = b.Choices.Find(c => c.Id == b.Correct);
            return right != null ? $"The call: {right.Label}. {right.Feedback}" : b.RuleText;
        }
    }
}
