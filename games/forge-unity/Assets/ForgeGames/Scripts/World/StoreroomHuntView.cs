using System.Collections.Generic;
using System.Linq;
using Newtonsoft.Json.Linq;
using SoteriaForge.Core.Games;
using UnityEngine;
using G = SoteriaForge.Games.ForgeGameUi;

namespace SoteriaForge.Games
{
    /// <summary>
    /// Hazard Hunt in a 3D room (first use: the HazCom Chemical Storeroom). Same rules
    /// as the flat <see cref="HazardHuntView"/>: limited DANGER tags (one spare), name
    /// what's wrong, a missed life-safety hazard fails the run. What changes is the
    /// looking: the learner stands at fixed points (doorway, aisles), drags to turn,
    /// and taps anything to lean in and read it. Real labels on real containers do the
    /// teaching, so the close-up is where the learning happens.
    ///
    /// Design rules (Fable 5.2 brief, 2026-12-16): no verdicts during play (a tag
    /// commits, the rulebook has no un-tag, so the panel asks before hanging); Ray only
    /// speaks at the start, at two tags left, at the last tag and at the end; every spot
    /// can be reached by keyboard (Tab through the spots you can see from here, 1-9 to
    /// pick a reason, Enter to tag, Esc to step back, arrow keys to change stand).
    ///
    /// Actions: `tag:spot:reason`, as in docs/forge-games-rules.md.
    /// </summary>
    public sealed class StoreroomHuntView : ForgeGameScreen
    {
        private sealed class Spot
        {
            public string Id, Label, Finding;
            public ForgeSpot3D Place;
            public bool Checked;
            public string Tagged;
        }

        private readonly List<Spot> _spots = new List<Spot>();
        private readonly List<(string id, string text, Texture2D icon)> _reasons = new List<(string, string, Texture2D)>();
        // True when every reason came with a picture: the picker then shows picture
        // tiles instead of a list of sentences (see DrawReasonTiles).
        private bool _pictures;
        private Texture2D _tagIcon, _fineIcon;
        private ForgeWorld _world;
        private ForgeCameraRig _rig;
        private Spot _open, _hover;
        private bool _choosing;
        private int _tags, _opened;
        private bool _saidUgly, _saidTwoLeft;
        private Vector2 _down;
        private bool _dragging;
        private Rect _panel, _standBar;

        protected override bool ShowsWorld => true;
        protected override string BriefingArt => "hunt-night";
        protected override string FinishLabel => "WALK OUT";

        protected override string HowToPlay =>
            $"Drag to look around. Tap anything to lean in and read it. If it would hurt someone, hang a DANGER tag and say why. " +
            $"You have {_tags} tags, one more than you need, so don't tag what's fine. A missed life-safety hazard fails the shift. " +
            "Keyboard: Tab to the next spot, 1-9 to pick, Enter to tag, Esc to step back, arrows to change where you stand.";

        private int TagsLeft => _tags - _spots.Count(s => s.Tagged != null);

        protected override void Prepare()
        {
            _world = ForgeWorld.Current;
            _rig = _world != null ? _world.Rig : null;
            var game = (JObject)Session.Game["game"];
            _tags = (int)game["tags"];
            var config = Session.Config;
            foreach (JObject s in config["spots"] as JArray ?? new JArray())
            {
                var id = (string)s["id"];
                _spots.Add(new Spot
                {
                    Id = id,
                    Label = (string)s["label"] ?? id,
                    Finding = (string)s["finding"] ?? "",
                    Place = _world != null ? _world.Spot(id) : null,
                });
            }
            // Reason wording comes from the view; the order is shuffled per run so the
            // right answer isn't always in the same place on the list.
            // A reason may also name a picture ("icon": "reason-bad-footing"), which the
            // room carries (ForgeWorld.Icons). Optional: views written before pictures
            // have no "icon" and play exactly as they did.
            var text = new Dictionary<string, string>();
            var icon = new Dictionary<string, Texture2D>();
            foreach (JObject r in config["reasons"] as JArray ?? new JArray())
            {
                text[(string)r["id"]] = (string)r["text"];
                icon[(string)r["id"]] = _world != null ? _world.Icon((string)r["icon"]) : null;
            }
            var shuffle = new System.Random();
            foreach (var id in ((JArray)game["reasons"]).Select(r => (string)r).OrderBy(_ => shuffle.Next()))
                _reasons.Add((id, text.TryGetValue(id, out var t) ? t : id, icon.TryGetValue(id, out var i) ? i : null));
            _pictures = _reasons.Count > 0 && _reasons.All(r => r.icon != null);
            if (_world != null)
            {
                _tagIcon = _world.Icon((string)config["removeIcon"]);
                _fineIcon = _world.Icon((string)config["proceedIcon"]);
            }
            if (_rig != null && _world.Stands.Count > 0) _rig.Stand(_world.Stands[0], true);
        }

