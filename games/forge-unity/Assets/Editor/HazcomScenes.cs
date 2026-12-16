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
    /// </summary>
    public static class HazcomScenes
    {
        private const string LayoutDir = "Assets/ForgeGames/Hazcom3D";
        private const string PolyHaven = "Assets/ForgeGames/ThirdParty/PolyHaven";
        // Set per layout ("art": "Construction3D" in the Site Walk layouts); the HazCom
        // rooms leave it out and get their own folder.
        private static string ArtDir = "Assets/ForgeGames/Art/Hazcom3D";
        private const string GeneratedDir = "Assets/ForgeGames/Hazcom3D/Generated";
        private const string SceneDir = "Assets/Scenes";

        /// <summary>The rooms, by layout file name.</summary>
        public static readonly string[] Layouts = { "storeroom", "glove-locker", "label-check", "eyewash", "spill-bay" };

        /// <summary>
        /// The construction Site Walk bays (Edge Work first). They live in their own folder
        /// and menu so the HazCom rooms can be rebuilt without touching them, but they go
        /// through the same builder: an open "site" is a room with no walls (see Site).
        /// </summary>
        public static readonly string[] SiteLayouts = { "Construction3D/edge-work", "Construction3D/scaffold-inspection" };

        /// <summary>Scene paths of the rooms that have been built (for the WebGL build).</summary>
        public static string[] BuiltScenes() =>
            Layouts.Concat(SiteLayouts).Select(ScenePath).Where(File.Exists).ToArray();

        /// <summary>"storeroom" is in the HazCom folder; "Construction3D/edge-work" names its own.</summary>
        private static string LayoutPath(string layout) =>
            layout.Contains('/') ? $"Assets/ForgeGames/{layout}.layout.json" : $"{LayoutDir}/{layout}.layout.json";

        private static string ScenePath(string layout)
        {
            var json = JObject.Parse(File.ReadAllText(LayoutPath(layout)));
            return $"{SceneDir}/{(string)json["scene"]}.unity";
        }

        [MenuItem("Soteria Forge/Construction 3D/Build Sites")]
        public static void BuildSites()
        {
            if (!EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo()) return;
            Directory.CreateDirectory(GeneratedDir);
            foreach (var layout in SiteLayouts) Build(layout);
            AddToBuildSettings();
            AssetDatabase.SaveAssets();
            Debug.Log("[Forge] Construction sites built. Next: Soteria Forge > HazCom 3D > Bake Lighting (it bakes every built room and site).");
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
            ArtDir = $"Assets/ForgeGames/Art/{(string)layout["art"] ?? "Hazcom3D"}";
            var outDir = $"{GeneratedDir}/{sceneName}";
            Directory.CreateDirectory(outDir);
            var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            var root = new GameObject(sceneName).transform;
            var world = root.gameObject.AddComponent<ForgeWorld>();
            var byId = new Dictionary<string, GameObject>();

            var room = (JObject)layout["room"];
            var size = V3(room["size"]);
            var open = (bool?)room["open"] ?? false;
            if (open) Site(root, room, size, outDir);
            else Shell(root, room, size, outDir);

            var overrides = layout["materials"] as JObject ?? new JObject();
            var props = new GameObject("Props").transform;
            props.SetParent(root, false);
            foreach (JObject p in layout["props"] ?? new JArray())
            {
                var go = Prop(p, overrides, outDir);
                if (go == null) continue;
                go.transform.SetParent(props, true);
                byId[(string)p["id"]] = go;
            }

            var boxes = new GameObject("Boxes").transform;
            boxes.SetParent(root, false);
            foreach (JObject b in layout["boxes"] ?? new JArray())
            {
                var go = Box(b, outDir);
                Place(go, b, boxes, byId);
            }

            // Tubes: guardrails, scaffold frames and braces, conduit. Steel tube is
            // most of what a site is made of, and a round tube reads as steel where a
            // box doesn't.
            var pipes = new GameObject("Tubes").transform;
            pipes.SetParent(root, false);
            foreach (JObject t in layout["pipes"] ?? new JArray())
            {
                var go = Pipe(t, outDir);
                Place(go, t, pipes, byId);
            }

            var decals = new GameObject("Labels and signs").transform;
            decals.SetParent(root, false);
            foreach (JObject d in layout["decals"] ?? new JArray())
            {
                var go = Decal(d, outDir);
                if (go == null) continue;
                go.transform.SetParent(decals, true);
                byId[(string)d["id"]] = go;
            }

            Lights(root, layout["lights"] as JArray ?? new JArray());
            if (room["sun"] is JObject sun) Sun(root, sun);
            Probes(root, size, open ? 2.0f : 0.9f);
            Sky(room, outDir);
            PostFx(root, outDir);

            var stands = new GameObject("Stands").transform;
            stands.SetParent(root, false);
            // "stands" are where the learner can go (the hunt shows a button for each);
            // "shots" are camera spots only a beat moves to (a role-play scene framed on
            // two people talking), so they never turn up as stand buttons in the hunt.
            foreach (var (key, list) in new[] { ("stands", world.Stands), ("shots", world.Shots) })
            {
                foreach (JObject s in layout[key] ?? new JArray())
                {
                    var go = new GameObject((key == "shots" ? "Shot " : "Stand ") + (string)s["id"]);
                    go.transform.SetParent(stands, false);
                    go.transform.position = V3(s["pos"]);
                    var stand = go.AddComponent<ForgeStandPoint>();
                    stand.Id = (string)s["id"];
                    stand.Label = (string)s["label"] ?? stand.Id;
                    stand.Yaw = (float?)s["yaw"] ?? 0f;
                    stand.Pitch = (float?)s["pitch"] ?? 0f;
                    go.transform.rotation = stand.Look;
                    list.Add(stand);
                }
            }

            // Pictures the 2D screens draw over the room (role-play portraits and photo
            // cards). Art outside Resources can't be loaded by name at run time, so the
            // builder hands the textures to the world here.
            foreach (var name in layout["pictures"] as JArray ?? new JArray())
            {
                var tex = Art((string)name);
                if (tex == null) { Debug.LogWarning($"[Forge] missing picture {(string)name}"); continue; }
                world.Pictures.Add(new ForgeWorld.Picture { Name = (string)name, Texture = tex });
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
                    Voice = (string)b["voice"] ?? "",
                };
                foreach (var id in b["show"] as JArray ?? new JArray())
                    if (byId.TryGetValue((string)id, out var go)) entry.Show.Add(go);
                foreach (var id in b["hide"] as JArray ?? new JArray())
                    if (byId.TryGetValue((string)id, out var go)) entry.Hide.Add(go);
                world.Beats.Add(entry);
            }
            foreach (var id in layout["hidden"] as JArray ?? new JArray())
                if (byId.TryGetValue((string)id, out var go)) go.SetActive(false);

            world.Rig = Camera(root, world.Stands.FirstOrDefault(), (float?)room["far"] ?? 40f);
            world.TagMaterial = Lit($"{outDir}/danger-tag.mat", Color.white, 0.3f, Art("danger-tag"), cutout: true);
            world.CardMaterial = Lit($"{outDir}/job-card.mat", new Color(0.95f, 0.94f, 0.88f), 0.15f, null);
            world.RoomTone = (string)layout["tone"] ?? "room-hum";
            Icons(world);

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

        // ------------------------------------------------------------------ open sites

        /// <summary>
        /// An open construction deck instead of a closed room (Site Walk, Edge Work): the
        /// slab the learner stands on, with real openings cut through it, the floors of
        /// the building below it, and the ground far underneath, so looking over an
        /// unguarded edge shows the actual drop. No walls or ceiling: the HDRI sky is the
        /// light, with a baked sun (see Sun).
        ///
        /// Layout keys under "room" (sizes in meters): "open": true; "floor" the deck
        /// surface; "slab" its thickness; "holes" [[x, z, width, depth], ...] openings cut
        /// through it; "levelsBelow" and "storey" for the building under it; "structure"
        /// the surface of the floors and columns below; "columns" [[x, z], ...] for that
        /// grid; "ground" and "groundTile" for the earth at the bottom; "groundY" to say
        /// where that earth sits when there is no building underneath (Scaffold
        /// Inspection stands at grade: the "deck" is its compacted pad and the open
        /// ground lies 2 cm under it, so the two never share a plane and flicker).
        /// </summary>
        private static void Site(Transform root, JObject room, Vector3 size, string outDir)
        {
            var site = new GameObject("Site").transform;
            site.SetParent(root, false);
            float w = size.x, d = size.z;
            var thick = (float?)room["slab"] ?? 0.25f;
            var tile = (float?)room["floorTile"] ?? 2f;
            var holes = new List<Rect>();
            foreach (JArray h in room["holes"] as JArray ?? new JArray())
            {
                float hw = (float)h[2], hd = (float)h[3];
                holes.Add(new Rect((float)h[0] - hw / 2f, (float)h[1] - hd / 2f, hw, hd));
            }

            // The deck is one mesh with its UVs in world meters, so the concrete runs on
            // across the cuts round the holes instead of restarting at every piece.
            var mesh = DeckMesh(w, d, thick, holes, tile);
            var meshPath = $"{outDir}/deck.asset";
            AssetDatabase.DeleteAsset(meshPath);
            AssetDatabase.CreateAsset(mesh, meshPath);
            var deck = new GameObject("Deck", typeof(MeshFilter), typeof(MeshRenderer));
            deck.transform.SetParent(site, false);
            deck.GetComponent<MeshFilter>().sharedMesh = mesh;
            var r = deck.GetComponent<MeshRenderer>();
            r.sharedMaterial = Tiled($"{outDir}/deck.mat", (string)room["floor"], Vector2.one);
            r.receiveGI = ReceiveGI.Lightmaps;
            r.scaleInLightmap = 1.2f;
            GameObjectUtility.SetStaticEditorFlags(deck, StaticEditorFlags.ContributeGI | StaticEditorFlags.ReflectionProbeStatic | StaticEditorFlags.BatchingStatic);

            // The building below: a slab every storey and the column grid between them.
            // Seen mostly over the edge and through the holes, so plain boxes are enough;
            // they are lit by probes, not the lightmap, to keep the bake small.
            var levels = (int?)room["levelsBelow"] ?? 0;
            var storey = (float?)room["storey"] ?? 3.6f;
            var structure = (string)room["structure"] ?? (string)room["floor"];
            var slabMat = Tiled($"{outDir}/structure-slab.mat", structure, new Vector2(w / 3f, d / 3f));
            var columnMat = Tiled($"{outDir}/structure-column.mat", structure, new Vector2(0.4f, storey / 2.5f));
            var columns = room["columns"] as JArray ?? new JArray();
            for (var k = 1; k < levels; k++)
            {
                var y = -k * storey;
                Block(site, $"Slab level -{k}", new Vector3(0, y - thick / 2f, 0), new Vector3(w, thick, d), slabMat);
            }
            for (var k = 0; k < levels; k++)
            {
                var top = -k * storey - thick;
                var height = storey - thick;
                foreach (JArray c in columns)
                    Block(site, $"Column {k}", new Vector3((float)c[0], top - height / 2f, (float)c[1]), new Vector3(0.6f, height, 0.6f), columnMat);
            }

            var groundSize = (float?)room["groundSize"] ?? 240f;
            var groundTile = (float?)room["groundTile"] ?? 4f;
            var ground = Tiled($"{outDir}/ground.mat", (string)room["ground"] ?? "dry_ground_01", new Vector2(groundSize / groundTile, groundSize / groundTile));
            var g = GameObject.CreatePrimitive(PrimitiveType.Quad);
            g.name = "Ground";
            Object.DestroyImmediate(g.GetComponent<Collider>());
            g.transform.SetParent(site, false);
            g.transform.SetPositionAndRotation(new Vector3(0, (float?)room["groundY"] ?? -levels * storey, 0), Quaternion.Euler(90, 0, 0));
            g.transform.localScale = new Vector3(groundSize, groundSize, 1f);
            var gr = g.GetComponent<MeshRenderer>();
            gr.sharedMaterial = ground;
            gr.receiveGI = ReceiveGI.LightProbes;
            gr.shadowCastingMode = ShadowCastingMode.Off;
            GameObjectUtility.SetStaticEditorFlags(g, StaticEditorFlags.BatchingStatic);
        }

        private static void Block(Transform parent, string name, Vector3 center, Vector3 size, Material mat)
        {
            var go = GameObject.CreatePrimitive(PrimitiveType.Cube);
            go.name = name;
            Object.DestroyImmediate(go.GetComponent<Collider>());
            go.transform.SetParent(parent, false);
            go.transform.position = center;
            go.transform.localScale = size;
            var r = go.GetComponent<MeshRenderer>();
            r.sharedMaterial = mat;
            r.receiveGI = ReceiveGI.LightProbes;
            GameObjectUtility.SetStaticEditorFlags(go, StaticEditorFlags.ContributeGI | StaticEditorFlags.BatchingStatic);
        }

        /// <summary>
        /// The deck slab, centred on x and z, top at y 0: the rectangle is split into a
        /// grid at every hole edge, and each grid cell that isn't a hole gets a top, a
        /// bottom and a side face wherever its neighbour is a hole or the outside. That
        /// gives real openings with real concrete edges, which is the whole point of the
        /// Edge Work bay: the learner has to see that a hole goes all the way through.
        /// </summary>
        private static Mesh DeckMesh(float w, float d, float thick, List<Rect> holes, float tile)
        {
            var xs = new SortedSet<float> { -w / 2f, w / 2f };
            var zs = new SortedSet<float> { -d / 2f, d / 2f };
            foreach (var h in holes) { xs.Add(h.xMin); xs.Add(h.xMax); zs.Add(h.yMin); zs.Add(h.yMax); }
            var xa = xs.ToArray();
            var za = zs.ToArray();
            int nx = xa.Length - 1, nz = za.Length - 1;
            var solid = new bool[nx, nz];
            for (var i = 0; i < nx; i++)
            for (var j = 0; j < nz; j++)
            {
                var c = new Vector2((xa[i] + xa[i + 1]) / 2f, (za[j] + za[j + 1]) / 2f);
                solid[i, j] = !holes.Any(h => h.Contains(c));
            }
            bool Solid(int i, int j) => i >= 0 && j >= 0 && i < nx && j < nz && solid[i, j];

            var verts = new List<Vector3>();
            var normals = new List<Vector3>();
            var uvs = new List<Vector2>();
            var tris = new List<int>();
            // One flat quad: a b c d in order round its edge. Unity draws the side a
            // clockwise triangle faces, which is the side cross(b - a, c - a) points to,
            // so the order is flipped when that isn't the way the face should look.
            void Quad(Vector3 a, Vector3 b, Vector3 c, Vector3 dd, Vector3 normal, Vector2 ua, Vector2 ub, Vector2 uc, Vector2 ud)
            {
                if (Vector3.Dot(Vector3.Cross(b - a, c - a), normal) < 0f)
                {
                    (b, dd) = (dd, b);
                    (ub, ud) = (ud, ub);
                }
                var start = verts.Count;
                verts.AddRange(new[] { a, b, c, dd });
                uvs.AddRange(new[] { ua, ub, uc, ud });
                for (var k = 0; k < 4; k++) normals.Add(normal);
                tris.AddRange(new[] { start, start + 1, start + 2, start, start + 2, start + 3 });
            }
            Vector2 Uv(float u, float v) => new Vector2(u / tile, v / tile);

            for (var i = 0; i < nx; i++)
            for (var j = 0; j < nz; j++)
            {
                if (!solid[i, j]) continue;
                float x0 = xa[i], x1 = xa[i + 1], z0 = za[j], z1 = za[j + 1], yb = -thick;
                Quad(new Vector3(x0, 0, z0), new Vector3(x0, 0, z1), new Vector3(x1, 0, z1), new Vector3(x1, 0, z0), Vector3.up,
                    Uv(x0, z0), Uv(x0, z1), Uv(x1, z1), Uv(x1, z0));
                Quad(new Vector3(x0, yb, z0), new Vector3(x0, yb, z1), new Vector3(x1, yb, z1), new Vector3(x1, yb, z0), Vector3.down,
                    Uv(x0, z0), Uv(x0, z1), Uv(x1, z1), Uv(x1, z0));
                if (!Solid(i - 1, j))
                    Quad(new Vector3(x0, 0, z0), new Vector3(x0, 0, z1), new Vector3(x0, yb, z1), new Vector3(x0, yb, z0), Vector3.left,
                        Uv(z0, 0), Uv(z1, 0), Uv(z1, yb), Uv(z0, yb));
                if (!Solid(i + 1, j))
                    Quad(new Vector3(x1, 0, z0), new Vector3(x1, 0, z1), new Vector3(x1, yb, z1), new Vector3(x1, yb, z0), Vector3.right,
                        Uv(z0, 0), Uv(z1, 0), Uv(z1, yb), Uv(z0, yb));
                if (!Solid(i, j - 1))
                    Quad(new Vector3(x0, 0, z0), new Vector3(x1, 0, z0), new Vector3(x1, yb, z0), new Vector3(x0, yb, z0), Vector3.back,
                        Uv(x0, 0), Uv(x1, 0), Uv(x1, yb), Uv(x0, yb));
                if (!Solid(i, j + 1))
                    Quad(new Vector3(x0, 0, z1), new Vector3(x1, 0, z1), new Vector3(x1, yb, z1), new Vector3(x0, yb, z1), Vector3.forward,
                        Uv(x0, 0), Uv(x1, 0), Uv(x1, yb), Uv(x0, yb));
            }

            var mesh = new Mesh { name = "Deck" };
            mesh.SetVertices(verts);
            mesh.SetNormals(normals);
            mesh.SetUVs(0, uvs);
            mesh.SetTriangles(tris, 0);
            mesh.RecalculateBounds();
            mesh.RecalculateTangents(); // the concrete has a normal map
            Unwrapping.GenerateSecondaryUVSet(mesh); // lightmap UVs
            return mesh;
        }

        /// <summary>
        /// The sun for an open site: one directional light, baked like everything else
        /// (Fable's rule for these rooms: no realtime shadows in WebGL). "euler" is
        /// [down-angle, compass], late-morning Las Vegas by default.
        /// </summary>
        private static void Sun(Transform root, JObject sun)
        {
            var go = new GameObject("Sun");
            go.transform.SetParent(root, false);
            var e = sun["euler"] as JArray;
            go.transform.rotation = Quaternion.Euler(e != null ? (float)e[0] : 50f, e != null ? (float)e[1] : 140f, 0f);
            var light = go.AddComponent<Light>();
            light.type = LightType.Directional;
            light.lightmapBakeType = LightmapBakeType.Baked;
            light.color = Rgb(sun["color"] ?? new JArray(1.0, 0.95, 0.86));
            light.intensity = (float?)sun["intensity"] ?? 1.4f;
            light.shadows = LightShadows.Soft;
            light.shadowAngle = 0.6f; // the sun's real size: soft edges on baked shadows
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
            // tilt leans a prop back about its own x axis (a ladder against an edge).
            go.transform.rotation = Quaternion.Euler(0f, (float?)p["rotY"] ?? 0f, 0f) * Quaternion.Euler((float?)p["tilt"] ?? 0f, 0f, 0f);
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
        /// Parent a built piece and remember it by id. Pieces with a "group" (the posts
        /// and rails of one guardrail run, the frames of one scaffold bay) go under one
        /// object with that id, so a hunt spot can name the whole run as one prop.
        /// </summary>
        private static void Place(GameObject go, JObject spec, Transform parent, Dictionary<string, GameObject> byId)
        {
            var group = (string)spec["group"];
            if (group == null)
            {
                go.transform.SetParent(parent, true);
                byId[(string)spec["id"]] = go;
                return;
            }
            if (!byId.TryGetValue(group, out var holder))
            {
                holder = new GameObject(group);
                holder.transform.SetParent(parent, false);
                byId[group] = holder;
            }
            go.transform.SetParent(holder.transform, true);
            var own = (string)spec["id"];
            if (own != null) byId[own] = go;
        }

        /// <summary>
        /// A round tube from "from" to "to" (meters), radius "r" (default 24 mm, about a
        /// 1.9 in scaffold tube). Colours are shared per colour so a hundred rail pieces
        /// still batch as one material.
        /// </summary>
        private static GameObject Pipe(JObject t, string outDir)
        {
            var from = V3(t["from"]);
            var to = V3(t["to"]);
            var r = (float?)t["r"] ?? 0.024f;
            var go = GameObject.CreatePrimitive(PrimitiveType.Cylinder);
            go.name = (string)t["id"] ?? "tube";
            Object.DestroyImmediate(go.GetComponent<Collider>());
            var along = to - from;
            // Unity's cylinder is 2 m tall along its y axis, 1 m across.
            go.transform.position = (from + to) / 2f;
            go.transform.rotation = Quaternion.FromToRotation(Vector3.up, along.normalized);
            go.transform.localScale = new Vector3(r * 2f, along.magnitude / 2f, r * 2f);
            var color = Rgb(t["color"] ?? new JArray(0.62, 0.64, 0.66));
            var smooth = (float?)t["smooth"] ?? 0.45f;
            var key = $"tube-{ColorUtility.ToHtmlStringRGB(color)}-{Mathf.RoundToInt(smooth * 100)}";
            var path = $"{outDir}/{key}.mat";
            var mat = AssetDatabase.LoadAssetAtPath<Material>(path);
            if (mat == null)
            {
                mat = Lit(path, color, smooth, null);
                mat.SetFloat("_Metallic", (float?)t["metal"] ?? 0.6f);
            }
            var mr = go.GetComponent<MeshRenderer>();
            mr.sharedMaterial = mat;
            mr.receiveGI = ReceiveGI.LightProbes;
            GameObjectUtility.SetStaticEditorFlags(go, StaticEditorFlags.ContributeGI | StaticEditorFlags.ReflectionProbeStatic | StaticEditorFlags.BatchingStatic);
            return go;
        }

        /// <summary>Plain boxes in the layout (spill pallet, drill stand, sheet stock). pos.y is the bottom.</summary>
        private static GameObject Box(JObject b, string outDir)
        {
            var go = GameObject.CreatePrimitive(PrimitiveType.Cube);
            go.name = (string)b["id"];
            Object.DestroyImmediate(go.GetComponent<Collider>());
            var size = V3(b["size"]);
            var pos = V3(b["pos"]);
            pos.y += size.y / 2f;
            go.transform.SetPositionAndRotation(pos, Quaternion.Euler(0f, (float?)b["rotY"] ?? 0f, (float?)b["rotZ"] ?? 0f));
            go.transform.localScale = size;
            var r = go.GetComponent<MeshRenderer>();
            // A box can wear a Poly Haven surface ("surface": "plywood") instead of a flat
            // colour: hole covers and toe boards read as real plywood that way. The tiling
            // follows the box's biggest face so the grain isn't stretched.
            var surface = (string)b["surface"];
            if (surface != null)
            {
                var tile = (float?)b["tile"] ?? 1.2f;
                var faces = new[] { size.x, size.y, size.z }.OrderByDescending(v => v).ToArray();
                r.sharedMaterial = Tiled($"{outDir}/box-{go.name}.mat", surface, new Vector2(faces[0] / tile, faces[1] / tile));
                if (b["color"] != null) r.sharedMaterial.SetColor("_BaseColor", Rgb(b["color"]));
            }
            else r.sharedMaterial = Lit($"{outDir}/box-{go.name}.mat", Rgb(b["color"]), (float?)b["smooth"] ?? 0.3f, null);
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
            var tex = Art((string)d["tex"]);
            if (tex == null) { Debug.LogWarning($"[Forge] missing art {(string)d["tex"]}"); return null; }
            var go = GameObject.CreatePrimitive(PrimitiveType.Quad);
            go.name = (string)d["id"];
            Object.DestroyImmediate(go.GetComponent<Collider>());
            var size = (JArray)d["size"];
            var floor = (bool?)d["floor"] ?? false;
            go.transform.position = V3(d["pos"]);
            go.transform.rotation = floor
                ? Quaternion.Euler(90f, (float?)d["rotY"] ?? 0f, 0f)
                : Quaternion.Euler(0f, ((float?)d["rotY"] ?? 0f) + 180f, 0f);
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
            place.Lift = (float?)s["lift"] ?? 0f;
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
        private static void Probes(Transform root, Vector3 size, float step)
        {
            var probes = new GameObject("Light probes");
            probes.transform.SetParent(root, false);
            var group = probes.AddComponent<LightProbeGroup>();
            var points = new List<Vector3>();
            // 0.9 m apart in a room; an open deck is bigger and its light changes slowly,
            // so 2 m keeps the probe count (and the bake) sensible.
            for (var x = -size.x / 2 + 0.4f; x <= size.x / 2 - 0.39f; x += step)
            for (var z = -size.z / 2 + 0.4f; z <= size.z / 2 - 0.39f; z += step)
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
            // Outdoors the sky is the light source, so a site layout turns these up.
            sky.SetFloat("_Exposure", (float?)room["skyExposure"] ?? 0.6f);
            sky = Save(sky, $"{outDir}/sky.mat");
            RenderSettings.skybox = sky;
            RenderSettings.ambientMode = AmbientMode.Skybox;
            RenderSettings.ambientIntensity = (float?)room["ambient"] ?? 0.35f;
            RenderSettings.defaultReflectionMode = DefaultReflectionMode.Skybox;
            RenderSettings.reflectionIntensity = (float?)room["reflections"] ?? 0.6f;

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
        private static ForgeCameraRig Camera(Transform root, ForgeStandPoint first, float far)
        {
            var go = new GameObject("Learner camera", typeof(UnityEngine.Camera), typeof(AudioListener));
            go.transform.SetParent(root, false);
            var cam = go.GetComponent<UnityEngine.Camera>();
            cam.fieldOfView = 55f;
            cam.nearClipPlane = 0.05f;
            cam.farClipPlane = far; // 40 m in a room; a site sees the ground six floors down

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
        /// Hand the room its picture choices: every PNG in the art folder's icons/
        /// (drawn by Tools~/construction3d/build_signs.py). Some learners can't read
        /// well, so a hunt's "what's wrong here?" list shows a picture with each reason.
        /// The pictures ride on the room and not in Resources because they belong to
        /// its art set, and a room with no icons folder simply gets none: its hunt
        /// shows the words-only list it always did.
        /// </summary>
        private static void Icons(ForgeWorld world)
        {
            var dir = $"{ArtDir}/icons";
            if (!Directory.Exists(dir)) return;
            foreach (var file in Directory.GetFiles(dir, "*.png").OrderBy(f => f))
            {
                var tex = Art("icons/" + Path.GetFileNameWithoutExtension(file));
                if (tex != null) world.Icons.Add(tex);
            }
        }

        /// <summary>Art from Art/Hazcom3D, imported clamped and with real alpha (labels, tags, puddle).</summary>
        private static Texture2D Art(string name)
        {
            var path = $"{ArtDir}/{name}.png";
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
