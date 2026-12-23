import * as THREE from "three";
import { MeshoptDecoder } from "three/examples/jsm/libs/meshopt_decoder.module.js";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import { HDRLoader } from "three/examples/jsm/loaders/HDRLoader.js";
import { EffectComposer } from "three/examples/jsm/postprocessing/EffectComposer.js";
import { OutputPass } from "three/examples/jsm/postprocessing/OutputPass.js";
import { RenderPass } from "three/examples/jsm/postprocessing/RenderPass.js";
import { ShaderPass } from "three/examples/jsm/postprocessing/ShaderPass.js";
import { UnrealBloomPass } from "three/examples/jsm/postprocessing/UnrealBloomPass.js";
import type { GarageCallbacks, GarageContent, GarageHandle, SectionId } from "../types";
import { createAtmosphere, type LightInfo } from "./fx";
import { HazePass, type HazeInfo } from "./haze";
import { createScreens } from "./screens";

type Vec3 = [number, number, number];
type View = { position: Vec3; target: Vec3; lens: number };
type Manifest = {
  groups: Record<string, { tris: number; size: number; normal?: boolean }>;
  light_range: number;
  views: Record<string, View>;
  hotspots: Record<string, { center: Vec3; half: Vec3; groups: string[] }>;
  lights?: LightInfo[];
  haze: HazeInfo;
  /** The room as a box for reflections, and where the reflection panorama was taken. */
  room: { min: Vec3; max: Vec3; probe: Vec3 };
};

export type GarageOptions = { content: GarageContent; callbacks: GarageCallbacks; startAt?: SectionId | null };

const BASE = "/garage";
// The panorama's centre faces into the garage (-Z here); three.js puts an equirect's centre on +X.
const ENV_YAW = Math.PI / 2;
// Keep in step with the panel sizes in garage.css.
const PANEL_WIDE = 900;
const panelWidth = (w: number) => Math.min(560, w * 0.42) + Math.max(12, Math.min(28, w * 0.016));

const bakedLight = THREE.ShaderChunk.lights_fragment_maps
  // Light maps store the square root of the light, to keep gradation in deep shadow. See encode_light in bake.py.
  .replace("lightMapTexel.rgb * lightMapIntensity", "lightMapTexel.rgb * lightMapTexel.rgb * lightMapIntensity")
  .replace("iblIrradiance += getIBLIrradiance( geometryNormal );", "")
  // A surface no light reaches is also hidden from most of what it would mirror. Without this, reflections
  // glow in corners and under benches and the picture loses its blacks.
  .replace(
    "vec3 iblRadiance = getIBLRadiance( geometryViewDir, geometryNormal, material.roughness );",
    `vec3 iblRadiance = getIBLRadiance( geometryViewDir, geometryNormal, material.roughness );
    #ifdef USE_LIGHTMAP
      iblRadiance *= mix( smoothstep( 0.0, 0.32, dot( irradiance, vec3( 0.333 ) ) * 0.318 ), 1.0, 0.18 + 0.5 * pow( 1.0 - clamp( material.roughness, 0.0, 1.0 ), 4.0 ) );
    #endif`,
  );
const boxedReflections = THREE.ShaderChunk.envmap_physical_pars_fragment.replace(
  "reflectVec = transformDirectionByInverseViewMatrix( reflectVec, viewMatrix );",
  "reflectVec = garageBox( transformDirectionByInverseViewMatrix( reflectVec, viewMatrix ) );",
);

/**
 * Baked surfaces already carry all their diffuse light, so the environment map is used for
 * reflections only, and those are projected onto the room's walls so they land where they should.
 */
