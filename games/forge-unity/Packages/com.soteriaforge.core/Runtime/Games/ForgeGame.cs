using System;
using System.Collections.Generic;
using System.Linq;
using Newtonsoft.Json.Linq;

namespace SoteriaForge.Core.Games
{
    /// <summary>What the launch seed decided for a run (forge-sim <c>games::plan</c>).</summary>
    public sealed class GamePlan
    {
        public string Template = "";
        /// <summary>Item, call or beat ids in play order.</summary>
        public List<string> Order = new List<string>();
        /// <summary>Conveyor Sort: <see cref="Order"/> dealt into waves.</summary>
        public List<List<string>> Waves = new List<List<string>>();
        /// <summary>Procedure Bench: the inherited job in play, or null.</summary>
        public string Inherited;
        /// <summary>Procedure Bench: the condition in play, or null.</summary>
        public string Condition;
    }

    public sealed class ItemVerdict
    {
        public string Id = "";
        /// <summary>"correct", "partial", "wrong" or "missed".</summary>
        public string Verdict = "";
        public bool Critical;
        public string Chose;
    }

    public sealed class GameOutcome
    {
        public int Score;
        public bool Passed;
        public string Critical;
        public List<string> MissedRequired = new List<string>();
        public bool TooFast;
        public string FaultId;
        public long DurationMs;
        public int Mistakes;
        public int TimeBonus;
        public long Hats;
        public int ArcadePoints;
        public List<ItemVerdict> Items = new List<ItemVerdict>();
        /// <summary>Ordered Shift Call: beats off the learner's path (not scored).</summary>
        public List<string> Skipped = new List<string>();
    }

    /// <summary>The action log would be impossible: the server would reject it.</summary>
    public sealed class GameLogException : Exception
    {
        public GameLogException(string message) : base(message) { }
    }

    /// <summary>
    /// The Forge game rulebooks (forge-sim scenario format 3), mirrored in C# so the game
    /// can show the learner the score the server will find. The server replays the log
    /// with the Rust original and its result is the one that counts. Kept in step by
    /// Tests/Editor/Fixtures/forge-games-golden.json, which the Rust tests write; see
    /// docs/forge-games-rules.md.
    ///
    /// This class doesn't validate game files: they are checked when a lesson is seeded.
    /// </summary>
    public static class ForgeGame
    {
        public const int RulesVersion = 3;
        public const int Format = 3;
        public const int MaxTimeBonus = 15;
        public const int MaxWager = 3;

        // ------------------------------------------------------------------ RNG + plan

        /// <summary>SplitMix64, exactly as forge-sim's Rng.</summary>
        public sealed class Rng
        {
            private ulong _state;
            public Rng(ulong seed) { _state = seed; }

            public ulong NextU64()
            {
                unchecked
                {
                    _state += 0x9E3779B97F4A7C15UL;
                    var z = _state;
                    z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9UL;
                    z = (z ^ (z >> 27)) * 0x94D049BB133111EBUL;
                    return z ^ (z >> 31);
                }
            }

            public ulong Below(ulong n)
            {
                if (n == 0) throw new ArgumentOutOfRangeException(nameof(n));
                var zone = ulong.MaxValue - (ulong.MaxValue % n);
                while (true)
                {
                    var value = NextU64();
                    if (value < zone) return value % n;
                }
            }
        }

        private static JArray Arr(JToken t) => t as JArray ?? new JArray();
        private static string S(JToken t) => t?.Type == JTokenType.String ? (string)t : null;
        private static bool B(JToken t) => t?.Type == JTokenType.Boolean && (bool)t;

        private static List<string> Shuffled(IEnumerable<string> ids, Rng rng)
        {
            var list = ids.ToList();
            for (var i = list.Count - 1; i >= 1; i--)
            {
                var j = (int)rng.Below((ulong)i + 1);
                (list[i], list[j]) = (list[j], list[i]);
            }
            return list;
        }

