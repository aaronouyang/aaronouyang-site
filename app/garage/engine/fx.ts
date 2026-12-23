import * as THREE from "three";
import { hazeUniforms, sunVisibility, type HazeInfo } from "./haze";

export type LightInfo = { name: string; position: [number, number, number]; color: [number, number, number]; power: number };

function radial(stops: [number, number][]) {
  const size = 128;
  const canvas = document.createElement("canvas");
  canvas.width = canvas.height = size;
  const ctx = canvas.getContext("2d")!;
  const g = ctx.createRadialGradient(size / 2, size / 2, 0, size / 2, size / 2, size / 2);
  for (const [at, v] of stops) g.addColorStop(at, `rgba(255,255,255,${v})`);
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, size, size);
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

export type Atmosphere = { group: THREE.Group; update(time: number, dt: number): void; dispose(): void };

/** The small things baked light cannot show: glare around a bare lamp, and dust turning in the sun. */
export function createAtmosphere(lights: LightInfo[], info: HazeInfo): Atmosphere {
  const group = new THREE.Group();
  const disposables: { dispose(): void }[] = [];
  const glowTexture = radial([[0, 1], [0.12, 0.45], [0.4, 0.08], [1, 0]]);
  disposables.push(glowTexture);
  const flickers: { material: THREE.SpriteMaterial; base: number; phase: number }[] = [];

  for (const light of lights) {
    const pendant = /^pendant_\d+$/.test(light.name);
    const work = light.name.startsWith("worklight");
    const lamp = light.name.includes("desklamp");
    if (!pendant && !work && !lamp) continue;
    const color = new THREE.Color().setRGB(...light.color);
    const material = new THREE.SpriteMaterial({
      map: glowTexture, color, blending: THREE.AdditiveBlending, depthWrite: false, transparent: true,
      opacity: pendant ? 0.6 : work ? 0.25 : 0.45,
    });
    const sprite = new THREE.Sprite(material);
    sprite.position.set(...light.position);
    if (pendant) sprite.position.y -= 0.1;
    sprite.scale.setScalar(pendant ? 0.75 : work ? 0.38 : 0.36);
    group.add(sprite);
    disposables.push(material);
    flickers.push({ material, base: material.opacity, phase: Math.random() * 40 });
  }

  // Dust: slow points that only show where they cross a sunbeam.
  const count = 1400;
  const positions = new Float32Array(count * 3);
  const seeds = new Float32Array(count);
  for (let i = 0; i < count; i++) {
    positions[i * 3] = (Math.random() - 0.5) * 8.6;
    positions[i * 3 + 1] = 0.2 + Math.random() * 4.2;
    positions[i * 3 + 2] = 3.5 - Math.random() * 15;
    seeds[i] = Math.random();
  }
  const dustGeometry = new THREE.BufferGeometry();
  dustGeometry.setAttribute("position", new THREE.BufferAttribute(positions, 3));
  dustGeometry.setAttribute("seed", new THREE.BufferAttribute(seeds, 1));
  const dustMaterial = new THREE.ShaderMaterial({
    uniforms: { ...hazeUniforms(info), time: { value: 0 }, pixelRatio: { value: Math.min(window.devicePixelRatio, 2) } },
    transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
    vertexShader: /* glsl */ `
      ${sunVisibility}
      attribute float seed; uniform float time; uniform float pixelRatio;
      varying float vLit;
      void main() {
        vec3 p = position;
        p.x += sin( time * 0.07 + seed * 40.0 ) * 0.35;
        p.y += sin( time * 0.05 + seed * 91.0 ) * 0.25;
        p.z += cos( time * 0.06 + seed * 17.0 ) * 0.35;
        vLit = sunAt( p ) * ( 0.3 + 0.7 * fract( seed * 7.3 ) );
        vec4 mv = modelViewMatrix * vec4( p, 1.0 );
        gl_Position = projectionMatrix * mv;
        gl_PointSize = pixelRatio * ( 1.0 + seed * 1.6 ) * 4.0 / max( -mv.z, 0.8 );
      }`,
    fragmentShader: /* glsl */ `
      varying float vLit;
      void main() {
        float d = length( gl_PointCoord - 0.5 ) * 2.0;
        float a = ( 1.0 - smoothstep( 0.0, 1.0, d ) ) * clamp( vLit, 0.0, 1.0 );
        if ( a < 0.004 ) discard;
        gl_FragColor = vec4( vec3( 1.0, 0.9, 0.74 ) * a * 1.1, 1.0 );
      }`,
  });
  const dust = new THREE.Points(dustGeometry, dustMaterial);
  dust.frustumCulled = false;
  dust.renderOrder = 6;
  group.add(dust);
  disposables.push(dustGeometry, dustMaterial);

  return {
    group,
    update(time) {
      dustMaterial.uniforms.time.value = time;
      // Filament lamps breathe a little; nothing strobes.
      for (const f of flickers) f.material.opacity = f.base * (0.94 + 0.06 * Math.sin(time * 1.7 + f.phase) * Math.sin(time * 0.31 + f.phase * 2.0));
    },
    dispose() {
      for (const d of disposables) d.dispose();
    },
  };
}
