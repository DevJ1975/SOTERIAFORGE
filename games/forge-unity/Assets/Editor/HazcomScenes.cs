using System.Collections.Generic;
using System.IO;
using System.Linq;
using Newtonsoft.Json.Linq;
using SoteriaForge.Games;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

namespace SoteriaForge.EditorTools
{
    /// <summary>
    /// Builds the HazCom 3D rooms (Chemical Storeroom, Glove Locker) from their layout
    /// files in Assets/ForgeGames/Hazcom3D/*.layout.json. The layout is the source of
    /// truth: placement was checked with test renders (Tools~/hazcom3d/preview) before
    /// any Unity work, and rebuilding a scene from it is repeatable, so nobody has to
    /// hand-place forty props twice.
    ///
    /// Look (Fable 5.2 lighting plan): fully baked lights, one 2K lightmap for the room
    /// shell, props lit by light probes, HDRI ambient only, a baked reflection probe,
    /// no realtime shadows, then Neutral tonemapping, light bloom, vignette, a little
    /// film grain and FXAA. That reads as a real storeroom and stays fast in WebGL.
    ///
    /// Steps on the Mac: run Tools~/hazcom3d/fetch_polyhaven.py once (the CC0 models and
    /// textures, git-ignored), let Unity import them (glTFast), then
    /// Soteria Forge > HazCom 3D > Build Rooms, then Bake Lighting.
    ///
    /// The same builder makes the Lockout Breakout bay (Loto3D/case-packer, menu
    /// Soteria Forge > LOTO 3D). That layout added a few things the HazCom rooms never
    /// needed, all optional so the old layouts build exactly as before: "pivots" (empty
    /// hinges that a disconnect handle, a gauge needle or the case elevator hang from),
    /// "parent" on a part (hang it on a pivot), round parts ("shape": "cylinder"),
    /// rotX/rotY on boxes, "metal" and "glow" on boxes, a per-layout art folder, and
    /// beats that turn or slide a pivot ("anim"), play a sound ("sfx") or change the
    /// room's background sound ("tone").
    /// </summary>
    public static class HazcomScenes
    {
        private const string LayoutDir = "Assets/ForgeGames/Hazcom3D";
        private const string PolyHaven = "Assets/ForgeGames/ThirdParty/PolyHaven";
        private const string SharedArtDir = "Assets/ForgeGames/Art/Hazcom3D";
        private const string GeneratedDir = "Assets/ForgeGames/Hazcom3D/Generated";
        private const string SceneDir = "Assets/Scenes";

        /// <summary>The rooms, by layout file name (a folder in front means Assets/ForgeGames/<folder>).</summary>
        public static readonly string[] Layouts =
        {
            "storeroom", "glove-locker", "label-check", "eyewash", "spill-bay",
            // Forge Manufacturing Lesson 8, Guard Check: one machine line in three
            // versions (the faults sit on different machines), written by
            // Tools~/hazcom3d/machine_line.py. The game picks one per run from the seed.
            "machine-line", "machine-line-b", "machine-line-c",
            // Lesson 13, Tank Watch: the tank bay around Tank 4, a shift call like the
            // Spill Bay (Tools~/hazcom3d/tank_bay.py).
            "tank-bay",
            // LOTO Lesson 7, Lockout Breakout: the case packer bay (Tools~/loto3d).
            "Loto3D/case-packer",
        };

        /// <summary>The Lockout Breakout bay alone, for the LOTO 3D menu.</summary>
        public static readonly string[] LotoLayouts = { "Loto3D/case-packer" };

        // Art for the layout being built: its own folder (layout "art"), with the shared
        // HazCom folder as the fallback for the banner and the danger tag.
        private static string _artDir = SharedArtDir;

        private static string LayoutPath(string layout) =>
            layout.Contains('/') ? $"Assets/ForgeGames/{layout}.layout.json" : $"{LayoutDir}/{layout}.layout.json";

        /// <summary>Scene paths of the rooms that have been built (for the WebGL build).</summary>
        public static string[] BuiltScenes() =>
            Layouts.Select(ScenePath).Where(File.Exists).ToArray();

        private static string ScenePath(string layout)
        {
            var json = JObject.Parse(File.ReadAllText(LayoutPath(layout)));
            return $"{SceneDir}/{(string)json["scene"]}.unity";
        }

        [MenuItem("Soteria Forge/HazCom 3D/Build Rooms")]
        public static void BuildRooms()
        {
            if (!EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo()) return;
            Directory.CreateDirectory(GeneratedDir);
            foreach (var layout in Layouts) Build(layout);
            AddToBuildSettings();
            AssetDatabase.SaveAssets();
            Debug.Log("[Forge] HazCom rooms built. Next: Soteria Forge > HazCom 3D > Bake Lighting.");
        }

