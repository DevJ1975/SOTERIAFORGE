using System;
using System.IO;
using System.Linq;
using Newtonsoft.Json.Linq;
using SoteriaForge.Core.Games;

// Every golden case: the C# plan and outcome must match what forge-sim (Rust) produced.
var path = Path.Combine(AppContext.BaseDirectory, "../../../../../Packages/com.soteriaforge.core/Tests/Editor/Fixtures/forge-games-golden.json");
var root = JObject.Parse(File.ReadAllText(Path.GetFullPath(path)));
if ((int)root["rulesVersion"] != ForgeGame.RulesVersion)
{
    Console.WriteLine($"rules version {root["rulesVersion"]} in fixtures, {ForgeGame.RulesVersion} in C#");
    return 1;
}
var failures = 0;
var cases = (JArray)root["cases"];
foreach (JObject c in cases)
{
    var game = (JObject)c["game"];
    var seed = ulong.Parse((string)c["seed"]);
    var log = ((JArray)c["log"]).Select(a => ((long)a["t"], (string)a["step"])).ToList();
    var plan = ForgeGame.Plan(game, seed);
    var got = ForgeGame.Replay(game, seed, log);
    var want = (JObject)c["outcome"];
    var wantPlan = (JObject)c["plan"];
    var gotOut = new JObject
    {
        ["score"] = got.Score, ["passed"] = got.Passed, ["critical"] = N(got.Critical),
        ["missedRequired"] = new JArray(got.MissedRequired), ["tooFast"] = got.TooFast,
        ["faultId"] = N(got.FaultId), ["mistakes"] = got.Mistakes, ["timeBonus"] = got.TimeBonus,
        ["hats"] = got.Hats, ["arcadePoints"] = got.ArcadePoints,
        ["items"] = new JArray(got.Items.Select(i =>
        {
            var o = new JObject { ["id"] = i.Id, ["verdict"] = i.Verdict, ["critical"] = i.Critical };
            if (i.Chose != null) o["chose"] = i.Chose;
            return o;
        })),
    };
    var gotPlan = new JObject
    {
        ["template"] = plan.Template, ["order"] = new JArray(plan.Order),
        ["waves"] = new JArray(plan.Waves.Select(w => new JArray(w))),
        ["inherited"] = N(plan.Inherited), ["condition"] = N(plan.Condition),
    };
    if (!JToken.DeepEquals(gotOut, want) || !JToken.DeepEquals(gotPlan, wantPlan))
    {
        failures++;

        if (failures <= 5)
        {
            Console.WriteLine($"MISMATCH {c["name"]}");
            Console.WriteLine($"  want {want.ToString(Newtonsoft.Json.Formatting.None)}");
            Console.WriteLine($"  got  {gotOut.ToString(Newtonsoft.Json.Formatting.None)}");
            if (!JToken.DeepEquals(gotPlan, wantPlan))
                Console.WriteLine($"  plan want {wantPlan.ToString(Newtonsoft.Json.Formatting.None)} got {gotPlan.ToString(Newtonsoft.Json.Formatting.None)}");
        }
    }
}

// A log the server would reject is refused live, not logged.
var hunt = (JObject)((JArray)root["cases"]).First(c => (string)c["game"]["game"]["template"] == "hazard_hunt")["game"];
var run = new GameRun(hunt, 1);
var refused = !run.Act("tag:no-such-spot:x", 1000) && run.Log.Count == 0;
if (!refused) { failures++; Console.WriteLine("GameRun accepted an impossible action"); }

Console.WriteLine($"{cases.Count - failures + (refused ? 0 : 1)} of {cases.Count} golden cases match; GameRun refuses bad actions: {refused}");
return failures == 0 ? 0 : 1;

static JValue N(string s) => s == null ? JValue.CreateNull() : new JValue(s);
