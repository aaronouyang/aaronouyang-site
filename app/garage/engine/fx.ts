import * as THREE from "three";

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

/**
 * What baked light cannot show: the glare around a bare bulb, the haze a lamp throws its
 * cone through, and dust drifting in the air.
 */
export function createAtmosphere(lights: LightInfo[]): Atmosphere {
  const group = new THREE.Group();
  const disposables: { dispose(): void }[] = [];
  const glowTexture = radial([[0, 1], [0.12, 0.55], [0.4, 0.12], [1, 0]]);
  disposables.push(glowTexture);
  const flickers: { material: THREE.SpriteMaterial; base: number; phase: number }[] = [];

  const coneMaterial = new THREE.ShaderMaterial({
    uniforms: { tint: { value: new THREE.Color(1, 0.72, 0.42) }, strength: { value: 0.048 } },
    transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, side: THREE.DoubleSide,
    vertexShader: /* glsl */ `
      varying vec3 vNormal; varying vec3 vView; varying float vH; varying float vNear;
      void main() {
        vH = uv.y;
        vec4 mv = modelViewMatrix * vec4( position, 1.0 );
        vNormal = normalize( normalMatrix * normal );
        vView = normalize( -mv.xyz );
        // Haze right in front of the lens would fog the whole picture, so it thins out up close.
        vNear = smoothstep( 1.6, 5.5, length( mv.xyz ) );
        gl_Position = projectionMatrix * mv;
      }`,
    fragmentShader: /* glsl */ `
      uniform vec3 tint; uniform float strength;
      varying vec3 vNormal; varying vec3 vView; varying float vH; varying float vNear;
      void main() {
        // Brightest looking through the middle of the cone, fading to nothing at its silhouette and toward the floor.
        // Clamp first: at a multisampled edge these can be extrapolated just outside 0..1, and pow() of a
        // negative number is undefined. One such pixel is enough for bloom to smear into a black block.
        float facing = clamp( abs( dot( normalize( vNormal ), normalize( vView ) ) ), 0.0, 1.0 );
        float h = clamp( vH, 0.0, 1.0 );
        float body = pow( facing, 2.2 );
        float fall = smoothstep( 0.0, 0.25, h ) * pow( h, 1.6 );
        gl_FragColor = vec4( tint * strength * body * fall * vNear, 1.0 );
      }`,
  });
  disposables.push(coneMaterial);

  for (const light of lights) {
    const pendant = /^pendant_\d+$/.test(light.name);
    const work = light.name.startsWith("worklight");
    const lamp = light.name.includes("desklamp");
    if (!pendant && !work && !lamp) continue;
    const color = new THREE.Color().setRGB(...light.color);
    const material = new THREE.SpriteMaterial({
      map: glowTexture, color, blending: THREE.AdditiveBlending, depthWrite: false, transparent: true,
      opacity: pendant ? 0.8 : work ? 0.28 : 0.5,
    });
    const sprite = new THREE.Sprite(material);
    sprite.position.set(...light.position);
    if (pendant) sprite.position.y -= 0.16;
    sprite.scale.setScalar(pendant ? 1.4 : work ? 0.38 : 0.36);
    group.add(sprite);
    disposables.push(material);
    flickers.push({ material, base: material.opacity, phase: Math.random() * 40 });

    if (pendant) {
      // The cone of haze under the shade, from the lamp down to the floor.
      const height = light.position[1] - 0.05;
      const cone = new THREE.Mesh(new THREE.ConeGeometry(height * 0.95, height, 40, 1, true), coneMaterial);
      cone.position.set(light.position[0], light.position[1] - height / 2 - 0.1, light.position[2]);
      cone.renderOrder = 5;
      group.add(cone);
      disposables.push(cone.geometry);
    }
  }

  // Dust: a few hundred slow points, only bright where a lamp cone would catch them.
  const count = 420;
  const positions = new Float32Array(count * 3);
  const seeds = new Float32Array(count);
  for (let i = 0; i < count; i++) {
    positions[i * 3] = (Math.random() - 0.5) * 8.4;
    positions[i * 3 + 1] = 0.3 + Math.random() * 3.2;
    positions[i * 3 + 2] = -Math.random() * 11.5;
    seeds[i] = Math.random();
  }
  const dustGeometry = new THREE.BufferGeometry();
  dustGeometry.setAttribute("position", new THREE.BufferAttribute(positions, 3));
  dustGeometry.setAttribute("seed", new THREE.BufferAttribute(seeds, 1));
  const lampXZ = lights.filter((l) => /^pendant_\d+$/.test(l.name)).slice(0, 4).map((l) => new THREE.Vector3(l.position[0], l.position[1], l.position[2]));
  while (lampXZ.length < 4) lampXZ.push(new THREE.Vector3(0, -100, 0));
  const dustMaterial = new THREE.ShaderMaterial({
    uniforms: { time: { value: 0 }, lamps: { value: lampXZ }, pixelRatio: { value: Math.min(window.devicePixelRatio, 2) } },
    transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
    vertexShader: /* glsl */ `
      attribute float seed; uniform float time; uniform vec3 lamps[4]; uniform float pixelRatio;
      varying float vLit;
      void main() {
        vec3 p = position;
        p.x += sin( time * 0.07 + seed * 40.0 ) * 0.35;
        p.y += sin( time * 0.05 + seed * 91.0 ) * 0.25;
        p.z += cos( time * 0.06 + seed * 17.0 ) * 0.35;
        float lit = 0.0;
        for ( int i = 0; i < 4; i++ ) {
          float drop = lamps[i].y - p.y;
          float spread = length( p.xz - lamps[i].xz ) / max( drop * 0.9, 0.05 );
          lit = max( lit, step( 0.0, drop ) * ( 1.0 - smoothstep( 0.35, 1.0, spread ) ) );
        }
        vLit = lit * ( 0.4 + 0.6 * fract( seed * 7.3 ) );
        vec4 mv = modelViewMatrix * vec4( p, 1.0 );
        gl_Position = projectionMatrix * mv;
        gl_PointSize = pixelRatio * ( 1.2 + seed * 1.8 ) * 3.2 / max( -mv.z, 0.5 );
      }`,
    fragmentShader: /* glsl */ `
      varying float vLit;
      void main() {
        float d = length( gl_PointCoord - 0.5 ) * 2.0;
        float a = ( 1.0 - smoothstep( 0.0, 1.0, d ) ) * clamp( vLit, 0.0, 1.0 ) * 0.55;
        if ( a < 0.004 ) discard;
        gl_FragColor = vec4( vec3( 1.0, 0.82, 0.6 ) * a, 1.0 );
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