        [MenuItem("Soteria Forge/LOTO 3D/Build Bay")]
        public static void BuildLotoBay()
        {
            if (!EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo()) return;
            Directory.CreateDirectory(GeneratedDir);
            foreach (var layout in LotoLayouts) Build(layout);
            AddToBuildSettings();
            AssetDatabase.SaveAssets();
            Debug.Log("[Forge] Lockout Breakout bay built. Next: Soteria Forge > LOTO 3D > Bake Lighting.");
        }

        [MenuItem("Soteria Forge/LOTO 3D/Bake Lighting")]
        public static void BakeLotoBay()
        {
            foreach (var layout in LotoLayouts)
            {
                var path = ScenePath(layout);
                if (!File.Exists(path)) { Debug.LogWarning("[Forge] build the bay first: " + path); continue; }
                var scene = EditorSceneManager.OpenScene(path, OpenSceneMode.Single);
                Lightmapping.Bake();
                EditorSceneManager.SaveScene(scene);
                Debug.Log("[Forge] baked " + path);
            }
        }

        [MenuItem("Soteria Forge/HazCom 3D/Bake Lighting")]
        public static void BakeLighting()
        {
            foreach (var path in BuiltScenes())
            {
                var scene = EditorSceneManager.OpenScene(path, OpenSceneMode.Single);
                Lightmapping.Bake();
                EditorSceneManager.SaveScene(scene);
                Debug.Log("[Forge] baked " + path);
            }
        }

        /// <summary>The games scene first (it's the one the player opens), then the rooms.</summary>
        public static void AddToBuildSettings()
        {
            var scenes = new List<EditorBuildSettingsScene>(EditorBuildSettings.scenes);
            foreach (var path in BuiltScenes())
                if (scenes.All(s => s.path != path)) scenes.Add(new EditorBuildSettingsScene(path, true));
            EditorBuildSettings.scenes = scenes.ToArray();
        }

        // ------------------------------------------------------------------ the room

