using System;
using System.Collections.Generic;
using System.Globalization;
using System.Threading.Tasks;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;

namespace SoteriaForge.Core
{
    public enum SessionState
    {
        NotStarted,
        Starting,
        Active,
        Terminated,
        /// <summary>The launch could not start, or the server ended it (expired or relaunched).</summary>
        Ended,
    }

    /// <summary>One thing the learner did in a simulator run, for the server to replay.</summary>
    public readonly struct SimAction
    {
        /// <summary>Milliseconds since the run started. Never decreases through a log.</summary>
        public readonly long T;
        /// <summary>The scenario step performed.</summary>
        public readonly string Step;

        public SimAction(long t, string step)
        {
            T = t;
            Step = step;
        }
    }

    /// <summary>
    /// One cmi5 session with Soteria Forge: fetch the token, read the launch data,
    /// send `initialized`, then queue and deliver statements in order.
    /// No Unity types here, so it runs in EditMode tests.
    /// </summary>
    public sealed class Cmi5Session
    {
        public const string XapiVersion = "1.0.3";
        public const string VerbBase = "https://soteriaforge.com/xapi/verbs/";
        public const string ActionLogExtension =
            "https://soteriaforge.com/xapi/extensions/action-log";
        private const string Adl = "http://adlnet.gov/expapi/verbs/";
        private const int MaxBackoffSeconds = 30;

        private readonly Cmi5LaunchParams _launch;
        private readonly IXapiTransport _transport;
        private readonly Func<float, Task> _delay;
        private readonly Action<string> _log;
        private readonly Func<DateTime> _now;
        private readonly List<JObject> _queue = new List<JObject>();
        private readonly JObject _actor;
        private Dictionary<string, string> _headers;
        private Task _pump = Task.CompletedTask;
        private bool _completed;
        private bool _judged;
        // `terminated` gets its id once, so the copy sent as a page closes and the one sent
        // normally are the same statement: the server keeps one.
        private JObject _terminated;

        /// <summary>A statement batch is at most this many statements (the server's limit).</summary>
        public const int MaxBatch = 50;

        /// <summary>
        /// A browser sends at most 64 KiB in a request that outlives its page (fetch
        /// keepalive); a batch larger than this is not offered for unload.
        /// </summary>
        public const int MaxUnloadBytes = 60_000;

        /// <summary>Changes whenever the unload batch would change (a statement queued or delivered).</summary>
        public int Revision { get; private set; }
        private string _actionLogKey = ActionLogExtension;

        public SessionState State { get; private set; } = SessionState.NotStarted;

        /// <summary>Statements not yet accepted by the server.</summary>
        public int Pending => _queue.Count;

        /// <summary>cmi5 moveOn from the launch data, e.g. "CompletedOrPassed".</summary>
        public string MoveOn { get; private set; } = "";

        /// <summary>
        /// The lesson's own launch data, as JSON text; empty when it has none. A simulator
        /// lesson gets <c>scenario</c>, <c>seed</c> (a decimal string) and <c>rulesVersion</c>.
        /// </summary>
        public string LaunchParameters { get; private set; } = "";

        /// <summary>Why the session ended, in words a learner can be shown.</summary>
        public string EndReason { get; private set; } = "";

        public event Action<SessionState> StateChanged;

        /// <param name="delay">Waits the given seconds before a retry.</param>
        public Cmi5Session(
            Cmi5LaunchParams launch,
            IXapiTransport transport,
            Func<float, Task> delay,
            Action<string> log = null,
            Func<DateTime> now = null)
        {
            _launch = launch ?? throw new ArgumentNullException(nameof(launch));
            _transport = transport ?? throw new ArgumentNullException(nameof(transport));
            _delay = delay ?? throw new ArgumentNullException(nameof(delay));
            _log = log ?? (_ => { });
            _now = now ?? (() => DateTime.UtcNow);
            _actor = JObject.Parse(launch.Actor);
        }

