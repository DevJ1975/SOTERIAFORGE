using System.Collections.Generic;
using System.Linq;
using Newtonsoft.Json.Linq;
using SoteriaForge.Core.Games;
using UnityEngine;
using G = SoteriaForge.Games.ForgeGameUi;

namespace SoteriaForge.Games
{
    /// <summary>
    /// Hazard Hunt: walk the area by flashlight, check each spot, and hang a DANGER tag
    /// on what would hurt someone, naming why. Tags are limited (one spare), so tagging
    /// everything doesn't work, and naming the wrong reason only earns half. A life-safety
    /// hazard left untagged fails the run. The debrief shows every finding.
    ///
    /// Actions: `tag:spot:reason` (rules in docs/forge-games-rules.md). "It's fine" is not
    /// an action: leaving a spot untagged is how you say it's fine.
    /// </summary>
    public sealed class HazardHuntView : ForgeGameScreen
    {
        [Tooltip("Hunt by flashlight (the night shift look). Off: the whole picture is lit.")]
        public bool Flashlight = true;

        private sealed class Spot
        {
            public string Id, Label, Finding;
            public Vector2 Pos; // percent of the picture
            public bool Checked;
            public string Tagged;
            public float TaggedAt;
        }

        private readonly List<Spot> _spots = new List<Spot>();
        private List<string> _reasons = new List<string>();
        private readonly Dictionary<string, string> _reasonText = new Dictionary<string, string>();
        private Texture2D _picture;
        private Spot _open;
        private bool _choosing;
        private int _tags;
        private Vector2 _beam = new Vector2(G.W / 2, G.H / 2);

        protected override string BriefingArt => "hunt-night";

        protected override string HowToPlay =>
            $"Tap a spot to check it. If it would hurt someone, hang a DANGER tag and pick what's wrong. You have {_tags} tags, " +
            "one more than you need, so don't tag what's fine. A missed life-safety hazard fails the shift.";

        protected override string FinishLabel => "WALK OUT";

        protected override void Prepare()
        {
            var game = (JObject)Session.Game["game"];
            _tags = (int)game["tags"];
            var config = Session.Config;
            var spots = config["spots"] as JArray ?? new JArray();
            foreach (JObject s in spots)
            {
                _spots.Add(new Spot
                {
                    Id = (string)s["id"],
                    Label = (string)s["label"] ?? (string)s["id"],
                    Finding = (string)s["finding"] ?? "",
                    Pos = new Vector2((float?)s["x"] ?? 50f, (float?)s["y"] ?? 50f),
                });
            }
            // Reasons are the hazards' own findings, shortened: picking one is naming the
            // hazard, which is the point. Shuffled for display (scoring doesn't care).
            _reasons = ((JArray)game["reasons"]).Select(r => (string)r).ToList();
            foreach (var id in _reasons)
            {
                var spot = _spots.FirstOrDefault(x => x.Id == id);
                _reasonText[id] = G.FirstSentence(spot?.Finding ?? id);
            }
            var shuffle = new System.Random();
            _reasons = _reasons.OrderBy(_ => shuffle.Next()).ToList();
            Session.LoadPicture((string)config["imageUrl"], tex => _picture = tex);
        }

        protected override void OnBegin() => Say("Find what would stop someone getting home tonight.", G.Yellow);

        private Rect PictureRect(Rect canvas)
        {
            var area = new Rect(0, 64, canvas.width, canvas.height - 64);
            if (_picture == null) return area;
            var aspect = (float)_picture.width / _picture.height;
            var w = Mathf.Min(area.width, area.height * aspect);
            var h = w / aspect;
            return new Rect(area.x + (area.width - w) / 2f, area.y + (area.height - h) / 2f, w, h);
        }

