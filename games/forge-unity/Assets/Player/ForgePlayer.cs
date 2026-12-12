using System.Collections.Generic;
using SoteriaForge.Core;
using UnityEngine;
using UnityEngine.InputSystem;

namespace SoteriaForge.Player
{
    /// <summary>
    /// The Forge Arcade player: one WebGL build that plays every content-pack lesson
    /// (docs/content-packs.md). The lesson arrives in the cmi5 launch data; nothing here
    /// is specific to a module.
    ///
    /// Arcade feel without rewarding the wrong thing: a score, a streak of right calls and
    /// a clean-run finish, but no timer, no speed bonus and no flashing. The score shown
    /// is the player's estimate; the server replays the log and its score is official.
    /// Keys 1–9 pick a choice, Enter starts, so it plays without a mouse.
    /// </summary>
    public sealed class ForgePlayer : MonoBehaviour
    {
        private enum Screen { Waiting, Attract, Play, End, Problem }

        private static readonly Color Ink = new Color(0.04f, 0.05f, 0.09f);
        private static readonly Color Neon = new Color(0.20f, 0.95f, 0.85f);
        private static readonly Color Amber = new Color(1.00f, 0.76f, 0.20f);
        private static readonly Color Alarm = new Color(1.00f, 0.42f, 0.42f);
        private static readonly Color Paper = new Color(0.93f, 0.95f, 1.00f);

        private Screen _screen = Screen.Waiting;
        private PlayerRun _run;
        private List<Choice> _choices = new List<Choice>();
        private Feedback _feedback;
        private string _problem = "";
        private GUIStyle _title, _big, _body, _button, _panel, _small;
        private float _waited;

        private void Start()
        {
            var lesson = ForgeLesson.Current;
            if (lesson != null) lesson.Relaunched += () => { _run = null; _screen = Screen.Waiting; };
        }

        private void Update()
        {
            if (_screen == Screen.Waiting) TryLoad();
            var keys = Keyboard.current;
            if (keys == null) return;
            if (_screen == Screen.Attract && (keys.enterKey.wasPressedThisFrame || keys.numpadEnterKey.wasPressedThisFrame))
                Begin();
            if (_screen != Screen.Play) return;
            for (var i = 0; i < Mathf.Min(9, _choices.Count); i++)
            {
                var digit = keys[(Key)((int)Key.Digit1 + i)];
                var pad = keys[(Key)((int)Key.Numpad1 + i)];
                if (digit.wasPressedThisFrame || pad.wasPressedThisFrame) { Choose(_choices[i]); break; }
            }
        }

        private void TryLoad()
        {
            var lesson = ForgeLesson.Current;
            _waited += Time.unscaledDeltaTime;
            if (lesson == null || lesson.Preview)
            {
                if (_waited > 0.5f) Fail("Preview: open this lesson from a course to play it.");
                return;
            }
            if (lesson.Problem.Length > 0) { Fail(lesson.Problem); return; }
            var parameters = lesson.LaunchParameters;
            if (string.IsNullOrEmpty(parameters))
            {
                if (_waited > 20f) Fail("The lesson didn't load. Close it and open it again.");
                return;
            }
            var locale = Application.systemLanguage == SystemLanguage.Spanish ? "es" : "en";
            if (!PlayerRun.TryLoad(parameters, locale, out _run, out var problem)) { Fail(problem); return; }
            _screen = Screen.Attract;
        }

        private void Fail(string message)
        {
            _problem = message;
            _screen = Screen.Problem;
        }

        private void Begin()
        {
            _choices = _run.Choices();
            _feedback = null;
            _screen = Screen.Play;
        }

        private void Choose(Choice choice)
        {
            var lesson = ForgeLesson.Current;
            lesson?.Perform(choice.Id);
            _feedback = _run.Pick(choice);
            lesson?.Record(
                choice.IsStep && _feedback.Good ? "performed-step" : "made-mistake",
                choice.IsStep && _feedback.Good ? "performed step" : "made a mistake",
                null,
                new Dictionary<string, object> { ["https://soteriaforge.com/xapi/extensions/step"] = choice.Id });
            _choices = _run.Choices();
            if (_run.Finished) Finish(lesson);
        }

        private void Finish(ForgeLesson lesson)
        {
            _screen = Screen.End;
            if (lesson == null) return;
            var scaled = _run.Score / 100f;
            if (_run.Passed)
            {
                lesson.Completed();
                lesson.Passed(scaled);
            }
            else
            {
                lesson.Failed(scaled); // no `completed`: a failed run doesn't complete the lesson
            }
            _ = lesson.EndAsync();
        }

        // --- drawing -------------------------------------------------------------------
        private void Styles(float scale)
        {
            if (_title != null) return;
            var flat = new Texture2D(1, 1);
            flat.SetPixel(0, 0, new Color(1f, 1f, 1f, 0.06f));
            flat.Apply();
            _title = new GUIStyle(GUI.skin.label) { fontSize = 30, fontStyle = FontStyle.Bold, wordWrap = true };
            _title.normal.textColor = Neon;
            _big = new GUIStyle(_title) { fontSize = 40, alignment = TextAnchor.MiddleRight };
            _big.normal.textColor = Amber;
            _body = new GUIStyle(GUI.skin.label) { fontSize = 18, wordWrap = true };
            _body.normal.textColor = Paper;
            _small = new GUIStyle(_body) { fontSize = 14 };
            _small.normal.textColor = new Color(0.65f, 0.72f, 0.85f);
            _button = new GUIStyle(GUI.skin.button) { fontSize = 18, alignment = TextAnchor.MiddleLeft, wordWrap = true,
                padding = new RectOffset(16, 16, 10, 10) };
            _button.normal.textColor = Paper;
            _button.hover.textColor = Neon;
            _panel = new GUIStyle(GUI.skin.box) { padding = new RectOffset(16, 16, 12, 12) };
            _panel.normal.background = flat;
        }

