using System.IO;
using System.Linq;
using Newtonsoft.Json.Linq;
using NUnit.Framework;
using SoteriaForge.Core.Games;

namespace SoteriaForge.Core.Tests
{
    /// <summary>The C# game rulebooks against the golden cases forge-sim writes
    /// (rust/forge-sim/tests/unity_fixtures.rs). Outside Unity the same check runs with
    /// `dotnet run` in Tools~/GamesParity.</summary>
    public class ForgeGameTests
    {
        private static JObject Fixtures() => JObject.Parse(File.ReadAllText(
            "Packages/com.soteriaforge.core/Tests/Editor/Fixtures/forge-games-golden.json"));

        [Test]
        public void RulesVersionMatchesTheFixtures()
        {
            Assert.AreEqual((int)Fixtures()["rulesVersion"], ForgeGame.RulesVersion);
        }

        [Test]
        public void EveryGoldenCaseScoresLikeTheServer()
        {
            foreach (JObject c in (JArray)Fixtures()["cases"])
            {
                var game = (JObject)c["game"];
                var seed = ulong.Parse((string)c["seed"]);
                var log = ((JArray)c["log"]).Select(a => ((long)a["t"], (string)a["step"])).ToList();
                var plan = ForgeGame.Plan(game, seed);
                var got = ForgeGame.Replay(game, seed, log);
                var want = (JObject)c["outcome"];
                var name = (string)c["name"];
                CollectionAssert.AreEqual(((JArray)c["plan"]["order"]).Select(x => (string)x).ToList(), plan.Order, name);
                Assert.AreEqual((string)c["plan"]["inherited"], plan.Inherited, name);
                Assert.AreEqual((string)c["plan"]["condition"], plan.Condition, name);
                Assert.AreEqual((int)want["score"], got.Score, name);
                Assert.AreEqual((bool)want["passed"], got.Passed, name);
                Assert.AreEqual((string)want["critical"], got.Critical, name);
                Assert.AreEqual((int)want["timeBonus"], got.TimeBonus, name);
                Assert.AreEqual((long)want["hats"], got.Hats, name);
                Assert.AreEqual((int)want["arcadePoints"], got.ArcadePoints, name);
                CollectionAssert.AreEqual(
                    ((JArray)want["items"]).Select(i => (string)i["id"] + "=" + (string)i["verdict"]).ToList(),
                    got.Items.Select(i => i.Id + "=" + i.Verdict).ToList(), name);
            }
        }

        [Test]
        public void ALiveRunRefusesAnActionTheServerWouldReject()
        {
            var game = JObject.Parse(@"{""id"":""g"",""format"":3,""passScore"":80,""game"":{""template"":""switchboard"",
              ""sockets"":[""a"",""b""],""calls"":[{""id"":""x"",""to"":""a""},{""id"":""y"",""to"":""b""}]}}");
            var run = new GameRun(game, 7);
            Assert.IsTrue(run.Act("patch:x:a", 1000));
            Assert.IsFalse(run.Act("patch:x:b", 2000)); // already answered
            Assert.IsTrue(run.Act("patch:y:b", 3000));
            Assert.AreEqual(2, run.Log.Count);
            Assert.AreEqual(100, run.Outcome.Score);
            Assert.IsTrue(run.Outcome.Passed);
        }
    }
}