        private static void Build(string name)
        {
            var layout = JObject.Parse(File.ReadAllText(LayoutPath(name)));
            var sceneName = (string)layout["scene"];
            _artDir = layout["art"] != null ? $"Assets/ForgeGames/Art/{(string)layout["art"]}" : SharedArtDir;
            var outDir = $"{GeneratedDir}/{sceneName}";
            Directory.CreateDirectory(outDir);
            var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            var root = new GameObject(sceneName).transform;
            var world = root.gameObject.AddComponent<ForgeWorld>();
            var byId = new Dictionary<string, GameObject>();

            var room = (JObject)layout["room"];
            var size = V3(room["size"]);
            Shell(root, room, size, outDir);

            // Pivots first, so parts can hang on them. A pivot is an empty object at the hinge;
            // beats turn or slide it and everything hung on it moves along.
            var moving = new GameObject("Moving parts").transform;
            moving.SetParent(root, false);
            foreach (JObject pv in layout["pivots"] ?? new JArray())
            {
                var go = new GameObject((string)pv["id"]);
                go.transform.SetParent(moving, false);
                go.transform.SetPositionAndRotation(V3(pv["pos"]), pv["rot"] != null ? Quaternion.Euler(V3(pv["rot"])) : Quaternion.identity);
                byId[go.name] = go;
            }
            var parents = new List<(GameObject part, string pivot)>();
            void Remember(JObject item, GameObject go)
            {
                var parent = (string)item["parent"];
                if (!string.IsNullOrEmpty(parent)) parents.Add((go, parent));
            }

            var overrides = layout["materials"] as JObject ?? new JObject();
            var props = new GameObject("Props").transform;
            props.SetParent(root, false);
            foreach (JObject p in layout["props"] ?? new JArray())
            {
                var go = Prop(p, overrides, outDir);
                if (go == null) continue;
                go.transform.SetParent(props, true);
                byId[(string)p["id"]] = go;
                Remember(p, go);
            }

            var boxes = new GameObject("Boxes").transform;
            boxes.SetParent(root, false);
            foreach (JObject b in layout["boxes"] ?? new JArray())
            {
                var go = Box(b, outDir);
                go.transform.SetParent(boxes, true);
                byId[(string)b["id"]] = go;
                Remember(b, go);
            }

            var decals = new GameObject("Labels and signs").transform;
            decals.SetParent(root, false);
            foreach (JObject d in layout["decals"] ?? new JArray())
            {
                var go = Decal(d, outDir);
                if (go == null) continue;
                go.transform.SetParent(decals, true);
                byId[(string)d["id"]] = go;
                Remember(d, go);
            }

            // Hang parts on their pivots, keeping where they are. Anything that moves can't
            // be static (static batching would freeze it), so those lose their flags and
            // take their light from the probes like the props do.
            foreach (var (part, pivot) in parents)
            {
                if (!byId.TryGetValue(pivot, out var hinge)) { Debug.LogWarning($"[Forge] {part.name}: no pivot {pivot}"); continue; }
                part.transform.SetParent(hinge.transform, true);
                foreach (var t in part.GetComponentsInChildren<Transform>())
                    GameObjectUtility.SetStaticEditorFlags(t.gameObject, 0);
                foreach (var r in part.GetComponentsInChildren<MeshRenderer>())
                {
                    r.receiveGI = ReceiveGI.LightProbes;
                    r.lightProbeUsage = LightProbeUsage.BlendProbes;
                }
            }

            Lights(root, layout["lights"] as JArray ?? new JArray());
            Probes(root, size);
            Sky(room, outDir);
            PostFx(root, outDir);

            var stands = new GameObject("Stands").transform;
            stands.SetParent(root, false);
            foreach (JObject s in layout["stands"] ?? new JArray())
            {
                var go = new GameObject("Stand " + (string)s["id"]);
                go.transform.SetParent(stands, false);
                go.transform.position = V3(s["pos"]);
                var stand = go.AddComponent<ForgeStandPoint>();
                stand.Id = (string)s["id"];
                stand.Label = (string)s["label"] ?? stand.Id;
                stand.Yaw = (float?)s["yaw"] ?? 0f;
                stand.Pitch = (float?)s["pitch"] ?? 0f;
                go.transform.rotation = stand.Look;
                world.Stands.Add(stand);
            }

            var spots = new GameObject("Spots").transform;
            spots.SetParent(root, false);
            foreach (JObject s in layout["spots"] ?? new JArray())
            {
                var spot = Spot(s, byId);
                if (spot == null) continue;
                spot.transform.SetParent(spots, true);
                world.Spots.Add(spot);
            }

            // Beats: what the room does when a step happens (Eyewash Drill: the water comes
            // on, Dee moves to the station). "hidden" objects start switched off and a beat
            // shows them. They are switched off after the build so the bake ignores them:
            // keep them small, unlit-by-bake things like the cut-out figures and the water.
            foreach (var beat in layout["beats"] as JObject ?? new JObject())
            {
                var b = (JObject)beat.Value;
                var entry = new ForgeWorld.Beat
                {
                    Id = beat.Key,
                    Stand = (string)b["stand"] ?? "",
                    Sfx = (string)b["sfx"] ?? "",
                    Tone = (string)b["tone"] ?? "",
                };
                // "anim": turn a pivot to an absolute rotation and/or slide it to a world
                // position over a few tenths of a second (a handle thrown, a needle falling).
                foreach (JObject a in b["anim"] as JArray ?? new JArray())
                {
                    if (!byId.TryGetValue((string)a["id"], out var target)) { Debug.LogWarning($"[Forge] beat {beat.Key}: no {(string)a["id"]}"); continue; }
                    entry.Moves.Add(new ForgeWorld.Move
                    {
                        Target = target.transform,
                        Turn = a["rot"] != null,
                        Rotation = a["rot"] != null ? V3(a["rot"]) : Vector3.zero,
                        Slide = a["pos"] != null,
                        Position = a["pos"] != null ? V3(a["pos"]) : Vector3.zero,
                        Seconds = (float?)a["secs"] ?? 0.4f,
                    });
                }
                foreach (var id in b["show"] as JArray ?? new JArray())
                    if (byId.TryGetValue((string)id, out var go)) entry.Show.Add(go);
                foreach (var id in b["hide"] as JArray ?? new JArray())
                    if (byId.TryGetValue((string)id, out var go)) entry.Hide.Add(go);
                world.Beats.Add(entry);
            }
            foreach (var id in layout["hidden"] as JArray ?? new JArray())
                if (byId.TryGetValue((string)id, out var go)) go.SetActive(false);

            world.Rig = Camera(root, world.Stands.FirstOrDefault());
            world.TagMaterial = Lit($"{outDir}/danger-tag.mat", Color.white, 0.3f, Art("danger-tag"), cutout: true);
            world.CardMaterial = Lit($"{outDir}/job-card.mat", new Color(0.95f, 0.94f, 0.88f), 0.15f, null);
            world.RoomTone = (string)layout["roomTone"] ?? "room-hum";

            var path = $"{SceneDir}/{sceneName}.unity";
            EditorSceneManager.SaveScene(scene, path);
            Debug.Log($"[Forge] built {path}: {byId.Count} objects, {world.Spots.Count} spots");
        }

