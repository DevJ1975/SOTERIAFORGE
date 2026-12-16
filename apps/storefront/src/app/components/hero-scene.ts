/**
 * The hero's three.js layer: forge embers drifting up through a dark warehouse, over a
 * receding floor grid with lane markings, and a slowly turning wireframe shield. The
 * camera leans toward the pointer and sinks as the page scrolls, so the hero feels
 * like a space rather than a picture. Loaded on demand, browser only, and skipped
 * entirely with reduced motion or without WebGL.
 */
import * as THREE from 'three';

export interface HeroScene {
  /** -1..1 pointer position across the hero. */
  setPointer(x: number, y: number): void;
  /** 0..1 how far the hero has scrolled out of view. */
  setScroll(progress: number): void;
  setPaused(paused: boolean): void;
  dispose(): void;
}

const EMBER_COUNT = 650;

function emberTexture(): THREE.Texture {
  const size = 64;
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = size;
  const ctx = canvas.getContext('2d')!;
  const g = ctx.createRadialGradient(size / 2, size / 2, 0, size / 2, size / 2, size / 2);
  g.addColorStop(0, 'rgba(255,240,210,1)');
  g.addColorStop(0.25, 'rgba(246,154,60,0.9)');
  g.addColorStop(0.6, 'rgba(220,72,27,0.25)');
  g.addColorStop(1, 'rgba(220,72,27,0)');
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, size, size);
  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  return texture;
}

/** The Forge shield outline (matches the logo's proportions), as a closed path. */
function shieldShape(): THREE.Shape {
  const s = new THREE.Shape();
  s.moveTo(0, 1.25);
  s.bezierCurveTo(0.55, 1.05, 0.85, 1.0, 1.0, 1.0);
  s.lineTo(1.0, 0.1);
  s.bezierCurveTo(1.0, -0.55, 0.55, -1.0, 0, -1.3);
  s.bezierCurveTo(-0.55, -1.0, -1.0, -0.55, -1.0, 0.1);
  s.lineTo(-1.0, 1.0);
  s.bezierCurveTo(-0.85, 1.0, -0.55, 1.05, 0, 1.25);
  return s;
}

