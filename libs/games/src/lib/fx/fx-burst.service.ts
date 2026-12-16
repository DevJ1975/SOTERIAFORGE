import { isPlatformBrowser } from '@angular/common';
import { Injectable, PLATFORM_ID, inject } from '@angular/core';
import type * as THREE_NS from 'three';
import { prefersReducedMotion } from './motion';

/**
 * What kind of burst to throw.
 * - `spark`: a small puff of warm sparks where a card lands. Neutral on purpose: it
 *   plays before grading, so it must never hint right or wrong.
 * - `correct`: a green-and-gold pop for a right answer.
 * - `confetti`: tumbling Forge-coloured confetti for passing.
 * - `perfect`: a bigger confetti shower plus sparks, for every answer right.
 */
export type FxBurstKind = 'spark' | 'correct' | 'confetti' | 'perfect';

/** Forge palette (ember, amber, success green, warm white, steel). */
const FORGE = [0xdc481b, 0xf5b82e, 0x1e9e6a, 0xfff4e0, 0x8a94a6];
const SPARK = [0xf5b82e, 0xffd27a, 0xfff4e0, 0xdc481b];
const GOOD = [0x1e9e6a, 0x5fd39b, 0xf5b82e, 0xfff4e0];

const MAX_PARTICLES = 420;
/** Free the GPU this long after the last particle dies (phones are tight on memory). */
const IDLE_DISPOSE_MS = 4000;

interface Particle {
  alive: boolean;
  confetti: boolean;
  x: number;
  y: number;
  vx: number;
  vy: number;
  /** Tumble: rotation about a random 3D axis, which is what makes confetti flutter. */
  ax: number;
  ay: number;
  az: number;
  angle: number;
  spin: number;
  w: number;
  h: number;
  age: number;
  life: number;
  color: number;
}

interface Stage {
  THREE: typeof THREE_NS;
  renderer: THREE_NS.WebGLRenderer;
  scene: THREE_NS.Scene;
  camera: THREE_NS.OrthographicCamera;
  confetti: THREE_NS.InstancedMesh;
  sparks: THREE_NS.InstancedMesh;
  canvas: HTMLCanvasElement;
}

/**
 * The celebration layer for the drag-and-drop games and quizzes: a transparent
 * three.js canvas over the page that throws sparks and confetti from a point.
 *
 * Why three.js and not CSS: a few hundred pieces of confetti tumbling in real 3D
 * (they turn edge-on and catch the light as they fall) is what reads as "premium",
 * and it costs one draw call per layer with instancing. The canvas only exists while
 * something is flying, and three.js is only downloaded the first time a burst plays.
 *
 * It is decoration only, never feedback: every burst has a text and colour signal
 * beside it. Nothing plays with reduced motion, without WebGL, or on the server.
 */
@Injectable({ providedIn: 'root' })
export class FxBurstService {
  private readonly isBrowser = isPlatformBrowser(inject(PLATFORM_ID));
  private stage: Promise<Stage | null> | null = null;
  private readonly particles: Particle[] = [];
  private frame = 0;
  private last = 0;
  private idleTimer: ReturnType<typeof setTimeout> | null = null;

  /** Throws a burst from a point on screen (client pixels). Never throws. */
  burst(x: number, y: number, kind: FxBurstKind = 'spark'): void {
    if (!this.isBrowser || prefersReducedMotion() || !hasWebGL()) return;
    void this.ensureStage().then((stage) => {
      if (!stage) return;
      this.spawn(x, y, kind);
      this.start(stage);
    });
  }

  /** Throws from the middle of an element, handy for "this button was right". */
  burstFrom(el: Element | null | undefined, kind: FxBurstKind = 'correct'): void {
    if (!el) return;
    const r = el.getBoundingClientRect();
    this.burst(r.left + r.width / 2, r.top + r.height / 2, kind);
  }

  private ensureStage(): Promise<Stage | null> {
    if (!this.stage) {
      this.stage = import('three').then(
        (THREE) => {
          try {
            return createStage(THREE);
          } catch {
            return null;
          }
        },
        () => null,
      );
    }
    return this.stage;
  }

