import * as THREE from "three";
import { FullScreenQuad, Pass } from "three/examples/jsm/postprocessing/Pass.js";

type Vec3 = [number, number, number];

/** Where the sun comes from and the openings it comes through, written by tools/garage/bake.py. */
export type HazeInfo = {
  travel: Vec3;
  ridge: number;
  slope: number;
  x: [number, number];
  panes: [number, number];
  /** side (-1 left, 1 right), then the z range of the opening. */
  skylights: Vec3[];
  window: { x: [number, number]; y: [number, number]; z: number };
};

const MAX_OPENINGS = 6;

export function hazeUniforms(info: HazeInfo) {
  const openings = info.skylights.slice(0, MAX_OPENINGS).map((s) => new THREE.Vector3(...s));
  const count = openings.length;
  while (openings.length < MAX_OPENINGS) openings.push(new THREE.Vector3(1, 1e3, 1e3 + 1));
  return {
    sunTravel: { value: new THREE.Vector3(...info.travel) },
    roof: { value: new THREE.Vector4(info.ridge, info.slope, info.x[0], info.x[1]) },
    openings: { value: openings },
    openingCount: { value: count },
    windowRect: { value: new THREE.Vector4(info.window.x[0], info.window.x[1], info.window.y[0], info.window.y[1]) },
    windowZ: { value: info.window.z },
  };
}

/**
 * Is this point in the room in direct sun? Follows the ray back toward the sun to the plane each opening
 * sits in and checks whether it lands on glass. Exact, needs no shadow map, and matches the baked light.
 */
export const sunVisibility = /* glsl */ `
  uniform vec3 sunTravel; uniform vec4 roof; uniform vec3 openings[${MAX_OPENINGS}]; uniform int openingCount;
  uniform vec4 windowRect; uniform float windowZ;
  float hazeHash( vec2 p ) { vec3 q = fract( vec3( p.xyx ) * 0.1031 ); q += dot( q, q.yzx + 33.33 ); return fract( ( q.x + q.y ) * q.z ); }
  float span( float v, float lo, float hi, float soft ) { return smoothstep( lo - soft, lo + soft, v ) * ( 1.0 - smoothstep( hi - soft, hi + soft, v ) ); }
  // Every pane is differently filthy, which is what splits one beam into several.
  float pane( vec2 cell ) { float h = hazeHash( floor( cell ) + 7.0 ); return 0.08 + 0.92 * h * h; }
  float sunAt( vec3 p ) {
    float lit = 0.0;
    for ( int i = 0; i < ${MAX_OPENINGS}; i++ ) {
      if ( i >= openingCount ) break;
      vec3 o = openings[i];
      // Roof plane on this side: y = ridge - slope * side * x.
      float s = ( p.y - roof.x + roof.y * o.x * p.x ) / ( sunTravel.y + roof.y * o.x * sunTravel.x );
      if ( s <= 0.0 ) continue;
      vec3 q = p - sunTravel * s;
      float soft = 0.02 + s * 0.012;
      float m = span( q.x * o.x, roof.z, roof.w, soft ) * span( q.z, o.y, o.z, soft );
      if ( m > 0.0 ) m *= pane( vec2( ( q.z - o.y ) / ( o.z - o.y ) * 4.0, ( q.x * o.x - roof.z ) / ( roof.w - roof.z ) * 2.0 + float( i ) * 5.0 ) );
      lit = max( lit, m );
    }
    float s = ( p.z - windowZ ) / sunTravel.z;
    vec3 q = p - sunTravel * s;
    float w = span( q.x, windowRect.x, windowRect.y, 0.04 ) * span( q.y, windowRect.z, windowRect.w, 0.04 );
    if ( w > 0.0 ) w *= pane( vec2( ( q.x - windowRect.x ) * 2.17, 40.0 ) );
    return max( lit, w * 0.35 );
  }
`;