export function createHeroScene(canvas: HTMLCanvasElement): HeroScene | null {
  let renderer: THREE.WebGLRenderer;
  try {
    renderer = new THREE.WebGLRenderer({
      canvas,
      alpha: true,
      antialias: true,
      powerPreference: 'low-power',
    });
  } catch {
    return null;
  }
  renderer.setPixelRatio(Math.min(globalThis.devicePixelRatio || 1, 1.75));
  renderer.setClearColor(0x000000, 0);

  const scene = new THREE.Scene();
  scene.fog = new THREE.FogExp2(0x14171c, 0.055);
  const camera = new THREE.PerspectiveCamera(55, 1, 0.1, 80);
  camera.position.set(0, 1.4, 9);

  // Floor grid with two ember lane lines, receding into fog.
  const grid = new THREE.GridHelper(60, 60, 0x3a3f48, 0x262a31);
  grid.position.y = -2.2;
  (grid.material as THREE.Material).transparent = true;
  (grid.material as THREE.Material).opacity = 0.55;
  scene.add(grid);
  const laneMaterial = new THREE.LineBasicMaterial({
    color: 0xdc481b,
    transparent: true,
    opacity: 0.7,
  });
  for (const x of [-3.2, 3.2]) {
    const lane = new THREE.BufferGeometry().setFromPoints([
      new THREE.Vector3(x, -2.19, 8),
      new THREE.Vector3(x, -2.19, -40),
    ]);
    scene.add(new THREE.Line(lane, laneMaterial));
  }

  // Racking silhouettes either side: simple boxes of edges.
  const rackMaterial = new THREE.LineBasicMaterial({
    color: 0x4b5563,
    transparent: true,
    opacity: 0.35,
  });
  const rackGeometry = new THREE.EdgesGeometry(new THREE.BoxGeometry(1.2, 5, 3.2));
  for (let i = 0; i < 9; i++) {
    for (const side of [-1, 1]) {
      const rack = new THREE.LineSegments(rackGeometry, rackMaterial);
      rack.position.set(side * 6.2, 0.3, 4 - i * 4.2);
      scene.add(rack);
    }
  }

  // Wireframe shield, floating above the aisle.
  const shield = new THREE.Group();
  const shape = shieldShape();
  const outline = new THREE.BufferGeometry().setFromPoints(shape.getPoints(48));
  const shieldLine = new THREE.LineLoop(
    outline,
    new THREE.LineBasicMaterial({ color: 0xf69a3c, transparent: true, opacity: 0.85 }),
  );
  const inner = shieldLine.clone();
  inner.scale.setScalar(0.78);
  (inner.material as THREE.LineBasicMaterial) = new THREE.LineBasicMaterial({
    color: 0xdc481b,
    transparent: true,
    opacity: 0.5,
  });
  const face = new THREE.Mesh(
    new THREE.ShapeGeometry(shape, 24),
    new THREE.MeshBasicMaterial({
      color: 0xdc481b,
      transparent: true,
      opacity: 0.06,
      side: THREE.DoubleSide,
    }),
  );
  shield.add(face, shieldLine, inner);
  shield.position.set(2.8, 0.9, -3);
  shield.scale.setScalar(1.25);
  scene.add(shield);

  // Embers.
  const positions = new Float32Array(EMBER_COUNT * 3);
  const speeds = new Float32Array(EMBER_COUNT);
  const sway = new Float32Array(EMBER_COUNT);
  for (let i = 0; i < EMBER_COUNT; i++) {
    positions[i * 3] = (Math.random() - 0.5) * 22;
    positions[i * 3 + 1] = Math.random() * 9 - 2.5;
    positions[i * 3 + 2] = Math.random() * -26 + 6;
    speeds[i] = 0.25 + Math.random() * 0.7;
    sway[i] = Math.random() * Math.PI * 2;
  }
  const emberGeometry = new THREE.BufferGeometry();
  emberGeometry.setAttribute('position', new THREE.BufferAttribute(positions, 3));
  const texture = emberTexture();
  const embers = new THREE.Points(
    emberGeometry,
    new THREE.PointsMaterial({
      size: 0.16,
      map: texture,
      transparent: true,
      depthWrite: false,
      blending: THREE.AdditiveBlending,
      sizeAttenuation: true,
    }),
  );
  scene.add(embers);

  const pointer = { x: 0, y: 0, tx: 0, ty: 0 };
  let scroll = 0;
  let paused = false;
  let frame = 0;
  let last = performance.now();

  const resize = () => {
    const { clientWidth: w, clientHeight: h } = canvas;
    if (!w || !h) return;
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    // Narrow screens: pull back so the shield and lanes stay in frame.
    camera.fov = w < 640 ? 68 : 55;
    shield.position.x = w < 640 ? 0.9 : 2.8;
    camera.updateProjectionMatrix();
  };
  const observer = new ResizeObserver(resize);
  observer.observe(canvas);
  resize();

  const tick = (now: number) => {
    frame = requestAnimationFrame(tick);
    if (paused) {
      last = now;
      return;
    }
    const dt = Math.min((now - last) / 1000, 0.05);
    last = now;
    const t = now / 1000;
    const pos = emberGeometry.attributes['position'] as THREE.BufferAttribute;
    for (let i = 0; i < EMBER_COUNT; i++) {
      let y = positions[i * 3 + 1] + speeds[i] * dt;
      if (y > 7) y = -2.5;
      positions[i * 3 + 1] = y;
      positions[i * 3] += Math.sin(t * 0.6 + sway[i]) * 0.004;
    }
    pos.needsUpdate = true;

    shield.rotation.y = Math.sin(t * 0.35) * 0.6;
    shield.position.y = 0.9 + Math.sin(t * 0.8) * 0.12;
    grid.position.z = (t * 0.6) % 1;

    pointer.x += (pointer.tx - pointer.x) * 0.04;
    pointer.y += (pointer.ty - pointer.y) * 0.04;
    camera.position.x = pointer.x * 0.9;
    camera.position.y = 1.4 + pointer.y * 0.4 - scroll * 1.6;
    camera.position.z = 9 - scroll * 3;
    camera.lookAt(pointer.x * 0.4, 0.4 - scroll * 0.8, -6);
    renderer.render(scene, camera);
  };
  frame = requestAnimationFrame(tick);

  return {
    setPointer(x, y) {
      pointer.tx = x;
      pointer.ty = y;
    },
    setScroll(progress) {
      scroll = Math.max(0, Math.min(1, progress));
    },
    setPaused(p) {
      paused = p;
    },
    dispose() {
      cancelAnimationFrame(frame);
      observer.disconnect();
      scene.traverse((obj) => {
        const o = obj as THREE.Mesh;
        o.geometry?.dispose?.();
        const m = o.material as THREE.Material | THREE.Material[] | undefined;
        if (Array.isArray(m)) m.forEach((x) => x.dispose());
        else m?.dispose?.();
      });
      texture.dispose();
      renderer.dispose();
    },
  };
}
