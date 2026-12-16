# Trainovations intro splash

Every Forge app opens with the Trainovations logo intro (the same 7 s animation that
opens the explainer video): orange rings swirl in, the figure rises, the star flares,
the wordmark wipes on and "PRESENTS" fades in.

## Web (learner, admin, superadmin, public site)

`<sf-intro-splash />` from `@assurance/ui` (`libs/ui/src/lib/forge/sf-intro-splash.component.ts`),
placed once in each app root. Media lives in `libs/ui/src/assets/forge/intro/` and is copied
to `assets/forge/intro/` by each app's `project.json`.

| Rule                                  | Behavior                                                                                                  |
| ------------------------------------- | --------------------------------------------------------------------------------------------------------- |
| How often                             | Once per browser session (learner, admin, superadmin). Public site: `frequency="once"`, first visit only. |
| Sound                                 | Starts muted (browsers block autoplay with sound). "Sound on" button.                                     |
| Skip                                  | Click/tap anywhere, "Skip intro", or Escape.                                                              |
| Reduced motion                        | The finished logo as a still for 1.5 s, no animation or fade.                                             |
| Autoplay refused / video fails        | Same still, then out. Hard stop at 10 s.                                                                  |
| SSR, crawlers, Lighthouse, Playwright | Never shown; SSR HTML is unchanged, so SEO is unaffected.                                                 |
| Override                              | `?intro=1` forces it (demos, checks), `?intro=0` turns it off.                                            |

Files: `trainovations-intro.webm` (VP9/Opus) and `.mp4` (H.264/AAC), 1280x720, about
175 KB each; `trainovations-intro-poster.webp` (16 KB). The video is only fetched when
the splash plays.

## Apple (Forge Immersive, Mac and iPhone/iPad)

- iOS launch screen: plain charcoal (`LaunchBackground`, #111317), matching the first frame.
- `apple/Apps/Shared/Intro/IntroSplash.swift`: `.introSplash()` on the first window
  (`LearnerRootView` on iOS, `StaffRootView` on the Mac). Once per launch, first window only.
- Sound: iOS uses the ambient audio session (the silent switch mutes it; other audio keeps
  playing). The Mac plays it at system volume.
- Tap, "Skip intro", or Esc skips. Reduce Motion shows the still logo for 1.5 s.
- Launch argument `-ForgeSkipIntro` turns it off for UI tests and screenshots.
- Native video: `Shared/Intro/trainovations-intro.mp4` (1440x810 H.264/AAC, about 270 KB).

## Re-encoding

Source: the explainer intro (`trainovations_intro_v1.mp4`, 1920x1080). The splash crops the
middle 1440x810 so the logo is larger on phones:

```sh
VF="crop=1440:810:240:135,scale=1280:720:flags=lanczos"
ffmpeg -i intro.mp4 -vf $VF -c:v libx264 -crf 26 -preset veryslow -tune animation \
  -movflags +faststart -c:a aac -b:a 64k trainovations-intro.mp4
ffmpeg -i intro.mp4 -vf $VF -c:v libvpx-vp9 -b:v 0 -crf 36 -row-mt 1 -c:a libopus -b:a 48k \
  trainovations-intro.webm
ffmpeg -ss 5.5 -i intro.mp4 -frames:v 1 -vf $VF -c:v libwebp -quality 82 trainovations-intro-poster.webp
```