function bakedSurface(material: THREE.MeshStandardMaterial, room: Manifest["room"]) {
  material.onBeforeCompile = (shader) => {
    shader.uniforms.garageMin = { value: new THREE.Vector3(...room.min) };
    shader.uniforms.garageMax = { value: new THREE.Vector3(...room.max) };
    shader.uniforms.garageProbe = { value: new THREE.Vector3(...room.probe) };
    shader.vertexShader = shader.vertexShader
      .replace("#include <common>", "#include <common>\nvarying vec3 vGaragePos;")
      .replace("#include <worldpos_vertex>", "#include <worldpos_vertex>\nvGaragePos = ( modelMatrix * vec4( transformed, 1.0 ) ).xyz;");
    shader.fragmentShader = shader.fragmentShader
      .replace(
        "#include <common>",
        `#include <common>
        varying vec3 vGaragePos;
        uniform vec3 garageMin; uniform vec3 garageMax; uniform vec3 garageProbe;
        vec3 garageBox( vec3 dir ) {
          if ( any( lessThan( vGaragePos, garageMin ) ) || any( greaterThan( vGaragePos, garageMax ) ) ) return dir;
          vec3 d = dir + step( abs( dir ), vec3( 1e-5 ) ) * 1e-5;
          vec3 far = max( ( garageMax - vGaragePos ) / d, ( garageMin - vGaragePos ) / d );
          float t = min( min( far.x, far.y ), far.z );
          return normalize( vGaragePos + d * t - garageProbe );
        }`,
      )
      .replace("#include <envmap_physical_pars_fragment>", boxedReflections)
      .replace("#include <lights_fragment_maps>", bakedLight);
  };
  return material;
}

/** Final grade in display space. */
const GradeShader = {
  uniforms: { tDiffuse: { value: null }, time: { value: 0 }, grain: { value: 0.02 }, vignette: { value: 0.48 } },
  vertexShader: /* glsl */ `varying vec2 vUv; void main() { vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4( position, 1.0 ); }`,
  fragmentShader: /* glsl */ `
    uniform sampler2D tDiffuse; uniform float time; uniform float grain; uniform float vignette;
    varying vec2 vUv;
    float hash( vec2 p ) { vec3 q = fract( vec3( p.xyx ) * 0.1031 ); q += dot( q, q.yzx + 33.33 ); return fract( ( q.x + q.y ) * q.z ); }
    void main() {
      vec3 c = clamp( texture2D( tDiffuse, vUv ).rgb, 0.0, 1.0 );
      // Film-style curve: a firm toe so shadows go properly dark, a long shoulder so windows burn out softly.
      c = mix( c, c * c * ( 3.0 - 2.0 * c ), 0.6 );
      float l = dot( c, vec3( 0.2126, 0.7152, 0.0722 ) );
      // Colour thins out in the shadows; what is left leans cool, against warm highlights.
      c = mix( vec3( l ), c, mix( 0.82, 1.08, smoothstep( 0.02, 0.35, l ) ) );
      c += vec3( -0.008, 0.003, 0.012 ) * ( 1.0 - smoothstep( 0.0, 0.4, l ) );
      c *= mix( vec3( 1.0 ), vec3( 1.03, 1.0, 0.945 ), smoothstep( 0.35, 0.85, l ) );
      vec2 v = vUv - 0.5;
      c *= 1.0 - vignette * smoothstep( 0.25, 0.95, dot( v, v ) * 2.2 );
      c += ( hash( gl_FragCoord.xy + fract( time ) * 311.0 ) - 0.5 ) * grain;
      gl_FragColor = vec4( c, 1.0 );
    }`,
};

/** Connections hiccup. Try a file a few times before giving up on the whole garage. */
async function persist<T>(load: () => Promise<T>): Promise<T> {
  for (const pause of [400, 1500]) {
    try {
      return await load();
    } catch {
      await new Promise((resolve) => setTimeout(resolve, pause));
    }
  }
  return load();
}

/** Vertical field of view for a 36 mm-wide sensor at this aspect, never narrower than the 16:9 framing. */
function fovFor(lens: number, aspect: number) {
  const half = Math.atan(18 / lens);
  const fit = Math.max(aspect, 1.45);
  return THREE.MathUtils.radToDeg(2 * Math.atan(Math.tan(half) / fit));
}