        /// <summary>
        /// Ray's clip for a moment of the hunt. The view can name its own clips under
        /// config.voice (Label Check does: "intro": "ray-labels-intro"); anything it
        /// leaves out falls back to the storeroom's lines, so the storeroom needs no map.
        /// </summary>
        private string Line(string moment) =>
            (string)(Session.Config["voice"] as JObject)?[moment] ?? "ray-store-" + moment;

        protected override void OnBegin()
        {
            ForgeGameAudio.Instance.Voice(Line("intro"));
            if (_world != null && !string.IsNullOrEmpty(_world.RoomTone)) ForgeGameAudio.Instance.Loop(_world.RoomTone, 0.35f);
            ForgeGameAudio.Instance.SetIntensity(0);
        }

        protected override void OnEnded(GameOutcome outcome)
        {
            ForgeGameAudio.Instance.Loop(null);
            ForgeGameAudio.Instance.Voice(Line(outcome.Critical != null ? "critical" : outcome.Passed ? "pass" : "not-yet"));
        }

        protected override void DrawPlay(Rect canvas)
        {
            if (_world == null || _rig == null)
            {
                G.Fill(canvas, G.Ink);
                GUI.Label(new Rect(240, 320, 800, 80), "The storeroom didn't load. Close the lesson and open it again.", G.Center);
                return;
            }

            _panel = Rect.zero;
            DrawTags(canvas);
            DrawStands(canvas);
            if (_open != null) DrawSpotPanel(canvas);
            else DrawHover();
            Keys();
            Pointer(canvas);
        }

        // ---- what's on screen ----

        private void DrawTags(Rect canvas)
        {
            var counter = new Rect(20, canvas.height - 70, 250, 52);
            G.Fill(counter, new Color(0, 0, 0, 0.75f));
            G.Tag(new Vector2(counter.x + 30, counter.y - 2), true, 0f);
            GUI.Label(new Rect(counter.x + 64, counter.y + 10, 190, 34), $"TAGS LEFT: {TagsLeft}", G.Heading);
        }

        private void DrawStands(Rect canvas)
        {
            var stands = _world.Stands;
            const float w = 180f, gap = 10f;
            var total = stands.Count * w + (stands.Count - 1) * gap;
            _standBar = new Rect((canvas.width - total) / 2f, canvas.height - 66, total, 56);
            for (var i = 0; i < stands.Count; i++)
            {
                var here = _rig.At == stands[i] && _open == null;
                var r = new Rect(_standBar.x + i * (w + gap), _standBar.y, w, 52);
                if (G.Button(r, stands[i].Label.ToUpperInvariant(), here, !_rig.Moving)) GoStand(stands[i]);
            }
        }

        /// <summary>A soft ring and the spot's name under the pointer (mouse only; a tap leans straight in).</summary>
        private void DrawHover()
        {
            if (_hover == null || _hover.Place == null) return;
            var screen = _rig.Camera.WorldToScreenPoint(_hover.Place.Center);
            if (screen.z <= 0f) return;
            var at = G.ScreenToCanvas(screen);
            var size = 70f + 8f * Mathf.Sin(Time.time * 5f);
            var old = GUI.color;
            GUI.color = _hover.Tagged != null ? G.Red : G.Yellow;
            GUI.DrawTexture(new Rect(at.x - size / 2, at.y - size / 2, size, size), G.Ring);
            GUI.color = old;
        }