const vertexShader = /* glsl */ `varying vec2 vUv; void main() { vUv = uv; gl_Position = vec4( position.xy, 1.0, 1.0 ); }`;

/**
 * Dusty air. Marches each view ray through the room at low resolution, adding light wherever the ray is
 * in the sun, then lays the result over the picture with a blur that respects edges. It also replaces any
 * invalid pixel before bloom can smear it into a black block, so it must run straight after the render.
 */
export class HazePass extends Pass {
  private half = new THREE.WebGLRenderTarget(1, 1, { type: THREE.HalfFloatType, depthBuffer: false, minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter });
  private quad = new FullScreenQuad();
  readonly march: THREE.ShaderMaterial;
  private combine: THREE.ShaderMaterial;

  constructor(private camera: THREE.PerspectiveCamera, info: HazeInfo, steps: number) {
    super();
    this.march = new THREE.ShaderMaterial({
      depthTest: false, depthWrite: false, defines: { STEPS: steps },
      uniforms: {
        ...hazeUniforms(info),
        tDepth: { value: null }, inverseView: { value: new THREE.Matrix4() }, inverseProjection: { value: new THREE.Matrix4() },
        near: { value: 0.1 }, far: { value: 100 }, time: { value: 0 },
        beam: { value: 0.026 }, sunColor: { value: new THREE.Color(1.0, 0.88, 0.7) },
        air: { value: 0.0002 }, airColor: { value: new THREE.Color(0.62, 0.78, 0.95) },
      },
      vertexShader,
      fragmentShader: /* glsl */ `
        ${sunVisibility}
        uniform sampler2D tDepth; uniform mat4 inverseView; uniform mat4 inverseProjection; uniform float near; uniform float far; uniform float time;
        uniform float beam; uniform vec3 sunColor; uniform float air; uniform vec3 airColor;
        varying vec2 vUv;
        float hash3( vec3 p ) { p = fract( p * 0.1031 ); p += dot( p, p.zyx + 31.32 ); return fract( ( p.x + p.y ) * p.z ); }
        float drift( vec3 p ) {
          vec3 i = floor( p ), f = fract( p ); f = f * f * ( 3.0 - 2.0 * f );
          return mix( mix( mix( hash3( i ), hash3( i + vec3( 1, 0, 0 ) ), f.x ), mix( hash3( i + vec3( 0, 1, 0 ) ), hash3( i + vec3( 1, 1, 0 ) ), f.x ), f.y ),
                      mix( mix( hash3( i + vec3( 0, 0, 1 ) ), hash3( i + vec3( 1, 0, 1 ) ), f.x ), mix( hash3( i + vec3( 0, 1, 1 ) ), hash3( i + vec3( 1, 1, 1 ) ), f.x ), f.y ), f.z );
        }
        void main() {
          float depth = texture2D( tDepth, vUv ).x;
          vec4 v = inverseProjection * vec4( vUv * 2.0 - 1.0, depth * 2.0 - 1.0, 1.0 );
          v.xyz /= v.w;
          float reach = min( length( v.xyz ), 24.0 );
          vec3 from = inverseView[3].xyz;
          vec3 dir = normalize( mat3( inverseView ) * v.xyz );
          // Dust throws light mostly onward, so beams are brightest when they come toward the camera.
          float c = dot( dir, -sunTravel );
          float phase = 0.6 + 0.6 * pow( clamp( 0.5 + 0.5 * c, 0.0, 1.0 ), 3.0 );
          float jitter = fract( 52.9829189 * fract( dot( floor( gl_FragCoord.xy ), vec2( 0.06711056, 0.00583715 ) ) ) );
          float dt = reach / float( STEPS );
          vec3 sum = vec3( 0.0 );
          for ( int i = 0; i < STEPS; i++ ) {
            vec3 p = from + dir * dt * ( float( i ) + jitter );
            float smoke = 0.55 + 0.9 * drift( p * vec3( 0.9, 1.3, 0.9 ) + vec3( time * 0.05, -time * 0.03, time * 0.04 ) );
            // The air under the roof lights is brighter than the air at the floor.
            sum += ( sunColor * sunAt( p ) * beam * phase + airColor * air * ( 0.35 + 0.35 * clamp( p.y, 0.0, 5.0 ) ) ) * smoke * dt;
          }
          float linear = near * far / ( far - depth * ( far - near ) );
          gl_FragColor = vec4( sum, linear );
        }`,
    });
    this.combine = new THREE.ShaderMaterial({
      depthTest: false, depthWrite: false,
      uniforms: { tDiffuse: { value: null }, tDepth: { value: null }, tHaze: { value: null }, texel: { value: new THREE.Vector2() }, near: { value: 0.1 }, far: { value: 100 } },
      vertexShader,
      fragmentShader: /* glsl */ `
        uniform sampler2D tDiffuse; uniform sampler2D tDepth; uniform sampler2D tHaze; uniform vec2 texel; uniform float near; uniform float far;
        varying vec2 vUv;
        void main() {
          vec3 c = texture2D( tDiffuse, vUv ).rgb;
          // Comparisons with NaN are always false, so this passes only finite, non-negative values.
          bvec3 ok = bvec3( c.r >= 0.0 && c.r < 1e4, c.g >= 0.0 && c.g < 1e4, c.b >= 0.0 && c.b < 1e4 );
          c = min( vec3( ok.r ? c.r : 0.0, ok.g ? c.g : 0.0, ok.b ? c.b : 0.0 ), vec3( 48.0 ) );
          float depth = texture2D( tDepth, vUv ).x;
          float here = near * far / ( far - depth * ( far - near ) );
          vec3 sum = vec3( 0.0 ); float total = 1e-4;
          for ( int x = -1; x <= 1; x++ ) for ( int y = -1; y <= 1; y++ ) {
            vec4 h = texture2D( tHaze, vUv + vec2( float( x ), float( y ) ) * texel * 1.25 );
            float w = 1.0 / ( 1.0 + 9.0 * abs( h.a - here ) / max( here * 0.12, 0.05 ) );
            sum += h.rgb * w; total += w;
          }
          vec3 haze = sum / total;
          gl_FragColor = vec4( c * exp( -0.011 * min( here, 24.0 ) ) + clamp( haze, 0.0, 20.0 ), 1.0 );
        }`,
    });
  }