        public static GamePlan Plan(JObject game, ulong seed)
        {
            var g = (JObject)game["game"];
            var template = S(g["template"]) ?? "";
            var rng = new Rng(seed);
            var plan = new GamePlan { Template = template };
            switch (template)
            {
                case "conveyor_sort":
                {
                    plan.Order = Shuffled(Arr(g["items"]).Select(i => S(i["id"])), rng);
                    var waves = (int)g["waves"];
                    var size = plan.Order.Count / waves;
                    var extra = plan.Order.Count % waves;
                    var sizes = Enumerable.Range(0, waves).Select(w => size + (w < extra ? 1 : 0)).Reverse();
                    var at = 0;
                    foreach (var n in sizes)
                    {
                        plan.Waves.Add(plan.Order.GetRange(at, n));
                        at += n;
                    }
                    break;
                }
                case "switchboard":
                    plan.Order = Shuffled(Arr(g["calls"]).Select(i => S(i["id"])), rng);
                    break;
                case "shift_call":
                    // A role-play ("ordered") tells a story, so it isn't shuffled.
                    plan.Order = B(g["ordered"]) ? StoryOrder(Arr(g["beats"])) : Shuffled(Arr(g["beats"]).Select(i => S(i["id"])), rng);
                    break;
                case "procedure_bench":
                {
                    var jobs = Arr(g["inherited"]);
                    if (jobs.Count > 0)
                    {
                        var pick = (int)rng.Below((ulong)jobs.Count + 1);
                        plan.Inherited = pick < jobs.Count ? S(jobs[pick]["id"]) : null;
                    }
                    var conditions = Arr(g["conditions"]);
                    if (conditions.Count > 0)
                    {
                        ulong total = 0;
                        foreach (var c in conditions) total += Weight(c);
                        var pick = rng.Below(total);
                        foreach (var c in conditions)
                        {
                            if (pick < Weight(c)) { plan.Condition = S(c["id"]); break; }
                            pick -= Weight(c);
                        }
                    }
                    break;
                }
            }
            return plan;
        }

        private static ulong Weight(JToken c) => (ulong?)c["weight"] ?? 1UL;

        /// <summary>The file's order, except a beat never comes before the beat it waits
        /// on (forge-sim ShiftCall::story_order).</summary>
        private static List<string> StoryOrder(JArray beats)
        {
            var order = new List<string>();
            while (order.Count < beats.Count)
            {
                var before = order.Count;
                foreach (var beat in beats)
                {
                    var id = S(beat["id"]);
                    if (order.Contains(id)) continue;
                    var gate = beat["after"] as JObject;
                    if (gate == null || order.Contains(S(gate["beat"]))) { order.Add(id); break; }
                }
                if (order.Count == before) break;
            }
            return order;
        }

        /// <summary>
        /// Ordered Shift Call: is the beat on the learner's path, given their answers so
        /// far? Null while the beat it waits on hasn't been answered. The role-play view
        /// uses this to pick the next scene.
        /// </summary>
        public static bool? BeatLive(JObject g, string id, IReadOnlyDictionary<string, string> answered)
        {
            var beat = Arr(g["beats"]).FirstOrDefault(x => S(x["id"]) == id);
            if (beat == null) return null;
            if (!(beat["after"] is JObject gate)) return true;
            var parent = S(gate["beat"]);
            var up = BeatLive(g, parent, answered);
            if (up != true) return up;
            if (!answered.TryGetValue(parent, out var chose)) return null;
            var choice = S(gate["choice"]);
            return choice == null || choice == chose;
        }

        // ------------------------------------------------------------------ replay

        private sealed class Tally
        {
            public int Earned, Total;
            public int? Cap;
            public long Hats;
            public int Mistakes;
            public string Critical;
            public readonly List<string> Missed = new List<string>();
            public readonly List<ItemVerdict> Items = new List<ItemVerdict>();
            public readonly List<string> Skipped = new List<string>();

            public void Wrong(string id, bool critical)
            {
                Mistakes++;
                if (critical && Critical == null) Critical = id;
            }
        }

        private static (string verb, string[] args) Parts(string step)
        {
            var bits = (step ?? "").Split(':');
            return (bits[0], bits.Skip(1).ToArray());
        }

        private static void Expect(string[] args, int n, int index, string verb)
        {
            if (args.Length != n) throw Bad(index, $"{verb} takes {n} argument(s)");
        }

        private static GameLogException Bad(int index, string why) => new GameLogException($"action {index}: {why}");

