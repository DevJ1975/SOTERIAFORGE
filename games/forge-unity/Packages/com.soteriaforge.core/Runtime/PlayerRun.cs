using System;
using System.Collections.Generic;
using System.Linq;
using Newtonsoft.Json.Linq;

namespace SoteriaForge.Core
{
    /// <summary>One thing the learner can pick: a step of the procedure, an unsafe action,
    /// or (in a quiz) an answer. The id is what goes in the action log.</summary>
    public sealed class Choice
    {
        public string Id;
        public string Label;
        public bool IsStep;
    }

    /// <summary>What the player says after a pick.</summary>
    public sealed class Feedback
    {
        public bool Good;
        public bool Critical;
        public string Text = "";
    }

    /// <summary>
    /// A data-driven run of a content-pack lesson (docs/content-packs.md): the scenario and
    /// presentation from the cmi5 launch data, no game code per lesson.
    ///
    /// The score here is only for display. It follows forge-sim rules version 2 so the
    /// learner sees what the server will find, but the server replays the action log and
    /// its score is the one that counts. No clock is involved: nothing is ranked on speed.
    /// </summary>
    public sealed class PlayerRun
    {
        public const int Contract = 1;

        public string Kind { get; private set; } = "procedure";
        public string Title { get; private set; } = "";
        public string Briefing { get; private set; } = "";
        public string FaultBriefing { get; private set; } = "";
        public string FaultId { get; private set; }
        public bool Daily { get; private set; }
        public int Score => Math.Max(0, 100 - _deducted);
        public int Mistakes { get; private set; }
        /// <summary>Right picks in a row: the arcade combo. Resets on any mistake.</summary>
        public int Streak { get; private set; }
        public int BestStreak { get; private set; }
        public bool Finished { get; private set; }
        public bool Passed { get; private set; }
        public string EndReason { get; private set; } = "";
        public int StepsDone => _done.Count;
        public int StepsRequired => _required.Count;

        private readonly string _locale;
        private string _defaultLocale = "en";
        private readonly List<JObject> _steps = new List<JObject>();
        private readonly Dictionary<string, JObject> _deductions = new Dictionary<string, JObject>();
        private JObject _shownSteps, _shownDeductions;
        private JArray _questions;
        private readonly HashSet<string> _done = new HashSet<string>();
        private readonly HashSet<string> _required = new HashSet<string>();
        private int _passScore = 80, _penalty, _maxDeductions, _strikes, _deducted;
        private ulong _seed;
        private int _question;

        private PlayerRun(string locale) { _locale = locale; }

        /// <summary>Reads `LMS.LaunchData.launchParameters`. False when the lesson has no
        /// presentation (a bespoke build) or needs a newer player than this one.</summary>
        public static bool TryLoad(string launchParameters, string locale, out PlayerRun run, out string problem)
        {
            run = null;
            problem = "";
            if (string.IsNullOrEmpty(launchParameters))
            {
                problem = "This lesson has no content for the player.";
                return false;
            }
            JObject root;
            try { root = JObject.Parse(launchParameters); }
            catch (Exception) { problem = "The lesson's launch data can't be read."; return false; }
            var shown = root["presentation"] as JObject;
            var scenario = root["scenario"] as JObject;
            if (shown == null || scenario == null)
            {
                problem = "This lesson has no content for the player.";
                return false;
            }
            if ((int?)shown["player"] > Contract)
            {
                problem = "This lesson needs a newer version of the player. Reload the page.";
                return false;
            }
            run = new PlayerRun(locale);
            run.Load(root, scenario, shown);
            return true;
        }

        private void Load(JObject root, JObject scenario, JObject shown)
        {
            _defaultLocale = (string)shown["defaultLocale"] ?? "en";
            Kind = (string)shown["kind"] ?? "procedure";
            Title = Text(shown["title"]);
            Briefing = Text(shown["briefing"]);
            FaultId = (string)root["faultId"];
            Daily = root["challenge"]?.Type == JTokenType.String;
            ulong.TryParse((string)root["seed"] ?? "0", out _seed);
            _passScore = (int?)scenario["passScore"] ?? 80;
            _penalty = (int?)scenario["penaltyPoints"] ?? 0;
            _maxDeductions = (int?)scenario["maxDeductions"] ?? 0;
            _shownSteps = shown["steps"] as JObject ?? new JObject();
            _shownDeductions = shown["deductions"] as JObject ?? new JObject();
            _questions = shown["questions"] as JArray ?? new JArray();
            if (FaultId != null) FaultBriefing = Text(shown["faults"]?[FaultId]?["briefing"]);

            var faultRequires = new HashSet<string>();
            foreach (var fault in scenario["faults"] as JArray ?? new JArray())
            {
                if ((string)fault["id"] != FaultId) continue;
                foreach (var id in fault["requires"] as JArray ?? new JArray()) faultRequires.Add((string)id);
            }
            foreach (JObject step in scenario["steps"] as JArray ?? new JArray())
            {
                _steps.Add(step);
                var id = (string)step["id"];
                if ((bool?)step["required"] == true || faultRequires.Contains(id)) _required.Add(id);
            }
            foreach (JObject d in scenario["deductions"] as JArray ?? new JArray())
                _deductions[(string)d["id"]] = d;
        }