        /// <summary>
        /// Floor, walls and ceiling as quads facing in, tiled with the Poly Haven
        /// concrete. The room is centred on x and z, floor at y 0. These are the only
        /// lightmapped surfaces; props take their light from the probes.
        /// </summary>
        private static void Shell(Transform root, JObject room, Vector3 size, string outDir)
        {
            var shell = new GameObject("Room").transform;
            shell.SetParent(root, false);
            float w = size.x, h = size.y, d = size.z;
            var floorTile = (float?)room["floorTile"] ?? 2f;
            var wallTile = (float?)room["wallTile"] ?? 2.5f;
            var floor = Tiled($"{outDir}/floor.mat", (string)room["floor"], new Vector2(w / floorTile, d / floorTile));
            Surface(shell, "Floor", new Vector3(0, 0, 0), Quaternion.Euler(90, 0, 0), new Vector2(w, d), floor);
            var ceiling = Lit($"{outDir}/ceiling.mat", new Color(0.54f, 0.54f, 0.52f), 0.1f, null);
            Surface(shell, "Ceiling", new Vector3(0, h, 0), Quaternion.Euler(-90, 0, 0), new Vector2(w, d), ceiling);
            var back = Tiled($"{outDir}/wall-long.mat", (string)room["walls"], new Vector2(w / wallTile, h / wallTile));
            var side = Tiled($"{outDir}/wall-short.mat", (string)room["walls"], new Vector2(d / wallTile, h / wallTile));
            // A quad's visible face looks along -Z, so each wall turns to face the middle.
            Surface(shell, "Wall far", new Vector3(0, h / 2, d / 2), Quaternion.Euler(0, 0, 0), new Vector2(w, h), back);
            Surface(shell, "Wall near", new Vector3(0, h / 2, -d / 2), Quaternion.Euler(0, 180, 0), new Vector2(w, h), back);
            Surface(shell, "Wall right", new Vector3(w / 2, h / 2, 0), Quaternion.Euler(0, 90, 0), new Vector2(d, h), side);
            Surface(shell, "Wall left", new Vector3(-w / 2, h / 2, 0), Quaternion.Euler(0, -90, 0), new Vector2(d, h), side);
        }

        private static void Surface(Transform parent, string name, Vector3 pos, Quaternion rot, Vector2 size, Material mat)
        {
            var go = GameObject.CreatePrimitive(PrimitiveType.Quad);
            go.name = name;
            Object.DestroyImmediate(go.GetComponent<Collider>()); // nothing in a room should catch a tap but a spot
            go.transform.SetParent(parent, false);
            go.transform.SetPositionAndRotation(pos, rot);
            go.transform.localScale = new Vector3(size.x, size.y, 1f);
            var r = go.GetComponent<MeshRenderer>();
            r.sharedMaterial = mat;
            r.receiveGI = ReceiveGI.Lightmaps;
            r.shadowCastingMode = ShadowCastingMode.TwoSided;
            // Bigger surfaces get more of the 2K lightmap than their share of the room.
            r.scaleInLightmap = name == "Floor" ? 1.4f : 1f;
            GameObjectUtility.SetStaticEditorFlags(go, StaticEditorFlags.ContributeGI | StaticEditorFlags.ReflectionProbeStatic | StaticEditorFlags.BatchingStatic | StaticEditorFlags.OccluderStatic);
        }

        // ------------------------------------------------------------------ props

        /// <summary>
        /// One Poly Haven model, placed like the preview places it: pos.y is the surface
        /// it sits on (the model's lowest point goes there), or for a hanging prop its
        /// highest point. glTFast imports with +Z forward, matching rotY in the layout.
        /// </summary>
        private static GameObject Prop(JObject p, JObject overrides, string outDir)
        {
            var model = (string)p["model"];
            var asset = AssetDatabase.LoadAssetAtPath<GameObject>($"{PolyHaven}/Models/{model}/{model}_1k.gltf");
            if (asset == null)
            {
                Debug.LogWarning($"[Forge] missing model {model}: run Tools~/hazcom3d/fetch_polyhaven.py and let Unity import");
                return null;
            }
            var go = (GameObject)PrefabUtility.InstantiatePrefab(asset);
            go.name = (string)p["id"];
            var scale = (float?)p["scale"] ?? 1f;
            go.transform.localScale = Vector3.one * scale;
            go.transform.rotation = Quaternion.Euler(0f, (float?)p["rotY"] ?? 0f, 0f);
            go.transform.position = Vector3.zero;
            var bounds = Bounds(go);
            var pos = V3(p["pos"]);
            var hang = (bool?)p["hang"] ?? false;
            pos.y += hang ? -bounds.max.y : -bounds.min.y;
            go.transform.position = pos;

            Material swap = null;
            var key = (string)p["override"];
            if (key != null && overrides[key] is JObject o)
                swap = Override($"{outDir}/{key}.mat", o, go);
            var emissive = p["emissive"] as JArray;
            foreach (var r in go.GetComponentsInChildren<MeshRenderer>())
            {
                if (swap != null) r.sharedMaterials = r.sharedMaterials.Select(_ => swap).ToArray();
                if (emissive != null)
                    r.sharedMaterials = r.sharedMaterials.Select((m, i) => Glow($"{outDir}/{go.name}-glow-{i}.mat", m, emissive)).ToArray();
                // Hanging fixtures don't cast: their shadow on the ceiling only looks wrong.
                r.shadowCastingMode = hang ? ShadowCastingMode.Off : ShadowCastingMode.On;
                r.receiveGI = ReceiveGI.LightProbes;
                r.lightProbeUsage = LightProbeUsage.BlendProbes;
            }
            GameObjectUtility.SetStaticEditorFlags(go, StaticEditorFlags.ContributeGI | StaticEditorFlags.ReflectionProbeStatic | StaticEditorFlags.BatchingStatic);
            foreach (Transform t in go.GetComponentsInChildren<Transform>())
                GameObjectUtility.SetStaticEditorFlags(t.gameObject, GameObjectUtility.GetStaticEditorFlags(go));
            return go;
        }