        /// <summary>Score a run from its log. Throws <see cref="GameLogException"/> for a log
        /// the server would reject.</summary>
        public static GameOutcome Replay(JObject game, ulong seed, IList<(long t, string step)> log)
        {
            var plan = Plan(game, seed);
            var g = (JObject)game["game"];
            long last = 0;
            for (var i = 0; i < log.Count; i++)
            {
                if (log[i].t < last) throw Bad(i, "goes back in time");
                last = log[i].t;
            }
            var tally = new Tally();
            switch (plan.Template)
            {
                case "hazard_hunt": Hunt(g, log, tally); break;
                case "conveyor_sort": Conveyor(g, plan, log, tally); break;
                case "switchboard": Switchboard(g, log, tally); break;
                case "shift_call": ShiftCall(g, plan, log, tally); break;
                case "procedure_bench": Bench(g, plan, log, tally); break;
                default: throw new GameLogException($"unknown template {plan.Template}");
            }

            var score = Percent(tally.Earned, tally.Total);
            if (tally.Cap.HasValue) score = Math.Min(score, tally.Cap.Value);
            var min = (long?)game["minDurationMs"] ?? 0;
            var tooFast = last < min;
            var pass = (int?)game["passScore"] ?? 0;
            var passed = score >= pass && tally.Critical == null && tally.Missed.Count == 0 && !tooFast;
            var bonus = passed ? TimeBonus((long?)game["parTimeMs"] ?? 0, last) : 0;
            var arcade = (score + bonus) * 10L + tally.Hats * 5;
            string fault;
            if (plan.Inherited != null && plan.Condition != null) fault = plan.Inherited + "+" + plan.Condition;
            else fault = plan.Inherited ?? plan.Condition;
            return new GameOutcome
            {
                Score = score,
                Passed = passed,
                Critical = tally.Critical,
                MissedRequired = tally.Missed,
                TooFast = tooFast,
                FaultId = fault,
                DurationMs = last,
                Mistakes = tally.Mistakes,
                TimeBonus = bonus,
                Hats = tally.Hats,
                ArcadePoints = (int)Math.Min(int.MaxValue, Math.Max(0, arcade)),
                Items = tally.Items,
                Skipped = tally.Skipped,
            };
        }

        public static int Percent(int part, int whole)
        {
            if (whole <= 0) return 0;
            return (int)(((long)part * 200 + whole) / ((long)whole * 2));
        }

        public static int TimeBonus(long parMs, long tookMs)
        {
            if (parMs <= 0 || tookMs >= parMs * 2) return 0;
            if (tookMs <= parMs) return MaxTimeBonus;
            return (int)(MaxTimeBonus * (parMs * 2 - tookMs) / parMs);
        }

        private static void Hunt(JObject g, IList<(long t, string step)> log, Tally tally)
        {
            var spots = Arr(g["spots"]);
            var reasons = new HashSet<string>(Arr(g["reasons"]).Select(S));
            var tags = (int)g["tags"];
            var tagged = new Dictionary<string, string>();
            for (var i = 0; i < log.Count; i++)
            {
                var (verb, args) = Parts(log[i].step);
                if (verb != "tag") throw Bad(i, $"hazard hunt has no {verb} action");
                Expect(args, 2, i, "tag");
                var spot = spots.FirstOrDefault(s => S(s["id"]) == args[0]) ?? throw Bad(i, $"no spot {args[0]}");
                if (!reasons.Contains(args[1])) throw Bad(i, $"no reason {args[1]}");
                if (tagged.ContainsKey(args[0])) throw Bad(i, "already tagged");
                if (tagged.Count >= tags) throw Bad(i, "out of tags");
                if (S(spot["reason"]) == null) tally.Wrong(args[0], false);
                tagged[args[0]] = args[1];
            }
            var decoys = 0;
            foreach (var spot in spots)
            {
                var id = S(spot["id"]);
                var reason = S(spot["reason"]);
                tagged.TryGetValue(id, out var chose);
                string verdict;
                if (reason != null) verdict = chose == null ? "missed" : chose == reason ? "correct" : "partial";
                else verdict = chose == null ? "correct" : "wrong";
                var critical = B(spot["critical"]);
                if (reason != null)
                {
                    tally.Total += 2;
                    tally.Earned += verdict == "correct" ? 2 : verdict == "partial" ? 1 : 0;
                    if (verdict == "missed" && critical)
                    {
                        tally.Missed.Add(id);
                        if (tally.Critical == null) tally.Critical = id;
                    }
                }
                else if (verdict == "wrong") decoys++;
                tally.Items.Add(new ItemVerdict { Id = id, Verdict = verdict, Critical = critical, Chose = chose });
            }
            tally.Earned = Math.Max(0, tally.Earned - decoys);
        }

