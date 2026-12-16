#!/usr/bin/env node
/**
 * Generates the preset learner avatars (industrial badge style) as small SVGs in
 * apps/learner/public/assets/avatars/. Run: node scripts/avatars/generate-avatars.mjs
 *
 * The slugs must match PRESET_AVATARS in backend/apps/accounts/avatars.py and
 * AVATAR_PRESETS in libs/shared/src/lib/avatars.ts.
 *
 * Each preset is written twice:
 * - `<slug>.svg`: still artwork (the picker grid, anywhere many avatars show at once).
 * - `live/<slug>.svg`: the same picture with a small CSS idle loop inside the SVG
 *   (people blink and breathe, icons have one moving part). It runs inside the image
 *   document, so it costs one compositor layer per avatar on screen and needs no JS.
 *   The loop sits behind `prefers-reduced-motion: no-preference`; the app also swaps
 *   to the still file when the learner asks for reduced motion.
 */
import { mkdirSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const OUT = join(
  dirname(fileURLToPath(import.meta.url)),
  '../../apps/learner/public/assets/avatars',
);
const LIVE_OUT = join(OUT, 'live');
// The iPhone/iPad app gets the still pictures in its asset catalog (Xcode renders SVG
// there as vector art), so the avatar picker works offline and with no web view.
const APPLE_OUT = join(
  dirname(fileURLToPath(import.meta.url)),
  '../../apple/Apps/iOS/Assets.xcassets/Avatars',
);

// ---- colour helpers --------------------------------------------------------
const hex = (n) => n.toString(16).padStart(2, '0');
function shade(color, amt) {
  const c = color.replace('#', '');
  const [r, g, b] = [0, 2, 4].map((i) => parseInt(c.slice(i, i + 2), 16));
  const f = (v) =>
    Math.max(0, Math.min(255, Math.round(amt < 0 ? v * (1 + amt) : v + (255 - v) * amt)));
  return `#${hex(f(r))}${hex(f(g))}${hex(f(b))}`;
}

const SKIN = {
  porcelain: '#F3D3B8',
  light: '#EBBF97',
  tan: '#D29B6C',
  olive: '#B9875A',
  brown: '#8D5A3B',
  deep: '#5E3A24',
};

const HAT = {
  yellow: '#F7C21B',
  white: '#F2F2EE',
  orange: '#F27A1A',
  blue: '#2E6FD6',
  green: '#3FA34D',
  red: '#D63A2B',
};

// ---- background: a riveted steel badge --------------------------------------
function badge(bg, { stripes = false } = {}) {
  const rivets = Array.from({ length: 12 }, (_, i) => {
    const a = (i / 12) * Math.PI * 2 + Math.PI / 12;
    const x = (64 + Math.cos(a) * 58).toFixed(1);
    const y = (64 + Math.sin(a) * 58).toFixed(1);
    return `<circle cx="${x}" cy="${y}" r="1.6" fill="#fff" opacity=".22"/>`;
  }).join('');
  const hazard = stripes
    ? `<g opacity=".18" clip-path="url(#c)"><path d="M-10 128 L28 90 L40 90 L2 128Z M14 128 L52 90 L64 90 L26 128Z M38 128 L76 90 L88 90 L50 128Z M62 128 L100 90 L112 90 L74 128Z M86 128 L124 90 L136 90 L98 128Z" fill="#F7C21B"/></g>`
    : '';
  return `<circle cx="64" cy="64" r="64" fill="url(#bg)"/>${hazard}<circle cx="64" cy="64" r="61" fill="none" stroke="#fff" stroke-opacity=".12" stroke-width="2"/>${rivets}`;
}

function bgGradient(bg) {
  return `<radialGradient id="bg" cx="38%" cy="30%" r="80%"><stop offset="0" stop-color="${shade(bg, 0.22)}"/><stop offset="1" stop-color="${shade(bg, -0.35)}"/></radialGradient>`;
}

function svg(name, bg, body, opts = {}) {
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128" role="img" aria-label="${name}"><title>${name}</title><defs><clipPath id="c"><circle cx="64" cy="64" r="64"/></clipPath>${bgGradient(bg)}</defs>${STYLE_SLOT}${badge(bg, opts)}<g clip-path="url(#c)"><g class="art">${body}</g></g></svg>\n`;
}

/** Marker replaced by the idle-loop <style> in live files, and by nothing in stills. */
const STYLE_SLOT = '<!--live-->';

// ---- person parts ----------------------------------------------------------
const TORSO = 'M10 132 C12 106 34 96 64 96 C94 96 116 106 118 132 Z';

function torso(color) {
  return `<path d="${TORSO}" fill="${color}"/><path d="M10 132 C12 106 34 96 64 96 C40 100 26 110 22 132Z" fill="#000" opacity=".12"/>`;
}

function hiVis(vest, shirt) {
  const stripe = '#E9ECEF';
  return `${torso(vest)}<path d="M52 96 L64 118 L76 96 Z" fill="${shirt}"/>
<path d="M64 118 V132" stroke="${shade(vest, -0.3)}" stroke-width="1.5"/>
<g fill="${stripe}" stroke="${shade(stripe, -0.25)}" stroke-width=".8"><path d="M16 114 H60 V120 H14Z"/><path d="M68 114 H112 L114 120 H68Z"/><rect x="40" y="99" width="6" height="15"/><rect x="82" y="99" width="6" height="15"/></g>`;
}

function neck(skin) {
  return `<path d="M53 78 H75 V98 C70 103 58 103 53 98Z" fill="${skin}"/><path d="M53 82 C58 88 70 88 75 82 V86 C70 92 58 92 53 86Z" fill="#000" opacity=".15"/>`;
}

function face(
  skin,
  { brows = '#2a1d16', mouth = 'smile', glasses = false, soot = false, cheeks = true } = {},
) {
  const dark = shade(skin, -0.28);
  const m =
    mouth === 'smile'
      ? '<path d="M56 74 Q64 81 72 74" fill="none" stroke="#6b2f24" stroke-width="2.2" stroke-linecap="round"/>'
      : mouth === 'grin'
        ? '<path d="M55 73 Q64 83 73 73 Z" fill="#fff" stroke="#6b2f24" stroke-width="1.8" stroke-linejoin="round"/>'
        : '<path d="M58 75 H70" stroke="#6b2f24" stroke-width="2.2" stroke-linecap="round"/>';
  return `<circle cx="42.5" cy="63" r="5.5" fill="${skin}"/><circle cx="85.5" cy="63" r="5.5" fill="${skin}"/>
<ellipse cx="64" cy="61" rx="21.5" ry="24" fill="${skin}"/>
<path d="M85.5 61 C85.5 76 76 85 64 85 C74 80 80 72 81 58Z" fill="${dark}" opacity=".35"/>
${cheeks ? `<circle cx="52" cy="70" r="3.5" fill="#e0675a" opacity=".18"/><circle cx="76" cy="70" r="3.5" fill="#e0675a" opacity=".18"/>` : ''}
<path d="M51 56.5 Q55.5 54 60 56.5 M68 56.5 Q72.5 54 77 56.5" fill="none" stroke="${brows}" stroke-width="2.6" stroke-linecap="round"/>
<g class="eyes"><circle cx="56" cy="62.5" r="2.6" fill="#1B1E23"/><circle cx="72" cy="62.5" r="2.6" fill="#1B1E23"/>
<circle cx="56.9" cy="61.6" r=".8" fill="#fff"/><circle cx="72.9" cy="61.6" r=".8" fill="#fff"/></g>
<path d="M64 63 Q61.5 69 64.5 70" fill="none" stroke="${dark}" stroke-width="1.8" stroke-linecap="round"/>
${m}
${soot ? `<path d="M48 68 q4 2 8 0 M73 66 q3 3 7 1" stroke="#3a3330" stroke-width="2.5" stroke-linecap="round" opacity=".45" fill="none"/>` : ''}
${glasses ? `<g fill="#cfe8ff" fill-opacity=".35" stroke="#1B1E23" stroke-width="2"><rect x="47" y="57" width="15" height="11" rx="4"/><rect x="66" y="57" width="15" height="11" rx="4"/></g><path d="M62 61 H66 M47 61 H43 M81 61 H85" stroke="#1B1E23" stroke-width="2"/>` : ''}`;
}

function hardHat(color, { stripe, lamp = false, sticker = false } = {}) {
  const hi = shade(color, 0.35);
  const lo = shade(color, -0.25);
  return `<path d="M39 52 C39 31 51 22 64 22 C77 22 89 31 89 52 Z" fill="${color}"/>
<path d="M39 52 C39 31 51 22 64 22 C55 26 48 36 47 52Z" fill="${hi}" opacity=".55"/>
<path d="M59.5 23 C60 30 60 42 60 52 H68 C68 42 68 30 68.5 23 C66 22 62 22 59.5 23Z" fill="${lo}" opacity=".55"/>
${stripe ? `<path d="M40.5 45 H87.5 L88.3 49 H39.7Z" fill="${stripe}"/>` : ''}
${sticker ? `<rect x="72" y="33" width="9" height="7" rx="1.5" fill="#2E6FD6" transform="rotate(12 76 36)"/><circle cx="50" cy="38" r="3.5" fill="#3FA34D"/>` : ''}
<rect x="33" y="50" width="62" height="7" rx="3.5" fill="${lo}"/><rect x="33" y="50" width="62" height="3" rx="1.5" fill="${color}"/>
${
  lamp
    ? `<path class="beam" d="M64 34 L40 4 L88 4Z" fill="#FFF3B0" opacity=".25"/><rect x="56" y="34" width="16" height="12" rx="3" fill="#2b2f36"/><circle cx="64" cy="40" r="4.5" fill="#FFE27A"/><circle cx="64" cy="40" r="2" fill="#fff"/>`
    : ''
}`;
}

// ---- people ----------------------------------------------------------------
const people = {
  'crew-lead': () =>
    svg(
      'Crew lead in a yellow hard hat',
      '#2E4A6B',
      `${hiVis('#C8E62E', '#2b2f36')}${neck(SKIN.deep)}
<path d="M42 58 C42 66 44 70 46 72 L46 60Z M86 58 C86 66 84 70 82 72 L82 60Z" fill="#1d1410"/>
${face(SKIN.deep, { brows: '#120c09', mouth: 'grin' })}
<path d="M50 78 C54 86 74 86 78 78 C76 84 70 88 64 88 C58 88 52 84 50 78Z" fill="#1d1410"/>
${hardHat(HAT.yellow)}`,
    ),

  welder: () =>
    svg(
      'Welder with helmet flipped up',
      '#3A2F2A',
      `<g class="sparks" fill="#FFB347"><circle cx="18" cy="40" r="1.8"/><circle cx="24" cy="30" r="1.2"/><circle cx="108" cy="36" r="1.6"/><circle cx="104" cy="26" r="1.1"/><circle cx="14" cy="56" r="1.1"/><circle cx="114" cy="52" r="1.3"/></g>
<path d="M14 40 L26 34 M110 34 L100 40" stroke="#FFD27A" stroke-width="1.2" stroke-linecap="round"/>
${torso('#7A4B2A')}<path d="M48 97 L64 112 L80 97 L76 96 L64 106 L52 96Z" fill="#5c3820"/>
<path d="M30 112 h14 v10 h-14z" fill="#5c3820" opacity=".7"/>
${neck(SKIN.olive)}${face(SKIN.olive, { brows: '#2a1d16', mouth: 'smile' })}
<path d="M43 52 C43 42 52 36 64 36 C76 36 85 42 85 52 C80 47 72 45 64 45 C56 45 48 47 43 52Z" fill="#2a1d16"/>
<path d="M36 48 C36 22 50 10 64 10 C78 10 92 22 92 48 L86 50 C84 34 76 26 64 26 C52 26 44 34 42 50Z" fill="#30343B"/>
<path d="M40 18 C46 10 56 6 64 6 C72 6 82 10 88 18 L84 28 C78 22 72 20 64 20 C56 20 50 22 44 28Z" fill="#3C4149"/>
<rect x="50" y="9" width="28" height="9" rx="2" fill="#1f5c3a" transform="rotate(-2 64 13)"/>
<rect x="53" y="10.5" width="9" height="3" rx="1" fill="#9fe0b8" opacity=".6"/>
<circle cx="38" cy="48" r="4" fill="#5a5f68"/><circle cx="90" cy="48" r="4" fill="#5a5f68"/>`,
    ),

  lineman: () =>
    svg(
      'Lineman with harness and white hard hat',
      '#2F5D50',
      `<g stroke="#1b2a26" stroke-width="3" opacity=".55"><path d="M104 0 V128"/><path d="M90 20 H124"/></g>
<g fill="#1b2a26" opacity=".55"><rect x="91" y="12" width="4" height="8"/><rect x="113" y="12" width="4" height="8"/></g>
<path d="M0 24 Q50 34 93 14 M0 30 Q60 40 115 14" stroke="#1b2a26" stroke-width="1.2" fill="none" opacity=".5"/>
${torso('#2F5FA8')}<path d="M54 96 L64 106 L74 96Z" fill="#244b86"/>
<g stroke="#4a2f1c" stroke-width="6" stroke-linecap="round" fill="none"><path d="M40 98 L58 132"/><path d="M88 98 L70 132"/></g>
<rect x="56" y="114" width="16" height="10" rx="3" fill="#B8BEC6" stroke="#6b7280" stroke-width="1.5"/>
${neck(SKIN.porcelain)}
<path d="M43 52 C43 62 44 66 45 68 L47 56Z M85 52 C85 62 84 66 83 68 L81 56Z" fill="#B5652E"/>
${face(SKIN.porcelain, { brows: '#8a4a22', mouth: 'smile' })}
<path d="M52 79 Q64 84 76 79" stroke="#B5652E" stroke-width="2.5" fill="none" opacity=".5" stroke-linecap="round"/>
${hardHat(HAT.white, { stripe: '#DC481B' })}`,
    ),

  'forklift-operator': () =>
    svg(
      'Forklift operator with ear protection',
      '#5B3A6E',
      `<path d="M38 56 C30 74 32 96 40 108 C46 100 46 82 46 66Z M90 56 C98 74 96 96 88 108 C82 100 82 82 82 66Z" fill="#20140f"/>
${hiVis('#FF8A1F', '#3a3f48')}${neck(SKIN.brown)}
${face(SKIN.brown, { brows: '#1a100b', mouth: 'grin' })}
<path d="M43 54 C46 44 56 42 66 44 C74 45 82 48 85 54 C84 46 76 40 64 40 C52 40 44 46 43 54Z" fill="#20140f"/>
<path d="M37 56 C37 30 48 18 64 18" stroke="#2b2f36" stroke-width="0" fill="none"/>
${hardHat(HAT.yellow, { stripe: '#E9ECEF' })}
<path d="M38 54 C36 40 40 32 44 28" stroke="#2b2f36" stroke-width="4" fill="none"/>
<path d="M90 54 C92 40 88 32 84 28" stroke="#2b2f36" stroke-width="4" fill="none"/>
<rect x="31" y="54" width="12" height="18" rx="5" fill="#D63A2B"/><rect x="85" y="54" width="12" height="18" rx="5" fill="#D63A2B"/>
<rect x="34" y="57" width="4" height="12" rx="2" fill="#fff" opacity=".25"/><rect x="88" y="57" width="4" height="12" rx="2" fill="#fff" opacity=".25"/>`,
    ),

  'safety-lead': () =>
    svg(
      'Safety lead with glasses and clipboard',
      '#6E2E1F',
      `<path d="M40 54 C34 70 36 90 44 98 L48 64Z M88 54 C94 70 92 90 84 98 L80 64Z" fill="#6b3a1f"/>
${hiVis('#C8E62E', '#DC481B')}${neck(SKIN.light)}
${face(SKIN.light, { brows: '#5a3218', mouth: 'smile', glasses: true })}
<path d="M43 54 C46 44 58 42 64 46 C70 42 82 44 85 54 C84 44 76 38 64 38 C52 38 44 44 43 54Z" fill="#6b3a1f"/>
${hardHat(HAT.white, { stripe: '#2E6FD6' })}
<g transform="rotate(-8 96 112)"><rect x="84" y="98" width="26" height="32" rx="3" fill="#8B5A2B"/><rect x="87" y="103" width="20" height="25" rx="1.5" fill="#fff"/><rect x="91" y="96" width="12" height="6" rx="2" fill="#B8BEC6"/>
<path class="ticks" d="M90 109 l2 2 l4-4 M90 116 l2 2 l4-4" stroke="#1E9E6A" stroke-width="1.6" fill="none" stroke-linecap="round"/><path d="M98 110 h6 M98 117 h6 M90 123 h14" stroke="#9AA3AF" stroke-width="1.4"/></g>`,
    ),

  mechanic: () =>
    svg(
      'Mechanic with cap and wrench',
      '#26313D',
      `${torso('#24406B')}<path d="M52 96 L64 110 L76 96 Z" fill="#1a2f50"/>
<path d="M64 110 V132" stroke="#16273f" stroke-width="2"/>
<rect x="76" y="108" width="20" height="10" rx="2" fill="#fff"/><path d="M79 113 h14" stroke="#DC481B" stroke-width="2"/>
<g transform="rotate(-38 28 108)"><rect x="24" y="84" width="7" height="40" rx="3" fill="#AEB4BC"/><path d="M19 80 a8.5 8.5 0 1 0 17 0 l-4 0 v5 h-9 v-5Z" fill="#AEB4BC"/></g>
${neck(SKIN.tan)}${face(SKIN.tan, { brows: '#2a1d16', mouth: 'flat' })}
<path d="M44 66 C44 82 54 92 64 92 C74 92 84 82 84 66 C80 72 76 74 72 72 Q64 70 56 72 C52 74 48 72 44 66Z" fill="#3a271b"/>
<path d="M57 75 Q64 79 71 75" stroke="#f0d0b0" stroke-width="2" fill="none" stroke-linecap="round" opacity=".7"/>
<path d="M40 52 C40 34 50 26 64 26 C78 26 88 34 88 52Z" fill="#DC481B"/>
<path d="M40 52 C40 34 50 26 64 26 C56 30 50 40 49 52Z" fill="#fff" opacity=".15"/>
<path d="M38 50 H98 C100 50 100 56 96 56 H40 C36 56 36 50 38 50Z" fill="#AE3A14"/>
<circle cx="64" cy="27" r="2.5" fill="#AE3A14"/>
<path d="M58 34 h12 v8 h-12z" fill="#fff" opacity=".9"/><path d="M60 38 h8" stroke="#DC481B" stroke-width="2"/>`,
    ),

  electrician: () =>
    svg(
      'Electrician with a headlamp',
      '#1F3B57',
      `${hiVis('#FF8A1F', '#2E6FD6')}${neck(SKIN.light)}
<path d="M42 56 C42 64 43 68 45 70 L46 58Z M86 56 C86 64 85 68 83 70 L82 58Z" fill="#15100c"/>
${face(SKIN.light, { brows: '#15100c', mouth: 'smile' })}
${hardHat(HAT.blue, { lamp: true })}
<path class="zap" d="M18 92 L28 76 L24 76 L32 62" stroke="#FFE27A" stroke-width="3" fill="none" stroke-linejoin="round" stroke-linecap="round"/>`,
    ),

  'hazmat-tech': () =>
    svg(
      'Hazmat technician in a respirator',
      '#2D4A3A',
      `<g class="bubbles" opacity=".3" fill="none" stroke="#F7C21B" stroke-width="2"><circle cx="20" cy="30" r="7"/><circle cx="108" cy="28" r="5"/></g>
${torso('#F2D21B')}<path d="M64 98 V132" stroke="#b39a10" stroke-width="2"/>
<path d="M34 72 C30 40 44 22 64 22 C84 22 98 40 94 72 C92 90 82 100 64 100 C46 100 36 90 34 72Z" fill="#F2D21B"/>
<path d="M34 72 C30 40 44 22 64 22 C52 28 42 42 42 70 C42 84 48 94 56 99 C44 96 36 86 34 72Z" fill="#fff" opacity=".2"/>
<ellipse cx="64" cy="62" rx="21" ry="24" fill="${SKIN.olive}"/>
<rect x="44" y="50" width="40" height="16" rx="7" fill="#9fd3e8" fill-opacity=".55" stroke="#2b2f36" stroke-width="3"/>
<g class="eyes"><circle cx="56" cy="58" r="2.6" fill="#1B1E23"/><circle cx="72" cy="58" r="2.6" fill="#1B1E23"/></g>
<path d="M50 52 l6 10" stroke="#fff" stroke-width="2" opacity=".6"/>
<path d="M46 72 C46 66 54 64 64 64 C74 64 82 66 82 72 C82 82 74 88 64 88 C54 88 46 82 46 72Z" fill="#5a5f68"/>
<circle cx="45" cy="80" r="8" fill="#C2185B"/><circle cx="83" cy="80" r="8" fill="#C2185B"/>
<circle cx="45" cy="80" r="4" fill="#8a1141"/><circle cx="83" cy="80" r="4" fill="#8a1141"/>
<rect x="58" y="74" width="12" height="8" rx="3" fill="#3a3f48"/>
<path d="M60 76 h8 M60 79 h8" stroke="#6b7280" stroke-width="1"/>`,
    ),

  miner: () =>
    svg(
      'Miner with a cap lamp',
      '#33302C',
      `${torso('#2b2f36')}<g fill="#F7C21B"><path d="M14 112 H58 V118 H13Z"/><path d="M70 112 H114 L115 118 H70Z"/></g>
<path d="M52 96 L64 108 L76 96Z" fill="#5a5f68"/>
${neck(SKIN.brown)}
${face(SKIN.brown, { brows: '#120c09', mouth: 'grin', soot: true, cheeks: false })}
${hardHat('#E9E4D8', { lamp: true })}
<path d="M54 46 h20" stroke="#1B1E23" stroke-width="3" opacity=".6"/>`,
    ),

  ironworker: () =>
    svg(
      'Ironworker with goggles on the brim',
      '#4A3B2A',
      `<g stroke="#2a2118" stroke-width="5" opacity=".5"><path d="M0 22 H128 M0 34 H128"/><path d="M14 22 L26 34 M38 22 L50 34 M62 22 L74 34 M86 22 L98 34 M110 22 L122 34" stroke-width="2.5"/></g>
${hiVis('#C8E62E', '#7a4b2a')}${neck(SKIN.tan)}
${face(SKIN.tan, { brows: '#3a2414', mouth: 'smile' })}
<path d="M48 78 C52 82 58 84 64 84 C70 84 76 82 80 78 C78 82 72 88 64 88 C56 88 50 82 48 78Z" fill="#6b4a2c" opacity=".55"/>
${hardHat(HAT.orange, { sticker: true })}
<g><rect x="44" y="42" width="40" height="9" rx="4" fill="#1B1E23"/><circle cx="54" cy="46.5" r="5.5" fill="#76c7e8" stroke="#1B1E23" stroke-width="2"/><circle cx="74" cy="46.5" r="5.5" fill="#76c7e8" stroke="#1B1E23" stroke-width="2"/><path d="M51 44 l3 3 M71 44 l3 3" stroke="#fff" stroke-width="1.4"/></g>`,
    ),
};

// ---- icons -----------------------------------------------------------------
function gearPath(cx, cy, rOut, rIn, teeth) {
  const pts = [];
  for (let i = 0; i < teeth * 2; i++) {
    const a0 = (i / (teeth * 2)) * Math.PI * 2;
    const a1 = ((i + 1) / (teeth * 2)) * Math.PI * 2;
    const r = i % 2 === 0 ? rOut : rIn;
    const inset = (a1 - a0) * 0.12;
    pts.push([cx + Math.cos(a0 + inset) * r, cy + Math.sin(a0 + inset) * r]);
    pts.push([cx + Math.cos(a1 - inset) * r, cy + Math.sin(a1 - inset) * r]);
  }
  return 'M' + pts.map(([x, y]) => `${x.toFixed(1)} ${y.toFixed(1)}`).join(' L') + 'Z';
}

const icons = {
  'gear-works': () =>
    svg(
      'Gears',
      '#2B2F36',
      `<g class="gear-a"><path d="${gearPath(54, 70, 34, 27, 10)}" fill="#F69A3C"/><circle cx="54" cy="70" r="18" fill="#DC481B"/><circle cx="54" cy="70" r="8" fill="#2B2F36"/></g>
<g class="gear-b"><path d="${gearPath(92, 40, 20, 15, 8)}" fill="#C9CED6"/><circle cx="92" cy="40" r="9" fill="#8A929C"/><circle cx="92" cy="40" r="4" fill="#2B2F36"/></g>
<path d="M40 56 A20 20 0 0 1 60 52" stroke="#FFE6B0" stroke-width="3" fill="none" stroke-linecap="round" opacity=".7"/>`,
      { stripes: true },
    ),

  'hazard-sign': () =>
    svg(
      'Hazard warning sign',
      '#1B1E23',
      `<path d="M64 20 L108 98 H20Z" fill="#F7C21B" stroke="#1B1E23" stroke-width="5" stroke-linejoin="round"/>
<path d="M64 31 L99 93 H29Z" fill="none" stroke="#1B1E23" stroke-width="2.5" stroke-linejoin="round"/>
<g class="mark"><rect x="59" y="46" width="10" height="28" rx="4" fill="#1B1E23"/><circle cx="64" cy="84" r="5.5" fill="#1B1E23"/></g>
<path d="M0 108 L20 128 M16 108 L36 128 M32 108 L52 128 M48 108 L68 128 M64 108 L84 128 M80 108 L100 128 M96 108 L116 128 M112 108 L132 128" stroke="#F7C21B" stroke-width="6"/>`,
    ),

  forklift: () =>
    svg(
      'Forklift',
      '#3A4A5C',
      `<rect x="0" y="100" width="128" height="28" fill="#1B1E23" opacity=".35"/>
<rect x="84" y="28" width="6" height="68" fill="#2b2f36"/><rect x="92" y="28" width="6" height="68" fill="#3a3f48"/>
<g class="lift"><rect x="96" y="58" width="6" height="34" fill="#5a5f68"/><path d="M98 92 H120 V97 H98Z" fill="#C9CED6"/>
<rect x="100" y="44" width="22" height="14" fill="#B5652E"/><path d="M100 51 H122" stroke="#8a4a22" stroke-width="1.5"/><rect x="100" y="58" width="22" height="3" fill="#8a4a22"/></g>
<path d="M30 92 V62 C30 58 32 56 36 56 H62 L78 74 V92Z" fill="#F7C21B"/>
<path d="M44 56 V34 H72 L80 56" fill="none" stroke="#1B1E23" stroke-width="4" stroke-linejoin="round"/>
<path d="M48 60 H62 L72 72 H48Z" fill="#9fd3e8" opacity=".75"/>
<rect x="18" y="64" width="14" height="24" rx="2" fill="#2b2f36"/>
<path d="M30 80 H80" stroke="#1B1E23" stroke-width="3" opacity=".3"/>
<circle cx="42" cy="94" r="10" fill="#1B1E23"/><circle cx="42" cy="94" r="4" fill="#8A929C"/>
<circle cx="72" cy="96" r="8" fill="#1B1E23"/><circle cx="72" cy="96" r="3.2" fill="#8A929C"/>
<g fill="#1B1E23"><path d="M30 66 h48 v4 h-48z" opacity=".15"/></g>`,
    ),

  'crane-hook': () =>
    svg(
      'Crane hook',
      '#4C5B66',
      `<g class="hook"><path d="M58 0 V28 M70 0 V28" stroke="#AEB4BC" stroke-width="3"/>
<rect x="48" y="26" width="32" height="24" rx="5" fill="#F7C21B"/><circle cx="64" cy="38" r="6" fill="#1B1E23"/><circle cx="64" cy="38" r="2.5" fill="#AEB4BC"/>
<path d="M50 30 L78 46 M50 46 L78 30" stroke="#1B1E23" stroke-width="0"/>
<rect x="60" y="50" width="8" height="12" fill="#8A929C"/>
<path d="M64 62 V88 C64 102 54 110 44 104 C36 99 36 88 44 84" fill="none" stroke="#C9CED6" stroke-width="11" stroke-linecap="round"/>
<path d="M64 62 V88 C64 102 54 110 44 104" fill="none" stroke="#fff" stroke-width="3" stroke-linecap="round" opacity=".35"/>
<path d="M40 82 L50 88" stroke="#DC481B" stroke-width="5" stroke-linecap="round"/></g>
<path d="M14 116 h100" stroke="#F7C21B" stroke-width="6" stroke-dasharray="10 8"/>`,
    ),

  'hard-hat': () =>
    svg(
      'Hard hat',
      '#7A2E1A',
      `<path d="M26 82 C26 46 44 30 64 30 C84 30 102 46 102 82 Z" fill="#F7C21B"/>
<path d="M26 82 C26 46 44 30 64 30 C50 36 40 52 40 82Z" fill="#fff" opacity=".3"/>
<path d="M57 31 C58 46 58 66 58 82 H70 C70 66 70 46 71 31 C68 30 60 30 57 31Z" fill="#c99a10"/>
<path d="M16 80 H112 C116 80 116 92 110 92 H18 C12 92 12 80 16 80Z" fill="#c99a10"/><path d="M16 80 H112 V84 H16Z" fill="#F7C21B"/>
<path d="M30 66 H98" stroke="#DC481B" stroke-width="5"/>
<path class="glint" d="M54 50 l6 -8 M48 58 l4 -5" stroke="#fff" stroke-width="2.5" stroke-linecap="round" opacity=".5"/>`,
      { stripes: true },
    ),

  'wrench-shield': () =>
    svg(
      'Shield with wrench and bolt',
      '#2B2F36',
      `<path d="M64 14 L102 28 V60 C102 86 86 104 64 114 C42 104 26 86 26 60 V28Z" fill="#DC481B"/>
<path d="M64 14 L102 28 V60 C102 86 86 104 64 114Z" fill="#AE3A14"/>
<path d="M64 22 L95 33 V60 C95 81 82 96 64 105 C46 96 33 81 33 60 V33Z" fill="none" stroke="#FFE6B0" stroke-width="2" opacity=".6"/>
<g class="wrench"><g transform="rotate(45 64 64)"><rect x="60" y="40" width="8" height="44" rx="3" fill="#E9ECEF"/><path d="M54 40 a10 10 0 1 1 20 0 l-5 0 v-6 h-10 v6Z" fill="#E9ECEF"/><path d="M54 88 a10 10 0 1 0 20 0 l-5 0 v6 h-10 v-6Z" fill="#E9ECEF"/></g></g>
<path d="M64 52 l10.4 6 v12 l-10.4 6 l-10.4 -6 v-12Z" fill="#2b2f36"/><circle cx="64" cy="64" r="4.5" fill="#AEB4BC"/>`,
    ),

  'high-voltage': () =>
    svg(
      'High voltage bolt',
      '#1B1E23',
      `<circle cx="64" cy="64" r="44" fill="#F7C21B"/><circle cx="64" cy="64" r="44" fill="none" stroke="#1B1E23" stroke-width="4"/>
<circle cx="64" cy="64" r="38" fill="none" stroke="#1B1E23" stroke-width="1.5" stroke-dasharray="4 4"/>
<path class="bolt" d="M70 22 L42 70 H60 L54 106 L88 54 H68Z" fill="#1B1E23" stroke="#1B1E23" stroke-width="2" stroke-linejoin="round"/>
<path d="M69 30 L48 66" stroke="#5a5f68" stroke-width="2" stroke-linecap="round"/>`,
    ),

  'fire-extinguisher': () =>
    svg(
      'Fire extinguisher',
      '#3B2A2A',
      `<g class="flame"><path d="M98 30 C104 40 100 46 104 52 C110 46 108 36 104 30 C112 36 116 48 110 58 C104 68 90 66 88 56 C86 46 96 42 98 30Z" fill="#F69A3C" opacity=".7"/>
<path d="M98 44 C100 50 98 54 102 58 C96 60 92 56 94 50Z" fill="#FFE6B0" opacity=".8"/></g>
<rect x="46" y="44" width="34" height="68" rx="12" fill="#D63A2B"/>
<rect x="46" y="44" width="10" height="68" rx="5" fill="#fff" opacity=".18"/>
<rect x="50" y="66" width="26" height="22" rx="2" fill="#fff"/><path d="M54 72 h18 M54 77 h18 M54 82 h12" stroke="#1B1E23" stroke-width="1.6"/>
<rect x="56" y="34" width="14" height="12" rx="2" fill="#2b2f36"/>
<path d="M58 28 H82 L78 34 H58Z" fill="#AEB4BC"/><path d="M60 28 L52 20 H62 L66 28" fill="#AEB4BC"/>
<path d="M70 38 C84 38 88 50 86 62" stroke="#1B1E23" stroke-width="4" fill="none" stroke-linecap="round"/>
<circle cx="74" cy="40" r="3" fill="#F7C21B"/>`,
    ),
};

// ---- idle loops (live/<slug>.svg) ------------------------------------------
// Every loop is long and mostly still, so a screen of avatars never looks busy.
// transform-box: fill-box makes transform-origin relative to the shape itself. It is
// set only on the moving groups: on a shape with its own transform="rotate(a x y)" it
// would move the shape.
const BASE_CSS = `.art,.eyes,.gear-a,.gear-b,.hook,.wrench,.flame,.lift,.bubbles circle{transform-box:fill-box}`;
const PERSON_CSS = `
.art{animation:breathe 4.6s ease-in-out infinite}
.eyes{transform-origin:center;animation:blink 5.8s infinite}
@keyframes breathe{50%{transform:translateY(1.2px)}}
@keyframes blink{0%,93%,100%{transform:scaleY(1)}95.5%{transform:scaleY(.1)}}`;

/** Extra moving part per preset, on top of PERSON_CSS for people. */
const LIVE_CSS = {
  'crew-lead': `.eyes{animation-delay:-1.3s}`,
  welder: `.sparks circle{animation:twinkle 1.6s ease-in-out infinite}.sparks circle:nth-child(2n){animation-delay:-.8s}.sparks circle:nth-child(3n){animation-delay:-.4s}
@keyframes twinkle{50%{opacity:.15}}`,
  lineman: `.eyes{animation-delay:-2.6s}`,
  'forklift-operator': `.eyes{animation-delay:-3.4s}`,
  'safety-lead': `.ticks{stroke-dasharray:10;animation:tick 6s ease-out infinite}
@keyframes tick{0%{stroke-dashoffset:10}12%,100%{stroke-dashoffset:0}}`,
  mechanic: `.eyes{animation-delay:-4.1s}`,
  electrician: `.zap{animation:zap 3.2s steps(1) infinite}.beam{animation:beam 3.6s ease-in-out infinite}
@keyframes zap{0%,40%,48%,100%{opacity:1}42%,46%{opacity:.2}}
@keyframes beam{50%{opacity:.5}}`,
  'hazmat-tech': `.bubbles circle{transform-origin:center;animation:bub 3.4s ease-in-out infinite}.bubbles circle+circle{animation-delay:-1.7s}
@keyframes bub{50%{transform:translateY(-3px) scale(1.15)}}`,
  miner: `.beam{animation:beam 3.6s ease-in-out infinite}.eyes{animation-delay:-2s}
@keyframes beam{50%{opacity:.5}}`,
  ironworker: `.eyes{animation-delay:-.7s}`,
  'gear-works': `.gear-a{transform-origin:center;animation:spin 14s linear infinite}.gear-b{transform-origin:center;animation:spin 8.4s linear infinite reverse}
@keyframes spin{to{transform:rotate(360deg)}}`,
  'hazard-sign': `.mark{animation:flash 2.4s ease-in-out infinite}
@keyframes flash{50%{opacity:.35}}`,
  forklift: `.lift{animation:lift 4.8s ease-in-out infinite}
@keyframes lift{0%,15%,85%,100%{transform:translateY(0)}45%,55%{transform:translateY(-10px)}}`,
  'crane-hook': `.hook{transform-origin:50% 0;animation:sway 4.4s ease-in-out infinite}
@keyframes sway{0%,100%{transform:rotate(-3deg)}50%{transform:rotate(3deg)}}`,
  'hard-hat': `.glint{animation:glint 4s ease-in-out infinite}
@keyframes glint{0%,60%,100%{opacity:.15}75%{opacity:1}}`,
  'wrench-shield': `.wrench{transform-origin:center;animation:turn 5s ease-in-out infinite}
@keyframes turn{0%,70%,100%{transform:rotate(0)}80%{transform:rotate(-14deg)}90%{transform:rotate(6deg)}}`,
  'high-voltage': `.bolt{animation:zap 3s steps(1) infinite}
@keyframes zap{0%,30%,36%,100%{opacity:1}32%,34%{opacity:.35}}`,
  'fire-extinguisher': `.flame{transform-origin:50% 100%;animation:flick .9s ease-in-out infinite alternate}
@keyframes flick{to{transform:scale(.92,1.08)}}`,
};

function liveStyle(slug) {
  const css = BASE_CSS + (slug in people ? PERSON_CSS : '') + (LIVE_CSS[slug] ?? '');
  const tight = css.replace(/\n\s*/g, '');
  return `<style>@media (prefers-reduced-motion:no-preference){${tight}}</style>`;
}

const all = { ...people, ...icons };
mkdirSync(LIVE_OUT, { recursive: true });
for (const [slug, make] of Object.entries(all)) {
  const body = make().replace(/\n\s*/g, '').replace(/>\s+</g, '><');
  writeFileSync(join(OUT, `${slug}.svg`), body.replace(STYLE_SLOT, '') + '\n');
  writeFileSync(join(LIVE_OUT, `${slug}.svg`), body.replace(STYLE_SLOT, liveStyle(slug)) + '\n');
  // Asset names are prefixed so they can't clash with the app's own images.
  const set = join(APPLE_OUT, `avatar-${slug}.imageset`);
  mkdirSync(set, { recursive: true });
  writeFileSync(join(set, `${slug}.svg`), body.replace(STYLE_SLOT, '') + '\n');
  writeFileSync(
    join(set, 'Contents.json'),
    JSON.stringify(
      {
        images: [{ filename: `${slug}.svg`, idiom: 'universal' }],
        info: { author: 'xcode', version: 1 },
        properties: { 'preserves-vector-representation': true },
      },
      null,
      2,
    ) + '\n',
  );
}
writeFileSync(
  join(APPLE_OUT, 'Contents.json'),
  JSON.stringify({ info: { author: 'xcode', version: 1 } }, null, 2) + '\n',
);
console.log(`Wrote ${Object.keys(all).length} avatars (still + live) to ${OUT}`);
