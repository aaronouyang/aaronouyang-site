import * as THREE from "three";
import type { GarageContent } from "../types";
import { persist, pictureTexture } from "./textures";

export type Screens = { update(time: number, dt: number): void; dispose(): void };

const fragment = /* glsl */ `
  uniform sampler2D map; uniform float ready; uniform float time; uniform float seed; uniform float change;
  varying vec2 vUv;
  float hash( vec2 p ) { vec3 q = fract( vec3( p.xyx ) * 0.1031 ); q += dot( q, q.yzx + 33.33 ); return fract( ( q.x + q.y ) * q.z ); }
  void main() {
    // Tube curvature. The pictures come letterboxed to the tube's own 4:3.
    vec2 c = vUv - 0.5;
    vec2 uv = 0.5 + c * ( 1.0 + 0.16 * dot( c, c ) );
    float inside = step( 0.0, uv.x ) * step( uv.x, 1.0 ) * step( 0.0, uv.y ) * step( uv.y, 1.0 );
    float tear = change * ( hash( vec2( floor( uv.y * 40.0 ), floor( time * 30.0 ) ) ) - 0.5 ) * 0.25;
    vec3 col = vec3(
      texture2D( map, uv + vec2( 0.0025 + tear, 0.0 ) ).r,
      texture2D( map, uv + vec2( tear, 0.0 ) ).g,
      texture2D( map, uv - vec2( 0.0025 - tear, 0.0 ) ).b );
    float snow = hash( uv * 420.0 + fract( time * 13.0 + seed ) * 97.0 );
    vec3 noise = vec3( 0.35, 0.62, 0.6 ) * ( 0.25 + 0.75 * snow );
    col = mix( noise, col, ready * ( 1.0 - change * 0.85 ) );
    col *= 0.82 + 0.18 * sin( uv.y * 300.0 );
    col *= 1.0 - 0.55 * dot( c, c ) * 1.6;
    col *= 0.96 + 0.04 * sin( time * 9.0 + seed * 20.0 );
    // A band of interference rolling slowly up the tube.
    col += 0.05 * ( 1.0 - smoothstep( 0.0, 0.03, abs( fract( uv.y - time * 0.07 - seed ) - 0.5 ) ) );
    gl_FragColor = vec4( col * 1.2 * inside, 1.0 );
    #include <tonemapping_fragment>
    #include <colorspace_fragment>
  }`;

/** Puts the video thumbnails on the television tubes, cycling them with a burst of static. */
export function createScreens(meshes: THREE.Mesh[], content: GarageContent, calm: boolean): Screens {
  const textures: THREE.Texture[] = [];
  let disposed = false, pending = content.screens.length;
  for (const item of content.screens) {
    const add = (t: THREE.Texture) => {
      if (disposed) return t.dispose();
      t.colorSpace = THREE.SRGBColorSpace;
      textures.push(t);
    };
    pictureTexture(item.url).catch(() => persist(() => pictureTexture(item.fallback))).then(add, () => {}).finally(() => pending--); // static, if neither loads
  }

  const tubes = meshes.map((mesh, i) => {
    const material = new THREE.ShaderMaterial({
      uniforms: { map: { value: null }, ready: { value: 0 }, time: { value: 0 }, seed: { value: i * 0.37 + 0.11 }, change: { value: 0 } },
      vertexShader: /* glsl */ `varying vec2 vUv; void main() { vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4( position, 1.0 ); }`,
      fragmentShader: fragment,
    });
    mesh.material = material;
    return { material, index: -1, next: 2 + i * 1.7, changing: 0 };
  });

  const any = <T>(list: T[]) => list[Math.floor(Math.random() * list.length)];
  const show = (tube: (typeof tubes)[number], index: number) => {
    tube.index = index;
    tube.material.uniforms.map.value = textures[index];
    tube.material.uniforms.ready.value = 1;
    tube.next = 7 + Math.random() * 9;
    tube.changing = calm ? 0 : 0.5;
  };

  return {
    update(time, dt) {
      for (const tube of tubes) {
        const u = tube.material.uniforms;
        u.time.value = time;
        // Static until there is a different picture for every tube, or no more are coming.
        if (textures.length === 0 || (pending > 0 && textures.length < tubes.length)) continue;
        tube.next -= dt;
        if (tube.index < 0 || tube.next <= 0) {
          // A picture no other tube is showing. With none spare, trade with another tube instead.
          const used = new Set(tubes.map((t) => t.index));
          const free = textures.map((_, i) => i).filter((i) => !used.has(i));
          if (free.length) show(tube, any(free));
          else {
            const others = tubes.filter((t) => t !== tube && t.index >= 0);
            if (tube.index < 0) show(tube, any(textures.map((_, i) => i)));
            else if (others.length) {
              const other = any(others), mine = tube.index;
              show(tube, other.index);
              show(other, mine);
            } else tube.next = 10;
          }
        }
        tube.changing = Math.max(0, tube.changing - dt);
        u.change.value = tube.changing * 2;
      }
    },
    dispose() {
      disposed = true;
      for (const t of textures) t.dispose();
      for (const tube of tubes) tube.material.dispose();
    },
  };
}
