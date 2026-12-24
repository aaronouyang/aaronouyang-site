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

/** Loads the baked atlases. `lean` keeps only half the resolution, for machines short of memory. */
export function atlasLoader(renderer: THREE.WebGLRenderer, base: string, version: string, lean: boolean) {
  const unpacker = () => new KTX2Loader().setTranscoderPath(`${base}/basis/`).detectSupport(renderer).setWorkerLimit(3);
  let ktx = unpacker();
  const spent = new Set<KTX2Loader>();
  const compressed = async (address: string) => {
    const mine = ktx;
    try {
      return await mine.loadAsync(address);
    } catch (error) {
      // If its own code failed to download, the unpacker never tries again. Only a new one will.
      spent.add(mine);
      if (ktx === mine) ktx = unpacker();
      throw error;
    }
  };
  const retire = () => {
    for (const old of [...spent, ktx]) old.dispose();
    spent.clear();
  };
  const all: THREE.Texture[] = [];
  const finish = (t: THREE.Texture) => {
    t.anisotropy = Math.min(8, renderer.capabilities.getMaxAnisotropy());
    all.push(t);
    return t;
  };
  const url = (name: string, kind: string) => `${base}/tex/${name}.${kind}?v=${version}`;
  return {
    async color(group: string, kind: string) {
      const t = kind === "ktx2"
        ? await persist(() => compressed(url(`${group}_color`, kind)))
        : await persist(() => pictureTexture(url(`${group}_color`, kind), { scale: lean ? 0.5 : 1 }));
      if (lean && kind === "ktx2" && t.mipmaps && t.mipmaps.length > 1) {
        t.mipmaps.shift();
        const top = t.mipmaps[0] as { width: number; height: number };
        (t.image as { width: number; height: number }).width = top.width;
        (t.image as { width: number; height: number }).height = top.height;
      }
      if (kind === "ktx2") t.onUpdate = () => {
        t.mipmaps = []; // the graphics card has its copy
        t.onUpdate = null;
      };
      t.colorSpace = THREE.SRGBColorSpace;
      return finish(t);
    },
    async light(group: string) {
      const t = await persist(() => pictureTexture(url(`${group}_light`, "webp"), { scale: lean ? 0.5 : 1 }));
      t.colorSpace = THREE.SRGBColorSpace;
      if (group === "car") {
        // Cloth has hair-thin triangles in its creases, where the card would pick the smallest copy: the
        // average of the whole cover, which shows as white specks in the dark. Light is smooth enough without.
        t.generateMipmaps = false;
        t.minFilter = THREE.LinearFilter;
      }
      return finish(t);
    },
    /** Two numbers per texel: roughness and metal, or the lean of the surface. */
    async pair(group: string, kind: "orm" | "normal") {
      const t = await persist(() => pictureTexture(url(`${group}_${kind}`, "webp"), { scale: lean ? 0.5 : 1 }));
      t.format = THREE.RGFormat;
      return finish(t);
    },
    /** Hand everything to the graphics card a piece at a time, so the page never freezes. */
    async upload() {
      for (const t of all) {
        renderer.initTexture(t);
        await breathe();
      }
      retire();
    },
    dispose() {
      retire();
      for (const t of all) t.dispose();
    },
  };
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
