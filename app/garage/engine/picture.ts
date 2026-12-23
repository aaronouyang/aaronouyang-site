import * as THREE from "three";
import { FullScreenQuad } from "three/examples/jsm/postprocessing/Pass.js";
import { hazeMaterial, screenVertex, type HazeInfo } from "./haze";

/**
 * Everything between the 3D scene and the screen. On a sharp display the cost of a frame is mostly how
 * many times each pixel is visited, so there is one full-size buffer and one full-size pass:
 *
 *   scene -> [haze, blurred] -> [bright parts, blurred at five sizes] -> final pass to the screen
 *
 * The bracketed steps are soft by nature and run at a fixed low resolution, whatever the display.
 */

const HAZE_LINES = 450;
const BLOOM_LINES = 512;
const BLOOM_KERNELS = [6, 10, 14, 18, 22];
/** Weight of each blur size, smallest first. They favour the wide ones: a veil of glare, not a halo. */
const BLOOM_WEIGHTS = [1.32, 1.56, 1.8, 2.04, 2.28];

/** Comparisons with NaN are always false, so only finite, non-negative values survive. Without it one bad pixel becomes a black block. */
const clean = /* glsl */ `
  vec3 clean( vec3 c ) {
    return min( vec3( c.r >= 0.0 && c.r < 1e4 ? c.r : 0.0, c.g >= 0.0 && c.g < 1e4 ? c.g : 0.0, c.b >= 0.0 && c.b < 1e4 ? c.b : 0.0 ), vec3( 48.0 ) );
  }`;
const distance = /* glsl */ `
  uniform float near; uniform float far;
  float distanceAt( float depth ) { return near * far / ( far - depth * ( far - near ) ); }
  float fog( float d ) { return exp( -0.011 * min( d, 24.0 ) ); }
  float alike( float a, float b ) { return 1.0 / ( 1.0 + 9.0 * abs( a - b ) / max( b * 0.12, 0.05 ) ); }`;

function screenMaterial(uniforms: Record<string, THREE.IUniform>, fragmentShader: string, toneMapped = false) {
  return new THREE.ShaderMaterial({ uniforms, vertexShader: screenVertex, fragmentShader, toneMapped, depthTest: false, depthWrite: false });
}

function gaussian(radius: number) {
  const sigma = radius / 3;
  const at = (i: number) => (i < radius ? (0.39894 * Math.exp((-0.5 * i * i) / (sigma * sigma))) / sigma : 0);
  // Two neighbours per fetch, placed so the sampler blends them in the right proportion.
  let taps = `vec3 sum = texture2D( tInput, vUv ).rgb * ${at(0).toFixed(6)};\n`;
  for (let i = 1; i < radius; i += 2) {
    const w = at(i) + at(i + 1);
    const o = ((i * at(i) + (i + 1) * at(i + 1)) / w).toFixed(6);
    taps += `sum += ( texture2D( tInput, vUv + stride * ${o} ).rgb + texture2D( tInput, vUv - stride * ${o} ).rgb ) * ${w.toFixed(6)};\n`;
  }
  return screenMaterial(
    { tInput: { value: null }, stride: { value: new THREE.Vector2() } },
    `uniform sampler2D tInput; uniform vec2 stride; varying vec2 vUv;\nvoid main() { ${taps} gl_FragColor = vec4( sum, 1.0 ); }`,
  );
}

export class Picture {
  /** Glare around bright things. */
  bloom = 0.1;
  readonly march: THREE.ShaderMaterial;
  readonly target: THREE.WebGLRenderTarget;
  private haze = [0, 1].map(() => new THREE.WebGLRenderTarget(1, 1, { type: THREE.HalfFloatType, depthBuffer: false, minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter }));
  private bright = small();
  private blurs = BLOOM_KERNELS.map((radius) => ({ across: small(), down: small(), material: gaussian(radius) }));
  private glare = small();
  private quad = new FullScreenQuad();
  private smooth: THREE.ShaderMaterial;
  private extract: THREE.ShaderMaterial;
  private gather: THREE.ShaderMaterial;
  private final: THREE.ShaderMaterial;