        /// <summary>The learner's language, then the lesson's default.</summary>
        public string Text(JToken value)
        {
            if (value is JObject map)
                return (string)map[_locale] ?? (string)map[_defaultLocale] ?? "";
            return value?.Type == JTokenType.String ? (string)value : "";
        }

        public string Prompt => Kind == "quiz" && _question < _questions.Count
            ? Text(_questions[_question]["prompt"]) : "";

        public int QuestionNumber => _question + 1;
        public int QuestionCount => _questions.Count;

        /// <summary>What to offer now, in a fixed order for this run's seed.</summary>
        public List<Choice> Choices()
        {
            var choices = new List<Choice>();
            if (Finished) return choices;
            if (Kind == "quiz")
            {
                if (_question >= _questions.Count) return choices;
                var step = (string)_questions[_question]["step"];
                choices.Add(new Choice { Id = step, Label = Label(_shownSteps, step), IsStep = true });
                foreach (var pair in _shownDeductions)
                    if ((string)pair.Value["question"] == step)
                        choices.Add(new Choice { Id = pair.Key, Label = Text(pair.Value["label"]) });
                return Shuffle(choices, _question);
            }
            foreach (var step in _steps)
            {
                var id = (string)step["id"];
                if (_done.Contains(id)) continue;
                var onlyIn = (string)_shownSteps[id]?["fault"];
                if (onlyIn != null && onlyIn != FaultId) continue; // not this run's condition
                choices.Add(new Choice { Id = id, Label = Label(_shownSteps, id), IsStep = true });
            }
            foreach (var id in _deductions.Keys)
                choices.Add(new Choice { Id = id, Label = Label(_shownDeductions, id) });
            return Shuffle(choices, _done.Count);
        }

        public string Hint(string stepId) => Text(_shownSteps[stepId]?["hint"]);

        /// <summary>Apply a pick. The caller also logs `choice.Id` with ForgeLesson.Perform.</summary>
        public Feedback Pick(Choice choice)
        {
            if (Finished) return new Feedback { Text = "" };
            if (_deductions.TryGetValue(choice.Id, out var d))
            {
                var critical = (bool?)d["critical"] == true;
                var points = (int?)d["points"] ?? 0;
                _deducted += points;
                Mistakes++;
                Streak = 0;
                if (!critical && points > 0) _strikes++;
                var text = Text(_shownDeductions[choice.Id]?["feedback"]);
                if (critical) End(false, "A critical error ends the run.");
                else if (_maxDeductions > 0 && _strikes >= _maxDeductions) End(false, "Too many mistakes this run.");
                return new Feedback { Good = false, Critical = critical, Text = text };
            }
            var step = _steps.FirstOrDefault(s => (string)s["id"] == choice.Id);
            if (step == null) return new Feedback { Text = "" };
            var missing = (step["after"] as JArray ?? new JArray())
                .Select(x => (string)x).Where(x => !_done.Contains(x)).ToList();
            if (missing.Count > 0)
            {
                _deducted += _penalty;
                Mistakes++;
                Streak = 0;
                return new Feedback
                {
                    Good = false,
                    Text = "Not yet. First: " + string.Join(", ", missing.Select(m => Label(_shownSteps, m))) + ".",
                };
            }
            _done.Add(choice.Id);
            Streak++;
            BestStreak = Math.Max(BestStreak, Streak);
            var why = Text(_shownSteps[choice.Id]?["why"]);
            if (Kind == "quiz") _question++;
            if (_required.All(_done.Contains)) End(Score >= _passScore, Score >= _passScore ? "" : "Below the pass mark.");
            return new Feedback { Good = true, Text = why };
        }

        private void End(bool passed, string reason)
        {
            Finished = true;
            Passed = passed;
            EndReason = reason;
        }

        private string Label(JObject shown, string id) => Text(shown[id]?["label"]);

        // Fisher–Yates with SplitMix64 on the run's seed and the turn: stable for a run (and
        // the same for everyone on a daily challenge), different from run to run.
        private List<Choice> Shuffle(List<Choice> items, int turn)
        {
            var state = _seed ^ (0x9E3779B97F4A7C15UL * (ulong)(turn + 1));
            for (var i = items.Count - 1; i > 0; i--)
            {
                state += 0x9E3779B97F4A7C15UL;
                var z = state;
                z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9UL;
                z = (z ^ (z >> 27)) * 0x94D049BB133111EBUL;
                z ^= z >> 31;
                var j = (int)(z % (ulong)(i + 1));
                (items[i], items[j]) = (items[j], items[i]);
            }
            return items;
        }
    }
}
