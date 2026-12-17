using System.Collections.Generic;
using System.Linq;
using Newtonsoft.Json.Linq;
using SoteriaForge.Core.Games;
using UnityEngine;
using G = SoteriaForge.Games.ForgeGameUi;

namespace SoteriaForge.Games
{
    /// <summary>
    /// Procedure Bench played with your hands in a 3D room (first use: Lockout Breakout,
    /// the L7 case-packer bay). Same rulebook, same actions and same score as the card
    /// deck in <see cref="ProcedureBenchView"/>: only the way a step is picked changes.
    /// Instead of tapping a card that says "Open the main disconnect", the learner walks
    /// to the disconnect, taps it, and chooses OFF from a small picture menu. The
    /// shortcuts people really take sit in the same menus (the operator's lock, a tag
    /// with no lock, reaching under the raised elevator), so the learner meets each one
    /// at the device where it would really tempt them.
    ///
    /// Why a separate screen and not a mode of the bench: the bench is a list on a desk;
    /// this is looking, walking and touching (stands, lean-in close-ups, a hover ring),
    /// the same hands as <see cref="StoreroomHuntView"/>. Scoring stays in the session
    /// (forge-sim on the server, the C# mirror here): nothing in this file decides a
    /// point, so a run here and a run on the card deck are graded identically.
    ///
    /// The view says which device offers which choice (config.devices):
    ///   { "spot": "disconnect", "label": "Main disconnect",
    ///     "choices": [ { "id": "isolate-electric", "short": "Turn it OFF", "icon": "off" } ] }
    /// Every step and shortcut id in the rulebook appears at one device. The room's beats
    /// (layout "beats", keyed by the same ids) show what each choice does.
    ///
    /// Low-literacy and access rules (Jay, 2026-12-16): choices are pictures with one to
    /// four words, numbered for the keyboard; a LIST VIEW plays the whole run as plain
    /// cards for keyboard, switch and screen-reader players; nothing is timed.
    /// Keyboard: arrows change stand, Tab goes to the next device you can see, 1-9 picks,
    /// Esc steps back, L toggles the list view (Up/Down and Enter inside it).
    ///
    /// Actions: `do:step`, `do:trap`, `flag:step` (docs/forge-games-rules.md).
    /// </summary>
    public sealed class ProcedureHandsView : ForgeGameScreen
    {
        private sealed class Choice
        {
            public string Id, Short, Icon, Voice;
            public bool Trap, Critical, Used;
            public float Shake;
        }

        private sealed class Device
        {
            public string Id, Label;
            public ForgeSpot3D Place;
            public readonly List<Choice> Choices = new List<Choice>();
            public IEnumerable<Choice> Open => Choices.Where(c => !c.Used);
        }

        private readonly List<Device> _devices = new List<Device>();
        private readonly List<string> _done = new List<string>();
        private readonly HashSet<string> _flagged = new HashSet<string>();
        private readonly Dictionary<string, string> _labels = new Dictionary<string, string>();
        private readonly Dictionary<string, string> _why = new Dictionary<string, string>();
        private readonly HashSet<string> _traps = new HashSet<string>();
        private readonly HashSet<string> _critical = new HashSet<string>();
        private List<string> _inherited = new List<string>();
        private string _conditionText = "";

        private ForgeWorld _world;
        private ForgeCameraRig _rig;
        private Device _open, _hover;
        private bool _list;
        private int _listSel;
        private Vector2 _down, _listScroll, _jobScroll;
        private bool _dragging;
        private Rect _panel, _standBar, _jobPanel, _listButton;

        protected override bool ShowsWorld => !_list;
        protected override string BriefingArt => "bench-bg";
        protected override string FinishLabel => "SIGN OFF";

        protected override string HowToPlay =>
            "Walk the machine and do the job with your own hands: tap a device to lean in, then pick what you do there. " +
            "Shortcuts are on offer too, just like on a real shift: a deadly one fails the run. Order matters. " +
            "Sign off when the machine is at zero energy. LIST VIEW plays the same job as a list. " +
            "Keyboard: arrows change where you stand, Tab to the next device, 1-9 to pick, Esc to step back, L for the list.";

