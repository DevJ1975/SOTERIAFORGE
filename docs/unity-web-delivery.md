# Serving Unity sims (WebGPU and WebGL 2) from the Forge server

How Forge's Unity web builds get from the server to a learner's browser, what the
server does to make them load fast, and the steps to put a new build live.

Short version: Unity builds live on their own host, `https://games.<root>`
(`games.soteriaforge.online` in production). It is a small nginx container
(`games` in `deploy/vps/compose.yaml`) that reads `/srv/forge-games` on the
server's disk. You put a build there with `deploy/vps/publish-game.sh`, then point
the lesson at its `index.html`.

## Why a separate host

- **Speed.** The learner app's web server and the Traefik `forge-compress`
  middleware both compress text on the fly. Unity's files are already Brotli, and
  compressing them again breaks Safari (the PASS trainer on iPhone failed with
  `Invalid character '\u001f'` on 2026-12-11). The games host never re-compresses.
- **Safety.** A Unity build is a large blob of code. Keeping it on its own origin
  means it cannot read the learner app's storage or use its sign-in. `games` is on
  the CORS "untrusted" list (`backend/forge/settings.py`) and is a reserved tenant
  id, so no company can take `games.<root>` either. The sims only talk to the
  cmi5/xAPI endpoints, which accept any origin by design.
- **No rebuild of Forge.** A new sim version is a folder copy, not a deploy.

## What the server sends, file by file

| File                                        | Content-Type               | Content-Encoding | Cache-Control                        |
| ------------------------------------------- | -------------------------- | ---------------- | ------------------------------------ |
| `Build/*.wasm.unityweb` / `.wasm.br`        | `application/wasm`         | `br`             | 1 year, immutable (inside a version) |
| `Build/*.framework.js.unityweb` / `.js.br`  | `application/javascript`   | `br`             | 1 year, immutable                    |
| `Build/*.data.unityweb` / `.data.br`        | `application/octet-stream` | `br`             | 1 year, immutable                    |
| `Build/*.gz` (gzip builds without fallback) | as above                   | `gzip`           | 1 year, immutable                    |
| `Build/*.loader.js`, `TemplateData/*`       | normal                     | gzip on the fly  | 1 year, immutable                    |
| `index.html`, `ServiceWorker.js`, manifest  | normal                     | gzip on the fly  | `no-cache` (re-checked every visit)  |

Why each part matters:

- **Content-Encoding: br.** The browser unpacks the file natively while it
  downloads. Without the header Unity's "decompression fallback" unpacks it in
  JavaScript afterwards. Measured on the forklift sim (`WebGL-Forge`, 92 MB) in
  headless Chromium on 2026-12-17, same machine, nothing cached: the engine started
  **1.2 s** after page load with the header and **3.8 s** without, and the old way
  prints "You can reduce startup time if you configure your web server to add
  Content-Encoding: br". The gap is bigger on phones, whose CPUs unpack slower.
  Browsers only accept `br` over HTTPS, which Traefik always provides.
- **application/wasm.** Lets the browser compile the code while it downloads
  (streaming compilation) on builds made without the decompression fallback.
- **A year of caching.** A version folder never changes (publish-game.sh refuses to
  overwrite one), so a returning learner loads the sim from their own disk without
  asking the server at all. Unity's own "Data Caching" (IndexedDB) also keeps the
  `.data` file; both are on for every Forge build.
- **Byte ranges** work (`206 Partial Content`), so an interrupted download on site
  Wi-Fi resumes instead of starting over.
- **HTTP/2** comes from Traefik automatically: every file shares one connection.
  HTTP/3 is optional, see the last section.

Headers deliberately **not** sent:

- No `frame-ancestors` / `X-Frame-Options`: the sims are always framed by the
  learner app, which can itself be framed by a customer's LMS. A list here would
  break those LMS launches. Same choice as the learner app (`docker/nginx.conf`).
- No COOP/COEP (cross-origin isolation). Only multithreaded Unity builds need it,
  and the learner app cannot be isolated (Zoom, LMS framing, cross-origin media).
  **Keep Forge's Unity builds single-threaded.**

## The learner app's side

- The lesson frame (`libs/standards/src/lib/cmi5-launcher.component.ts`) allows
  fullscreen, gamepad and autoplay, and now pointer lock (mouse look on a
  computer). WebGPU and WebGL need no `allow=` entry; no browser gates them per
  frame.
- The learner app's CSP already allows any `https:` frame, so no CSP change was
  needed for WebGPU. The CSP governs the learner page, not the sim inside the
  frame.
- Before a `unity` lesson opens, the page checks the browser can draw 3D at all
  (`libs/standards/src/lib/web-graphics.ts`: a WebGPU adapter, else a WebGL 2
  context). If neither works it says so in plain words, with three things to try
  and a **Try anyway** button, instead of downloading 50 MB into a black box. The
  "Can't use the simulator?" link to the lesson's alternative still shows below.
- Preloading the sim from the lesson page would not help: browsers keep a separate
  cache for each embedding site and frame, so a file fetched by the learner page
  is not reused by the sim's frame. The year-long cache plus Unity's Data Caching
  is what makes the second visit fast.
- Offline: a sim on another origin can only be kept offline by its own service
  worker (the PASS trainer has one). The learner app's offline media cannot reach
  inside the frame.