        private void DrawSpotPanel(Rect canvas)
        {
            if (_choosing && _pictures && _open.Tagged == null) { DrawReasonTiles(canvas); return; }
            var twoPictures = _tagIcon != null && _fineIcon != null && !_choosing && _open.Tagged == null;
            var h = _choosing ? 130 + 58 * _reasons.Count : twoPictures ? 360 : 250;
            _panel = new Rect(canvas.width - 520, Mathf.Max(76, (canvas.height - h) / 2f - 20), 500, Mathf.Min(h, canvas.height - 150));
            var inner = G.Panel(_panel, true);
            GUI.Label(new Rect(inner.x, inner.y, inner.width, 40), _open.Label.ToUpperInvariant(), G.Heading);
            if (_open.Tagged != null)
            {
                GUI.Label(new Rect(inner.x, inner.y + 44, inner.width, 80), "Your tag is on this one.", G.Body);
                if (G.Button(new Rect(inner.xMax - 200, inner.yMax - 58, 200, 54), "BACK", false)) Close();
                return;
            }
            if (!_choosing)
            {
                GUI.Label(new Rect(inner.x, inner.y + 44, inner.width, 90),
                    "Would this hurt someone? Hang a tag and say why, or step back if it's fine.", G.Body);
                if (TagsLeft == 0) GUI.Label(new Rect(inner.x, inner.y + 120, inner.width, 30), "You're out of tags.", G.Small);
                if (twoPictures)
                {
                    // The two answers as pictures over their buttons (a red tag, a green
                    // tick), so the choice doesn't hang on reading the button.
                    GUI.DrawTexture(new Rect(inner.x + 59, inner.yMax - 180, 112, 112), _tagIcon, ScaleMode.ScaleToFit);
                    GUI.DrawTexture(new Rect(inner.xMax - 171, inner.yMax - 180, 112, 112), _fineIcon, ScaleMode.ScaleToFit);
                }
                if (G.Button(new Rect(inner.x, inner.yMax - 58, 230, 54), ((string)Session.Config["removeLabel"] ?? "Hang a tag").ToUpperInvariant(), true, TagsLeft > 0))
                    StartChoosing();
                if (G.Button(new Rect(inner.xMax - 230, inner.yMax - 58, 230, 54), ((string)Session.Config["proceedLabel"] ?? "It's fine").ToUpperInvariant(), false))
                    Close();
                return;
            }
            GUI.Label(new Rect(inner.x, inner.y + 40, inner.width, 30), "What's wrong here?", G.Body);
            var y = inner.y + 78;
            for (var i = 0; i < _reasons.Count; i++)
            {
                if (G.Card(new Rect(inner.x, y, inner.width, 52), $"{i + 1}.  {_reasons[i].text}", G.Red)) { Hang(_reasons[i].id); return; }
                y += 58;
            }
            if (G.Button(new Rect(inner.xMax - 160, inner.yMax - 46, 160, 44), "BACK", false)) _choosing = false;
        }

        /// <summary>
        /// "What's wrong here?" as picture tiles, two across: a big pictogram with one to
        /// four words beside it, numbered for the 1-9 keys. Used when the view gives
        /// every reason an icon (the construction Site Walk does). Jay's rule: some
        /// learners can't read well, so the picture carries the choice, the label only
        /// confirms it, and Ray's voice has already explained what to look for.
        /// </summary>
        private void DrawReasonTiles(Rect canvas)
        {
            // Sized so eight reasons (four rows) fit the 720-high canvas with the heading and BACK.
            const float tileW = 232f, tileH = 108f, gap = 8f;
            var rows = (_reasons.Count + 1) / 2;
            var h = 118 + rows * (tileH + gap) + 42;
            _panel = new Rect(canvas.width - 530, Mathf.Max(70, (canvas.height - h) / 2f - 10), 510, Mathf.Min(h, canvas.height - 84));
            var inner = G.Panel(_panel, true);
            GUI.Label(new Rect(inner.x, inner.y, inner.width, 40), _open.Label.ToUpperInvariant(), G.Heading);
            GUI.Label(new Rect(inner.x, inner.y + 38, inner.width, 30), "What's wrong? Pick the picture.", G.Body);
            for (var i = 0; i < _reasons.Count; i++)
            {
                var r = new Rect(inner.x + (i % 2) * (tileW + gap), inner.y + 74 + (i / 2) * (tileH + gap), tileW, tileH);
                // The card is the button; the picture and words are drawn over it and
                // don't take the click.
                var clicked = G.Card(r, "", G.Red);
                GUI.DrawTexture(new Rect(r.x + 14, r.y + 8, 92, 92), _reasons[i].icon, ScaleMode.ScaleToFit);
                GUI.Label(new Rect(r.x + 114, r.y + 8, tileW - 120, 92), $"{i + 1}. {_reasons[i].text}", G.Body);
                if (clicked) { Hang(_reasons[i].id); return; }
            }
            if (G.Button(new Rect(inner.xMax - 160, inner.yMax - 46, 160, 44), "BACK", false)) _choosing = false;
        }

        // ---- input ----

        private void Keys()
        {
            var e = Event.current;
            if (e.type != EventType.KeyDown || _rig.Moving) return;
            switch (e.keyCode)
            {
                case KeyCode.Escape:
                    if (_choosing) _choosing = false;
                    else if (_open != null) Close();
                    break;
                case KeyCode.Tab:
                    NextSpot();
                    break;
                case KeyCode.Return:
                case KeyCode.KeypadEnter:
                    if (_open != null && !_choosing && _open.Tagged == null && TagsLeft > 0) StartChoosing();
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
                    if (_choosing && n >= 0 && n < _reasons.Count) Hang(_reasons[n].id);
                    else return;
                    break;
            }
            e.Use();
        }