  constructor(private renderer: THREE.WebGLRenderer, private scene: THREE.Scene, private camera: THREE.PerspectiveCamera, info: HazeInfo, options: { steps: number; samples: number }) {
    // Packed 11-bit floats: half the memory traffic of half floats, and no alpha is needed here.
    this.target = new THREE.WebGLRenderTarget(1, 1, {
      format: THREE.RGBFormat, type: THREE.UnsignedInt101111Type, samples: options.samples, depthTexture: new THREE.DepthTexture(1, 1),
    });
    this.march = hazeMaterial(info, options.steps);
    const near = { value: camera.near }, far = { value: camera.far };
    const tScene = { value: this.target.texture }, tDepth = { value: this.target.depthTexture }, tHaze = { value: this.haze[1].texture };
    const hazeTexel = { value: new THREE.Vector2() };
    this.march.uniforms.tDepth = tDepth;
    this.march.uniforms.near = near;
    this.march.uniforms.far = far;

    this.smooth = screenMaterial({ tHaze: { value: this.haze[0].texture }, hazeTexel }, /* glsl */ `
      uniform sampler2D tHaze; uniform vec2 hazeTexel; varying vec2 vUv;
      ${distance}
      void main() {
        vec4 here = texture2D( tHaze, vUv );
        vec4 sum = vec4( here.rgb, 1.0 );
        for ( int x = -1; x <= 1; x++ ) for ( int y = -1; y <= 1; y++ ) {
          if ( x == 0 && y == 0 ) continue;
          vec4 h = texture2D( tHaze, vUv + vec2( float( x ), float( y ) ) * hazeTexel );
          sum += vec4( h.rgb, 1.0 ) * alike( h.a, here.a );
        }
        gl_FragColor = vec4( clamp( sum.rgb / sum.a, 0.0, 20.0 ), here.a );
      }`);

    this.extract = screenMaterial({ tScene, tDepth, tHaze, near, far, texel: { value: new THREE.Vector2() } }, /* glsl */ `
      uniform sampler2D tScene; uniform sampler2D tDepth; uniform sampler2D tHaze; uniform vec2 texel; varying vec2 vUv;
      ${clean} ${distance}
      vec3 bright( vec2 uv, float dim, vec3 haze ) {
        vec3 c = clean( texture2D( tScene, uv ).rgb ) * dim + haze;
        return c * smoothstep( 1.2, 1.21, dot( c, vec3( 0.2126, 0.7152, 0.0722 ) ) );
      }
      void main() {
        vec3 haze = texture2D( tHaze, vUv ).rgb;
        float dim = fog( distanceAt( texture2D( tDepth, vUv ).x ) );
        vec2 o = texel * 0.25;
        gl_FragColor = vec4( 0.25 * ( bright( vUv + o, dim, haze ) + bright( vUv - o, dim, haze )
          + bright( vUv + vec2( o.x, -o.y ), dim, haze ) + bright( vUv + vec2( -o.x, o.y ), dim, haze ) ), 1.0 );
      }`);

    this.gather = screenMaterial(
      Object.fromEntries(this.blurs.map((b, i) => [`t${i}`, { value: b.down.texture }])),
      `${this.blurs.map((_, i) => `uniform sampler2D t${i};`).join(" ")} varying vec2 vUv;
      void main() { gl_FragColor = vec4( ${BLOOM_WEIGHTS.map((w, i) => `texture2D( t${i}, vUv ).rgb * ${w.toFixed(3)}`).join(" + ")}, 1.0 ); }`,
    );

    this.final = screenMaterial({
      tScene, tDepth, tHaze, near, far, hazeTexel, tGlare: { value: this.glare.texture },
      glare: { value: 0.1 }, time: { value: 0 }, grain: { value: 0.02 }, vignette: { value: 0.48 },
    }, /* glsl */ `
      uniform sampler2D tScene; uniform sampler2D tDepth; uniform sampler2D tHaze; uniform sampler2D tGlare;
      uniform vec2 hazeTexel; uniform float glare; uniform float time; uniform float grain; uniform float vignette;
      varying vec2 vUv;
      ${clean} ${distance}
      float hash( vec2 p ) { vec3 q = fract( vec3( p.xyx ) * 0.1031 ); q += dot( q, q.yzx + 33.33 ); return fract( ( q.x + q.y ) * q.z ); }
      void main() {
        vec3 c = clean( texture2D( tScene, vUv ).rgb );
        float here = distanceAt( texture2D( tDepth, vUv ).x );
        // Haze: blend the four nearest texels, ignoring those that belong to something nearer or further away.
        vec2 at = vUv / hazeTexel - 0.5;
        vec2 f = fract( at );
        vec2 uv = ( floor( at ) + 0.5 ) * hazeTexel;
        vec4 h0 = texture2D( tHaze, uv );
        vec4 h1 = texture2D( tHaze, uv + vec2( hazeTexel.x, 0.0 ) );
        vec4 h2 = texture2D( tHaze, uv + vec2( 0.0, hazeTexel.y ) );
        vec4 h3 = texture2D( tHaze, uv + hazeTexel );
        vec4 w = vec4( ( 1.0 - f.x ) * ( 1.0 - f.y ), f.x * ( 1.0 - f.y ), ( 1.0 - f.x ) * f.y, f.x * f.y )
          * vec4( alike( h0.a, here ), alike( h1.a, here ), alike( h2.a, here ), alike( h3.a, here ) ) + 1e-5;
        vec3 haze = ( h0.rgb * w.x + h1.rgb * w.y + h2.rgb * w.z + h3.rgb * w.w ) / ( w.x + w.y + w.z + w.w );
        gl_FragColor = vec4( c * fog( here ) + haze + texture2D( tGlare, vUv ).rgb * glare, 1.0 );
        #include <tonemapping_fragment>
        #include <colorspace_fragment>

        // The grade, in display space. A firm toe so shadows go properly dark, a long shoulder so windows burn out softly.
        c = clamp( gl_FragColor.rgb, 0.0, 1.0 );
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
      }`, true);
  }

