using System;
using Newtonsoft.Json.Linq;

namespace SoteriaForge.Core
{
    /// <summary>
    /// Which game this build is and which version of it. Every statement the build sends
    /// carries it (<see cref="Extension"/>), so Forge records the version each learner
    /// played, and the game shows <see cref="Label"/> on its title or results screen.
    ///
    /// By default it reads the Player settings: Product Name, Version (MAJOR.MINOR.PATCH,
    /// from the project's VERSION file) and the build number. A game with its own id calls
    /// <see cref="Set"/> once at start, e.g. <c>ForgeVersion.Set("fire-trainer")</c>.
    /// </summary>
    public static class ForgeVersion
    {
        /// <summary>`context.extensions` key of every statement: `{app, version, build}`.</summary>
        public const string Extension = "https://soteriaforge.com/xapi/extensions/app-version";

        /// <summary>This package's own version (also in package.json).</summary>
        public const string CoreVersion = "0.2.0";

        private static string _app, _version, _build;

        /// <summary>The game's id, lower-case with dashes ("forklift-sim", "fire-trainer").</summary>
        public static string App => _app ?? DefaultApp();

        /// <summary>MAJOR.MINOR.PATCH.</summary>
        public static string Version => _version ?? DefaultVersion();

        /// <summary>The build number (the git commit count when the build was made); may be empty.</summary>
        public static string Build => _build ?? DefaultBuild();

        /// <summary>"v1.4.0 (212)", or "v1.4.0" without a build number.</summary>
        public static string Label =>
            "v" + Version + (string.IsNullOrEmpty(Build) ? "" : " (" + Build + ")");

        /// <summary>Overrides what the Player settings say. Pass null to keep a value.</summary>
        public static void Set(string app, string version = null, string build = null)
        {
            if (app != null) _app = app.Trim();
            if (version != null) _version = version.Trim();
            if (build != null) _build = build.Trim();
        }

        /// <summary>Back to the Player settings (tests).</summary>
        public static void Reset() => _app = _version = _build = null;

        /// <summary>The extension value, as sent in each statement.</summary>
        public static JObject ToJson()
        {
            var value = new JObject { ["app"] = App, ["version"] = Version };
            if (!string.IsNullOrEmpty(Build)) value["build"] = Build;
            value["core"] = CoreVersion;
            return value;
        }

        /// <summary>"PASS Fire Extinguisher Trainer" -> "pass-fire-extinguisher-trainer".</summary>
        public static string Slug(string name)
        {
            if (string.IsNullOrEmpty(name)) return "unity-game";
            var chars = new System.Text.StringBuilder();
            var dash = false;
            foreach (var c in name.Trim().ToLowerInvariant())
            {
                if ((c >= 'a' && c <= 'z') || (c >= '0' && c <= '9')) { chars.Append(c); dash = false; }
                else if (!dash && chars.Length > 0) { chars.Append('-'); dash = true; }
            }
            var slug = chars.ToString().TrimEnd('-');
            return slug.Length == 0 ? "unity-game" : slug;
        }

#if UNITY_5_3_OR_NEWER
        // A project that makes several builds (forge-unity: the drill and the arcade player)
        // writes the build's id into Resources/forge-app.txt; otherwise the Product Name.
        private static string DefaultApp()
        {
            var file = UnityEngine.Resources.Load<UnityEngine.TextAsset>("forge-app");
            return file != null && file.text.Trim().Length > 0
                ? file.text.Trim()
                : Slug(UnityEngine.Application.productName);
        }
        private static string DefaultVersion() => UnityEngine.Application.version;
        // The build number is written into Resources/forge-build.txt by the build script
        // (Application has no build number on WebGL); empty when the file is missing.
        private static string DefaultBuild()
        {
            var file = UnityEngine.Resources.Load<UnityEngine.TextAsset>("forge-build");
            return file != null ? file.text.Trim() : "";
        }
#else
        private static string DefaultApp() => "unity-game";
        private static string DefaultVersion() => "0.0.0";
        private static string DefaultBuild() => "";
#endif
    }
}