        /// <summary>
        /// Plain shapes in the layout (spill pallet, drill stand, sheet stock, and the
        /// Guard Check machines, which Poly Haven has no scans of). pos.y is the bottom of
        /// the shape's upright box. `shape` is "box" (default) or "cylinder"; a cylinder's
        /// `axis` ("x", "y" or "z", default "y") is the way its length runs, and `size` is
        /// still the box it fills, so a grinder wheel 8 inches across and 1 inch wide on an
        /// x axis is size [0.025, 0.2, 0.2]. `rotX`, `rotY` and `rotZ` turn it (Unity's
        /// order: Z, then X, then Y), `metal` (0 to 1) makes it metallic and `glow`
        /// ([r, g, b, strength]) makes it light up (the light curtain's status lamp).
        /// </summary>
        private static GameObject Box(JObject b, string outDir)
        {
            var cylinder = (string)b["shape"] == "cylinder";
            var go = GameObject.CreatePrimitive(cylinder ? PrimitiveType.Cylinder : PrimitiveType.Cube);
            go.name = (string)b["id"];
            Object.DestroyImmediate(go.GetComponent<Collider>());
            var size = V3(b["size"]);
            var pos = V3(b["pos"]);
            pos.y += size.y / 2f;
            var turn = Quaternion.Euler((float?)b["rotX"] ?? 0f, (float?)b["rotY"] ?? 0f, (float?)b["rotZ"] ?? 0f);
            var scale = size;
            if (cylinder)
            {
                // Unity's cylinder is 1 across and 2 tall on y. Lay it along the asked axis
                // first, then scale so it fills `size` exactly.
                switch ((string)b["axis"] ?? "y")
                {
                    case "x": turn *= Quaternion.Euler(0f, 0f, 90f); scale = new Vector3(size.y, size.x / 2f, size.z); break;
                    case "z": turn *= Quaternion.Euler(90f, 0f, 0f); scale = new Vector3(size.x, size.z / 2f, size.y); break;
                    default: scale = new Vector3(size.x, size.y / 2f, size.z); break;
                }
            }
            go.transform.SetPositionAndRotation(pos, turn);
            go.transform.localScale = scale;
            var r = go.GetComponent<MeshRenderer>();
            var m = Lit($"{outDir}/box-{go.name}.mat", Rgb(b["color"]), (float?)b["smooth"] ?? 0.3f, null);
            if (b["metal"] != null) m.SetFloat("_Metallic", (float)b["metal"]);
            if (b["glow"] is JArray e)
            {
                m.SetColor("_EmissionColor", new Color((float)e[0], (float)e[1], (float)e[2]) * (e.Count > 3 ? (float)e[3] : 1f));
                m.EnableKeyword("_EMISSION");
                m.globalIlluminationFlags = MaterialGlobalIlluminationFlags.BakedEmissive;
            }
            EditorUtility.SetDirty(m); // changed after Lit() saved it: SaveAssets writes it again
            r.sharedMaterial = m;
            r.receiveGI = ReceiveGI.LightProbes;
            GameObjectUtility.SetStaticEditorFlags(go, StaticEditorFlags.ContributeGI | StaticEditorFlags.ReflectionProbeStatic | StaticEditorFlags.BatchingStatic);
            return go;
        }

        /// <summary>
        /// A label, sign, tag or puddle: a quad with the art from Art/Hazcom3D, nudged
        /// off its surface by a millimetre so it never flickers. At rotY 0 it faces +Z
        /// (toward the door), which for a Unity quad is a 180 turn.
        /// </summary>
        private static GameObject Decal(JObject d, string outDir)
        {
            var tex = d["art"] != null ? Art((string)d["tex"], $"Assets/ForgeGames/Art/{(string)d["art"]}") : Art((string)d["tex"]);
            if (tex == null) { Debug.LogWarning($"[Forge] missing art {(string)d["tex"]}"); return null; }
            var go = GameObject.CreatePrimitive(PrimitiveType.Quad);
            go.name = (string)d["id"];
            Object.DestroyImmediate(go.GetComponent<Collider>());
            var size = (JArray)d["size"];
            var floor = (bool?)d["floor"] ?? false;
            go.transform.position = V3(d["pos"]);
            go.transform.rotation = floor
                ? Quaternion.Euler(90f, (float?)d["rotY"] ?? 0f, 0f)
                : Quaternion.Euler(0f, ((float?)d["rotY"] ?? 0f) + 180f, (float?)d["rotZ"] ?? 0f);
            go.transform.localScale = new Vector3((float)size[0], (float)size[1], 1f);
            var wet = (bool?)d["wet"] ?? false;
            var cutout = (bool?)d["cutout"] ?? false;
            var r = go.GetComponent<MeshRenderer>();
            r.sharedMaterial = Lit($"{outDir}/decal-{go.name}.mat", Color.white, wet ? 0.95f : 0.35f, tex, cutout);
            r.shadowCastingMode = ShadowCastingMode.Off;
            r.receiveGI = ReceiveGI.LightProbes;
            GameObjectUtility.SetStaticEditorFlags(go, StaticEditorFlags.BatchingStatic | StaticEditorFlags.ReflectionProbeStatic);
            return go;
        }

