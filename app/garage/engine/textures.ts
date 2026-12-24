import * as THREE from "three";
import { FullScreenQuad } from "three/examples/jsm/postprocessing/Pass.js";
import { KTX2Loader } from "three/examples/jsm/loaders/KTX2Loader.js";
import { screenVertex } from "./haze";

/** Connections hiccup. Try a file a few times before giving up on the whole garage. */
export async function persist<T>(load: () => Promise<T>): Promise<T> {
  for (const pause of [400, 1500]) {
    try {
      return await load();
    } catch {
      await new Promise((resolve) => setTimeout(resolve, pause));
    }
  }
  return load();
}

async function get(url: string) {
  const response = await fetch(url);
  if (!response.ok) throw new Error(`${url}: ${response.status}`);
  return response;
}

/**
 * A picture as a texture, decoded away from the main thread. The decoded copy is thrown away as soon as
 * the graphics card has its own, so it does not sit in memory twice.
 */
export async function pictureTexture(url: string, options: { flipY?: boolean; scale?: number } = {}) {
  const blob = await (await get(url)).blob();
  // The numbers in these files are data: no colour management, no alpha, thank you.
  const how: ImageBitmapOptions = { imageOrientation: options.flipY ? "flipY" : "none", premultiplyAlpha: "none", colorSpaceConversion: "none" };
  let image = await createImageBitmap(blob, how);
  if (options.scale && options.scale < 1) {
    const small = await createImageBitmap(image, { resizeWidth: Math.round(image.width * options.scale), resizeHeight: Math.round(image.height * options.scale), resizeQuality: "high", premultiplyAlpha: "none" });
    image.close();
    image = small;
  }
  const texture = new THREE.Texture(image);
  texture.flipY = false; // already done above; bitmaps cannot be flipped on upload
  texture.needsUpdate = true;
  texture.onUpdate = () => {
    image.close();
    texture.onUpdate = null;
  };
  return texture;
}

export type AtlasKind = "color" | "orm" | "light" | "normal";

const single = (r: number, g: number, b: number, color: boolean, two = false) => {
  const t = new THREE.DataTexture(two ? new Uint8Array([r, g]) : new Uint8Array([r, g, b, 255]), 1, 1, two ? THREE.RGFormat : THREE.RGBAFormat);
  if (color) t.colorSpace = THREE.SRGBColorSpace;
  t.needsUpdate = true;
  return t;
};
/** One-texel stand-ins, so shaders can be prepared before any picture has arrived. */
export const standIn: Record<AtlasKind, () => THREE.Texture> = {
  color: () => single(40, 40, 40, true),
  light: () => single(0, 0, 0, true),
  orm: () => single(200, 0, 0, false, true),
  normal: () => single(128, 128, 0, false, true),
};

/**
 * Loads the baked atlases: first a small draft of each, enough to open on, then the full ones.
 * `lean` stops at half resolution, for machines short of memory.
 */
export function atlasLoader(renderer: THREE.WebGLRenderer, base: string, version: string, lean: boolean) {
  let ktx: KTX2Loader | null = null;
  const spent = new Set<KTX2Loader>();
  const compressed = async (address: string) => {
    const mine = (ktx ??= new KTX2Loader().setTranscoderPath(`${base}/basis/`).detectSupport(renderer).setWorkerLimit(2));
    try {
      return await mine.loadAsync(address);
    } catch (error) {
      // If its own code failed to download, the unpacker never tries again. Only a new one will.
      spent.add(mine);
      if (ktx === mine) ktx = null;
      throw error;
    }
  };
  const finish = (t: THREE.Texture, group: string, kind: AtlasKind) => {
    t.anisotropy = Math.min(8, renderer.capabilities.getMaxAnisotropy());
    if (kind === "orm" || kind === "normal") t.format = THREE.RGFormat; // two numbers per texel
    else t.colorSpace = THREE.SRGBColorSpace;
    if (kind === "light" && group === "car") {
      // Cloth has hair-thin triangles in its creases, where the card would pick the smallest copy: the
      // average of the whole cover, which shows as white specks in the dark. Light is smooth enough without.
      t.generateMipmaps = false;
      t.minFilter = THREE.LinearFilter;
    }
    return t;
  };
  return {
    async draft(group: string, kind: AtlasKind) {
      return finish(await persist(() => pictureTexture(`${base}/tex/draft/${group}_${kind}.webp?v=${version}`)), group, kind);
    },
    async full(group: string, kind: AtlasKind, format: "ktx2" | "webp" = "webp") {
      const url = `${base}/tex/${group}_${kind}.${format}?v=${version}`;
      if (format === "webp") return finish(await persist(() => pictureTexture(url, { scale: lean ? 0.5 : 1 })), group, kind);
      const t = await persist(() => compressed(url));
      if (lean && t.mipmaps && t.mipmaps.length > 1) {
        t.mipmaps.shift();
        const { width, height } = t.mipmaps[0] as { width: number; height: number };
        Object.assign(t.image as object, { width, height });
      }
      t.onUpdate = () => {
        t.mipmaps = []; // the graphics card has its copy
        t.onUpdate = null;
      };
      return finish(t, group, kind);
    },
    /** Close the unpacker's workers. */
    dispose() {
      for (const old of [...spent, ktx]) old?.dispose();
      spent.clear();
      ktx = null;
    },
  };
}

/** The models, gzipped. */
export async function unzipped(url: string) {
  const { body } = await get(url);
  return new Response(body!.pipeThrough(new DecompressionStream("gzip"))).arrayBuffer();
}

/** Let the browser draw and handle input before carrying on. */
export const breathe = () => new Promise<void>((resolve) => {
  // Frames stop in a hidden tab; loading should not.
  const timer = setTimeout(done, 50);
  const frame = requestAnimationFrame(done);
  function done() {
    clearTimeout(timer);
    cancelAnimationFrame(frame);
    resolve();
  }
});

/** The panorama of the room that shiny things mirror. Stored as the square root of the light; undone here. */
export async function reflections(renderer: THREE.WebGLRenderer, url: string, range: number) {
  const packed = await persist(() => pictureTexture(url, { flipY: true }));
  packed.generateMipmaps = false;
  packed.minFilter = THREE.LinearFilter;
  const { width, height } = packed.image as ImageBitmap;
  const target = new THREE.WebGLRenderTarget(width, height, { type: THREE.HalfFloatType, depthBuffer: false });
  const quad = new FullScreenQuad(new THREE.ShaderMaterial({
    uniforms: { map: { value: packed }, range: { value: range } }, depthTest: false, depthWrite: false, toneMapped: false,
    vertexShader: screenVertex,
    fragmentShader: `uniform sampler2D map; uniform float range; varying vec2 vUv; void main() { vec3 c = texture2D( map, vUv ).rgb; gl_FragColor = vec4( c * c * range, 1.0 ); }`,
  }));
  renderer.setRenderTarget(target);
  quad.render(renderer);
  renderer.setRenderTarget(null);
  target.texture.mapping = THREE.EquirectangularReflectionMapping;
  const pmrem = new THREE.PMREMGenerator(renderer);
  const environment = pmrem.fromEquirectangular(target.texture);
  pmrem.dispose();
  (quad.material as THREE.Material).dispose();
  quad.dispose();
  packed.dispose();
  target.dispose();
  return environment;
}
