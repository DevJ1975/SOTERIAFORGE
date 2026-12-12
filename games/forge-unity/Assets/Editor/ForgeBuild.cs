using System.IO;
using SoteriaForge.Core;
using SoteriaForge.Drill;
using SoteriaForge.Games;
using SoteriaForge.Player;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace SoteriaForge.EditorTools
{
    /// <summary>Batch-mode entry points: `-executeMethod SoteriaForge.EditorTools.ForgeBuild.X`.</summary>
    public static class ForgeBuild
    {
        private const string DrillScene = "Assets/Scenes/LockoutDrill.unity";
        private const string PlayerScene = "Assets/Scenes/ForgePlayer.unity";
        private const string GamesScene = "Assets/Scenes/ForgeGames.unity";

        [MenuItem("Soteria Forge/Create Drill Scene")]
        public static void CreateDrillScene()
        {
            var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);

            var camera = new GameObject("Main Camera", typeof(Camera), typeof(AudioListener));
            camera.tag = "MainCamera";
            var view = camera.GetComponent<Camera>();
            view.clearFlags = CameraClearFlags.SolidColor;
            view.backgroundColor = new Color(0.11f, 0.12f, 0.14f);

            new GameObject("Forge Lesson", typeof(ForgeLesson));
            new GameObject("Lockout Drill", typeof(LockoutDrill));

            EditorSceneManager.SaveScene(scene, DrillScene);
            EditorBuildSettings.scenes = new[] { new EditorBuildSettingsScene(DrillScene, true) };
            AssetDatabase.SaveAssets();
            Debug.Log("[Forge] Drill scene created: " + DrillScene);
        }

        /// <summary>
        /// Version stamp for a build: Player settings Version = the VERSION file next to
        /// Assets, and Resources/forge-app.txt + forge-build.txt hold the build's id and its
        /// build number (the git commit count), which ForgeVersion reads at run time and
        /// sends to Forge with every statement. See docs/versioning.md.
        /// </summary>
        public static void StampVersion(string app)
        {
            var version = File.Exists("VERSION") ? File.ReadAllText("VERSION").Trim() : "0.0.0";
            PlayerSettings.bundleVersion = version;
            var build = GitCommitCount();
            if (build > 0) PlayerSettings.Android.bundleVersionCode = build;
            Directory.CreateDirectory("Assets/Resources");
            File.WriteAllText("Assets/Resources/forge-app.txt", app);
            File.WriteAllText("Assets/Resources/forge-build.txt", build > 0 ? build.ToString() : "");
            AssetDatabase.Refresh();
            Debug.Log($"[Forge] {app} v{version} build {build}");
        }

        private static int GitCommitCount()
        {
            try
            {
                var git = new System.Diagnostics.Process
                {
                    StartInfo = new System.Diagnostics.ProcessStartInfo("git", "rev-list --count HEAD")
                    {
                        RedirectStandardOutput = true,
                        UseShellExecute = false,
                        CreateNoWindow = true,
                    },
                };
                git.Start();
                var output = git.StandardOutput.ReadToEnd().Trim();
                git.WaitForExit();
                return int.TryParse(output, out var count) ? count : 0;
            }
            catch (System.Exception)
            {
                return 0;
            }
        }

        /// <summary>
        /// BuildPipeline.BuildPlayer with the VERSION file stepped aside: the WebGL C++ compiler runs in the
        /// project folder and, on macOS (file names ignore case), resolves #include &lt;version&gt; to it.
        /// The forklift sim's BuildTools does the same.
        /// </summary>
        private static UnityEditor.Build.Reporting.BuildReport Build(BuildPlayerOptions options)
        {
            const string hold = "VERSION.build-hold";
            var moved = false;
            if (File.Exists("VERSION") && !File.Exists(hold)) { File.Move("VERSION", hold); moved = true; }
            try
            {
                return BuildPipeline.BuildPlayer(options);
            }
            finally
            {
                if (moved) File.Move(hold, "VERSION");
            }
        }

        /// <summary>A small version label in the corner of a scene (added once).</summary>
        private static void EnsureVersionLabel(string scenePath)
        {
            var scene = EditorSceneManager.OpenScene(scenePath, OpenSceneMode.Single);
            if (Object.FindFirstObjectByType<ForgeVersionLabel>() != null) return;
            new GameObject("Forge Version", typeof(ForgeVersionLabel));
            EditorSceneManager.SaveScene(scene);
        }

        [MenuItem("Soteria Forge/Build WebGL")]
        public static void BuildWebGL()
        {
            if (!File.Exists(DrillScene)) CreateDrillScene();
            EnsureVersionLabel(DrillScene);
            StampVersion("lockout-drill");
            // Hosts that cannot send Content-Encoding headers still load the build.
            PlayerSettings.WebGL.decompressionFallback = true;
            var report = Build(new BuildPlayerOptions
            {
                scenes = new[] { DrillScene },
                locationPathName = "Builds/WebGL",
                target = BuildTarget.WebGL,
                options = BuildOptions.None,
            });
            var summary = report.summary;
            Debug.Log($"[Forge] WebGL build {summary.result}: {summary.totalSize / 1048576f:0.0} MB");
            if (summary.result != UnityEditor.Build.Reporting.BuildResult.Succeeded)
            {
                EditorApplication.Exit(1);
            }
        }
    
        /// <summary>The Forge Arcade player scene: one build for every content-pack lesson.</summary>
        [MenuItem("Soteria Forge/Create Player Scene")]
        public static void CreatePlayerScene()
        {
            var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            var camera = new GameObject("Main Camera", typeof(Camera), typeof(AudioListener));
            camera.tag = "MainCamera";
            var view = camera.GetComponent<Camera>();
            view.clearFlags = CameraClearFlags.SolidColor;
            view.backgroundColor = new Color(0.04f, 0.05f, 0.09f);
            new GameObject("Forge Lesson", typeof(ForgeLesson));
            new GameObject("Forge Player", typeof(ForgePlayer));
            EditorSceneManager.SaveScene(scene, PlayerScene);
            AssetDatabase.SaveAssets();
            Debug.Log("[Forge] Player scene created: " + PlayerScene);
        }

        /// <summary>
        /// The player for the CDN: `Builds/WebGL-Player`, uploaded to one versioned path
        /// (`/forge-player/<version>/`) that every content-pack lesson points at.
        /// </summary>
        [MenuItem("Soteria Forge/Build Player WebGL")]
        public static void BuildPlayerWebGL()
        {
            if (!File.Exists(PlayerScene)) CreatePlayerScene();
            StampVersion("forge-player");
            PlayerSettings.WebGL.decompressionFallback = true;
            PlayerSettings.WebGL.compressionFormat = WebGLCompressionFormat.Brotli;
            var report = Build(new BuildPlayerOptions
            {
                scenes = new[] { PlayerScene },
                locationPathName = "Builds/WebGL-Player",
                target = BuildTarget.WebGL,
                options = BuildOptions.None,
            });
            var summary = report.summary;
            Debug.Log($"[Forge] Player WebGL build {summary.result}: {summary.totalSize / 1048576f:0.0} MB");
            if (summary.result != UnityEditor.Build.Reporting.BuildResult.Succeeded)
            {
                EditorApplication.Exit(1);
            }
        }

        /// <summary>
        /// The Forge games player: one scene for every format-3 game. With no cmi5 launch
        /// it plays the preview set on the session (Hazard Hunt by default; set
        /// PreviewGame to "preview-bench" for Procedure Bench).
        /// </summary>
        [MenuItem("Soteria Forge/Create Games Scene")]
        public static void CreateGamesScene()
        {
            var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            var camera = new GameObject("Main Camera", typeof(Camera), typeof(AudioListener));
            camera.tag = "MainCamera";
            var view = camera.GetComponent<Camera>();
            view.clearFlags = CameraClearFlags.SolidColor;
            view.backgroundColor = Color.black;
            new GameObject("Forge Lesson", typeof(ForgeLesson));
            new GameObject("Forge Game Audio", typeof(ForgeGameAudio));
            new GameObject("Forge Game", typeof(ForgeGameSession), typeof(ForgeGameRouter));
            EditorSceneManager.SaveScene(scene, GamesScene);
            AssetDatabase.SaveAssets();
            Debug.Log("[Forge] Games scene created: " + GamesScene);
        }

        /// <summary>`Builds/WebGL-Games`, uploaded to `/forge-games/<version>/`.</summary>
        [MenuItem("Soteria Forge/Build Games WebGL")]
        public static void BuildGamesWebGL()
        {
            if (!File.Exists(GamesScene)) CreateGamesScene();
            StampVersion(ForgeGameSession.AppId);
            PlayerSettings.WebGL.decompressionFallback = true;
            PlayerSettings.WebGL.compressionFormat = WebGLCompressionFormat.Brotli;
            var report = Build(new BuildPlayerOptions
            {
                scenes = new[] { GamesScene },
                locationPathName = "Builds/WebGL-Games",
                target = BuildTarget.WebGL,
                options = BuildOptions.None,
            });
            var summary = report.summary;
            Debug.Log($"[Forge] Games WebGL build {summary.result}: {summary.totalSize / 1048576f:0.0} MB");
            if (summary.result != UnityEditor.Build.Reporting.BuildResult.Succeeded)
            {
                EditorApplication.Exit(1);
            }
        }
    }
}
