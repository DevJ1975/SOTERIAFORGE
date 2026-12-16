using System.Collections.Generic;
using UnityEngine;

namespace SoteriaForge.Games
{
    /// <summary>
    /// The industrial look shared by every Forge game screen (style sheet approved
    /// 2026-12-11): brushed steel panels, hazard stripes, safety orange buttons, status
    /// lamps and a pressure-gauge timer. Drawn with IMGUI on a 1280x720 virtual canvas
    /// that scales to any screen, so a scene needs no prefabs or wiring.
    /// </summary>
    public static class ForgeGameUi
    {
        public const float W = 1280f, H = 720f;

        public static readonly Color Ink = new Color(0.07f, 0.08f, 0.09f);
        public static readonly Color Orange = new Color(0.93f, 0.36f, 0.13f);
        public static readonly Color Yellow = new Color(0.98f, 0.78f, 0.12f);
        public static readonly Color Green = new Color(0.22f, 0.74f, 0.33f);
        public static readonly Color Red = new Color(0.86f, 0.16f, 0.14f);
        public static readonly Color Paper = new Color(0.94f, 0.93f, 0.9f);
        public static readonly Color Muted = new Color(0.72f, 0.74f, 0.76f);

        private static readonly Dictionary<string, Texture2D> Art = new Dictionary<string, Texture2D>();
        private static Texture2D _white, _ring, _light;
        private static GUIStyle _title, _heading, _body, _small, _button, _ghost, _center, _big;

        /// <summary>A picture from Resources/ForgeArt (steel, stripes, diamond, rubber,
        /// yellow, bench-bg, plant-bay, coach-ray, hunt-night), or null.</summary>
        public static Texture2D ArtTexture(string name)
        {
            if (!Art.TryGetValue(name, out var tex))
            {
                tex = Resources.Load<Texture2D>("ForgeArt/" + name);
                Art[name] = tex;
            }
            return tex;
        }

        /// <summary>
        /// Scale the canvas to the screen (letterboxed). Call first in OnGUI. Pass
        /// clear: false when a 3D world is behind the screen, so it isn't painted over.
        /// </summary>
        public static Rect Begin(bool clear = true)
        {
            var scale = Scale;
            var offset = Offset;
            if (clear)
            {
                GUI.color = Color.black;
                GUI.DrawTexture(new Rect(0, 0, Screen.width, Screen.height), White);
            }
            GUI.color = Color.white;
            GUI.matrix = Matrix4x4.TRS(offset, Quaternion.identity, new Vector3(scale, scale, 1f));
            EnsureStyles();
            return new Rect(0, 0, W, H);
        }

        /// <summary>How many screen pixels one canvas unit is.</summary>
        public static float Scale => Mathf.Min(Screen.width / W, Screen.height / H);

        /// <summary>Where the canvas's top-left corner sits on the screen (the letterbox).</summary>
        public static Vector2 Offset => new Vector2((Screen.width - W * Scale) / 2f, (Screen.height - H * Scale) / 2f);

        /// <summary>
        /// A canvas point (IMGUI, y down) as a screen point (y up), for a camera ray:
        /// the 3D games pick what was tapped with Camera.ScreenPointToRay.
        /// </summary>
        public static Vector2 CanvasToScreen(Vector2 p)
        {
            var s = Offset + p * Scale;
            return new Vector2(s.x, Screen.height - s.y);
        }

        /// <summary>A screen point (y up) as a canvas point, to draw a label over a 3D object.</summary>
        public static Vector2 ScreenToCanvas(Vector3 screen) =>
            (new Vector2(screen.x, Screen.height - screen.y) - Offset) / Scale;

        public static Texture2D White => _white != null ? _white : (_white = Solid(Color.white));

        private static Texture2D Solid(Color c)
        {
            var t = new Texture2D(1, 1) { hideFlags = HideFlags.DontSave };
            t.SetPixel(0, 0, c);
            t.Apply();
            return t;
        }