        protected override void DrawPlay(Rect canvas)
        {
            G.Fill(canvas, G.Ink);
            var pic = PictureRect(canvas);
            if (_picture != null) GUI.DrawTexture(pic, _picture, ScaleMode.StretchToFill);
            else GUI.Label(new Rect(pic.x, pic.center.y - 20, pic.width, 40), (string)Session.Config["imageAlt"] ?? "", G.Center);

            var e = Event.current;
            if (e.type == EventType.MouseMove || e.type == EventType.MouseDrag || e.type == EventType.MouseDown)
                if (_open == null) _beam = e.mousePosition;

            if (Flashlight && _open == null)
            {
                var size = 520f;
                var r = new Rect(_beam.x - size / 2, _beam.y - size / 2, size, size);
                GUI.DrawTexture(r, G.Beam);
                G.Fill(new Rect(0, 0, canvas.width, r.y), new Color(0, 0, 0, 0.9f));
                G.Fill(new Rect(0, r.yMax, canvas.width, canvas.height - r.yMax), new Color(0, 0, 0, 0.9f));
                G.Fill(new Rect(0, r.y, r.x, size), new Color(0, 0, 0, 0.9f));
                G.Fill(new Rect(r.xMax, r.y, canvas.width - r.xMax, size), new Color(0, 0, 0, 0.9f));
            }

            foreach (var spot in _spots)
            {
                var at = new Vector2(pic.x + pic.width * spot.Pos.x / 100f, pic.y + pic.height * spot.Pos.y / 100f);
                var lit = !Flashlight || Vector2.Distance(at, _beam) < 230f || spot.Tagged != null || spot.Checked;
                if (spot.Tagged != null)
                {
                    var swing = Mathf.Sin((Time.time - spot.TaggedAt) * 6f) * 18f * Mathf.Exp(-(Time.time - spot.TaggedAt) * 1.5f);
                    G.Tag(at + new Vector2(0, -20), true, swing);
                    continue;
                }
                if (!lit) continue;
                var pulse = 1f + 0.12f * Mathf.Sin(Time.time * 5f + spot.Pos.x);
                var size = 54f * pulse;
                var old = GUI.color;
                GUI.color = spot.Checked ? new Color(0.7f, 0.75f, 0.8f, 0.7f) : G.Yellow;
                GUI.DrawTexture(new Rect(at.x - size / 2, at.y - size / 2, size, size), G.Ring);
                GUI.color = old;
                if (_open == null && GUI.Button(new Rect(at.x - 30, at.y - 30, 60, 60), GUIContent.none, GUIStyle.none))
                {
                    _open = spot;
                    _choosing = false;
                    spot.Checked = true;
                    ForgeGameAudio.Instance.Play(ForgeGameAudio.Cue.Whoosh, 0.5f);
                }
            }

            var left = _tags - _spots.Count(s => s.Tagged != null);
            var counter = new Rect(20, canvas.height - 70, 260, 52);
            G.Fill(counter, new Color(0, 0, 0, 0.75f));
            G.Tag(new Vector2(counter.x + 30, counter.y - 2), true, 0f);
            GUI.Label(new Rect(counter.x + 64, counter.y + 10, 200, 34), $"TAGS LEFT: {left}", G.Heading);

            if (_open != null) DrawSpotPanel(canvas, left);
        }

        private void DrawSpotPanel(Rect canvas, int left)
        {
            G.Fill(canvas, new Color(0, 0, 0, 0.35f));
            var h = _choosing ? 140 + 70 * _reasons.Count : 230;
            var inner = G.Panel(new Rect(330, Mathf.Max(80, (canvas.height - h) / 2f), 620, h), true);
            GUI.Label(new Rect(inner.x, inner.y, inner.width, 40), _open.Label.ToUpperInvariant(), G.Heading);
            if (!_choosing)
            {
                GUI.Label(new Rect(inner.x, inner.y + 44, inner.width, 60),
                    "Would this hurt someone? Tag it and say why, or leave it if it's fine.", G.Body);
                if (G.Button(new Rect(inner.x, inner.yMax - 62, 280, 58), (string)Session.Config["removeLabel"] ?? "Tag it", true, left > 0))
                {
                    _choosing = true;
                    ForgeGameAudio.Instance.Play(ForgeGameAudio.Cue.TagOut, 0.5f);
                }
                if (G.Button(new Rect(inner.xMax - 280, inner.yMax - 62, 280, 58), (string)Session.Config["proceedLabel"] ?? "It's fine", false))
                    _open = null;
                if (left == 0) GUI.Label(new Rect(inner.x, inner.y + 104, inner.width, 30), "You're out of tags.", G.Small);
                return;
            }
            GUI.Label(new Rect(inner.x, inner.y + 40, inner.width, 30), "What's wrong here?", G.Body);
            var y = inner.y + 80;
            foreach (var reason in _reasons)
            {
                if (G.Card(new Rect(inner.x, y, inner.width, 60), _reasonText[reason], G.Red))
                {
                    Hang(_open, reason);
                    return;
                }
                y += 68;
            }
            if (G.Button(new Rect(inner.xMax - 180, inner.yMax - 50, 180, 46), "Back", false)) _choosing = false;
        }

        private void Hang(Spot spot, string reason)
        {
            if (Session.Act($"tag:{spot.Id}:{reason}"))
            {
                spot.Tagged = reason;
                spot.TaggedAt = Time.time;
                ForgeGameAudio.Instance.Play(ForgeGameAudio.Cue.TagPlace, 0.9f);
            }
            _open = null;
            _choosing = false;
            var left = _tags - _spots.Count(s => s.Tagged != null);
            if (left == 0) Say("Last tag hung. Walk out when you're ready.", G.Orange);
        }

        protected override string ItemName(string id) => _spots.FirstOrDefault(s => s.Id == id)?.Label ?? id;

        protected override string ItemLesson(string id, ItemVerdict verdict)
        {
            var spot = _spots.FirstOrDefault(s => s.Id == id);
            var finding = spot?.Finding ?? "";
            if (verdict.Verdict == "partial" && verdict.Chose != null && _reasonText.TryGetValue(verdict.Chose, out var chose))
                return $"You tagged it, but for \"{chose}\" {finding}";
            if (verdict.Verdict == "wrong") return "You tagged this, but it's fine. " + finding;
            return finding;
        }
    }
}