## Unity build settings that match this server

Set in each Unity project's build script (`ForgeBuild.cs`, ForkliftSim
`BuildTools.cs`, `WebGraphics.cs`). None of these lower picture or sound quality.

| Setting                      | Use                                                              | Why                                                                                          |
| ---------------------------- | ---------------------------------------------------------------- | -------------------------------------------------------------------------------------------- |
| Graphics APIs                | WebGPU, then WebGL 2                                             | Unity 6.7 picks WebGPU where the browser passes its filter, WebGL 2 everywhere else          |
| Compression Format           | **Brotli**                                                       | Smallest download; publish-game.sh refuses gzip `.unityweb` files                            |
| Decompression Fallback       | On for Vercel and other hosts; **can be Off for the games host** | Off gives plain `.br` names and lets the `.wasm` stream-compile; the games host handles both |
| Data Caching                 | On                                                               | Second visit reads `.data` from IndexedDB                                                    |
| Name Files As Hashes         | Optional                                                         | Hashed names are cached for a year even outside a version folder                             |
| Code Optimization            | Disk Size with LTO                                               | Smaller `.wasm`, code-only change                                                            |
| Multithreading (Web)         | **Off**                                                          | Threads need cross-origin isolation, which Forge pages cannot have                           |
| Texture compression variants | ASTC data file for phones beside the desktop one (forklift sim)  | Already in place; the server treats `*.astc.data.unityweb` like any other data file          |

Browsers that get WebGPU with Unity 6.7's default filter: Chromium 146+, Firefox
152+, Safari 26+ (iOS/iPadOS 26 and macOS Tahoe; Safari 26 on older macOS has no
WebGPU and gets WebGL 2). iPhone Duo and iPad on iOS 26 therefore run WebGPU.

## How to: put a sim build live

You need: the Unity web build folder (holding `index.html` and `Build/`) and its
version number (the product's `VERSION` file).

1. On the Mac, pack the build folder, for example the forklift sim:

   ```sh
   cd ~/dev/ForkliftSim/Builds
   tar -czf ~/Desktop/forklift-1.6.0.tgz WebGL-Forge
   ```

2. Copy it to the server (or upload it anywhere that gives an `https://` link):

   ```sh
   scp -i ~/.ssh/soteria_vps ~/Desktop/forklift-1.6.0.tgz root@162.214.173.240:/root/
   ```

3. On the server (Coolify: Servers > localhost > Terminal, or ssh):

   ```sh
   cd /opt/soteriaforge
   deploy/vps/publish-game.sh forklift 1.6.0 /root/forklift-1.6.0.tgz
   ```

   It unpacks the build, checks it, moves it live in one step and prints the
   headers it got back. You should see `wasm: Content-Encoding: br` and
   `Content-Type: application/wasm`. It ends with the URL to use, for example
   `https://games.soteriaforge.online/forklift/1.6.0/index.html`.

4. Point the lessons at that URL, from the same terminal:

   ```sh
   C=$(docker ps --format '{{.Names}}' | grep -E '(^|[-_])api([-_][0-9]+)?$' | head -1)
   docker exec "$C" python manage.py seed_forklift_demo --tenant demo \
     --au-url https://games.soteriaforge.online/forklift/1.6.0/index.html --publish
   ```

   For the Forge games kit use `seed_forge_manufacturing ... --games-url
https://games.soteriaforge.online/forge-games/<version>/index.html`.

5. Open the lesson in the learner app and play it once.

A changed build always gets a **new version number**. Old version folders can be
deleted once no lesson points at them (`rm -r /srv/forge-games/forklift/1.5.0`).

### First time only: turn the games host on

The `games` container starts with the next normal deploy:

```sh
cd /opt/soteriaforge && deploy/vps/deploy.sh
docker compose -f deploy/vps/compose.yaml ps games      # should say "healthy"
curl -s https://games.soteriaforge.online/healthz       # prints: ok
```

DNS needs nothing: the existing `*.soteriaforge.online` record already points at
the server, and Traefik gets the certificate on the first visit (allow a minute).

### Checking a live build from any computer

```sh
curl -sI -H 'Accept-Encoding: br' \
  https://games.soteriaforge.online/forklift/1.6.0/Build/WebGL-Forge.wasm.unityweb
```

Expect `content-type: application/wasm`, `content-encoding: br` (exactly once, never
`br, gzip`) and `cache-control: public, max-age=31536000, immutable`.

## Optional: HTTP/3

HTTP/3 (QUIC) helps most on lossy phone connections. It is a Coolify proxy setting,
not part of Forge's compose file, so do it only if you want it:

1. Coolify > Servers > localhost > Proxy > Configuration: under the Traefik
   `command:` list add `--entrypoints.https.http3=true`, and under `ports:` add
   `- '443:443/udp'`. Save and restart the proxy.
2. Open the firewall for it: `ufw allow 443/udp`.
3. Check: `curl -sI https://games.soteriaforge.online/healthz | grep -i alt-svc`
   shows `h3=":443"`.

To undo, remove the two lines, restart the proxy and `ufw delete allow 443/udp`.
Browsers fall back to HTTP/2 on their own if UDP is blocked anywhere on the way.