  private spawn(x: number, y: number, kind: FxBurstKind): void {
    const recipe = RECIPES[kind];
    for (let i = 0; i < recipe.count; i++) {
      const p = this.slot();
      if (!p) return;
      const confetti = i < recipe.confetti;
      const angle = recipe.cone
        ? -Math.PI / 2 + (Math.random() - 0.5) * recipe.cone
        : Math.random() * Math.PI * 2;
      const speed = recipe.speed[0] + Math.random() * (recipe.speed[1] - recipe.speed[0]);
      const palette = confetti ? recipe.palette : SPARK;
      const axis = randomAxis();
      Object.assign(p, {
        alive: true,
        confetti,
        x: x + (Math.random() - 0.5) * 8,
        y: y + (Math.random() - 0.5) * 8,
        vx: Math.cos(angle) * speed,
        vy: Math.sin(angle) * speed,
        ax: axis[0],
        ay: axis[1],
        az: axis[2],
        angle: Math.random() * Math.PI * 2,
        spin: (confetti ? 6 : 0) + Math.random() * (confetti ? 10 : 0),
        w: confetti ? 6 + Math.random() * 5 : 5 + Math.random() * 7,
        h: confetti ? 10 + Math.random() * 8 : 0,
        age: 0,
        life: confetti ? 1.6 + Math.random() * 1.1 : 0.45 + Math.random() * 0.45,
        color: palette[Math.floor(Math.random() * palette.length)],
      });
      if (!confetti) p.h = p.w;
    }
  }

  private slot(): Particle | null {
    const free = this.particles.find((p) => !p.alive);
    if (free) return free;
    if (this.particles.length >= MAX_PARTICLES) return null;
    const p = { alive: false } as Particle;
    this.particles.push(p);
    return p;
  }

  private start(stage: Stage): void {
    if (this.idleTimer) {
      clearTimeout(this.idleTimer);
      this.idleTimer = null;
    }
    resize(stage);
    stage.canvas.style.display = 'block';
    if (this.frame) return;
    this.last = performance.now();
    const tick = (now: number) => {
      const dt = Math.min(0.05, (now - this.last) / 1000);
      this.last = now;
      const alive = this.step(stage, dt);
      stage.renderer.render(stage.scene, stage.camera);
      if (alive) {
        this.frame = requestAnimationFrame(tick);
      } else {
        this.frame = 0;
        stage.canvas.style.display = 'none';
        this.idleTimer = setTimeout(() => this.dispose(), IDLE_DISPOSE_MS);
      }
    };
    this.frame = requestAnimationFrame(tick);
  }

  /** Moves every particle and writes the instance matrices. Returns how many live. */
  private step(stage: Stage, dt: number): number {
    const { THREE } = stage;
    const m = new THREE.Matrix4();
    const q = new THREE.Quaternion();
    const axis = new THREE.Vector3();
    const pos = new THREE.Vector3();
    const scale = new THREE.Vector3();
    const color = new THREE.Color();
    let nConfetti = 0;
    let nSparks = 0;
    for (const p of this.particles) {
      if (!p.alive) continue;
      p.age += dt;
      if (p.age >= p.life) {
        p.alive = false;
        continue;
      }
      if (p.confetti) {
        // Air drag first, then gravity: confetti floats, it doesn't drop like a stone.
        p.vx *= 1 - 1.8 * dt;
        p.vy = p.vy * (1 - 1.6 * dt) + 900 * dt;
        p.vx += Math.sin(p.age * 7 + p.angle) * 30 * dt; // a little side-to-side flutter
      } else {
        p.vx *= 1 - 3.2 * dt;
        p.vy = p.vy * (1 - 3.2 * dt) + 380 * dt;
      }
      p.x += p.vx * dt;
      p.y += p.vy * dt;
      p.angle += p.spin * dt;

      // Grow in fast, shrink out over the last third of life.
      const t = p.age / p.life;
      const fade = t < 0.08 ? t / 0.08 : t > 0.66 ? 1 - (t - 0.66) / 0.34 : 1;
      axis.set(p.ax, p.ay, p.az);
      q.setFromAxisAngle(axis, p.angle);
      pos.set(p.x, p.y, 0);
      scale.set(p.w * fade, p.h * fade, 1);
      m.compose(pos, q, scale);
      color.setHex(p.color);
      if (p.confetti) {
        stage.confetti.setMatrixAt(nConfetti, m);
        stage.confetti.setColorAt(nConfetti, color);
        nConfetti++;
      } else {
        // Sparks cool from white-hot to their colour as they age.
        color.lerp(new THREE.Color(0xffffff), Math.max(0, 0.6 - t));
        stage.sparks.setMatrixAt(nSparks, m);
        stage.sparks.setColorAt(nSparks, color);
        nSparks++;
      }
    }
    for (const [mesh, n] of [
      [stage.confetti, nConfetti],
      [stage.sparks, nSparks],
    ] as const) {
      mesh.count = n;
      mesh.instanceMatrix.needsUpdate = true;
      if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true;
    }
    return nConfetti + nSparks;
  }

  private dispose(): void {
    const pending = this.stage;
    this.stage = null;
    this.idleTimer = null;
    void pending?.then((stage) => {
      if (!stage) return;
      stage.confetti.geometry.dispose();
      (stage.confetti.material as THREE_NS.Material).dispose();
      stage.sparks.geometry.dispose();
      const sparkMat = stage.sparks.material as THREE_NS.MeshBasicMaterial;
      sparkMat.map?.dispose();
      sparkMat.dispose();
      stage.renderer.dispose();
      stage.canvas.remove();
    });
  }
}

