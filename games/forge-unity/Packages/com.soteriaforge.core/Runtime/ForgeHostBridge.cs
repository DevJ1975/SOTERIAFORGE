using System.Collections.Generic;
using System.Runtime.InteropServices;
using Newtonsoft.Json;

namespace SoteriaForge.Core
{
    /// <summary>
    /// The page side of a WebGL lesson (Plugins/WebGL/ForgeLesson.jslib): the request to
    /// send as the page closes, and relaunches from the host. Does nothing elsewhere.
    /// </summary>
    public static class ForgeHostBridge
    {
#if UNITY_WEBGL && !UNITY_EDITOR
        [DllImport("__Internal")] private static extern void ForgeLessonListen();
        [DllImport("__Internal")] private static extern void ForgeLessonArmUnload(string url, string headersJson, string batchJson);
        [DllImport("__Internal")] private static extern string ForgeLessonTakeRelaunch();

        public static void Listen() => ForgeLessonListen();

        public static void ArmUnload(string url, IReadOnlyDictionary<string, string> headers, string batch) =>
            ForgeLessonArmUnload(url, JsonConvert.SerializeObject(headers), batch ?? "");

        public static string TakeRelaunch()
        {
            var url = ForgeLessonTakeRelaunch();
            return string.IsNullOrEmpty(url) ? null : url;
        }
#else
        public static void Listen() { }
        public static void ArmUnload(string url, IReadOnlyDictionary<string, string> headers, string batch) { }
        public static string TakeRelaunch() => null;
#endif
    }
}