        /// <summary>Returns true when the session is active and `initialized` is queued.</summary>
        public async Task<bool> StartAsync()
        {
            if (State != SessionState.NotStarted) return State == SessionState.Active;
            Set(SessionState.Starting);

            // The fetch URL works exactly once, so it is never retried.
            var fetched = await _transport.SendAsync(
                "POST", _launch.Fetch, null, new Dictionary<string, string>());
            var token = fetched.Ok ? Field(fetched.Body, "auth-token") : null;
            if (string.IsNullOrEmpty(token))
            {
                var code = Field(fetched.Body, "error-code");
                return End(code == "1"
                    ? "This lesson is already open somewhere else. Open it again from the course."
                    : "This lesson could not be started. Open it again from the course.");
            }
            _headers = new Dictionary<string, string>
            {
                ["Authorization"] = "Basic " + token,
                ["X-Experience-API-Version"] = XapiVersion,
            };

            var state = await _transport.SendAsync(
                "GET", _launch.Endpoint + "activities/state?stateId=LMS.LaunchData", null, _headers);
            if (state.Ok)
            {
                MoveOn = Field(state.Body, "moveOn") ?? "";
                LaunchParameters = Field(state.Body, "launchParameters") ?? "";
                var key = Field(LaunchParameters, "actionLogExtension");
                if (!string.IsNullOrEmpty(key)) _actionLogKey = key;
            }
            else _log($"Launch data unavailable ({state.Status}); continuing.");

            Set(SessionState.Active);
            Enqueue(Adl + "initialized", "initialized", null, null);
            return true;
        }

        /// <summary>The learner experienced the content. Once per session.</summary>
        public bool Completed()
        {
            if (!Accepting() || _completed) return false;
            _completed = true;
            Enqueue(Adl + "completed", "completed", null,
                new JObject { ["completion"] = true });
            return true;
        }

        /// <summary>
        /// The learner met the standard. Score is scaled, -1 to 1. A simulator lesson
        /// must pass its action log: the server replays it and records its own verdict
        /// and score, so `scaled` is only this build's estimate.
        /// </summary>
        public bool Passed(float scaled, IReadOnlyList<SimAction> actions = null) =>
            Judge("passed", true, scaled, actions);

        /// <summary>The learner did not meet the standard. Does not complete the lesson.</summary>
        public bool Failed(float scaled, IReadOnlyList<SimAction> actions = null) =>
            Judge("failed", false, scaled, actions);

        /// <summary>
        /// An in-game event. It is stored but does not change progress.
        /// `verb` is a short name ("isolated-energy") or a full IRI.
        /// </summary>
        public bool Record(
            string verb,
            string display,
            string objectId = null,
            IDictionary<string, object> extensions = null)
        {
            if (!Accepting() || string.IsNullOrEmpty(verb)) return false;
            var iri = verb.Contains(":") ? verb : VerbBase + verb;
            JObject result = null;
            if (extensions != null && extensions.Count > 0)
            {
                result = new JObject { ["extensions"] = JObject.FromObject(extensions) };
            }
            Enqueue(iri, display, objectId, result);
            return true;
        }

        /// <summary>Sends `terminated` and waits for the queue to drain or the session to end.</summary>
        public async Task TerminateAsync()
        {
            if (!Accepting())
            {
                await _pump;
                return;
            }
            _queue.Add(TerminatedStatement());
            Revision++;
            Set(SessionState.Terminated);
            if (_pump.IsCompleted) _pump = PumpAsync();
            await _pump;
        }

        /// <summary>The statements endpoint, for a request sent as the page closes.</summary>
        public string StatementsUrl => _launch.Endpoint + "statements";

        /// <summary>The headers that request needs; empty before the token is fetched.</summary>
        public IReadOnlyDictionary<string, string> Headers =>
            _headers ?? new Dictionary<string, string>();

        /// <summary>
        /// What to send if the page closes now: every statement not yet delivered, then
        /// `terminated`, as one batch. Null when there is nothing to send (no token, the
        /// session is over and drained, or the batch is too large for a closing page).
        /// A statement in flight is included; if it also arrives on its own, the server
        /// treats the repeat as a no-op.
        /// </summary>
        public string UnloadBatch()
        {
            if (_headers == null || State == SessionState.Ended) return null;
            var batch = new JArray();
            foreach (var statement in _queue)
            {
                if (batch.Count >= MaxBatch - 1) break;
                batch.Add(statement);
            }
            var terminated = TerminatedStatement();
            if (!ContainsId(batch, (string)terminated["id"]))
            {
                if (State == SessionState.Terminated && batch.Count == 0) return null;
                batch.Add(terminated);
            }
            var json = batch.ToString(Formatting.None);
            return json.Length <= MaxUnloadBytes ? json : null;
        }

