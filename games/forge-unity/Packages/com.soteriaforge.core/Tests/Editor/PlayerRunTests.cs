using System.Linq;
using NUnit.Framework;

namespace SoteriaForge.Core.Tests
{
    /// <summary>The data-driven player against launch data shaped like the content-pack
    /// compiler's output (backend/apps/library/packs.py). Scores mirror forge-sim v2.</summary>
    public class PlayerRunTests
    {
        private static string Launch(string fault, string kind = "procedure") => kind == "quiz" ? Quiz : @"{
          ""seed"": ""42"", ""faultId"": " + (fault == null ? "null" : "\"" + fault + "\"") + @", ""challenge"": null,
          ""scenario"": {
            ""id"": ""p/harness"", ""format"": 2, ""passScore"": 80, ""penaltyPoints"": 10, ""maxDeductions"": 3,
            ""steps"": [
              {""id"": ""inspect"", ""points"": 0, ""required"": true, ""after"": []},
              {""id"": ""tag-out"", ""points"": 0, ""required"": false, ""after"": [""inspect""]},
              {""id"": ""don"", ""points"": 0, ""required"": true, ""after"": [""inspect""]},
              {""id"": ""connect"", ""points"": 0, ""required"": true, ""after"": [""don""]}],
            ""deductions"": [
              {""id"": ""skip"", ""points"": 20, ""critical"": false},
              {""id"": ""rebar"", ""points"": 0, ""critical"": true}],
            ""faults"": [{""id"": ""cut"", ""requires"": [""tag-out""], ""weight"": 1},
                         {""id"": ""sound"", ""requires"": [], ""weight"": 1}]
          },
          ""presentation"": {
            ""player"": 1, ""kind"": ""procedure"", ""defaultLocale"": ""en"",
            ""title"": {""en"": ""Harness"", ""es"": ""Arnés""},
            ""steps"": {
              ""inspect"": {""label"": {""en"": ""Inspect"", ""es"": ""Inspeccionar""}, ""why"": {""en"": ""Before each use.""}},
              ""tag-out"": {""label"": {""en"": ""Tag out""}, ""fault"": ""cut""},
              ""don"": {""label"": {""en"": ""Don""}},
              ""connect"": {""label"": {""en"": ""Connect""}}},
            ""deductions"": {
              ""skip"": {""label"": {""en"": ""Skip it""}, ""feedback"": {""en"": ""Inspect first.""}},
              ""rebar"": {""label"": {""en"": ""Rebar""}, ""feedback"": {""en"": ""Not an anchor.""}}},
            ""faults"": {""cut"": {""briefing"": {""en"": ""Cut webbing.""}}, ""sound"": {""briefing"": {""en"": ""Fine.""}}}
          }}";

        private const string Quiz = @"{
          ""seed"": ""7"", ""faultId"": null,
          ""scenario"": {""id"": ""p/q"", ""format"": 2, ""passScore"": 80, ""penaltyPoints"": 0,
            ""steps"": [{""id"": ""q01"", ""points"": 0, ""required"": true, ""after"": []},
                        {""id"": ""q02"", ""points"": 0, ""required"": true, ""after"": [""q01""]}],
            ""deductions"": [{""id"": ""q01-a"", ""points"": 50}, {""id"": ""q02-a"", ""points"": 50}]},
          ""presentation"": {""player"": 1, ""kind"": ""quiz"", ""defaultLocale"": ""en"", ""title"": ""Q"",
            ""steps"": {""q01"": {""label"": ""No""}, ""q02"": {""label"": ""Daily""}},
            ""deductions"": {""q01-a"": {""label"": ""Yes"", ""question"": ""q01""},
                             ""q02-a"": {""label"": ""Yearly"", ""question"": ""q02""}},
            ""faults"": {},
            ""questions"": [{""step"": ""q01"", ""prompt"": ""Rebar an anchor?""}, {""step"": ""q02"", ""prompt"": ""Inspect when?""}]}}";

        private static PlayerRun Load(string fault, string locale = "en")
        {
            Assert.IsTrue(PlayerRun.TryLoad(Launch(fault), locale, out var run, out var problem), problem);
            return run;
        }

        private static Feedback Pick(PlayerRun run, string id) =>
            run.Pick(run.Choices().Single(c => c.Id == id));

        [Test]
        public void ACleanRunPassesWithFullMarksAndAStreak()
        {
            var run = Load("sound");
            Assert.AreEqual("Fine.", run.FaultBriefing);
            Assert.IsFalse(run.Choices().Any(c => c.Id == "tag-out"), "another fault's step is hidden");
            Assert.AreEqual("Before each use.", Pick(run, "inspect").Text);
            Pick(run, "don");
            Pick(run, "connect");
            Assert.IsTrue(run.Finished && run.Passed);
            Assert.AreEqual(100, run.Score);
            Assert.AreEqual(3, run.BestStreak);
        }

        [Test]
        public void TheFaultMakesItsStepRequired()
        {
            var run = Load("cut");
            Pick(run, "inspect");
            Pick(run, "don");
            Pick(run, "connect");
            Assert.IsFalse(run.Finished, "tag-out is still required in this fault");
            Pick(run, "tag-out");
            Assert.IsTrue(run.Passed);
        }

        [Test]
        public void MistakesCostPointsAndBreakTheStreak()
        {
            var run = Load("sound");
            Assert.IsFalse(Pick(run, "don").Good); // before inspect: -10
            Assert.IsFalse(Pick(run, "skip").Good); // hazard: -20
            Assert.AreEqual(0, run.Streak);
            Pick(run, "inspect");
            Pick(run, "don");
            Pick(run, "connect");
            Assert.AreEqual(70, run.Score);
            Assert.IsTrue(run.Finished);
            Assert.IsFalse(run.Passed, "below the pass mark of 80");
            Assert.AreEqual(2, run.Mistakes);
        }

        [Test]
        public void ACriticalHazardEndsTheRun()
        {
            var run = Load("sound");
            var feedback = Pick(run, "rebar");
            Assert.IsTrue(feedback.Critical);
            Assert.IsTrue(run.Finished);
            Assert.IsFalse(run.Passed);
            Assert.IsEmpty(run.Choices());
        }

        [Test]
        public void ChoicesAreStableForASeed()
        {
            var a = string.Join(",", Load("sound").Choices().Select(c => c.Id));
            var b = string.Join(",", Load("sound").Choices().Select(c => c.Id));
            Assert.AreEqual(a, b);
        }

        [Test]
        public void TextFallsBackToTheDefaultLocale()
        {
            var run = Load("sound", "es");
            Assert.AreEqual("Arnés", run.Title);
            Assert.AreEqual("Inspeccionar", run.Choices().Single(c => c.Id == "inspect").Label);
            Assert.AreEqual("Don", run.Choices().Single(c => c.Id == "don").Label);
        }

        [Test]
        public void AQuizOffersOneQuestionAtATime()
        {
            Assert.IsTrue(PlayerRun.TryLoad(Quiz, "en", out var run, out _));
            Assert.AreEqual("Rebar an anchor?", run.Prompt);
            CollectionAssert.AreEquivalent(new[] { "q01", "q01-a" }, run.Choices().Select(c => c.Id));
            Pick(run, "q01-a");
            Pick(run, "q01");
            Assert.AreEqual("Inspect when?", run.Prompt);
            Pick(run, "q02");
            Assert.IsTrue(run.Finished);
            Assert.AreEqual(50, run.Score);
            Assert.IsFalse(run.Passed);
        }

        [Test]
        public void RefusesContentForANewerPlayer()
        {
            var newer = Launch("sound").Replace("\"player\": 1", "\"player\": 99");
            Assert.IsFalse(PlayerRun.TryLoad(newer, "en", out _, out var problem));
            StringAssert.Contains("newer version", problem);
            Assert.IsFalse(PlayerRun.TryLoad("{\"scenario\": {}}", "en", out _, out _));
        }
    }
}
