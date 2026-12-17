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

        [MenuItem("Soteria Forge/Build WebGL")]
        public static void BuildWebGL()
        {
            if (!File.Exists(DrillScene)) CreateDrillScene();
            // Hosts that cannot send Content-Encoding headers still load the build.
            WebGraphics.Apply();
            PlayerSettings.WebGL.decompressionFallback = true;
            var report = BuildPipeline.BuildPlayer(new BuildPlayerOptions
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
            WebGraphics.Apply();
            PlayerSettings.WebGL.decompressionFallback = true;
            PlayerSettings.WebGL.compressionFormat = WebGLCompressionFormat.Brotli;
            var report = BuildPipeline.BuildPlayer(new BuildPlayerOptions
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
        /// PreviewGame to "preview-bench" for Procedure Bench, "preview-storeroom" or
        /// "preview-gloves", "preview-labels", "preview-eyewash", "preview-spillbay" for the HazCom 3D rooms once they are built).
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
            WebGraphics.Apply();
            PlayerSettings.WebGL.decompressionFallback = true;
            PlayerSettings.WebGL.compressionFormat = WebGLCompressionFormat.Brotli;
            // The games scene first (the player opens it), then any 3D rooms that have
            // been built (Soteria Forge > HazCom 3D > Build Rooms). A room missing from
            // the build falls back to "coming soon" in the router, never a crash.
            var scenes = new System.Collections.Generic.List<string> { GamesScene };
            scenes.AddRange(HazcomScenes.BuiltScenes());
            var report = BuildPipeline.BuildPlayer(new BuildPlayerOptions
            {
                scenes = scenes.ToArray(),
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