        private JObject TerminatedStatement()
        {
            if (_terminated == null) _terminated = Statement(Adl + "terminated", "terminated", null, null);
            return _terminated;
        }

        private static bool ContainsId(JArray batch, string id)
        {
            foreach (var statement in batch)
            {
                if ((string)statement["id"] == id) return true;
            }
            return false;
        }

        /// <summary>Waits until every queued statement is delivered or dropped.</summary>
        public Task FlushAsync() => _pump;

        private bool Judge(
            string verb, bool success, float scaled, IReadOnlyList<SimAction> actions)
        {
            if (!Accepting() || _judged) return false;
            if (float.IsNaN(scaled)) return false;
            _judged = true;
            var clamped = Math.Round(Math.Max(-1f, Math.Min(1f, scaled)), 4);
            var result = new JObject
            {
                ["success"] = success,
                ["score"] = new JObject { ["scaled"] = clamped },
            };
            if (actions != null && actions.Count > 0)
            {
                var log = new JArray();
                foreach (var action in actions)
                {
                    log.Add(new JObject { ["t"] = action.T, ["step"] = action.Step });
                }
                result["extensions"] = new JObject { [_actionLogKey] = log };
            }
            Enqueue(Adl + verb, verb, null, result);
            return true;
        }

        private bool Accepting() => State == SessionState.Active;

        private void Enqueue(string verb, string display, string objectId, JObject result)
        {
            _queue.Add(Statement(verb, display, objectId, result));
            Revision++;
            if (_pump.IsCompleted) _pump = PumpAsync();
        }

        private JObject Statement(string verb, string display, string objectId, JObject result)
        {
            var statement = new JObject
            {
                ["id"] = Guid.NewGuid().ToString(),
                // The server replaces actor, registration, session and tenant with its own.
                ["actor"] = _actor,
                ["verb"] = new JObject
                {
                    ["id"] = verb,
                    ["display"] = new JObject { ["en-US"] = display ?? verb },
                },
                ["object"] = new JObject
                {
                    ["objectType"] = "Activity",
                    ["id"] = string.IsNullOrEmpty(objectId) ? _launch.ActivityId : objectId,
                },
                ["context"] = new JObject
                {
                    ["registration"] = _launch.Registration,
                    // Which game and build sent it: Forge records the version each learner played.
                    ["extensions"] = new JObject { [ForgeVersion.Extension] = ForgeVersion.ToJson() },
                },
                ["timestamp"] = _now().ToString("o", CultureInfo.InvariantCulture),
            };
            if (result != null) statement["result"] = result;
            return statement;
        }

        /// <summary>
        /// One statement at a time, oldest first: the server enforces cmi5 order, and a
        /// retry must not overtake the statement before it.
        /// </summary>
        private async Task PumpAsync()
        {
            var attempt = 0;
            while (_queue.Count > 0 && State != SessionState.Ended)
            {
                var statement = _queue[0];
                var response = await _transport.SendAsync(
                    "POST",
                    _launch.Endpoint + "statements",
                    statement.ToString(Formatting.None),
                    _headers);

                if (response.Ok)
                {
                    _queue.RemoveAt(0);
                    Revision++;
                    attempt = 0;
                }
                else if (response.Status == 401 || response.Status == 403)
                {
                    End("This lesson was opened again or has expired. Open it again from the course.");
                }
                else if (response.Status == 0 || response.Status == 429 || response.Status >= 500)
                {
                    attempt++;
                    var wait = Math.Min(MaxBackoffSeconds, (float)Math.Pow(2, attempt - 1));
                    _log($"Statement not delivered ({response.Status}); retrying in {wait}s.");
                    await _delay(wait);
                }
                else
                {
                    // Rejected for good (400 invalid, 409 out of order): resending cannot help.
                    _log($"Statement dropped ({response.Status}): {response.Body}");
                    _queue.RemoveAt(0);
                    Revision++;
                    attempt = 0;
                }
            }
        }

        private bool End(string reason)
        {
            EndReason = reason;
            _log(reason);
            Set(SessionState.Ended);
            return false;
        }

        private void Set(SessionState state)
        {
            if (State == state) return;
            State = state;
            StateChanged?.Invoke(state);
        }

        private static string Field(string json, string name)
        {
            try
            {
                return JObject.Parse(json)[name]?.ToString();
            }
            catch (Exception)
            {
                return null;
            }
        }
    }
}