        /// <summary>
        /// A tappable spot: a box collider around its props, and the close-up data.
        /// The collider is padded 3 cm so a thin bottle is still easy to hit on a phone.
        /// </summary>
        private static ForgeSpot3D Spot(JObject s, Dictionary<string, GameObject> byId)
        {
            var id = (string)s["id"];
            Bounds? all = null;
            foreach (var p in (JArray)s["props"])
            {
                if (!byId.TryGetValue((string)p, out var go)) { Debug.LogWarning($"[Forge] spot {id}: no prop {(string)p}"); continue; }
                var b = Bounds(go);
                if (all == null) all = b;
                else { var a = all.Value; a.Encapsulate(b); all = a; }
            }
            if (all == null) return null;
            var bounds = all.Value;
            var spot = new GameObject("Spot " + id);
            spot.transform.position = bounds.center;
            var box = spot.AddComponent<BoxCollider>();
            box.size = bounds.size + Vector3.one * 0.06f;
            var place = spot.AddComponent<ForgeSpot3D>();
            place.Id = id;
            place.Stand = (string)s["stand"] ?? "";
            place.Center = bounds.center;
            place.Radius = Mathf.Max(0.12f, Mathf.Max(bounds.extents.x, bounds.extents.z));
            place.Close = (float?)s["close"] ?? 0f;
            place.Angle = (float?)s["angle"] ?? 0f;
            return place;
        }

        private static Bounds Bounds(GameObject go)
        {
            var renderers = go.GetComponentsInChildren<Renderer>();
            if (renderers.Length == 0) return new Bounds(go.transform.position, Vector3.one * 0.1f);
            var b = renderers[0].bounds;
            foreach (var r in renderers.Skip(1)) b.Encapsulate(r.bounds);
            return b;
        }

        // ------------------------------------------------------------------ light

        private static void Lights(Transform root, JArray lights)
        {
            var group = new GameObject("Lights").transform;
            group.SetParent(root, false);
            var i = 0;
            foreach (JObject l in lights)
            {
                var go = new GameObject($"Light {++i}");
                go.transform.SetParent(group, false);
                go.transform.position = V3(l["pos"]);
                var light = go.AddComponent<Light>();
                light.type = LightType.Point;
                light.lightmapBakeType = LightmapBakeType.Baked;
                light.color = Rgb(l["color"]);
                light.intensity = (float?)l["intensity"] ?? 2f;
                light.range = (float?)l["range"] ?? 6f;
                light.shadows = LightShadows.Soft;
                light.shadowRadius = 0.15f; // a tube fixture is wide: soft baked shadows
            }
        }

        /// <summary>A probe grid for the props, and one baked reflection probe the size of the room.</summary>
        private static void Probes(Transform root, Vector3 size)
        {
            var probes = new GameObject("Light probes");
            probes.transform.SetParent(root, false);
            var group = probes.AddComponent<LightProbeGroup>();
            var points = new List<Vector3>();
            for (var x = -size.x / 2 + 0.4f; x <= size.x / 2 - 0.39f; x += 0.9f)
            for (var z = -size.z / 2 + 0.4f; z <= size.z / 2 - 0.39f; z += 0.9f)
            foreach (var y in new[] { 0.25f, 1.1f, 2.0f, size.y - 0.3f })
                points.Add(new Vector3(x, y, z));
            group.probePositions = points.ToArray();

            var reflection = new GameObject("Reflection probe");
            reflection.transform.SetParent(root, false);
            reflection.transform.position = new Vector3(0, 1.4f, 0);
            var probe = reflection.AddComponent<ReflectionProbe>();
            probe.mode = ReflectionProbeMode.Baked;
            probe.boxProjection = true;
            probe.size = size;
            probe.center = new Vector3(0, size.y / 2 - 1.4f, 0);
            probe.resolution = 256;
        }