        /// <summary>A soft ring, for the spots in a Hazard Hunt.</summary>
        public static Texture2D Ring
        {
            get
            {
                if (_ring != null) return _ring;
                const int n = 96;
                _ring = new Texture2D(n, n, TextureFormat.RGBA32, false) { hideFlags = HideFlags.DontSave };
                for (var y = 0; y < n; y++)
                for (var x = 0; x < n; x++)
                {
                    var d = Vector2.Distance(new Vector2(x + 0.5f, y + 0.5f), new Vector2(n / 2f, n / 2f)) / (n / 2f);
                    var a = Mathf.Clamp01(1f - Mathf.Abs(d - 0.82f) / 0.12f);
                    _ring.SetPixel(x, y, new Color(1, 1, 1, a));
                }
                _ring.Apply();
                return _ring;
            }
        }

        /// <summary>A flashlight beam: clear in the middle, dark outside.</summary>
        public static Texture2D Beam
        {
            get
            {
                if (_light != null) return _light;
                const int n = 256;
                _light = new Texture2D(n, n, TextureFormat.RGBA32, false) { hideFlags = HideFlags.DontSave, wrapMode = TextureWrapMode.Clamp };
                for (var y = 0; y < n; y++)
                for (var x = 0; x < n; x++)
                {
                    var d = Vector2.Distance(new Vector2(x + 0.5f, y + 0.5f), new Vector2(n / 2f, n / 2f)) / (n / 2f);
                    var a = Mathf.SmoothStep(0f, 0.9f, Mathf.InverseLerp(0.45f, 1f, d));
                    _light.SetPixel(x, y, new Color(0, 0, 0, a));
                }
                _light.Apply();
                return _light;
            }
        }

        private static void EnsureStyles()
        {
            if (_title != null) return;
            _title = new GUIStyle(GUI.skin.label) { fontSize = 34, fontStyle = FontStyle.Bold, wordWrap = true };
            _title.normal.textColor = Paper;
            _heading = new GUIStyle(_title) { fontSize = 24 };
            _body = new GUIStyle(GUI.skin.label) { fontSize = 19, wordWrap = true, richText = true };
            _body.normal.textColor = Paper;
            _small = new GUIStyle(_body) { fontSize = 15 };
            _small.normal.textColor = Muted;
            _center = new GUIStyle(_body) { alignment = TextAnchor.MiddleCenter };
            _big = new GUIStyle(_title) { fontSize = 76, alignment = TextAnchor.MiddleCenter };
            _button = new GUIStyle(GUI.skin.label)
            {
                fontSize = 20, fontStyle = FontStyle.Bold, alignment = TextAnchor.MiddleCenter, wordWrap = true,
                padding = new RectOffset(14, 14, 8, 8),
            };
            _button.normal.textColor = Color.white;
            _ghost = new GUIStyle(_button) { fontStyle = FontStyle.Normal, alignment = TextAnchor.MiddleLeft, fontSize = 18 };
            _ghost.normal.textColor = Paper;
        }

        public static GUIStyle Title => _title;
        public static GUIStyle Heading => _heading;
        public static GUIStyle Body => _body;
        public static GUIStyle Small => _small;
        public static GUIStyle Center => _center;
        public static GUIStyle Big => _big;

        public static void Fill(Rect r, Color c)
        {
            var old = GUI.color;
            GUI.color = c;
            GUI.DrawTexture(r, White);
            GUI.color = old;
        }

        /// <summary>A picture scaled to cover <paramref name="r"/>, darkened by <paramref name="dim"/>.</summary>
        public static void Backdrop(Rect r, Texture tex, float dim = 0.55f)
        {
            if (tex != null) GUI.DrawTexture(r, tex, ScaleMode.ScaleAndCrop);
            Fill(r, new Color(0, 0, 0, dim));
        }