        private void OnGUI()
        {
            var scale = Mathf.Max(1f, UnityEngine.Screen.height / 720f);
            GUI.matrix = Matrix4x4.Scale(new Vector3(scale, scale, 1f));
            var w = UnityEngine.Screen.width / scale;
            var h = UnityEngine.Screen.height / scale;
            GUI.color = Ink;
            GUI.DrawTexture(new Rect(0, 0, w, h), Texture2D.whiteTexture);
            GUI.color = Color.white;
            Styles(scale);
            GUILayout.BeginArea(new Rect(32, 24, w - 64, h - 48));
            switch (_screen)
            {
                case Screen.Waiting: GUILayout.Label("Loading the lesson…", _body); break;
                case Screen.Problem: GUILayout.Label(_problem, _body); break;
                case Screen.Attract: Attract(); break;
                case Screen.Play: Play(); break;
                case Screen.End: End(); break;
            }
            GUILayout.EndArea();
        }

        private void Attract()
        {
            if (_run.Daily) GUILayout.Label("★ DAILY CHALLENGE · same run for everyone today", _small);
            GUILayout.Label(_run.Title.ToUpperInvariant(), _title);
            if (_run.Briefing.Length > 0) GUILayout.Label(_run.Briefing, _body);
            if (_run.FaultBriefing.Length > 0)
            {
                GUILayout.Space(8);
                GUILayout.BeginVertical(_panel);
                GUILayout.Label("ON SITE TODAY", _small);
                GUILayout.Label(_run.FaultBriefing, _body);
                GUILayout.EndVertical();
            }
            GUILayout.Space(12);
            GUILayout.Label(_run.Kind == "quiz"
                ? "Answer each question. Wrong answers cost points."
                : "Pick each step in the order you would do it. Unsafe choices cost points; a critical one ends the run. There is no clock: take your time.",
                _small);
            GUILayout.Space(12);
            if (GUILayout.Button("PRESS START  (Enter)", _button, GUILayout.Height(56), GUILayout.MaxWidth(360))) Begin();
            GUILayout.FlexibleSpace();
            GUILayout.Label("Forge Player " + ForgeVersion.Label, _small);
        }

        private void Play()
        {
            GUILayout.BeginHorizontal();
            GUILayout.BeginVertical();
            GUILayout.Label(_run.Title, _small);
            GUILayout.Label(_run.Kind == "quiz"
                ? $"QUESTION {_run.QuestionNumber} / {_run.QuestionCount}"
                : $"STEPS {_run.StepsDone} / {_run.StepsRequired}", _small);
            GUILayout.Label(_run.Streak > 1 ? $"STREAK ×{_run.Streak}" : " ", _title);
            GUILayout.EndVertical();
            GUILayout.FlexibleSpace();
            GUILayout.BeginVertical();
            GUILayout.Label(_run.Score.ToString("000"), _big);
            GUILayout.Label($"MISTAKES {_run.Mistakes}", _small);
            GUILayout.EndVertical();
            GUILayout.EndHorizontal();

            if (_run.Prompt.Length > 0) GUILayout.Label(_run.Prompt, _title);
            else GUILayout.Label("What do you do next?", _body);
            GUILayout.Space(6);
            for (var i = 0; i < _choices.Count; i++)
            {
                var choice = _choices[i];
                var key = i < 9 ? $"{i + 1}  " : "   ";
                if (GUILayout.Button(key + choice.Label, _button, GUILayout.MinHeight(44))) { Choose(choice); break; }
            }
            DrawFeedback();
            Status();
        }

        private void DrawFeedback()
        {
            if (_feedback == null || _feedback.Text.Length == 0) return;
            GUILayout.Space(8);
            var colour = _feedback.Good ? Neon : _feedback.Critical ? Alarm : Amber;
            var style = new GUIStyle(_body);
            style.normal.textColor = colour;
            GUILayout.BeginVertical(_panel);
            GUILayout.Label(_feedback.Good ? "✔ " + _feedback.Text : "✖ " + _feedback.Text, style);
            GUILayout.EndVertical();
        }

        private void End()
        {
            var clean = _run.Passed && _run.Mistakes == 0;
            GUILayout.Label(clean ? "CLEAN RUN!" : _run.Passed ? "PASSED" : "NOT THIS TIME", _title);
            GUILayout.Label($"SCORE {_run.Score:000}   ·   BEST STREAK ×{_run.BestStreak}   ·   MISTAKES {_run.Mistakes}", _body);
            if (_run.EndReason.Length > 0) GUILayout.Label(_run.EndReason, _body);
            DrawFeedback();
            GUILayout.Space(8);
            GUILayout.Label("Your official score is checked on the server and shown in the lesson, " +
                            "with the debrief and the leaderboards.", _small);
            GUILayout.Label("Forge Player " + ForgeVersion.Label, _small);
            Status();
        }

        private void Status()
        {
            var lesson = ForgeLesson.Current;
            if (lesson == null || lesson.Preview) return;
            GUILayout.FlexibleSpace();
            GUILayout.Label(lesson.Problem.Length > 0 ? lesson.Problem
                : lesson.Pending > 0 ? "Saving…" : "Saved.", _small);
        }
    }
}