        protected override void Prepare()
        {
            _world = ForgeWorld.Current;
            _rig = _world != null ? _world.Rig : null;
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
            foreach (JObject trap in game["traps"] as JArray ?? new JArray())
            {
                _traps.Add((string)trap["id"]);
                if ((bool?)trap["critical"] ?? false) _critical.Add((string)trap["id"]);
            }
            foreach (JObject step in (JArray)game["steps"])
                if ((bool?)step["critical"] ?? false) _critical.Add((string)step["id"]);

            foreach (JObject d in config["devices"] as JArray ?? new JArray())
            {
                var device = new Device
                {
                    Id = (string)d["spot"],
                    Label = (string)d["label"] ?? (string)d["spot"],
                    Place = _world != null ? _world.Spot((string)d["spot"]) : null,
                };
                foreach (JObject c in d["choices"] as JArray ?? new JArray())
                {
                    var id = (string)c["id"];
                    device.Choices.Add(new Choice
                    {
                        Id = id,
                        Short = (string)c["short"] ?? Label(id),
                        Icon = (string)c["icon"],
                        Voice = (string)c["voice"],
                        Trap = _traps.Contains(id),
                        Critical = _critical.Contains(id),
                    });
                }
                // Shuffle each menu per run so the safe choice isn't always first.
                var shuffle = new System.Random();
                var mixed = device.Choices.OrderBy(_ => shuffle.Next()).ToList();
                device.Choices.Clear();
                device.Choices.AddRange(mixed);
                _devices.Add(device);
            }

            var plan = Session.Plan;
            if (plan.Condition != null)
            {
                var fault = (config["faults"] as JArray ?? new JArray()).FirstOrDefault(f => (string)f["id"] == plan.Condition);
                _conditionText = (string)fault?["briefing"] ?? "";
                // Set the room up for today (the accumulator gauge reads 900, the second feed glows).
                _world?.PlayBeat("condition:" + plan.Condition);
            }
            if (plan.Inherited != null)
            {
                // A job the last shift left half done, one step wrong: it shows as done in the
                // room and on the job list, and the learner has to flag the wrong one.
                var job = (game["inherited"] as JArray ?? new JArray()).FirstOrDefault(j => (string)j["id"] == plan.Inherited);
                _inherited = (job?["done"] as JArray ?? new JArray()).Select(x => (string)x).ToList();
                var wrong = (string)job?["wrong"];
                if (wrong != null && !_inherited.Contains(wrong)) _inherited.Add(wrong);
                var steps = ((JArray)game["steps"]).Select(x => (string)x["id"]).ToList();
                _inherited = _inherited.OrderBy(id => steps.IndexOf(id)).ToList();
                foreach (var id in _inherited)
                {
                    _done.Add(id);
                    var choice = FindChoice(id);
                    if (choice != null) choice.Used = true;
                    _world?.PlayBeat(id);
                }
            }
            if (_rig != null && _world.Stands.Count > 0) _rig.Stand(_world.Stands[0], true);
        }

        private string Label(string id) => _labels.TryGetValue(id, out var l) && !string.IsNullOrEmpty(l) ? l : id;
        private string Why(string id) => _why.TryGetValue(id, out var w) ? w : "";
        private Choice FindChoice(string id) => _devices.SelectMany(d => d.Choices).FirstOrDefault(c => c.Id == id);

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

        /// <summary>Ray's clip for a moment (config.voice), e.g. "intro", "condition-accumulator", "pass".</summary>
        private string Line(string moment) => (string)(Session.Config["voice"] as JObject)?[moment];

        protected override void OnBegin()
        {
            ForgeGameAudio.Instance.Play(ForgeGameAudio.Cue.Whoosh, 0.6f);
            var line = Line(Session.Plan.Condition != null ? "condition-" + Session.Plan.Condition : "intro") ?? Line("intro");
            if (line != null) ForgeGameAudio.Instance.Voice(line);
            if (_world != null && !string.IsNullOrEmpty(_world.RoomTone)) ForgeGameAudio.Instance.Loop(_world.RoomTone, 0.35f);
        }

        protected override void OnEnded(GameOutcome outcome)
        {
            ForgeGameAudio.Instance.Loop(null);
            var line = Line(outcome.Critical != null ? "critical" : outcome.Passed ? "pass" : "not-yet");
            if (line != null) ForgeGameAudio.Instance.Voice(line);
        }

