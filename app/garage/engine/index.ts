import * as THREE from "three";
import { MeshoptDecoder } from "three/examples/jsm/libs/meshopt_decoder.module.js";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import type { GarageCallbacks, GarageContent, GarageHandle, SectionId } from "../types";
import bakeManifest from "../manifest.json";
import { createAtmosphere, type LightInfo } from "./fx";
import type { HazeInfo } from "./haze";
import { Picture } from "./picture";
import { createScreens } from "./screens";
import { atlasLoader, breathe, persist, reflections, standIn, unzipped, type AtlasKind } from "./textures";

type Vec3 = [number, number, number];
type View = { position: Vec3; target: Vec3; lens: number };
type Manifest = {
  groups: Record<string, { tris: number; size: number; normal?: boolean; color: "ktx2" | "webp" }>;
  /** Changes with every bake, so browsers can keep the files for good. */
  version: string;
  probe_range: number;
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

// Where only part of a pixel is covered, read the atlas from the covered part. Otherwise thin triangles read
// past their own edge, land on a neighbour in the atlas and show as white specks.
const insideEdges = (chunk: string) => chunk.replace(/varying vec2/g, "centroid varying vec2");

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
      .replace("#include <uv_pars_vertex>", insideEdges(THREE.ShaderChunk.uv_pars_vertex))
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
      .replace("#include <uv_pars_fragment>", insideEdges(THREE.ShaderChunk.uv_pars_fragment))
      .replace("#include <envmap_physical_pars_fragment>", boxedReflections)
      .replace("#include <lights_fragment_maps>", bakedLight)
      // Roughness and metal share one texture, red and green, read once.
      .replace("#include <roughnessmap_fragment>", "vec2 roughMetal = texture2D( roughnessMap, vRoughnessMapUv ).rg;\nfloat roughnessFactor = roughness * roughMetal.r;")
      .replace("#include <metalnessmap_fragment>", "float metalnessFactor = metalness * roughMetal.g;")
      // The hover glow is the object's own colour, already at hand.
      .replace("#include <emissivemap_fragment>", "totalEmissiveRadiance *= diffuseColor.rgb;");
  };
  return material;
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
  // Written by tools/garage/pack.mjs and shipped with the code, so there is nothing to wait for.
  const manifest = bakeManifest as unknown as Manifest;
  const groupNames = Object.keys(manifest.groups);
  // Low-memory machines stay at half resolution: a quarter of the texture memory.
  const memory = (navigator as Navigator & { deviceMemory?: number }).deviceMemory ?? 8;
  const lean = memory <= 4 || Math.min(screen.width, screen.height) < 720;
  const atlases = atlasLoader(renderer, BASE, manifest.version, lean);

  // For anyone who has asked for less motion: cut between views, and hold the camera still.
  const calm = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  const jobs = groupNames.flatMap((group) =>
    (["color", "light", "orm", "normal"] as const).filter((kind) => kind !== "normal" || manifest.groups[group].normal).map((kind) => ({ group, kind })),
  );
  let done = 0;
  const counted = async <T>(work: Promise<T>) => {
    const result = await work;
    callbacks.onProgress?.(Math.min(0.99, ++done / (2 + jobs.length)));
    return result;
  };
  const drafts = Promise.all(jobs.map(({ group, kind }) => counted(atlases.draft(group, kind))));
  drafts.catch(() => {}); // awaited below; the models may fail first
  const gltfLoader = new GLTFLoader();
  gltfLoader.setMeshoptDecoder(MeshoptDecoder);
  const [gltf, environment] = await Promise.all([
    counted(persist(() => unzipped(`${BASE}/models.bin?v=${manifest.version}`).then((data) => gltfLoader.parseAsync(data, "")))),
    counted(reflections(renderer, `${BASE}/probe.webp?v=${manifest.version}`, manifest.probe_range)),
  ]);

  // ---- materials: baked colour, roughness/metal and light share one atlas per group
  const baked = new Map<string, THREE.MeshStandardMaterial>();
  for (const g of groupNames) {
    const material = bakedSurface(new THREE.MeshStandardMaterial({
      map: standIn.color(), roughnessMap: standIn.orm(), roughness: 1, metalness: 1,
      lightMap: standIn.light(), lightMapIntensity: manifest.light_range * Math.PI,
      envMap: environment.texture, envMapIntensity: 1,
      // Hovering an object lifts its own colour a little (see bakedSurface).
      emissive: 0xffffff, emissiveIntensity: 0,
      // No tangents in the file, so three derives them from the UVs, whose v runs the other way.
      normalMap: manifest.groups[g].normal ? standIn.normal() : null, normalScale: new THREE.Vector2(1, -1),
    }), manifest.room);
    material.envMapRotation.set(0, ENV_YAW, 0);
    baked.set(`bake_${g}`, material);
  }
  const slots = { color: "map", light: "lightMap", orm: "roughnessMap", normal: "normalMap" } as const;
  /** Hand a texture to the graphics card, then show it in place of the one before. */
  const put = (group: string, kind: AtlasKind, texture: THREE.Texture) => {
    const material = baked.get(`bake_${group}`)!;
    renderer.initTexture(texture);
    material[slots[kind]]?.dispose();
    material[slots[kind]] = texture;
  };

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
      // Walls and floor are behind everything else, so draw them last and skip what is already covered.
      if (/bake_(shell|floor)/.test(source.name)) mesh.renderOrder = 1;
    } else if (/screen_(tv_\d|laptop)/.test(mesh.name)) {
      tubes.push(mesh);
    } else {
      // Glowing parts are not baked: draw them at their own brightness and let bloom do the rest.
      // Compress the authored strengths: a bulb should bloom, not burn a white hole in the picture.
      const strength = /pane_sun/.test(source.name) ? 2.6 : /pane_dim/.test(source.name) ? 1.15 : 1 + Math.log2(1 + (source.emissiveIntensity ?? 1)) * 0.42;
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
  const screens = createScreens(tubes, options.content, calm);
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
  let intro = options.startAt || calm ? 0 : 1;

  const picture = new Picture(renderer, scene, camera, manifest.haze, { steps: lean ? 12 : 16, samples: lean ? 2 : 4 });

  let paused = false, sharpening = true;
  const onReturn: (() => void)[] = [];
  // With nothing moving but dust, 30 frames a second look the same and leave the machine cool and quiet.
  let stirredAt = 0, drawnAt = 0, resting = false;
  const stir = () => { stirredAt = performance.now(); };
  // Sharpness gives way before smoothness: a machine that cannot keep up drops resolution a step at a time,
  // and climbs back once it has been keeping up for a while (another program may just have been busy).
  const full = Math.min(window.devicePixelRatio || 1, 2);
  let ratio = full;
  let slowTime = 0, slowFrames = 0;
  let before: { ratio: number; frame: number } | null = null, steady = false;
  let good = 0, patience = 12, raised = false;
  const keepUp = (raw: number) => {
    if (raw > 0.25) return; // a stall or a hidden tab says nothing about the GPU
    slowTime += raw;
    if (++slowFrames < 45) return;
    const average = slowTime / slowFrames;
    slowTime = slowFrames = 0;
    if (average <= 1 / 50) {
      before = null;
      raised = false;
      if (ratio >= full || average > 1 / 55 || ++good < patience) return;
      good = 0;
      raised = true;
      ratio = Math.min(full, ratio + 0.25);
      return resize();
    }
    good = 0;
    if (raised) {
      // The last climb was too much. Step back down, and wait far longer before the next.
      raised = false;
      patience *= 4;
      ratio -= 0.25;
    } else if (steady || ratio <= 0.75) {
      return;
    } else if (before && average > before.frame * 0.9) {
      // Fewer pixels did not help, so pixels are not the problem (a browser saving power, say). Put them back.
      ratio = before.ratio;
      before = null;
      steady = true;
    } else {
      before = { ratio, frame: average };
      ratio = Math.max(0.75, ratio - (average > 1 / 30 ? 0.5 : 0.25));
    }
    resize();
  };
  const resize = () => {
    if (paused) return;
    stir();
    width = Math.max(1, canvas.clientWidth);
    height = Math.max(1, canvas.clientHeight);
    renderer.setPixelRatio(ratio);
    renderer.setSize(width, height, false);
    picture.setSize(canvas.width, canvas.height);
    camera.aspect = width / height;
  };
  resize();
  const observer = new ResizeObserver(resize);
  observer.observe(canvas);

  // ---- pointer: hover and click on hotspots
  const ray = new THREE.Raycaster();
  const ndc = new THREE.Vector2();
  const hitPoint = new THREE.Vector3();
  let hovered: SectionId | null = null, labelled = false;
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
    stir();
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
    const rest = running && !hovered && now - stirredAt > 3000;
    if (rest && now - drawnAt < 30) return;
    timer.update(now);
    if (!running) return;
    drawnAt = now;
    const dt = Math.min(timer.getDelta(), 0.05);
    // Not while textures are still arriving: those frames are slower than the ones to come.
    if (!rest && !resting && !sharpening) keepUp(timer.getDelta());
    resting = rest;

    wantPos.set(...view.position);
    wantLook.set(...view.target);
    // Parallax: slide the camera a little against the pointer, less when close in on an object.
    const reach = wantPos.distanceTo(wantLook);
    const amount = calm ? 0 : Math.min(0.45, reach * 0.045);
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
      stir();
      const back = intro * intro * (3 - 2 * intro);
      wantPos.z += back * 1.7;
      wantPos.y += back * 0.25;
    }

    const k = first || calm || intro > 0 ? 1 : 1 - Math.exp(-2.6 * dt);
    pos.lerp(wantPos, k);
    look.lerp(wantLook, k);
    // With the card open the subject has to fit the part of the frame the card leaves free.
    const free = focus ? (width >= PANEL_WIDE ? (width - panelWidth(width)) / width : 0.8) : 1;
    lens += (view.lens * free - lens) * k;
    picture.bloom += ((focus ? 0.08 : 0.1) - picture.bloom) * k;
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
    const s = calm ? 1 : 1 - Math.exp(-3 * dt);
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
    screens.update(time, dt);
    atmosphere.update(time, dt);
    // Neon hums: mostly steady, with the odd stutter in the warm tube.
    neon.forEach((m, i) => {
      const stutter = !calm && i === neon.length - 1 && Math.sin(time * 0.9) > 0.985 ? 0.35 + 0.65 * Math.round(Math.sin(time * 61)) : 1;
      m.color.copy(m.userData.base).multiplyScalar((0.95 + 0.05 * Math.sin(time * 23 + i)) * Math.max(0.3, stutter));
    });
    if (hovered) {
      const spot = spots.find((sp) => sp.id === hovered)!;
      project.copy(spot.center).setY(spot.box.max.y).project(camera);
      callbacks.onHover?.(hovered, ((project.x + 1) / 2) * width, ((1 - project.y) / 2) * height);
    } else if (labelled) callbacks.onHover?.(null, 0, 0);
    labelled = !!hovered;

    picture.render(time);
  }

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

  // Prepare the shaders while the drafts are still arriving.
  try {
    // Shaders differ between drawing to a buffer and to the screen, so compile for the one that is used.
    renderer.setRenderTarget(picture.target);
    await renderer.compileAsync(scene, camera);
  } catch {
    // The first frame compiles on demand instead.
  }
  // One frame before anyone is looking, so whatever the browser puts off until first use is already done.
  picture.render(0);
  await breathe();
  const pictures = await drafts;
  let slice = performance.now();
  for (const [i, { group, kind }] of jobs.entries()) {
    put(group, kind, pictures[i]);
    if (performance.now() - slice < 8) continue;
    await breathe();
    slice = performance.now();
  }
  callbacks.onProgress?.(1);
  callbacks.onReady?.();
  frame = requestAnimationFrame(tick);

  // Now the full atlases, a few at a time. A draft whose replacement never comes simply stays.
  const queue = jobs.filter(({ kind }) => !lean || kind === "color");
  const hurry = (groups: string[]) => queue.sort((a, b) => Number(groups.includes(b.group)) - Number(groups.includes(a.group)));
  hurry(["floor", "shell", "car"]);
  const lookingAt = () => { if (focus) hurry(manifest.hotspots[focus]?.groups ?? []); };
  lookingAt();
  const refine = async () => {
    let turn = Promise.resolve();
    const worker = async () => {
      while (queue.length && !disposed) {
        // Nothing is downloaded for a garage nobody is in.
        if (paused) await new Promise<void>((resolve) => onReturn.push(resolve));
        const job = queue.shift();
        if (!job || disposed) break;
        const { group, kind } = job;
        try {
          const texture = await atlases.full(group, kind, kind === "color" ? manifest.groups[group].color : "webp");
          // One upload at a time, with frames in between, so the picture never hitches.
          turn = turn.then(async () => {
            if (disposed) return texture.dispose();
            put(group, kind, texture);
            stir();
            await breathe();
            await breathe();
          });
          await turn;
        } catch {
          // Keep the draft.
        }
      }
    };
    await Promise.all([worker(), worker(), worker(), worker()]);
    atlases.dispose();
  };
  const refined = refine().finally(() => { sharpening = false; });

  if (process.env.NODE_ENV !== "production") {
    (window as unknown as { __garage: unknown }).__garage = { THREE, picture, scene, camera, renderer, manifest, baked, atmosphere, refined };
  }

  return {
    focus(id) {
      focus = id;
      view = viewFor(id);
      lookingAt();
      stir();
      intro = 0;
      drag.wantYaw = drag.wantPitch = 0;
    },
    pause() {
      paused = true;
      onVisibility();
      pointer.inside = false;
      drag.active = false;
      canvas.style.cursor = "";
      // The screen-sized buffers are the largest thing in memory, and quick to make again.
      picture.setSize(1, 1);
    },
    resume(id) {
      paused = false;
      onVisibility();
      stir();
      focus = id;
      view = viewFor(id);
      lookingAt();
      for (const go of onReturn.splice(0)) go();
      // Cut straight to the view, then play the step forward again.
      first = true;
      intro = id || calm ? 0 : 1;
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
      for (const go of onReturn.splice(0)) go();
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
      atlases.dispose();
      for (const m of baked.values()) {
        for (const slot of Object.values(slots)) m[slot]?.dispose();
        m.dispose();
      }
      picture.dispose();
      renderer.dispose();
      renderer.forceContextLoss();
    },
  };
}