        /// <summary>
        /// The HDRI as the sky (seen only through nothing: the room is closed) and as
        /// the ambient light, turned well down because it's indoors. Baked GI with one
        /// 2K lightmap.
        /// </summary>
        private static void Sky(JObject room, string outDir)
        {
            var hdri = (string)room["hdri"];
            var tex = AssetDatabase.LoadAssetAtPath<Texture>($"{PolyHaven}/HDRIs/{hdri}_1k.hdr");
            var sky = new Material(Shader.Find("Skybox/Panoramic"));
            if (tex != null) sky.SetTexture("_MainTex", tex);
            sky.SetFloat("_Exposure", 0.6f);
            sky = Save(sky, $"{outDir}/sky.mat");
            RenderSettings.skybox = sky;
            RenderSettings.ambientMode = AmbientMode.Skybox;
            RenderSettings.ambientIntensity = 0.35f;
            RenderSettings.defaultReflectionMode = DefaultReflectionMode.Skybox;
            RenderSettings.reflectionIntensity = 0.6f;

            var settings = new LightingSettings
            {
                name = "Hazcom lighting",
                bakedGI = true,
                realtimeGI = false,
                lightmapper = LightingSettings.Lightmapper.ProgressiveGPU,
                lightmapResolution = 24,
                lightmapMaxSize = 2048,
                lightmapPadding = 4,
                directionalityMode = LightmapsMode.NonDirectional,
                ao = true,
                aoMaxDistance = 0.6f,
                indirectResolution = 2,
                filteringMode = LightingSettings.FilterMode.Auto,
            };
            var path = $"{outDir}/lighting.lighting";
            AssetDatabase.DeleteAsset(path);
            AssetDatabase.CreateAsset(settings, path);
            Lightmapping.lightingSettings = settings;
        }

        private static void PostFx(Transform root, string outDir)
        {
            var path = $"{outDir}/post.asset";
            AssetDatabase.DeleteAsset(path);
            var profile = ScriptableObject.CreateInstance<VolumeProfile>();
            AssetDatabase.CreateAsset(profile, path);
            var tone = profile.Add<Tonemapping>(true);
            tone.mode.Override(TonemappingMode.Neutral);
            var bloom = profile.Add<Bloom>(true);
            bloom.intensity.Override(0.3f);
            bloom.threshold.Override(1.0f);
            var vignette = profile.Add<Vignette>(true);
            vignette.intensity.Override(0.22f);
            vignette.smoothness.Override(0.5f);
            var grain = profile.Add<FilmGrain>(true);
            grain.type.Override(FilmGrainLookup.Thin1);
            grain.intensity.Override(0.12f);
            foreach (var c in profile.components) AssetDatabase.AddObjectToAsset(c, profile);
            EditorUtility.SetDirty(profile);

            var go = new GameObject("Post");
            go.transform.SetParent(root, false);
            var volume = go.AddComponent<Volume>();
            volume.isGlobal = true;
            volume.sharedProfile = profile;
        }

        /// <summary>
        /// The learner's camera. Not tagged MainCamera: the games scene keeps that one,
        /// and the router switches it off once the room is in.
        /// </summary>
        private static ForgeCameraRig Camera(Transform root, ForgeStandPoint first)
        {
            var go = new GameObject("Learner camera", typeof(UnityEngine.Camera), typeof(AudioListener));
            go.transform.SetParent(root, false);
            var cam = go.GetComponent<UnityEngine.Camera>();
            cam.fieldOfView = 55f;
            cam.nearClipPlane = 0.05f;
            cam.farClipPlane = 40f;
            cam.depth = 1f;
            var data = cam.GetUniversalAdditionalCameraData();
            data.renderPostProcessing = true;
            data.antialiasing = AntialiasingMode.FastApproximateAntialiasing;
            data.renderShadows = false; // everything is baked
            if (first != null) go.transform.SetPositionAndRotation(first.transform.position, first.Look);
            return go.AddComponent<ForgeCameraRig>();
        }

        // ------------------------------------------------------------------ materials

        private static Shader LitShader => Shader.Find("Universal Render Pipeline/Lit");

        private static Material Lit(string path, Color color, float smooth, Texture tex, bool cutout = false)
        {
            var m = new Material(LitShader);
            m.SetColor("_BaseColor", color);
            m.SetFloat("_Smoothness", smooth);
            m.SetFloat("_Metallic", 0f);
            if (tex != null) m.SetTexture("_BaseMap", tex);
            if (cutout)
            {
                m.SetFloat("_AlphaClip", 1f);
                m.SetFloat("_Cutoff", 0.3f);
                m.EnableKeyword("_ALPHATEST_ON");
                m.renderQueue = (int)RenderQueue.AlphaTest;
            }
            return Save(m, path);
        }

        /// <summary>A layout material override: a tint and smoothness, with or without the scan's own colour map.</summary>
        private static Material Override(string path, JObject o, GameObject source)
        {
            Texture map = null;
            if ((bool?)o["texture"] ?? false)
            {
                var first = source.GetComponentInChildren<Renderer>()?.sharedMaterial;
                map = BaseMap(first);
            }
            return Lit(path, Rgb(o["color"]), (float?)o["smooth"] ?? 0.4f, map);
        }

        /// <summary>A light fixture's tubes: the original look plus HDR emission that the bake picks up.</summary>
        private static Material Glow(string path, Material original, JArray e)
        {
            var m = new Material(LitShader);
            var map = BaseMap(original);
            if (map != null) m.SetTexture("_BaseMap", map);
            var c = new Color((float)e[0], (float)e[1], (float)e[2]) * (e.Count > 3 ? (float)e[3] : 1f);
            m.SetColor("_EmissionColor", c);
            m.EnableKeyword("_EMISSION");
            m.globalIlluminationFlags = MaterialGlobalIlluminationFlags.BakedEmissive;
            return Save(m, path);
        }