        // ------------------------------------------------------------------ drawing

        protected override void DrawPlay(Rect canvas)
        {
            if (_world == null || _rig == null)
            {
                // No room in this build: the list view still plays the whole job.
                _list = true;
            }
            _panel = Rect.zero;
            _listButton = new Rect(canvas.width - 220, 76, 200, 48);
            if (_list)
            {
                DrawList(canvas);
                ListKeys();
                return;
            }
            DrawStands(canvas);
            DrawJob(canvas);
            if (_open != null) DrawDevicePanel(canvas);
            else DrawHover();
            if (G.Button(_listButton, "LIST VIEW", false)) _list = true;
            if (!string.IsNullOrEmpty(_conditionText))
                GUI.Label(new Rect(20, 76, 700, 40), "<color=#f5c518>Today: " + G.FirstSentence(_conditionText) + "</color>", new GUIStyle(G.Small) { richText = true, wordWrap = true });
            Keys();
            Pointer(canvas);
        }

        private void DrawStands(Rect canvas)
        {
            var stands = _world.Stands;
            // Seven stands: a little narrower than the storeroom's so the bar fits a phone.
            var w = stands.Count > 6 ? 148f : 180f;
            const float gap = 8f;
            var total = stands.Count * w + (stands.Count - 1) * gap;
            _standBar = new Rect((canvas.width - total) / 2f, canvas.height - 66, total, 56);
            for (var i = 0; i < stands.Count; i++)
            {
                var here = _rig.At == stands[i] && _open == null;
                var r = new Rect(_standBar.x + i * (w + gap), _standBar.y, w, 52);
                if (G.Button(r, stands[i].Label.ToUpperInvariant(), here, !_rig.Moving)) GoStand(stands[i]);
            }
        }

        /// <summary>The job so far, oldest first, bottom left. Last shift's steps can be flagged.</summary>
        private void DrawJob(Rect canvas)
        {
            _jobPanel = new Rect(16, canvas.height - 300, 380, 222);
            var inner = G.Panel(_jobPanel, true);
            GUI.Label(new Rect(inner.x, inner.y, inner.width, 28), "THE JOB SO FAR", G.Heading);
            var area = new Rect(inner.x, inner.y + 32, inner.width, inner.height - 32);
            const float rowH = 36f;
            _jobScroll = GUI.BeginScrollView(area, _jobScroll, new Rect(0, 0, area.width - 20, Mathf.Max(area.height, _done.Count * rowH)));
            for (var i = 0; i < _done.Count; i++)
            {
                var id = _done[i];
                var y = i * rowH;
                var inherited = _inherited.Contains(id) && !_flagged.Contains(id);
                G.Fill(new Rect(0, y, area.width - 20, rowH - 4), new Color(0.1f, 0.12f, 0.1f, 0.9f));
                G.Lamp(new Vector2(14, y + (rowH - 4) / 2), 6, inherited ? G.Yellow : G.Green);
                GUI.Label(new Rect(28, y + 2, area.width - (inherited ? 130 : 50), rowH - 6), $"{i + 1}. {G.FirstSentence(Label(id))}", G.Small);
                if (inherited && G.Button(new Rect(area.width - 100, y + 3, 76, rowH - 10), "FLAG", false)) Flag(id);
            }
            GUI.EndScrollView();
        }

        private void DrawHover()
        {
            var target = _hover;
            if (target == null || target.Place == null) return;
            var screen = _rig.Camera.WorldToScreenPoint(target.Place.Center);
            if (screen.z <= 0f) return;
            var at = G.ScreenToCanvas(screen);
            var size = 70f + 8f * Mathf.Sin(Time.time * 5f);
            var old = GUI.color;
            GUI.color = G.Yellow;
            GUI.DrawTexture(new Rect(at.x - size / 2, at.y - size / 2, size, size), G.Ring);
            GUI.color = old;
            GUI.Label(new Rect(at.x - 150, at.y + size / 2, 300, 30), target.Label, G.Center);
        }