        /// <summary>A brushed steel panel with a dark inset, bolts and an optional stripe header.</summary>
        public static Rect Panel(Rect r, bool stripes = false)
        {
            var steel = ArtTexture("steel");
            Fill(new Rect(r.x + 6, r.y + 8, r.width, r.height), new Color(0, 0, 0, 0.45f));
            if (steel != null) GUI.DrawTexture(r, steel, ScaleMode.StretchToFill);
            else Fill(r, new Color(0.55f, 0.57f, 0.6f));
            var inner = new Rect(r.x + 10, r.y + 10, r.width - 20, r.height - 20);
            if (stripes)
            {
                var band = new Rect(inner.x, inner.y, inner.width, 14);
                var tex = ArtTexture("stripes");
                if (tex != null) GUI.DrawTextureWithTexCoords(band, tex, new Rect(0, 0, band.width / 90f, 0.16f));
                else Fill(band, Yellow);
                inner.yMin += 18;
            }
            Fill(inner, new Color(0.08f, 0.09f, 0.1f, 0.93f));
            foreach (var p in new[] { new Vector2(r.x + 2, r.y + 2), new Vector2(r.xMax - 8, r.y + 2), new Vector2(r.x + 2, r.yMax - 8), new Vector2(r.xMax - 8, r.yMax - 8) })
                Fill(new Rect(p.x, p.y, 6, 6), new Color(0.3f, 0.31f, 0.33f));
            return new Rect(inner.x + 14, inner.y + 10, inner.width - 28, inner.height - 20);
        }

        /// <summary>A chunky button. Orange is the main action; grey for the rest.</summary>
        public static bool Button(Rect r, string text, bool primary = true, bool enabled = true)
        {
            var hover = enabled && r.Contains(Event.current.mousePosition);
            var face = !enabled ? new Color(0.25f, 0.26f, 0.28f) : primary ? Orange : new Color(0.36f, 0.38f, 0.41f);
            if (hover) face = Color.Lerp(face, Color.white, 0.12f);
            Fill(new Rect(r.x + 3, r.y + 5, r.width, r.height), new Color(0, 0, 0, 0.5f));
            Fill(r, new Color(face.r * 0.6f, face.g * 0.6f, face.b * 0.6f));
            Fill(new Rect(r.x + 2, r.y + 2, r.width - 4, r.height - 6), face);
            var old = GUI.enabled;
            GUI.enabled = enabled;
            var clicked = GUI.Button(r, text, _button);
            GUI.enabled = old;
            if (clicked) ForgeGameAudio.Instance.Play(ForgeGameAudio.Cue.Tap, 0.5f);
            return clicked;
        }

        /// <summary>A left-aligned card button (an action in a list).</summary>
        public static bool Card(Rect r, string text, Color edge, bool enabled = true)
        {
            var hover = enabled && r.Contains(Event.current.mousePosition);
            Fill(r, hover ? new Color(0.2f, 0.22f, 0.24f, 0.97f) : new Color(0.13f, 0.14f, 0.16f, 0.95f));
            Fill(new Rect(r.x, r.y, 6, r.height), edge);
            var old = GUI.enabled;
            GUI.enabled = enabled;
            var clicked = GUI.Button(new Rect(r.x + 8, r.y, r.width - 8, r.height), text, _ghost);
            GUI.enabled = old;
            return clicked;
        }

        /// <summary>A status lamp: green, amber or red.</summary>
        public static void Lamp(Vector2 centre, float radius, Color c, float glow = 0f)
        {
            if (glow > 0f) Fill(new Rect(centre.x - radius * 1.6f, centre.y - radius * 1.6f, radius * 3.2f, radius * 3.2f), new Color(c.r, c.g, c.b, 0.18f * glow));
            Fill(new Rect(centre.x - radius - 2, centre.y - radius - 2, radius * 2 + 4, radius * 2 + 4), new Color(0.15f, 0.15f, 0.16f));
            Fill(new Rect(centre.x - radius, centre.y - radius, radius * 2, radius * 2), c);
            Fill(new Rect(centre.x - radius * 0.5f, centre.y - radius * 0.6f, radius * 0.6f, radius * 0.4f), new Color(1, 1, 1, 0.35f));
        }

