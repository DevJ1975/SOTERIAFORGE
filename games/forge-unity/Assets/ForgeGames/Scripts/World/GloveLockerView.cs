using System.Collections.Generic;
using System.Linq;
using SoteriaForge.Core.Games;
using Newtonsoft.Json.Linq;
using UnityEngine;
using G = SoteriaForge.Games.ForgeGameUi;

namespace SoteriaForge.Games
{
    /// <summary>
    /// The Glove Locker (HazCom glove chooser), a Switchboard game in a 3D room. Job
    /// cards come off the bench one at a time; the learner reads the job and its SDS
    /// section 8 line, then clips the card under the glove bin that job needs. One bin
    /// can take several cards, and one bin is "No gloves": at a spinning machine the
    /// right glove is none, and missing that one fails the run.
    ///
    /// The camera stays on the bench shot (Fable 5.2 brief: the gloves sell themselves
    /// by their bins and packaging, not by walking around). A job that names a machine
    /// has a "Look at the machine" button that leans in on it, so the placard on the
    /// drill press is something the learner can actually read before choosing.
    ///
    /// Actions: `patch:job:glove` (rules in docs/forge-games-rules.md). There's no
    /// drop: a job left on the bench at the end counts as missed.
    /// </summary>
    public sealed class GloveLockerView : ForgeGameScreen
    {
        private sealed class Job
        {
            public string Id, Text, Excerpt, Feedback;
            public string Clipped;
        }

        private sealed class Bin
        {
            public string Id, Label, Detail;
            public ForgeSpot3D Place;
            public int Cards;
        }

        private readonly List<Job> _jobs = new List<Job>();
        private readonly List<Bin> _bins = new List<Bin>();
        private ForgeWorld _world;
        private ForgeCameraRig _rig;
        private int _current;
        private Bin _hover, _confirm;
        private bool _looking;
        private Rect _card, _dialog;

        protected override bool ShowsWorld => true;
        protected override string BriefingArt => "bench-bg";
        protected override string FinishLabel => "DONE";

        protected override string HowToPlay =>
            "Read the job card on the left, then tap the glove bin that job needs (or press its number, 1 to 9). " +
            "One glove can serve more than one job. A missed life-safety call fails the shift.";

        private Job Current => _current >= 0 && _current < _jobs.Count ? _jobs[_current] : null;

        protected override void Prepare()
        {
            _world = ForgeWorld.Current;
            _rig = _world != null ? _world.Rig : null;
            var config = Session.Config;
            foreach (JObject s in config["sockets"] as JArray ?? new JArray())
            {
                var id = (string)s["id"];
                _bins.Add(new Bin
                {
                    Id = id,
                    Label = (string)s["label"] ?? id,
                    Detail = (string)s["detail"] ?? "",
                    Place = _world != null ? _world.Spot(id) : null,
                });
            }
            foreach (JObject c in config["calls"] as JArray ?? new JArray())
            {
                _jobs.Add(new Job
                {
                    Id = (string)c["id"],
                    Text = (string)c["job"] ?? (string)c["id"],
                    Excerpt = (string)c["excerpt"] ?? "",
                    Feedback = (string)c["feedback"] ?? "",
                });
            }
            if (_rig != null && _world.Stands.Count > 0) _rig.Stand(_world.Stands[0], true);
        }

        protected override void OnBegin()
        {
            ForgeGameAudio.Instance.Voice("ray-glove-intro");
            if (_world != null && !string.IsNullOrEmpty(_world.RoomTone)) ForgeGameAudio.Instance.Loop(_world.RoomTone, 0.3f);
            ForgeGameAudio.Instance.Play("paper-lift", 0.5f);
        }

        protected override void OnEnded(GameOutcome outcome)
        {
            ForgeGameAudio.Instance.Loop(null);
            ForgeGameAudio.Instance.Voice(outcome.Critical != null ? "ray-glove-critical" : outcome.Passed ? "ray-glove-pass" : "ray-glove-not-yet");
        }

        protected override void DrawPlay(Rect canvas)
        {
            if (_world == null || _rig == null)
            {
                G.Fill(canvas, G.Ink);
                GUI.Label(new Rect(240, 320, 800, 80), "The glove locker didn't load. Close the lesson and open it again.", G.Center);
                return;
            }
            _dialog = Rect.zero;
            DrawCard(canvas);
            DrawBinNumbers();
            if (_confirm != null) DrawConfirm(canvas);
            Keys();
            Pointer();
        }

        // ---- the job card ----

