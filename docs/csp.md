# Content Security Policy (web apps)

The learner, admin and superadmin images (nginx, `docker/nginx.conf`) send an
**enforced** `Content-Security-Policy` (SOC 2 CC6.7). The storefront (Node SSR) does not
set one yet.

## What it allows beyond `'self'`

| Directive     | Extra sources                                                       | Why                                                         |
| ------------- | ------------------------------------------------------------------- | ----------------------------------------------------------- |
| `script-src`  | `'wasm-unsafe-eval'`, `https://source.zoom.us`, `https://*.zoom.us` | WebAssembly (forge-sync, forge-deck); Zoom Meeting SDK      |
| `style-src`   | `'unsafe-inline'`, `https://source.zoom.us`                         | Angular/PrimeNG component styles; Zoom UI                   |
| `font-src`    | `data:`, Zoom hosts                                                 | Icon fonts; Zoom UI                                         |
| `img-src`     | `data:`, `blob:`, `https:`                                          | Avatars, tenant branding, signed asset URLs on the API host |
| `media-src`   | `data:`, `blob:`, `https:`                                          | Lesson video/narration on the API host, LiveKit/Zoom media  |
| `connect-src` | `https:`, `wss:`                                                    | The API, Sentry, LiveKit, Zoom                              |
| `frame-src`   | `https:`                                                            | SCORM/cmi5 content and Unity builds on their own origins    |
| `worker-src`  | `blob:`                                                             | Service worker, Zoom/LiveKit media workers                  |

There is deliberately no `frame-ancestors`: tenant LMSs frame the learner app for
dispatched courses.

## Build settings it depends on

- `inlineCritical` is off in the production builds (`apps/*/project.json`): Angular's
  critical-CSS loader is an inline `<script>`, which the policy blocks, and the page
  would render without its stylesheet.
- `libs/shared/src/zod-jitless.ts` is a polyfill: it turns off Zod's JIT before Zod
  loads, so Zod doesn't probe `new Function` (an eval violation on every page).

## How it was checked (2026-12-09)

Production builds of all three apps served by this nginx config with the policy
enforced, the API proxied on the same origin, demo data plus the forklift demo course
loaded. A headless Chromium signed in and opened every route (learner 8 pages plus 9
lessons with slides, narration, video and activities; admin 19 pages; superadmin 7) while
listening for `securitypolicyviolation`. Final run: no violations. Before the two fixes
above, every page reported them.

Not checked in the cloud sandbox: a live Zoom meeting (zoom.us is blocked there) and
LiveKit. Both are allowed by the policy; check them once in a normal browser.

## Rolling back

Rename the header to `Content-Security-Policy-Report-Only` in `docker/nginx.conf`
(one variable, `$forge_csp`, feeds all three locations) and redeploy the frontends.