        /// <summary>The picture menu for the device the learner leaned in on.</summary>
        private void DrawDevicePanel(Rect canvas)
        {
            var choices = _open.Open.ToList();
            var h = 130 + 76 * Mathf.Max(1, choices.Count);
            _panel = new Rect(canvas.width - 500, Mathf.Max(136, (canvas.height - h) / 2f), 480, Mathf.Min(h, canvas.height - 220));
            var inner = G.Panel(_panel, true);
            GUI.Label(new Rect(inner.x, inner.y, inner.width, 36), _open.Label.ToUpperInvariant(), G.Heading);
            var y = inner.y + 44;
            if (choices.Count == 0)
                GUI.Label(new Rect(inner.x, y, inner.width, 60), "Nothing left to do here.", G.Body);
            for (var i = 0; i < choices.Count; i++)
            {
                if (ChoiceCard(new Rect(inner.x, y, inner.width, 68), choices[i], i + 1)) { Do(choices[i]); return; }
                y += 76;
            }
            if (G.Button(new Rect(inner.xMax - 160, inner.yMax - 46, 160, 44), "BACK", false)) Close();
        }

        /// <summary>One choice: its picture, its number and a few words. Returns true when picked.</summary>
        private bool ChoiceCard(Rect r, Choice c, int number)
        {
            var shake = c.Shake > 0 ? Mathf.Sin(Time.time * 60f) * 8f * c.Shake : 0f;
            if (c.Shake > 0) c.Shake = Mathf.Max(0, c.Shake - Time.deltaTime * 2f);
            r.x += shake;
            // Every choice gets the same orange edge: the colour must not give the answer away.
            var picked = G.Card(r, "", c.Shake > 0 ? G.Red : G.Orange);
            var icon = string.IsNullOrEmpty(c.Icon) ? null : G.ArtTexture("loto-icon-" + c.Icon);
            if (icon != null) GUI.DrawTexture(new Rect(r.x + 14, r.y + 6, r.height - 12, r.height - 12), icon, ScaleMode.ScaleToFit);
            GUI.Label(new Rect(r.x + r.height + 16, r.y, r.width - r.height - 24, r.height), $"{number}.  {c.Short}", G.Body);
            return picked;
        }

        /// <summary>The whole job as a plain list: every choice still open, grouped by device.</summary>
        private void DrawList(Rect canvas)
        {
            G.Backdrop(canvas, G.ArtTexture("bench-bg"), 0.62f);
            var panel = G.Panel(new Rect(16, 76, canvas.width - 32, canvas.height - 92), false);
            GUI.Label(new Rect(panel.x, panel.y, panel.width, 34), "WHAT DO YOU DO NEXT?", G.Heading);
            if (_world != null && G.Button(new Rect(panel.xMax - 220, panel.y - 4, 210, 44), "BACK TO THE BAY", false)) { _list = false; return; }
            if (!string.IsNullOrEmpty(_conditionText))
                GUI.Label(new Rect(panel.x, panel.y + 34, panel.width - 240, 40), "<color=#f5c518>Today: " + G.FirstSentence(_conditionText) + "</color>", new GUIStyle(G.Small) { richText = true, wordWrap = true });
            var rows = ListRows();
            _listSel = Mathf.Clamp(_listSel, 0, Mathf.Max(0, rows.Count - 1));
            var area = new Rect(panel.x, panel.y + 76, panel.width * 0.62f, panel.height - 76);
            const float rowH = 74f;
            _listScroll = GUI.BeginScrollView(area, _listScroll, new Rect(0, 0, area.width - 20, rows.Count * rowH));
            for (var i = 0; i < rows.Count; i++)
            {
                var (device, choice) = rows[i];
                var r = new Rect(0, i * rowH, area.width - 20, rowH - 8);
                if (i == _listSel) G.Fill(new Rect(r.x - 2, r.y - 2, r.width + 4, r.height + 4), G.Yellow);
                var shown = new Choice { Id = choice.Id, Short = device.Label + ": " + choice.Short, Icon = choice.Icon, Shake = choice.Shake };
                if (ChoiceCard(r, shown, i + 1)) { Do(choice); break; }
                choice.Shake = shown.Shake;
            }
            GUI.EndScrollView();
            // The job so far beside the list.
            var job = new Rect(area.xMax + 12, area.y, panel.xMax - area.xMax - 12, area.height);
            GUI.Label(new Rect(job.x, job.y, job.width, 28), "THE JOB SO FAR", G.Heading);
            for (var i = 0; i < _done.Count; i++)
            {
                var id = _done[i];
                var inherited = _inherited.Contains(id) && !_flagged.Contains(id);
                var y = job.y + 34 + i * 34;
                GUI.Label(new Rect(job.x, y, job.width - (inherited ? 90 : 0), 32), $"{i + 1}. {G.FirstSentence(Label(id))}", G.Small);
                if (inherited && G.Button(new Rect(job.xMax - 84, y, 80, 30), "FLAG", false)) Flag(id);
            }
        }