  /** Size in real pixels. */
  setSize(width: number, height: number) {
    this.target.setSize(width, height);
    const fit = (lines: number, floor: number) => {
      const scale = Math.min(floor, lines / height);
      return [Math.max(1, Math.ceil(width * scale)), Math.max(1, Math.ceil(height * scale))] as const;
    };
    const [hw, hh] = fit(HAZE_LINES, 0.5);
    for (const t of this.haze) t.setSize(hw, hh);
    this.final.uniforms.hazeTexel.value.set(1 / hw, 1 / hh);
    let [w, h] = fit(BLOOM_LINES, 0.5);
    this.bright.setSize(w, h);
    this.glare.setSize(w, h);
    this.extract.uniforms.texel.value.set(1 / w, 1 / h);
    for (const blur of this.blurs) {
      blur.across.setSize(w, h);
      blur.down.setSize(w, h);
      w = Math.max(1, Math.round(w / 2));
      h = Math.max(1, Math.round(h / 2));
    }
  }

  render(time: number) {
    const { renderer, camera, march, final } = this;
    renderer.setRenderTarget(this.target);
    renderer.render(this.scene, camera);

    march.uniforms.time.value = time;
    march.uniforms.inverseView.value.copy(camera.matrixWorld);
    march.uniforms.inverseProjection.value.copy(camera.projectionMatrixInverse);
    this.draw(march, this.haze[0]);
    this.draw(this.smooth, this.haze[1]);

    this.draw(this.extract, this.bright);
    let from = this.bright;
    for (const { across, down, material } of this.blurs) {
      const u = material.uniforms;
      u.tInput.value = from.texture;
      u.stride.value.set(1 / down.width, 0);
      this.draw(material, across);
      u.tInput.value = across.texture;
      u.stride.value.set(0, 1 / down.height);
      this.draw(material, down);
      from = down;
    }
    this.draw(this.gather, this.glare);

    final.uniforms.time.value = time;
    final.uniforms.glare.value = this.bloom;
    this.draw(final, null);
  }

  private draw(material: THREE.ShaderMaterial, to: THREE.WebGLRenderTarget | null) {
    this.quad.material = material;
    this.renderer.setRenderTarget(to);
    this.quad.render(this.renderer);
  }

  dispose() {
    for (const t of [this.target, this.bright, this.glare, ...this.haze, ...this.blurs.flatMap((b) => [b.across, b.down])]) t.dispose();
    this.target.depthTexture?.dispose();
    for (const m of [this.march, this.smooth, this.extract, this.gather, this.final, ...this.blurs.map((b) => b.material)]) m.dispose();
    this.quad.dispose();
  }
}

function small() {
  return new THREE.WebGLRenderTarget(1, 1, { format: THREE.RGBFormat, type: THREE.UnsignedInt101111Type, depthBuffer: false });
}