export async function createGarage(canvas: HTMLCanvasElement, options: GarageOptions): Promise<GarageHandle> {
  const { callbacks } = options;
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: false, powerPreference: "high-performance" });
  renderer.toneMapping = THREE.AgXToneMapping;
  renderer.toneMappingExposure = 1.22;
  renderer.outputColorSpace = THREE.SRGBColorSpace;

  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x05070a);
  const camera = new THREE.PerspectiveCamera(50, 1, 0.08, 120);


  // ---- load
  const manifest: Manifest = await persist(() =>
    fetch(`${BASE}/manifest.json`).then((r) => {
      if (!r.ok) throw new Error(`manifest.json: ${r.status}`);
      return r.json();
    }),
  );
  const groupNames = Object.keys(manifest.groups);
  let done = 0;
  const total = 2 + groupNames.length * 4;
  const step = () => callbacks.onProgress?.(Math.min(0.99, ++done / total));

  // Phones and low-memory machines get the half-size atlases: a quarter of the texture memory.
  const memory = (navigator as Navigator & { deviceMemory?: number }).deviceMemory ?? 8;
  const lean = window.matchMedia("(pointer: coarse)").matches || memory <= 4 || Math.min(screen.width, screen.height) < 720;
  const texDir = lean ? "tex/half" : "tex";
  const textures: THREE.Texture[] = [];
  const loader = new THREE.TextureLoader();
  const maxAniso = renderer.capabilities.getMaxAnisotropy();
  const tex = async (name: string, color: boolean): Promise<THREE.Texture> => {
    const t = await persist(() => loader.loadAsync(`${BASE}/${texDir}/${name}.webp`));
    t.flipY = false;
    t.colorSpace = color ? THREE.SRGBColorSpace : THREE.NoColorSpace;
    t.anisotropy = Math.min(8, maxAniso);
    textures.push(t);
    step();
    return t;
  };

  const gltfLoader = new GLTFLoader();
  gltfLoader.setMeshoptDecoder(MeshoptDecoder);
  const [gltf, probe, ...maps] = await Promise.all([
    persist(() => gltfLoader.loadAsync(`${BASE}/garage.glb`)).then((g) => (step(), g)),
    persist(() => new HDRLoader().loadAsync(`${BASE}/probe.hdr`)).then((t) => (step(), t)),
    ...groupNames.map((g) => Promise.all([tex(`${g}_color`, true), tex(`${g}_orm`, false), tex(`${g}_light`, true), manifest.groups[g].normal ? tex(`${g}_normal`, false) : (step(), null)])),
  ]);

  // Reflections come from a panorama rendered inside the room.
  probe.mapping = THREE.EquirectangularReflectionMapping;
  const pmrem = new THREE.PMREMGenerator(renderer);
  const environment = pmrem.fromEquirectangular(probe).texture;
  probe.dispose();
  pmrem.dispose();

  // ---- materials: baked colour, roughness/metal and light share one atlas per group
  const baked = new Map<string, THREE.MeshStandardMaterial>();
  groupNames.forEach((g, i) => {
    const [color, orm, light, normal] = maps[i];
    const material = bakedSurface(new THREE.MeshStandardMaterial({
      map: color, roughnessMap: orm, metalnessMap: orm, roughness: 1, metalness: 1,
      lightMap: light, lightMapIntensity: manifest.light_range * Math.PI,
      envMap: environment, envMapIntensity: 1, 
      // Hovering an object lifts its own colour a little.
      emissiveMap: color, emissive: 0xffffff, emissiveIntensity: 0,
      // No tangents in the file, so three derives them from the UVs, whose v runs the other way.
      normalMap: normal, normalScale: new THREE.Vector2(1, -1),
    }), manifest.room);
    material.envMapRotation.set(0, ENV_YAW, 0);
    baked.set(`bake_${g}`, material);
  });

  const disposables: { dispose(): void }[] = [environment];
  const tubes: THREE.Mesh[] = [];
  const neon: THREE.MeshBasicMaterial[] = [];
  gltf.scene.traverse((o) => {
    const mesh = o as THREE.Mesh;
    if (!mesh.isMesh) return;
    disposables.push(mesh.geometry);
    const source = mesh.material as THREE.MeshStandardMaterial;
    const bakedMaterial = baked.get(source.name);
    if (bakedMaterial) {
      mesh.material = bakedMaterial;
    } else if (/screen_(tv_\d|laptop)/.test(mesh.name)) {
      tubes.push(mesh);
    } else {
      // Glowing parts are not baked: draw them at their own brightness and let bloom do the rest.
      // Compress the authored strengths: a bulb should bloom, not burn a white hole in the picture.
      const strength = /pane_sun/.test(source.name) ? 2.6 : /pane_dim/.test(source.name) ? 1.15 : /bulb/.test(source.name) ? 6 : 1 + Math.log2(1 + (source.emissiveIntensity ?? 1)) * 0.42;
      const glow = new THREE.MeshBasicMaterial({ color: source.emissive?.clone().multiplyScalar(strength) ?? 0xffffff });
      mesh.material = glow;
      disposables.push(glow);
      if (/neon_(teal|warm)/.test(mesh.name)) {
        glow.userData.base = glow.color.clone();
        neon.push(glow);
      }
    }
    mesh.matrixAutoUpdate = false;
    mesh.updateMatrix();
  });
  scene.add(gltf.scene);
  tubes.sort((a, b) => a.name.localeCompare(b.name));
  const screens = createScreens(tubes, options.content);
  const atmosphere = createAtmosphere(manifest.lights ?? [], manifest.haze);
  scene.add(atmosphere.group);

  // ---- hotspots
  const spots = Object.entries(manifest.hotspots).map(([id, h]) => {
    const center = new THREE.Vector3(...h.center);
    const half = new THREE.Vector3(...h.half).addScalar(0.04);
    return { id: id as SectionId, center, box: new THREE.Box3(center.clone().sub(half), center.clone().add(half)) };
  });
  // The baked materials that light up when each hotspot is hovered.
  const glow = new Map<string, THREE.MeshStandardMaterial[]>(
    Object.entries(manifest.hotspots).map(([id, h]) => [
      id,
      h.groups.map((g) => baked.get(`bake_${g}`)).filter((m): m is THREE.MeshStandardMaterial => !!m),
    ]),
  );
  const viewFor = (id: SectionId | null): View => {
    const named = manifest.views[id ? `spot_${id}` : "hero"];
    if (named) return named;
    const spot = spots.find((s) => s.id === id);
    const hero = manifest.views.hero;
    if (!spot) return hero;
    // No authored close-up: stand 2.4 m back from the object, on the line toward the wide view.
    const from = new THREE.Vector3(...hero.position).sub(spot.center).setY(0).normalize().multiplyScalar(2.4);
    return { position: [spot.center.x + from.x, spot.center.y + 0.5, spot.center.z + from.z], target: spot.center.toArray() as Vec3, lens: 35 };
  };

  // ---- camera rig: eases toward the current view; the pointer adds a little parallax
  let focus: SectionId | null = options.startAt ?? null;
  let view = viewFor(focus);
  const pos = new THREE.Vector3(...view.position), look = new THREE.Vector3(...view.target);
  const wantPos = pos.clone(), wantLook = look.clone();
  const offset = new THREE.Vector3(), right = new THREE.Vector3(), up = new THREE.Vector3(0, 1, 0);
  let lens = view.lens;
  let width = 1, height = 1;
  let shiftX = 0, shiftY = 0;
  const pointer = { x: 0, y: 0, sx: 0, sy: 0, inside: false, px: 0, py: 0 };
  // Dragging turns the head; it eases back when let go on a mouse, and stays put on touch.
  const drag = { active: false, touch: false, yaw: 0, pitch: 0, wantYaw: 0, wantPitch: 0, lastX: 0, lastY: 0 };
  // The opening move: a slow step forward into the room.
  let intro = options.startAt ? 0 : 1;

  const composer = new EffectComposer(renderer, new THREE.WebGLRenderTarget(1, 1, {
    type: THREE.HalfFloatType, samples: 4, depthTexture: new THREE.DepthTexture(1, 1),
  }));
  composer.addPass(new RenderPass(scene, camera));
  const haze = new HazePass(camera, manifest.haze, lean ? 12 : 20);
  composer.addPass(haze);
  const bloom = new UnrealBloomPass(new THREE.Vector2(256, 256), 0.1, 0.7, 1.2);
  composer.addPass(bloom);
  composer.addPass(new OutputPass());
  const grade = new ShaderPass(GradeShader);
  composer.addPass(grade);

  // Sharpness gives way before smoothness: a machine that cannot keep up drops resolution a step at a time.
  let ratio = Math.min(window.devicePixelRatio || 1, 2);
  let slowTime = 0, slowFrames = 0;
  const keepUp = (raw: number) => {
    if (raw > 0.25) return; // a stall or a hidden tab says nothing about the GPU
    slowTime += raw;
    if (++slowFrames < 45) return;
    if (slowTime / slowFrames > 1 / 50 && ratio > 1) {
      ratio = Math.max(1, ratio - 0.25);
      resize();
    }
    slowTime = slowFrames = 0;
  };
  const resize = () => {
    width = Math.max(1, canvas.clientWidth);
    height = Math.max(1, canvas.clientHeight);
    renderer.setPixelRatio(ratio);
    renderer.setSize(width, height, false);
    composer.setPixelRatio(ratio);
    composer.setSize(width, height);
    camera.aspect = width / height;
  };
  resize();
  const observer = new ResizeObserver(resize);
  observer.observe(canvas);

  // ---- pointer: hover and click on hotspots
  const ray = new THREE.Raycaster();
  const ndc = new THREE.Vector2();
  const hitPoint = new THREE.Vector3();
  let hovered: SectionId | null = null;
  const pick = () => {
    if (!pointer.inside) return null;
    ray.setFromCamera(ndc.set(pointer.x, pointer.y), camera);
    let best: SectionId | null = null, bestDist = Infinity;
    for (const s of spots) {
      if (s.id === focus) continue;
      if (!ray.ray.intersectBox(s.box, hitPoint)) continue;
      const d = hitPoint.distanceToSquared(ray.ray.origin);
      if (d < bestDist) { bestDist = d; best = s.id; }
    }
    return best;
  };
  const onMove = (e: PointerEvent) => {
    const r = canvas.getBoundingClientRect();
    pointer.px = e.clientX - r.left;
    pointer.py = e.clientY - r.top;
    pointer.x = (pointer.px / r.width) * 2 - 1;
    pointer.y = -(pointer.py / r.height) * 2 + 1;
    pointer.inside = e.pointerType !== "touch";
    if (drag.active) {
      const range = focus ? 0.22 : 0.62;
      drag.wantYaw = THREE.MathUtils.clamp(drag.wantYaw + ((e.clientX - drag.lastX) / r.width) * 1.5, -range, range);
      drag.wantPitch = THREE.MathUtils.clamp(drag.wantPitch + ((e.clientY - drag.lastY) / r.height) * 0.9, -0.16, 0.2);
      drag.lastX = e.clientX;
      drag.lastY = e.clientY;
    }
  };
  const onLeave = () => { pointer.inside = false; };
  let downAt = { x: 0, y: 0 };
  const onDown = (e: PointerEvent) => {
    onMove(e);
    downAt = { x: e.clientX, y: e.clientY };
    drag.active = true;
    drag.touch = e.pointerType === "touch";
    drag.lastX = e.clientX;
    drag.lastY = e.clientY;
    canvas.setPointerCapture(e.pointerId);
  };
  const onUp = (e: PointerEvent) => {
    drag.active = false;
    if (!drag.touch) drag.wantYaw = drag.wantPitch = 0;
    if (Math.hypot(e.clientX - downAt.x, e.clientY - downAt.y) > 6) return;
    pointer.inside = true;
    onMove(e);
    camera.updateMatrixWorld();
    const id = pick();
    if (e.pointerType === "touch") pointer.inside = false;
    if (id) callbacks.onSelect?.(id);
  };
  canvas.addEventListener("pointermove", onMove);
  canvas.addEventListener("pointerleave", onLeave);
  canvas.addEventListener("pointerdown", onDown);
  canvas.addEventListener("pointerup", onUp);

  // ---- loop
  const timer = new THREE.Timer();
  let frame = 0, disposed = false, running = true, first = true;
  const project = new THREE.Vector3();

  function tick(now: number) {
    if (disposed) return;
    frame = requestAnimationFrame(tick);
    timer.update(now);
    if (!running) return;
    const dt = Math.min(timer.getDelta(), 0.05);
    keepUp(timer.getDelta());

    wantPos.set(...view.position);
    wantLook.set(...view.target);
    // Parallax: slide the camera a little against the pointer, less when close in on an object.
    const reach = wantPos.distanceTo(wantLook);
    const amount = Math.min(0.45, reach * 0.045);
    const ease = 1 - Math.exp(-4 * dt);
    pointer.sx += ((pointer.inside ? pointer.x : 0) - pointer.sx) * ease;
    pointer.sy += ((pointer.inside ? pointer.y : 0) - pointer.sy) * ease;
    right.subVectors(wantLook, wantPos).cross(up).normalize();
    offset.copy(right).multiplyScalar(pointer.sx * amount).addScaledVector(up, pointer.sy * amount * 0.5);
    wantPos.add(offset);
    // Head turn from dragging: swing the look-at point around the camera.
    drag.yaw += (drag.wantYaw - drag.yaw) * ease;
    drag.pitch += (drag.wantPitch - drag.pitch) * ease;
    if (Math.abs(drag.yaw) > 1e-4 || Math.abs(drag.pitch) > 1e-4) {
      offset.subVectors(wantLook, wantPos);
      offset.applyAxisAngle(up, drag.yaw).applyAxisAngle(right, -drag.pitch);
      wantLook.copy(wantPos).add(offset);
    }
    if (intro > 0) {
      intro = Math.max(0, intro - dt / 4.2);
      const back = intro * intro * (3 - 2 * intro);
      wantPos.z += back * 1.7;
      wantPos.y += back * 0.25;
    }

    const k = first || intro > 0 ? 1 : 1 - Math.exp(-2.6 * dt);
    pos.lerp(wantPos, k);
    look.lerp(wantLook, k);
    // With the card open the subject has to fit the part of the frame the card leaves free.
    const free = focus ? (width >= PANEL_WIDE ? (width - panelWidth(width)) / width : 0.8) : 1;
    lens += (view.lens * free - lens) * k;
    bloom.strength += ((focus ? 0.08 : 0.1) - bloom.strength) * k;
    first = false;
    camera.position.copy(pos);
    camera.lookAt(look);
    camera.fov = fovFor(lens, camera.aspect);

    // Slide the picture out from under the reading panel.
    let wantX = 0, wantY = 0;
    if (focus) {
      if (width >= PANEL_WIDE) {
        wantX = panelWidth(width) / 2;
        wantY = 26; // clear of the row of tape labels
      } else wantY = height * 0.24;
    }
    const s = 1 - Math.exp(-3 * dt);
    shiftX += (wantX - shiftX) * s;
    shiftY += (wantY - shiftY) * s;
    if (Math.abs(shiftX) > 0.5 || Math.abs(shiftY) > 0.5) camera.setViewOffset(width, height, shiftX, shiftY, width, height);
    else if (camera.view) camera.clearViewOffset();
    camera.updateProjectionMatrix();
    camera.updateMatrixWorld();

    const over = pick();
    if (over !== hovered) {
      hovered = over;
      canvas.style.cursor = over ? "pointer" : "";
    }
    for (const [id, materials] of glow) {
      const want = id === hovered ? 0.16 + 0.05 * Math.sin(now * 0.004) : 0;
      for (const m of materials) m.emissiveIntensity += (want - m.emissiveIntensity) * Math.min(1, dt * 8);
    }
    const time = now * 0.001;
    grade.uniforms.time.value = time;
    screens.update(time, dt);
    atmosphere.update(time, dt);
    haze.march.uniforms.time.value = time;
    // Neon hums: mostly steady, with the odd stutter in the warm tube.
    neon.forEach((m, i) => {
      const stutter = i === neon.length - 1 && Math.sin(time * 0.9) > 0.985 ? 0.35 + 0.65 * Math.round(Math.sin(time * 61)) : 1;
      m.color.copy(m.userData.base).multiplyScalar((0.95 + 0.05 * Math.sin(time * 23 + i)) * Math.max(0.3, stutter));
    });
    if (hovered) {
      const spot = spots.find((sp) => sp.id === hovered)!;
      project.copy(spot.center).setY(spot.box.max.y).project(camera);
      callbacks.onHover?.(hovered, ((project.x + 1) / 2) * width, ((1 - project.y) / 2) * height);
    } else callbacks.onHover?.(null, 0, 0);

    composer.render(dt);
  }

  let paused = false;
  const onVisibility = () => { running = !document.hidden && !paused; };
  // The graphics driver can take the context away (sleep, memory pressure). Say so instead of going black.
  const onLost = (e: Event) => {
    e.preventDefault();
    paused = true;
    onVisibility();
    callbacks.onLost?.();
  };
  canvas.addEventListener("webglcontextlost", onLost);
  document.addEventListener("visibilitychange", onVisibility);

  try {
    await renderer.compileAsync(scene, camera);
  } catch {
    // The first frame compiles on demand instead.
  }
  callbacks.onProgress?.(1);
  callbacks.onReady?.();
  frame = requestAnimationFrame(tick);

  if (process.env.NODE_ENV !== "production") {
    (window as unknown as { __garage: unknown }).__garage = { THREE, scene, camera, renderer, manifest, bloom, baked, atmosphere, haze, grade };
  }

  return {
    focus(id) {
      focus = id;
      view = viewFor(id);
      intro = 0;
      drag.wantYaw = drag.wantPitch = 0;
    },
    pause() {
      paused = true;
      onVisibility();
      pointer.inside = false;
      drag.active = false;
      canvas.style.cursor = "";
    },
    resume(id) {
      paused = false;
      onVisibility();
      focus = id;
      view = viewFor(id);
      // Cut straight to the view, then play the step forward again.
      first = true;
      intro = id ? 0 : 1;
      drag.yaw = drag.pitch = drag.wantYaw = drag.wantPitch = 0;
      shiftX = shiftY = 0;
      lens = view.lens;
      resize();
      callbacks.onProgress?.(1);
      callbacks.onReady?.();
    },
    dispose() {
      if (disposed) return;
      disposed = true;
      canvas.removeEventListener("webglcontextlost", onLost);
      cancelAnimationFrame(frame);
      document.removeEventListener("visibilitychange", onVisibility);
      observer.disconnect();
      canvas.removeEventListener("pointermove", onMove);
      canvas.removeEventListener("pointerleave", onLeave);
      canvas.removeEventListener("pointerdown", onDown);
      canvas.removeEventListener("pointerup", onUp);
      for (const d of disposables) d.dispose();
      screens.dispose();
      atmosphere.dispose();
      for (const t of textures) t.dispose();
      for (const m of baked.values()) m.dispose();
      haze.dispose();
      composer.dispose();
      renderer.dispose();
      renderer.forceContextLoss();
    },
  };
}