        /// <summary>Drag turns the head; a press and release without much movement is a tap.</summary>
        private void Pointer(Rect canvas)
        {
            var e = Event.current;
            var p = e.mousePosition;
            var blocked = p.y < 64 || _panel.Contains(p) || _standBar.Contains(p) || p.y > canvas.height - 76 && p.x < 280;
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
                        if (hit != null && hit != _open) Open(hit);
                        else if (hit == null && _open != null && !_choosing) Close();
                    }
                    _dragging = false;
                    e.Use();
                    break;
            }
        }

        // ---- actions ----

        private Spot Find(ForgeSpot3D place) => place == null ? null : _spots.FirstOrDefault(s => s.Place == place);

        private void GoStand(ForgeStandPoint stand)
        {
            if (stand == null || _rig.Moving) return;
            _open = null;
            _choosing = false;
            _rig.Stand(stand);
            ForgeGameAudio.Instance.Play(ForgeGameAudio.Cue.Whoosh, 0.35f);
        }

        /// <summary>Tab: the next spot seen from where the learner stands, in left-to-right order.</summary>
        private void NextSpot()
        {
            var here = _rig.At != null ? _rig.At.Id : "";
            var list = _spots.Where(s => s.Place != null && s.Place.Stand == here)
                .OrderBy(s => _rig.Camera.WorldToScreenPoint(s.Place.Center).x).ToList();
            if (list.Count == 0) return;
            var i = _open != null ? list.IndexOf(_open) : -1;
            Open(list[(i + 1) % list.Count]);
        }

        private void Open(Spot spot)
        {
            _open = spot;
            _choosing = false;
            _hover = null;
            if (!spot.Checked) _opened++;
            spot.Checked = true;
            _rig.Lean(spot.Place, _world.Stand(spot.Place.Stand) ?? _rig.At);
            ForgeGameAudio.Instance.Play("paper-lift", 0.4f);
            // One nudge, early, that untidy isn't the same as dangerous: the spare tag
            // is there for honest doubt, not for tagging every dent.
            if (_opened == 3 && !_saidUgly)
            {
                _saidUgly = true;
                ForgeGameAudio.Instance.Voice(Line("ugly"));
            }
        }

        private void Close()
        {
            _open = null;
            _choosing = false;
            _rig.Back();
        }

        private void StartChoosing()
        {
            _choosing = true;
            ForgeGameAudio.Instance.Play(ForgeGameAudio.Cue.TagOut, 0.5f);
        }

        private void Hang(string reason)
        {
            var spot = _open;
            if (spot == null || !Session.Act($"tag:{spot.Id}:{reason}")) { _choosing = false; return; }
            spot.Tagged = reason;
            HangTag(spot);
            ForgeGameAudio.Instance.Play("tag-zip", 0.9f);
            ForgeGameAudio.Instance.SetIntensity(TagsLeft <= 2 ? 1 : 0);
            Close();
            if (TagsLeft == 0) ForgeGameAudio.Instance.Voice(Line("last-tag"));
            else if (TagsLeft == 2 && !_saidTwoLeft)
            {
                _saidTwoLeft = true;
                ForgeGameAudio.Instance.Voice(Line("two-left"));
            }
        }

        /// <summary>A real DANGER tag on the spot's front, swinging as it settles.</summary>
        private void HangTag(Spot spot)
        {
            if (spot.Place == null || _world.TagMaterial == null) return;
            var stand = _world.Stand(spot.Place.Stand);
            var front = spot.Place.Front(stand != null ? stand.transform.position : _rig.transform.position);
            var pivot = new GameObject("Tag " + spot.Id).transform;
            pivot.SetParent(spot.Place.transform, true);
            pivot.SetPositionAndRotation(front.position + Vector3.up * 0.12f, front.rotation);
            var quad = GameObject.CreatePrimitive(PrimitiveType.Quad);
            Destroy(quad.GetComponent<Collider>()); // never block a tap on the spot
            quad.transform.SetParent(pivot, false);
            // 1910.145 tag proportions: a little taller than wide, hanging below its string.
            quad.transform.localScale = new Vector3(0.09f, 0.16f, 1f);
            quad.transform.localPosition = new Vector3(0f, -0.08f, -0.01f);
            quad.GetComponent<Renderer>().sharedMaterial = _world.TagMaterial;
            pivot.gameObject.AddComponent<ForgeSwing>();
        }

        // ---- debrief ----

        protected override string ItemName(string id) => _spots.FirstOrDefault(s => s.Id == id)?.Label ?? id;

        protected override string ItemLesson(string id, ItemVerdict verdict)
        {
            var finding = _spots.FirstOrDefault(s => s.Id == id)?.Finding ?? "";
            if (verdict.Verdict == "partial" && verdict.Chose != null)
            {
                var chose = _reasons.FirstOrDefault(r => r.id == verdict.Chose).text ?? verdict.Chose;
                return $"You tagged it, but for \"{chose}\". {finding}";
            }
            if (verdict.Verdict == "wrong") return "You tagged this, but it's fine. " + finding;
            return finding;
        }
    }
}
