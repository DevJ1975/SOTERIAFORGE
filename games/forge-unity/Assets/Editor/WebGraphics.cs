using UnityEditor;
using UnityEngine.Rendering;

// Web player settings that came with Unity 6.7, shared by every web build in this project.
namespace SoteriaForge.EditorTools
{
public static class WebGraphics
{
    // WebGPU first, WebGL 2 second. A browser that can run WebGPU gets it (less CPU per object drawn, which is
    // what busy rooms on tablets run short of); anything older or locked down falls back to WebGL 2, so nobody is
    // shut out. The look is meant to match on both; FORGE_WEB_API=webgl2 builds a WebGL-2-only player so the two
    // can be compared side by side.
    //
    // Code is optimised for download size (the most size reduction, with link-time optimisation). It trades a
    // little frame time for a smaller wasm file, which is the right trade for lessons that open on phones over
    // site Wi-Fi. It is a per-machine build setting, so it is set here rather than trusted to the Editor's state.
    public static void Apply()
    {
        bool webgl2Only = System.Environment.GetEnvironmentVariable("FORGE_WEB_API") == "webgl2";
        PlayerSettings.SetUseDefaultGraphicsAPIs(BuildTarget.WebGL, false);
        PlayerSettings.SetGraphicsAPIs(BuildTarget.WebGL, webgl2Only
            ? new[] { GraphicsDeviceType.OpenGLES3 }
            : new[] { GraphicsDeviceType.WebGPU, GraphicsDeviceType.OpenGLES3 });
        UnityEditor.WebGL.UserBuildSettings.codeOptimization = UnityEditor.WebGL.WasmCodeOptimization.DiskSizeMaxLTO;

        // URP decides which shader variants to keep from the pipeline asset of the Editor's ACTIVE target. Built
        // from a Mac-target Editor (a fresh clone, or after a Mac test build) the lit and post-processing variants
        // are stripped and the 3D rooms draw as an empty sky, with no error. So the Editor moves to WebGL first.
        if (EditorUserBuildSettings.activeBuildTarget != BuildTarget.WebGL)
            EditorUserBuildSettings.SwitchActiveBuildTarget(BuildTargetGroup.WebGL, BuildTarget.WebGL);
    }
}
}