        private List<(Device, Choice)> ListRows() =>
            _devices.SelectMany(d => d.Open.Select(c => (d, c))).ToList();

        // ------------------------------------------------------------------ input

        private void Keys()
        {
            var e = Event.current;
            if (e.type != EventType.KeyDown || _rig.Moving) return;
            switch (e.keyCode)
            {
                case KeyCode.Escape:
                    if (_open != null) Close();
                    break;
                case KeyCode.Tab:
                    NextDevice();
                    break;
                case KeyCode.L:
                    _list = true;
                    break;
                case KeyCode.LeftArrow:
                case KeyCode.RightArrow:
                    if (_open != null) break;
                    var i = _world.Stands.IndexOf(_rig.At) + (e.keyCode == KeyCode.RightArrow ? 1 : -1);
                    GoStand(_world.Stands[(i + _world.Stands.Count) % _world.Stands.Count]);
                    break;
                default:
                    var n = e.keyCode - KeyCode.Alpha1;
                    if (n < 0 || n > 8) n = e.keyCode - KeyCode.Keypad1;
                    var open = _open?.Open.ToList();
                    if (open != null && n >= 0 && n < open.Count) Do(open[n]);
                    else return;
                    break;
            }
            e.Use();
        }

        private void ListKeys()
        {
            var e = Event.current;
            if (e.type != EventType.KeyDown) return;
            var rows = ListRows();
            switch (e.keyCode)
            {
                case KeyCode.UpArrow: _listSel = Mathf.Max(0, _listSel - 1); break;
                case KeyCode.DownArrow: _listSel = Mathf.Min(rows.Count - 1, _listSel + 1); break;
                case KeyCode.Return:
                case KeyCode.KeypadEnter:
                    if (_listSel >= 0 && _listSel < rows.Count) Do(rows[_listSel].Item2);
                    break;
                case KeyCode.L:
                case KeyCode.Escape:
                    if (_world != null) _list = false;
                    break;
                default: return;
            }
            e.Use();
        }

        /// <summary>Drag turns the head; a press and release without much movement is a tap.</summary>
        private void Pointer(Rect canvas)
        {
            var e = Event.current;
            var p = e.mousePosition;
            var blocked = p.y < 64 || _panel.Contains(p) || _standBar.Contains(p) || _jobPanel.Contains(p) || _listButton.Contains(p);
            switch (e.type)
            {
                case EventType.MouseMove:
                    _hover = _open == null && !blocked ? Find(_world.Pick(G.CanvasToScreen(p))) : null;
                    break;
                case EventType.MouseDown:
                    if (blocked) return;
                    _down = p;
                    _dragging = false;
                    e.Use();
                    break;
                case EventType.MouseDrag:
                    if ((p - _down).sqrMagnitude > 36f) _dragging = true;
                    if (_dragging && _open == null) _rig.Look(e.delta);
                    e.Use();
                    break;
                case EventType.MouseUp:
                    if (blocked && !_dragging) return;
                    if (!_dragging && !_rig.Moving)
                    {
                        var hit = Find(_world.Pick(G.CanvasToScreen(p)));
                        if (hit != null && hit != _open) OpenDevice(hit);
                        else if (hit == null && _open != null) Close();
                    }
                    _dragging = false;
                    e.Use();
                    break;
            }
        }

        private Device Find(ForgeSpot3D place) => place == null ? null : _devices.FirstOrDefault(d => d.Place == place);

        private void GoStand(ForgeStandPoint stand)
        {
            if (stand == null || _rig.Moving) return;
            _open = null;
            _rig.Stand(stand);
            ForgeGameAudio.Instance.Play(ForgeGameAudio.Cue.Whoosh, 0.35f);
        }