        /// <summary>The colour texture of a glTFast material (its property name differs from URP's).</summary>
        private static Texture BaseMap(Material m)
        {
            if (m == null) return null;
            foreach (var name in new[] { "baseColorTexture", "_BaseMap", "_MainTex" })
                if (m.HasProperty(name) && m.GetTexture(name) != null) return m.GetTexture(name);
            return null;
        }

        /// <summary>
        /// A tiled Poly Haven surface. Its ARM texture packs AO, roughness and metal in
        /// R, G, B; URP wants metal in R, AO in G and smoothness in alpha, so a mask is
        /// written once per surface into Generated/.
        /// </summary>
        private static Material Tiled(string path, string surface, Vector2 repeat)
        {
            var dir = $"{PolyHaven}/Textures/{surface}";
            var m = new Material(LitShader);
            var diff = AssetDatabase.LoadAssetAtPath<Texture2D>($"{dir}/{surface}_diff_2k.jpg");
            var normal = NormalMap($"{dir}/{surface}_nor_gl_2k.jpg");
            var mask = Mask($"{dir}/{surface}_arm_2k.jpg", $"{GeneratedDir}/{surface}_mask.png");
            if (diff != null) m.SetTexture("_BaseMap", diff);
            if (normal != null) { m.SetTexture("_BumpMap", normal); m.EnableKeyword("_NORMALMAP"); }
            if (mask != null)
            {
                m.SetTexture("_MetallicGlossMap", mask);
                m.SetTexture("_OcclusionMap", mask);
                m.EnableKeyword("_METALLICSPECGLOSSMAP");
                m.EnableKeyword("_OCCLUSIONMAP");
                m.SetFloat("_Smoothness", 1f);
            }
            m.SetTextureScale("_BaseMap", repeat);
            return Save(m, path);
        }

        private static Texture2D NormalMap(string path)
        {
            if (!File.Exists(path)) return null;
            if (AssetImporter.GetAtPath(path) is TextureImporter importer && importer.textureType != TextureImporterType.NormalMap)
            {
                importer.textureType = TextureImporterType.NormalMap;
                importer.SaveAndReimport();
            }
            return AssetDatabase.LoadAssetAtPath<Texture2D>(path);
        }

        private static Texture2D Mask(string armPath, string outPath)
        {
            if (!File.Exists(armPath)) return null;
            if (!File.Exists(outPath))
            {
                var arm = new Texture2D(2, 2);
                arm.LoadImage(File.ReadAllBytes(armPath));
                var px = arm.GetPixels32();
                for (var i = 0; i < px.Length; i++)
                {
                    var a = px[i];
                    px[i] = new Color32(a.b, a.r, 0, (byte)(255 - a.g)); // metal, AO, -, smoothness
                }
                var mask = new Texture2D(arm.width, arm.height, TextureFormat.RGBA32, true);
                mask.SetPixels32(px);
                File.WriteAllBytes(outPath, mask.EncodeToPNG());
                AssetDatabase.ImportAsset(outPath);
                if (AssetImporter.GetAtPath(outPath) is TextureImporter importer)
                {
                    importer.sRGBTexture = false; // data, not colour
                    importer.SaveAndReimport();
                }
            }
            return AssetDatabase.LoadAssetAtPath<Texture2D>(outPath);
        }

        /// <summary>
        /// Art from the layout's folder (Art/Hazcom3D, Art/Loto3D), falling back to the shared
        /// HazCom folder; imported clamped and with real alpha (labels, tags, puddle).
        /// </summary>
        private static Texture2D Art(string name, string folder = null)
        {
            var path = $"{folder ?? _artDir}/{name}.png";
            if (!File.Exists(path)) path = $"{SharedArtDir}/{name}.png";
            if (!File.Exists(path)) return null;
            if (AssetImporter.GetAtPath(path) is TextureImporter importer && (importer.wrapMode != TextureWrapMode.Clamp || !importer.alphaIsTransparency))
            {
                importer.wrapMode = TextureWrapMode.Clamp;
                importer.alphaIsTransparency = true;
                importer.mipmapEnabled = true;
                importer.anisoLevel = 4; // labels are read at an angle
                importer.SaveAndReimport();
            }
            return AssetDatabase.LoadAssetAtPath<Texture2D>(path);
        }

        private static Material Save(Material m, string path)
        {
            AssetDatabase.DeleteAsset(path);
            AssetDatabase.CreateAsset(m, path);
            return m;
        }

        // ------------------------------------------------------------------ json

        private static Vector3 V3(JToken t) => new Vector3((float)t[0], (float)t[1], (float)t[2]);

        /// <summary>Layout colours are sRGB 0-1, like the preview's.</summary>
        private static Color Rgb(JToken t) => t == null ? Color.white : new Color((float)t[0], (float)t[1], (float)t[2]);
    }
}