        private static void Conveyor(JObject g, GamePlan plan, IList<(long t, string step)> log, Tally tally)
        {
            var items = Arr(g["items"]);
            var bins = new HashSet<string>(Arr(g["bins"]).Select(S));
            var holdSlots = (int?)g["holdSlots"] ?? 0;
            var waveOf = new Dictionary<string, int>();
            for (var w = 0; w < plan.Waves.Count; w++)
                foreach (var id in plan.Waves[w]) waveOf[id] = w;
            var resolved = new Dictionary<string, string>();
            var held = new HashSet<string>();
            for (var i = 0; i < log.Count; i++)
            {
                var (verb, args) = Parts(log[i].step);
                var id = args.Length > 0 ? args[0] : "";
                var item = items.FirstOrDefault(x => S(x["id"]) == id) ?? throw Bad(i, $"no item {id}");
                if (resolved.ContainsKey(id)) throw Bad(i, "already off the belt");
                if (!held.Contains(id))
                {
                    var wave = waveOf[id];
                    if (items.Any(x => waveOf[S(x["id"])] < wave && !resolved.ContainsKey(S(x["id"])) && !held.Contains(S(x["id"]))))
                        throw Bad(i, "an earlier wave is still on the belt");
                }
                switch (verb)
                {
                    case "hold":
                        Expect(args, 1, i, "hold");
                        if (held.Contains(id) || held.Count >= holdSlots) throw Bad(i, "hold bay full");
                        held.Add(id);
                        break;
                    case "sort":
                        Expect(args, 2, i, "sort");
                        if (!bins.Contains(args[1])) throw Bad(i, $"no bin {args[1]}");
                        held.Remove(id);
                        if (args[1] != S(item["to"])) tally.Wrong(id, B(item["critical"]));
                        resolved[id] = args[1];
                        break;
                    case "miss":
                        Expect(args, 1, i, "miss");
                        if (held.Contains(id)) throw Bad(i, "a held item can't fall off");
                        resolved[id] = null;
                        break;
                    default: throw Bad(i, $"conveyor sort has no {verb} action");
                }
            }
            Routed(items, resolved, tally);
        }

        private static void Switchboard(JObject g, IList<(long t, string step)> log, Tally tally)
        {
            var calls = Arr(g["calls"]);
            var sockets = new HashSet<string>(Arr(g["sockets"]).Select(S));
            var resolved = new Dictionary<string, string>();
            for (var i = 0; i < log.Count; i++)
            {
                var (verb, args) = Parts(log[i].step);
                var id = args.Length > 0 ? args[0] : "";
                var call = calls.FirstOrDefault(x => S(x["id"]) == id) ?? throw Bad(i, $"no call {id}");
                if (resolved.ContainsKey(id)) throw Bad(i, "already answered");
                switch (verb)
                {
                    case "patch":
                        Expect(args, 2, i, "patch");
                        if (!sockets.Contains(args[1])) throw Bad(i, $"no socket {args[1]}");
                        if (args[1] != S(call["to"])) tally.Wrong(id, B(call["critical"]));
                        resolved[id] = args[1];
                        break;
                    case "drop":
                        Expect(args, 1, i, "drop");
                        resolved[id] = null;
                        break;
                    default: throw Bad(i, $"switchboard has no {verb} action");
                }
            }
            Routed(calls, resolved, tally);
        }

        private static void Routed(JArray items, Dictionary<string, string> resolved, Tally tally)
        {
            foreach (var item in items)
            {
                var id = S(item["id"]);
                resolved.TryGetValue(id, out var chose);
                var verdict = chose == null ? "missed" : chose == S(item["to"]) ? "correct" : "wrong";
                var critical = B(item["critical"]);
                tally.Total += 1;
                if (verdict == "correct") tally.Earned += 1;
                if (verdict == "missed" && critical) tally.Missed.Add(id);
                tally.Items.Add(new ItemVerdict { Id = id, Verdict = verdict, Critical = critical, Chose = chose });
            }
        }