        private void DrawCard(Rect canvas)
        {
            _card = new Rect(16, 76, 420, canvas.height - 92);
            var job = Current;
            var inner = G.Panel(_card, true);
            var done = _jobs.Count(j => j.Clipped != null);
            if (job == null)
            {
                GUI.Label(new Rect(inner.x, inner.y, inner.width, 40), "ALL JOBS CLIPPED", G.Heading);
                GUI.Label(new Rect(inner.x, inner.y + 48, inner.width, 120), "Every card is under a bin. Press DONE to send the crew out.", G.Body);
                return;
            }
            GUI.Label(new Rect(inner.x, inner.y, inner.width, 30), $"JOB {_current + 1} OF {_jobs.Count}   ·   {done} CLIPPED", G.Small);
            var y = inner.y + 32;
            var h = G.Heading.CalcHeight(new GUIContent(job.Text), inner.width);
            GUI.Label(new Rect(inner.x, y, inner.width, h), job.Text, G.Heading);
            y += h + 14;
            if (!string.IsNullOrEmpty(job.Excerpt))
            {
                // The SDS line reads like paper: dark ink on a light slip.
                var eh = G.Small.CalcHeight(new GUIContent(job.Excerpt), inner.width - 28) + 24;
                var slip = new Rect(inner.x, y, inner.width, eh);
                G.Fill(slip, G.Paper);
                G.Fill(new Rect(slip.x, slip.y, 6, slip.height), G.Orange);
                var ink = new GUIStyle(G.Small) { normal = { textColor = G.Ink } };
                GUI.Label(new Rect(slip.x + 18, slip.y + 12, slip.width - 28, eh - 24), job.Excerpt, ink);
                y += eh + 14;
            }
            var machine = Machine(job);
            if (machine != null)
            {
                var label = _looking ? "BACK TO THE BENCH" : "LOOK AT THE MACHINE";
                if (G.Button(new Rect(inner.x, y, inner.width, 50), label, false, !_rig.Moving)) ToggleLook(machine);
                y += 60;
            }
            GUI.Label(new Rect(inner.x, y, inner.width, 60), "Tap the bin this job needs.", G.Small);
            // Step through the cards still on the bench, in either direction.
            if (G.Button(new Rect(inner.x, inner.yMax - 52, 120, 48), "‹ PREV", false, Waiting().Count > 1)) Step(-1);
            if (G.Button(new Rect(inner.xMax - 120, inner.yMax - 52, 120, 48), "NEXT ›", false, Waiting().Count > 1)) Step(1);
        }

        /// <summary>A job that names a machine gets a close look at it (spot id "job-&lt;id&gt;").</summary>
        private ForgeSpot3D Machine(Job job) => _world.Spot("job-" + job.Id);

        private void ToggleLook(ForgeSpot3D machine)
        {
            _looking = !_looking;
            if (_looking) _rig.Lean(machine, _rig.At);
            else _rig.Back();
            ForgeGameAudio.Instance.Play(ForgeGameAudio.Cue.Whoosh, 0.35f);
        }

        /// <summary>Faint bin numbers for keyboard play, and the hovered bin's name and glove.</summary>
        private void DrawBinNumbers()
        {
            if (_looking) return;
            for (var i = 0; i < _bins.Count; i++)
            {
                var bin = _bins[i];
                if (bin.Place == null) continue;
                var screen = _rig.Camera.WorldToScreenPoint(bin.Place.Center + Vector3.up * 0.2f);
                if (screen.z <= 0f) continue;
                var at = G.ScreenToCanvas(screen);
                var hot = bin == _hover || bin == _confirm;
                G.Lamp(at, hot ? 15 : 12, hot ? G.Yellow : new Color(0, 0, 0, 0.65f));
                GUI.Label(new Rect(at.x - 15, at.y - 15, 30, 30), (i + 1).ToString(), G.Center);
                if (bin == _hover && _confirm == null)
                {
                    var tip = new Rect(at.x - 150, at.y - 92, 300, 70);
                    G.Fill(tip, new Color(0.05f, 0.06f, 0.07f, 0.9f));
                    GUI.Label(new Rect(tip.x + 10, tip.y + 4, tip.width - 20, 30), $"<b>{bin.Label}</b>", G.Body);
                    GUI.Label(new Rect(tip.x + 10, tip.y + 34, tip.width - 20, 34), bin.Detail, G.Small);
                }
            }
        }

        private void DrawConfirm(Rect canvas)
        {
            _dialog = new Rect(canvas.width - 520, 220, 500, 230);
            var inner = G.Panel(_dialog, true);
            GUI.Label(new Rect(inner.x, inner.y, inner.width, 40), _confirm.Label.ToUpperInvariant(), G.Heading);
            GUI.Label(new Rect(inner.x, inner.y + 40, inner.width, 60), _confirm.Detail, G.Small);
            GUI.Label(new Rect(inner.x, inner.y + 80, inner.width, 40), "Clip this job card here?", G.Body);
            if (G.Button(new Rect(inner.x, inner.yMax - 56, 220, 52), "CLIP IT")) Clip(_confirm);
            else if (G.Button(new Rect(inner.xMax - 180, inner.yMax - 56, 180, 52), "BACK", false)) _confirm = null;
        }

        // ---- input ----

