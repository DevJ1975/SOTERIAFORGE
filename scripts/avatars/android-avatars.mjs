#!/usr/bin/env node
/**
 * Makes the Android app's copies of the preset avatars.
 *
 * Android's vector drawables can't hold everything these SVGs use (radial gradients with
 * clip paths, opacity on groups), so the app ships them as pictures instead: each still
 * SVG from apps/learner/public/assets/avatars/ is drawn by Chromium at 256 x 256 and
 * saved as a lossless WebP in android/app/src/main/res/drawable-nodpi/. 256 px covers
 * the largest place the app shows one (the 96 dp Account header on a 3x screen is 288,
 * close enough that nobody can tell) and the 18 files add about 480 KB to the app.
 *
 * Run after `node scripts/avatars/generate-avatars.mjs` whenever the artwork changes:
 *   node scripts/avatars/android-avatars.mjs
 *
 * Needs the repo's Playwright (npm ci at the root, then npx playwright install chromium) and ImageMagick's `convert` for the WebP step.
 */
import { execFileSync } from 'node:child_process';
import { mkdirSync, readdirSync, readFileSync, rmSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { tmpdir } from 'node:os';
import { chromium } from '@playwright/test';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '../..');
const SOURCE = join(ROOT, 'apps/learner/public/assets/avatars');
const OUT = join(ROOT, 'android/app/src/main/res/drawable-nodpi');
const SIZE = 256;

mkdirSync(OUT, { recursive: true });
const scratch = join(tmpdir(), `forge-avatars-${process.pid}`);
mkdirSync(scratch, { recursive: true });

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: SIZE, height: SIZE } });
try {
  // Only the still pictures: the `live/` copies animate with CSS, which a picture can't.
  const files = readdirSync(SOURCE).filter((name) => name.endsWith('.svg'));
  for (const file of files) {
    const slug = file.replace(/\.svg$/, '');
    const svg = readFileSync(join(SOURCE, file), 'utf8');
    // A transparent page, so the corners outside the round badge stay see-through.
    await page.setContent(
      `<html><body style="margin:0;background:transparent">` +
        `<div style="width:${SIZE}px;height:${SIZE}px">${svg.replace('<svg ', `<svg width="${SIZE}" height="${SIZE}" `)}</div>` +
        `</body></html>`,
    );
    const png = join(scratch, `${slug}.png`);
    await page.locator('div').screenshot({ path: png, omitBackground: true });
    // Android resource names allow only a-z, 0-9 and "_".
    const name = `avatar_${slug.replace(/-/g, '_')}.webp`;
    execFileSync('convert', [png, '-define', 'webp:lossless=true', join(OUT, name)]);
    console.log(`wrote ${name}`);
  }
} finally {
  await browser.close();
  rmSync(scratch, { recursive: true, force: true });
}