        /// <summary>Tab: the next device seen from where the learner stands, left to right.</summary>
        private void NextDevice()
        {
            var here = _rig.At != null ? _rig.At.Id : "";
            var list = _devices.Where(d => d.Place != null && d.Place.Stand == here)
                .OrderBy(d => _rig.Camera.WorldToScreenPoint(d.Place.Center).x).ToList();
            if (list.Count == 0) return;
            var i = _open != null ? list.IndexOf(_open) : -1;
            OpenDevice(list[(i + 1) % list.Count]);
        }

        private void OpenDevice(Device device)
        {
            _open = device;
            _hover = null;
            _rig.Lean(device.Place, _world.Stand(device.Place.Stand) ?? _rig.At);
            ForgeGameAudio.Instance.Play(ForgeGameAudio.Cue.Tap, 0.4f);
        }

        private void Close()
        {
            _open = null;
            _rig.Back();
        }

        // ------------------------------------------------------------------ the job

        /// <summary>
        /// Pick a choice. Same handling as the card deck (ProcedureBenchView.Do), so the two
        /// screens teach the same lesson for the same mistake; only the room's answer differs.
        /// </summary>
        private void Do(Choice choice)
        {
            var before = Session.Outcome;
            if (!Session.Act("do:" + choice.Id)) return;
            var after = Session.Outcome;
            if (choice.Trap)
            {
                choice.Used = true;
                Beat(choice.Id);
                Say((choice.Critical ? "<b>Near miss. That shortcut kills people.</b> " : "<b>Shortcut.</b> ") + Why(choice.Id),
                    choice.Critical ? G.Red : G.Yellow, 6f, choice.Critical);
                if (!string.IsNullOrEmpty(choice.Voice)) ForgeGameAudio.Instance.Voice(choice.Voice);
                return;
            }
            if (after.Mistakes > before.Mistakes)
            {
                if (!InPlay(choice.Id))
                {
                    choice.Used = true;
                    Say("That doesn't apply to this machine today. Check the site condition.", G.Yellow, 4f);
                }
                else
                {
                    choice.Shake = 1f;
                    Say(_inherited.Count > 0 && _flagged.Count == 0 && IsInheritedWrong(choice.Id)
                        ? "The last shift did this one wrong. Flag it on the job list before you redo it."
                        : "Not yet. Something has to happen before this step.", G.Yellow, 3.5f);
                }
                return;
            }
            choice.Used = true;
            _done.Remove(choice.Id);
            _done.Add(choice.Id);
            Beat(choice.Id);
            if (!string.IsNullOrEmpty(choice.Voice)) ForgeGameAudio.Instance.Voice(choice.Voice);
            if (_devices.SelectMany(d => d.Choices).All(c => c.Used || c.Trap || !InPlay(c.Id)))
                Say("Every step is done. Sign off when you're sure.", G.Green, 4f);
        }

        /// <summary>
        /// The room's answer to a choice. A beat that moves the camera (notify sends you
        /// back to the line to see the crew step clear) closes the menu first.
        /// </summary>
        private void Beat(string id)
        {
            if (_world == null) return;
            var beat = _world.Beats.Find(b => b.Id == id);
            if (beat != null && !string.IsNullOrEmpty(beat.Stand)) _open = null;
            if (beat == null || string.IsNullOrEmpty(beat.Sfx))
            {
                // No sound named in the layout: use the bench's stock cues.
                var audio = ForgeGameAudio.Instance;
                if (id.Contains("bleed") || id.Contains("accumulator")) audio.Play(ForgeGameAudio.Cue.Bleed, 0.8f);
                else if (id.Contains("lock") || id.Contains("tag")) audio.Play(ForgeGameAudio.Cue.Lock, 0.9f);
                else if (id.Contains("isolate")) audio.Play(ForgeGameAudio.Cue.Valve, 0.8f);
            }
            _world.PlayBeat(id);
        }

        private void Flag(string id)
        {
            var before = Session.Outcome;
            if (!Session.Act("flag:" + id)) return;
            var after = Session.Outcome;
            if (after.Mistakes > before.Mistakes)
            {
                Say("That step was done right. Only flag what's wrong.", G.Yellow, 3.5f);
                _inherited.Remove(id);
                return;
            }
            _flagged.Add(id);
            _done.Remove(id);
            var choice = FindChoice(id);
            if (choice != null) choice.Used = false;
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