        /// <summary>A pressure-gauge style bar: green up to par, amber to twice par, red after.</summary>
        public static void Gauge(Rect r, float fraction, string label)
        {
            Fill(r, new Color(0.9f, 0.88f, 0.82f));
            var inner = new Rect(r.x + 4, r.y + 4, r.width - 8, r.height - 8);
            Fill(new Rect(inner.x, inner.y, inner.width * 0.5f, inner.height), new Color(0.3f, 0.7f, 0.35f, 0.35f));
            Fill(new Rect(inner.x + inner.width * 0.5f, inner.y, inner.width * 0.3f, inner.height), new Color(0.95f, 0.7f, 0.15f, 0.35f));
            Fill(new Rect(inner.x + inner.width * 0.8f, inner.y, inner.width * 0.2f, inner.height), new Color(0.85f, 0.2f, 0.15f, 0.35f));
            for (var i = 0; i <= 10; i++) Fill(new Rect(inner.x + inner.width * i / 10f, inner.y, 1, inner.height * 0.4f), Ink);
            var x = inner.x + inner.width * Mathf.Clamp01(fraction);
            Fill(new Rect(x - 2, r.y - 4, 4, r.height + 8), Red);
            var s = new GUIStyle(_small) { alignment = TextAnchor.MiddleCenter, fontStyle = FontStyle.Bold };
            s.normal.textColor = Ink;
            GUI.Label(inner, label, s);
        }

        /// <summary>Three stars, filled by score: 70, 90 and 100.</summary>
        public static void Stars(Rect r, int score)
        {
            var filled = score >= 100 ? 3 : score >= 90 ? 2 : score >= 70 ? 1 : 0;
            var size = r.height;
            var gap = (r.width - size * 3) / 2f;
            var s = new GUIStyle(_big) { fontSize = (int)(size * 0.95f) };
            for (var i = 0; i < 3; i++)
            {
                s.normal.textColor = i < filled ? Yellow : new Color(0.3f, 0.31f, 0.33f);
                GUI.Label(new Rect(r.x + i * (size + gap), r.y, size, size), "★", s);
            }
        }

        /// <summary>A hanging tag (DANGER in red, OK in green) drawn at a point.</summary>
        public static void Tag(Vector2 at, bool danger, float swing)
        {
            var m = GUI.matrix;
            GUIUtility.RotateAroundPivot(swing, at);
            var r = new Rect(at.x - 22, at.y, 44, 62);
            Fill(new Rect(at.x - 1, at.y - 12, 2, 14), Muted);
            Fill(r, Color.white);
            Fill(new Rect(r.x + 3, r.y + 3, r.width - 6, 22), danger ? Red : Green);
            var s = new GUIStyle(_small) { fontSize = 11, fontStyle = FontStyle.Bold, alignment = TextAnchor.MiddleCenter };
            s.normal.textColor = Color.white;
            GUI.Label(new Rect(r.x, r.y + 3, r.width, 22), danger ? "DANGER" : "OK", s);
            s.normal.textColor = danger ? Red : Green;
            s.fontSize = 20;
            GUI.Label(new Rect(r.x, r.y + 26, r.width, 30), danger ? "!" : "✓", s);
            GUI.matrix = m;
        }

        /// <summary>The first sentence of a finding: the short name of a hazard.</summary>
        public static string FirstSentence(string text)
        {
            if (string.IsNullOrEmpty(text)) return "";
            var cut = text.IndexOf(". ", System.StringComparison.Ordinal);
            var s = cut > 0 ? text.Substring(0, cut + 1) : text;
            var cite = s.IndexOf(" [", System.StringComparison.Ordinal);
            return cite > 0 ? s.Substring(0, cite) : s;
        }

        /// <summary>m:ss</summary>
        public static string Clock(long ms)
        {
            var s = Mathf.Max(0, (int)(ms / 1000));
            return $"{s / 60}:{s % 60:00}";
        }
    }
}