        private static void ShiftCall(JObject g, GamePlan plan, IList<(long t, string step)> log, Tally tally)
        {
            var ordered = B(g["ordered"]);
            var beats = Arr(g["beats"]);
            var started = new Dictionary<string, long>();
            var stopped = new Dictionary<string, long>();
            var answered = new Dictionary<string, string>();
            for (var i = 0; i < log.Count; i++)
            {
                var (verb, args) = Parts(log[i].step);
                var id = args.Length > 0 ? args[0] : "";
                var beat = beats.FirstOrDefault(x => S(x["id"]) == id) ?? throw Bad(i, $"no beat {id}");
                switch (verb)
                {
                    case "start":
                        Expect(args, 1, i, "start");
                        if (started.ContainsKey(id)) throw Bad(i, "started twice");
                        if (ordered)
                        {
                            var live = BeatLive(g, id, answered);
                            if (live == null) throw Bad(i, $"beat {id} isn't open yet");
                            if (live == false) throw Bad(i, $"beat {id} isn't on this path");
                            foreach (var earlier in plan.Order.TakeWhile(b => b != id))
                                if (BeatLive(g, earlier, answered) == true && !answered.ContainsKey(earlier))
                                    throw Bad(i, $"beat {earlier} comes first");
                        }
                        started[id] = log[i].t;
                        break;
                    case "stop":
                        Expect(args, 1, i, "stop");
                        if (!started.ContainsKey(id) || answered.ContainsKey(id)) throw Bad(i, "STOP out of turn");
                        if (!stopped.ContainsKey(id)) stopped[id] = log[i].t;
                        break;
                    case "answer":
                        Expect(args, 3, i, "answer");
                        if (!started.ContainsKey(id) || answered.ContainsKey(id)) throw Bad(i, "not waiting for an answer");
                        if (!Arr(beat["choices"]).Select(S).Contains(args[1])) throw Bad(i, $"no choice {args[1]}");
                        if (!uint.TryParse(args[2], out var hats) || hats < 1 || hats > MaxWager) throw Bad(i, "wager 1 to 3");
                        var right = args[1] == S(beat["correct"]);
                        tally.Hats += right ? hats : -(long)hats;
                        if (!right) tally.Wrong(id, B(beat["critical"]));
                        answered[id] = args[1];
                        break;
                    default: throw Bad(i, $"shift call has no {verb} action");
                }
            }
            foreach (var beat in beats)
            {
                var id = S(beat["id"]);
                if (BeatLive(g, id, answered) != true) { tally.Skipped.Add(id); continue; }
                answered.TryGetValue(id, out var chose);
                var verdict = chose == null ? "missed" : chose == S(beat["correct"]) ? "correct" : "wrong";
                var critical = B(beat["critical"]);
                tally.Total += 1;
                if (verdict == "correct")
                {
                    tally.Earned += 1;
                    if (beat["stopWindow"] is JArray w && started.TryGetValue(id, out var s) && stopped.TryGetValue(id, out var st))
                    {
                        var at = st - s;
                        if (at >= (long)w[0] && at <= (long)w[1]) tally.Hats += 1;
                    }
                }
                if (verdict == "missed" && critical) tally.Missed.Add(id);
                tally.Items.Add(new ItemVerdict { Id = id, Verdict = verdict, Critical = critical, Chose = chose });
            }
        }