  setSize(width: number, height: number) {
    // Haze is soft, so its cost need not grow with the screen: at most about 500 lines, whatever the display.
    const scale = Math.min(0.5, 500 / height);
    const w = Math.max(1, Math.ceil(width * scale)), h = Math.max(1, Math.ceil(height * scale));
    this.half.setSize(w, h);
    this.combine.uniforms.texel.value.set(1 / w, 1 / h);
  }

  render(renderer: THREE.WebGLRenderer, writeBuffer: THREE.WebGLRenderTarget, readBuffer: THREE.WebGLRenderTarget) {
    const m = this.march.uniforms, c = this.combine.uniforms;
    m.tDepth.value = c.tDepth.value = readBuffer.depthTexture;
    m.inverseView.value.copy(this.camera.matrixWorld);
    m.inverseProjection.value.copy(this.camera.projectionMatrixInverse);
    m.near.value = c.near.value = this.camera.near;
    m.far.value = c.far.value = this.camera.far;
    this.quad.material = this.march;
    renderer.setRenderTarget(this.half);
    this.quad.render(renderer);
    c.tDiffuse.value = readBuffer.texture;
    c.tHaze.value = this.half.texture;
    this.quad.material = this.combine;
    renderer.setRenderTarget(this.renderToScreen ? null : writeBuffer);
    this.quad.render(renderer);
  }

  dispose() {
    this.half.dispose();
    this.march.dispose();
    this.combine.dispose();
    this.quad.dispose();
  }
}