interface Recipe {
  count: number;
  /** How many of `count` are confetti; the rest are sparks. */
  confetti: number;
  speed: [number, number];
  /** Spread of an upward cone in radians, or 0 for all directions. */
  cone: number;
  palette: number[];
}

const RECIPES: Record<FxBurstKind, Recipe> = {
  spark: { count: 18, confetti: 0, speed: [140, 320], cone: 0, palette: SPARK },
  correct: { count: 34, confetti: 12, speed: [180, 420], cone: 0, palette: GOOD },
  confetti: { count: 140, confetti: 120, speed: [420, 900], cone: 1.6, palette: FORGE },
  perfect: { count: 260, confetti: 210, speed: [480, 1100], cone: 2.1, palette: FORGE },
};

function createStage(THREE: typeof THREE_NS): Stage {
  const canvas = document.createElement('canvas');
  canvas.setAttribute('aria-hidden', 'true');
  canvas.className = 'forge-fx-layer';
  Object.assign(canvas.style, {
    position: 'fixed',
    inset: '0',
    width: '100vw',
    height: '100vh',
    pointerEvents: 'none',
    zIndex: '2147483000',
    display: 'none',
  });
  document.body.appendChild(canvas);

  const renderer = new THREE.WebGLRenderer({
    canvas,
    alpha: true,
    antialias: true,
    powerPreference: 'low-power',
  });
  renderer.setClearColor(0x000000, 0);
  // Cap the pixel ratio: confetti at 3x on a phone costs battery and looks the same.
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));

  const scene = new THREE.Scene();
  // Pixel-space camera with y pointing down, so particle positions are plain
  // clientX/clientY from the DOM.
  const camera = new THREE.OrthographicCamera(0, 1, 0, 1, -1000, 1000);

  const confetti = new THREE.InstancedMesh(
    new THREE.PlaneGeometry(1, 1),
    new THREE.MeshBasicMaterial({ side: THREE.DoubleSide, transparent: true }),
    MAX_PARTICLES,
  );
  const sparks = new THREE.InstancedMesh(
    new THREE.PlaneGeometry(1, 1),
    new THREE.MeshBasicMaterial({
      map: glowTexture(THREE),
      transparent: true,
      depthWrite: false,
      blending: THREE.AdditiveBlending,
    }),
    MAX_PARTICLES,
  );
  for (const mesh of [confetti, sparks]) {
    mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
    mesh.frustumCulled = false;
    mesh.count = 0;
    // Allocate the colour buffer up front.
    mesh.setColorAt(0, new THREE.Color(0xffffff));
    scene.add(mesh);
  }
  const stage = { THREE, renderer, scene, camera, confetti, sparks, canvas };
  resize(stage);
  return stage;
}

function resize(stage: Stage): void {
  const w = window.innerWidth;
  const h = window.innerHeight;
  stage.renderer.setSize(w, h, false);
  stage.camera.left = 0;
  stage.camera.right = w;
  stage.camera.top = 0;
  stage.camera.bottom = h;
  stage.camera.updateProjectionMatrix();
}

/** A soft round glow drawn once into a canvas, used by every spark. */
function glowTexture(THREE: typeof THREE_NS): THREE_NS.Texture {
  const size = 64;
  const c = document.createElement('canvas');
  c.width = c.height = size;
  const ctx = c.getContext('2d');
  if (ctx) {
    const g = ctx.createRadialGradient(size / 2, size / 2, 0, size / 2, size / 2, size / 2);
    g.addColorStop(0, 'rgba(255,255,255,1)');
    g.addColorStop(0.3, 'rgba(255,255,255,0.8)');
    g.addColorStop(1, 'rgba(255,255,255,0)');
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, size, size);
  }
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
}

function randomAxis(): [number, number, number] {
  const x = Math.random() - 0.5;
  const y = Math.random() - 0.5;
  const z = Math.random() - 0.5;
  const len = Math.hypot(x, y, z) || 1;
  return [x / len, y / len, z / len];
}

let webglChecked: boolean | null = null;
/** WebGL is checked once with a throwaway canvas (jsdom and some kiosks have none). */
function hasWebGL(): boolean {
  if (webglChecked !== null) return webglChecked;
  // jsdom (tests) has no WebGL at all; bail before it logs "not implemented".
  if (typeof WebGLRenderingContext === 'undefined') return (webglChecked = false);
  try {
    const c = document.createElement('canvas');
    webglChecked = !!(c.getContext('webgl2') ?? c.getContext('webgl'));
  } catch {
    webglChecked = false;
  }
  return webglChecked;
}