        private static void Bench(JObject g, GamePlan plan, IList<(long t, string step)> log, Tally tally)
        {
            var steps = Arr(g["steps"]);
            var traps = Arr(g["traps"]);
            var job = plan.Inherited == null ? null : Arr(g["inherited"]).FirstOrDefault(j => S(j["id"]) == plan.Inherited);
            var wrong = job == null ? null : S(job["wrong"]);
            var done = new HashSet<string>(job == null ? Enumerable.Empty<string>() : Arr(job["done"]).Select(S));
            var preDone = new HashSet<string>(done);
            var flagged = false;
            var badOrder = new HashSet<string>();
            var penalty = 0;

            for (var i = 0; i < log.Count; i++)
            {
                var (verb, args) = Parts(log[i].step);
                var id = args.Length > 0 ? args[0] : "";
                var trap = traps.FirstOrDefault(x => S(x["id"]) == id);
                if (trap != null)
                {
                    if (verb != "do" || args.Length != 1) throw Bad(i, $"{id} is a trap: only do:{id}");
                    penalty++;
                    tally.Wrong(id, B(trap["critical"]));
                    continue;
                }
                var step = steps.FirstOrDefault(x => S(x["id"]) == id) ?? throw Bad(i, $"no step {id}");
                var onlyWhen = S(step["onlyWhen"]);
                var inPlay = onlyWhen == null || onlyWhen == plan.Condition;
                if (verb == "do" && !inPlay)
                {
                    Expect(args, 1, i, "do");
                    penalty++;
                    tally.Wrong(id, false);
                }
                else if (verb == "flag")
                {
                    Expect(args, 1, i, "flag");
                    if (wrong != null && wrong == id) flagged = true;
                    else
                    {
                        penalty++;
                        tally.Wrong("flag:" + id, false);
                    }
                }
                else if (verb == "do")
                {
                    Expect(args, 1, i, "do");
                    if (done.Contains(id)) continue;
                    var wrongUnflagged = wrong == id && !flagged;
                    var missing = Arr(step["after"]).Select(S).Where(d => !done.Contains(d)).ToList();
                    if (missing.Count == 0 && !wrongUnflagged) done.Add(id);
                    else
                    {
                        penalty++;
                        if (B(step["critical"])) badOrder.Add(id);
                    }
                }
                else throw Bad(i, $"procedure bench has no {verb} action");
            }

            foreach (var step in steps)
            {
                var id = S(step["id"]);
                if (preDone.Contains(id)) continue;
                var onlyWhen = S(step["onlyWhen"]);
                if (onlyWhen != null && onlyWhen != plan.Condition) continue;
                var ok = done.Contains(id);
                tally.Total += 1;
                if (ok) tally.Earned += 1;
                var verdict = !ok ? "missed" : badOrder.Contains(id) ? "partial" : "correct";
                var critical = B(step["critical"]);
                if (critical && (!ok || badOrder.Contains(id)))
                {
                    tally.Cap = (int)g["criticalCap"];
                    if (!ok) tally.Missed.Add(id);
                }
                tally.Items.Add(new ItemVerdict { Id = id, Verdict = verdict, Critical = critical });
            }
            if (job != null)
            {
                tally.Total += 1;
                if (flagged) tally.Earned += 1;
                else tally.Missed.Add("flag:" + wrong);
                tally.Items.Add(new ItemVerdict { Id = "flag:" + wrong, Verdict = flagged ? "correct" : "missed", Critical = true });
            }
            tally.Earned = Math.Max(0, tally.Earned - penalty);
        }
    }

    /// <summary>
    /// A run in progress: the game logs each action as the learner makes it and reads the
    /// live score. An action that would make the log impossible is refused (returns false)
    /// and not logged, so the server never sees a log it would reject.
    /// </summary>
    public sealed class GameRun
    {
        private readonly JObject _game;
        private readonly ulong _seed;
        private readonly List<(long t, string step)> _log = new List<(long t, string step)>();

        public GamePlan Plan { get; }
        public GameOutcome Outcome { get; private set; }
        public IReadOnlyList<(long t, string step)> Log => _log;

        public GameRun(JObject game, ulong seed)
        {
            _game = game;
            _seed = seed;
            Plan = ForgeGame.Plan(game, seed);
            Outcome = ForgeGame.Replay(game, seed, _log);
        }

        /// <summary>Log <paramref name="step"/> at <paramref name="elapsedMs"/> since the run
        /// started. False, and nothing logged, if the server would reject it.</summary>
        public bool Act(string step, long elapsedMs)
        {
            _log.Add((elapsedMs, step));
            try
            {
                Outcome = ForgeGame.Replay(_game, _seed, _log);
                return true;
            }
            catch (GameLogException)
            {
                _log.RemoveAt(_log.Count - 1);
                return false;
            }
        }

        /// <summary>The log as the cmi5 verdict carries it: [{"t":..,"step":..}].</summary>
        public JArray ActionLog()
        {
            var array = new JArray();
            foreach (var (t, step) in _log) array.Add(new JObject { ["t"] = t, ["step"] = step });
            return array;
        }
    }
}