        private void Keys()
        {
            var e = Event.current;
            if (e.type != EventType.KeyDown || Current == null) return;
            switch (e.keyCode)
            {
                case KeyCode.Escape:
                    if (_confirm != null) _confirm = null;
                    else if (_looking) ToggleLook(Machine(Current));
                    break;
                case KeyCode.Return:
                case KeyCode.KeypadEnter:
                    if (_confirm != null) Clip(_confirm);
                    break;
                case KeyCode.LeftArrow: Step(-1); break;
                case KeyCode.RightArrow: Step(1); break;
                default:
                    var n = e.keyCode - KeyCode.Alpha1;
                    if (n < 0 || n > 8) n = e.keyCode - KeyCode.Keypad1;
                    if (n >= 0 && n < _bins.Count && !_looking) Choose(_bins[n]);
                    else return;
                    break;
            }
            e.Use();
        }

        private void Pointer()
        {
            var e = Event.current;
            var p = e.mousePosition;
            var blocked = p.y < 64 || _card.Contains(p) || _dialog.Contains(p) || _looking;
            if (e.type == EventType.MouseMove) _hover = blocked ? null : Find(_world.Pick(G.CanvasToScreen(p)));
            else if (e.type == EventType.MouseUp && !blocked && !_rig.Moving)
            {
                var bin = Find(_world.Pick(G.CanvasToScreen(p)));
                if (bin != null) { Choose(bin); e.Use(); }
            }
        }

        // ---- actions ----

        private Bin Find(ForgeSpot3D place) => place == null ? null : _bins.FirstOrDefault(b => b.Place == place);

        private List<int> Waiting() => Enumerable.Range(0, _jobs.Count).Where(i => _jobs[i].Clipped == null).ToList();

        private void Step(int by)
        {
            var waiting = Waiting();
            if (waiting.Count == 0) return;
            var at = waiting.IndexOf(_current);
            _current = waiting[((at < 0 ? 0 : at + by) % waiting.Count + waiting.Count) % waiting.Count];
            _confirm = null;
            if (_looking) ToggleLook(null);
            ForgeGameAudio.Instance.Play("paper-lift", 0.4f);
        }

        private void Choose(Bin bin)
        {
            if (Current == null) return;
            _confirm = bin;
            ForgeGameAudio.Instance.Play("glove-snap", 0.6f);
        }

        private void Clip(Bin bin)
        {
            var job = Current;
            _confirm = null;
            if (job == null || !Session.Act($"patch:{job.Id}:{bin.Id}")) return;
            job.Clipped = bin.Id;
            ClipCard(bin);
            ForgeGameAudio.Instance.Play("clip-clack", 0.9f);
            var waiting = Waiting();
            var later = waiting.Where(i => i > _current).ToList();
            _current = later.Count > 0 ? later[0] : waiting.Count > 0 ? waiting[0] : -1;
            if (_current >= 0) ForgeGameAudio.Instance.Play("paper-lift", 0.4f);
            else Say("Every job has a glove. Press DONE when you're happy with them.", G.Orange, 4f);
        }

        /// <summary>A paper card hung under the bin, each new one a little lower and askew.</summary>
        private void ClipCard(Bin bin)
        {
            bin.Cards++;
            if (bin.Place == null || _world.CardMaterial == null) return;
            var stand = _rig.At != null ? _rig.At.transform.position : _rig.transform.position;
            var front = bin.Place.Front(stand);
            var pivot = new GameObject("Card " + bin.Id + " " + bin.Cards).transform;
            pivot.SetParent(bin.Place.transform, true);
            var drop = 0.11f + 0.035f * (bin.Cards - 1);
            pivot.SetPositionAndRotation(front.position - Vector3.up * drop + front.rotation * new Vector3(0.04f * (bin.Cards - 1), 0f, -0.01f * bin.Cards), front.rotation);
            var quad = GameObject.CreatePrimitive(PrimitiveType.Quad);
            Destroy(quad.GetComponent<Collider>());
            quad.transform.SetParent(pivot, false);
            quad.transform.localScale = new Vector3(0.13f, 0.08f, 1f);
            quad.transform.localPosition = new Vector3(0f, -0.04f, 0f);
            quad.transform.localRotation = Quaternion.Euler(0f, 0f, Random.Range(-6f, 6f));
            quad.GetComponent<Renderer>().sharedMaterial = _world.CardMaterial;
            pivot.gameObject.AddComponent<ForgeSwing>().Degrees = 12f;
        }

        // ---- debrief ----

        protected override string ItemName(string id) => _jobs.FirstOrDefault(j => j.Id == id)?.Text ?? id;

        protected override string ItemLesson(string id, ItemVerdict verdict)
        {
            var feedback = _jobs.FirstOrDefault(j => j.Id == id)?.Feedback ?? "";
            if (verdict.Verdict == "wrong" && verdict.Chose != null)
                return $"You picked {_bins.FirstOrDefault(b => b.Id == verdict.Chose)?.Label ?? verdict.Chose}. {feedback}";
            if (verdict.Verdict == "missed") return "This card was left on the bench. " + feedback;
            return feedback;
        }
    }
}
