/* ============================================================================
   The anime look, shared by the 3D pages.

   - celShading(THREE): every MeshToonMaterial gets one hard edge between light and shade, for
     its own shape and for shadows cast on it. Call it before the first material compiles. The
     colour of the shade comes from the lights: a warm sun over a violet-blue ambient.
   - createInkPass(): ink lines round every shape, found in the depth buffer, plus the colour grade.
   - createAnimeSky(): a painted sky: deep blue, towering cumulus with lit tops and violet bases.
   - createPetals(): cherry blossom drifting round the camera.
   - sakura(): recolours a leafy tree model into a cherry tree in bloom.

   Render-only: nothing here changes what the game does. ?art=classic turns it all off.
   ============================================================================ */
import { Pass, FullScreenQuad } from 'three/addons/postprocessing/Pass.js';

export const ANIME = typeof location === 'undefined' || new URLSearchParams(location.search).get('art') !== 'classic';

export function celShading(THREE) {
  const C = THREE.ShaderChunk, swap = (chunk, from, to) => {
    if (!C[chunk].includes(from)) { console.warn(`anime.js: ${chunk} changed, cel shading is partly off`); return; }
    C[chunk] = C[chunk].replace(from, to);
  };
  swap('lights_toon_pars_fragment', 'getGradientIrradiance( geometryNormal, directLight.direction ) * directLight.color',
    'smoothstep( 0.02, 0.09, dot( geometryNormal, directLight.direction ) ) * directLight.color');
  // a cast shadow's soft rim is pulled in to a crisp edge (toon materials only)
  swap('lights_fragment_begin', 'getShadow( directionalShadowMap[ i ], directionalLightShadow.shadowMapSize, directionalLightShadow.shadowBias, directionalLightShadow.shadowRadius, vDirectionalShadowCoord[ i ] )',
    `
    #ifdef TOON
      smoothstep( 0.36, 0.64, getShadow( directionalShadowMap[ i ], directionalLightShadow.shadowMapSize, directionalLightShadow.shadowBias, directionalLightShadow.shadowRadius, vDirectionalShadowCoord[ i ] ) )
    #else
      getShadow( directionalShadowMap[ i ], directionalLightShadow.shadowMapSize, directionalLightShadow.shadowBias, directionalLightShadow.shadowRadius, vDirectionalShadowCoord[ i ] )
    #endif
    `);
}

const QUAD = 'varying vec2 vUv; void main() { vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }';

/** Reads the composer's colour and depth; add it right after the RenderPass. `line` 0..1 is the ink's strength. */
export function createInkPass(THREE, camera, { line = 1, saturation = 1.16 } = {}) {
  const mat = new THREE.ShaderMaterial({
    uniforms: { tColor: { value: null }, tDepth: { value: null }, uPx: { value: new THREE.Vector2() }, uNF: { value: new THREE.Vector2() }, uPersp: { value: 1 }, uLine: { value: line }, uSat: { value: saturation } },
    vertexShader: QUAD, depthTest: false, depthWrite: false,
    fragmentShader: `
      uniform sampler2D tColor, tDepth; uniform vec2 uPx, uNF; uniform float uPersp, uLine, uSat; varying vec2 vUv;
      // 1 / distance: a flat surface is a straight ramp in this, so its second difference is zero at any slant
      float iz(vec2 o) { float d = texture2D(tDepth, vUv + o * uPx).x; return (uNF.y - (uNF.y - uNF.x) * d) / (uNF.x * uNF.y); }
      void main() {
        vec4 src = texture2D(tColor, vUv);
        vec3 c = src.rgb;
        float m = iz(vec2(0.0)), l = iz(vec2(-1.0, 0.0)), r = iz(vec2(1.0, 0.0)), u = iz(vec2(0.0, 1.0)), d = iz(vec2(0.0, -1.0));
        float z = 1.0 / max(m, 1e-5);
        float bend = max(2.0 * m - l - r, 2.0 * m - u - d) / m;   // > 0 on the near side of an edge
        float hollow = max(l + r - 2.0 * m, u + d - 2.0 * m) / m;  // > 0 in an inside corner
        float shape = smoothstep(0.035, 0.075, bend) * (1.0 - smoothstep(45.0, 120.0, z));
        float fold = max(smoothstep(0.55, 1.1, bend / uPersp), 0.7 * smoothstep(0.6, 1.2, hollow / uPersp) * step(hollow, 0.035)) * (1.0 - smoothstep(10.0, 26.0, z));
        float ink = clamp(max(shape, fold * 0.6), 0.0, 1.0) * uLine * step(z, 200.0);
        c = mix(c, c * vec3(0.24, 0.16, 0.30) + vec3(0.006, 0.002, 0.014), ink * 0.86); // lines are a deep tone of what they outline, never flat black
        float y = dot(c, vec3(0.2126, 0.7152, 0.0722));
        c = max(mix(vec3(y), c, uSat), 0.0);
        c = mix(c, c * c * (3.0 - 2.0 * min(c, 1.0)), 0.16 * step(max(c.r, max(c.g, c.b)), 1.0));
        gl_FragColor = vec4(c, src.a);
      }`,
  });
  class InkPass extends Pass {
    constructor() { super(); this.quad = new FullScreenQuad(mat); this.material = mat; }
    render(renderer, write, read) {
      const w = read.width, h = read.height;
      mat.uniforms.tColor.value = read.texture;
      mat.uniforms.tDepth.value = read.depthTexture;
      const px = Math.max(1, h / 820); // about one line width at 1080p, thicker on denser screens
      mat.uniforms.uPx.value.set(px / w, px / h);
      mat.uniforms.uNF.value.set(camera.near, camera.far);
      mat.uniforms.uPersp.value = 2 * Math.tan(camera.fov * Math.PI / 360) * px / h;
      renderer.setRenderTarget(this.renderToScreen ? null : write);
      this.quad.render(renderer);
    }
    dispose() { mat.dispose(); this.quad.dispose(); }
  }
  return new InkPass();
}

/** A sky dome that follows the camera. The clouds are painted once into a texture, then only tinted. */
export function createAnimeSky(THREE, renderer, { size = 4096 } = {}) {
  const rt = new THREE.WebGLRenderTarget(size, size / 2, { depthBuffer: false, wrapS: THREE.RepeatWrapping, generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter });
  const paint = new THREE.ShaderMaterial({
    vertexShader: QUAD, depthTest: false, depthWrite: false,
    fragmentShader: `
      varying vec2 vUv;
      vec3 h3(vec3 p) { p = vec3(dot(p, vec3(127.1, 311.7, 74.7)), dot(p, vec3(269.5, 183.3, 246.1)), dot(p, vec3(113.5, 271.9, 124.6))); return fract(sin(p) * 43758.5453); }
      float vn(vec3 p) { vec3 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f); float r = 0.0;
        for (int k = 0; k < 8; k++) { vec3 o = vec3(float(k & 1), float((k >> 1) & 1), float((k >> 2) & 1)); vec3 w = mix(1.0 - f, f, o); r += h3(i + o).x * w.x * w.y * w.z; } return r; }
      float h1(float n) { return fract(sin(n * 91.345 + 7.13) * 47453.5453); }
      // One cumulus: a heap of balls on a flat base. The ball nearest the eye gives the shading.
      vec2 cumulus(vec2 p, float id, float size) {
        float top = -1.0, lit = 0.0;
        for (int k = 0; k < 30; k++) {
          float n = id * 57.0 + float(k), t = (float(k) + h1(n)) / 15.0 - 1.0;
          float peak = 0.45 + 0.55 * sin(3.0 + id * 2.7 + t * 2.6) * sin(id + t * 1.7 + 1.0);
          float hill = pow(max(1.0 - t * t, 0.0), 0.8) * (0.35 + 0.65 * abs(peak));
          float r = size * mix(0.13, 0.30, h1(n + 0.3)) * (1.0 - 0.55 * abs(t));
          vec2 c = vec2(t * size * 1.25, h1(n + 0.6) * hill * size * 0.95), q = (p - c) / r;
          float d = dot(q, q);
          if (d < 1.0) {
            float z = sqrt(1.0 - d), hgt = z * r + (1.0 - c.y / size) * size * 0.22 + h1(n + 0.9) * size * 0.08;
            if (hgt > top) { top = hgt; lit = dot(vec3(q, z), normalize(vec3(-0.55, 0.8, 0.35))) + 0.55 * (c.y + q.y * r) / size - 0.12; }
          }
        }
        return vec2(top, lit);
      }
      void main() {
        float a = vUv.x * 6.2831853, e = (vUv.y - 0.12) * 1.75;
        vec3 d = vec3(cos(a) * cos(e), sin(e), sin(a) * cos(e));
        // ragged edges, finer toward the rim
        vec2 rag = vec2(vn(d * 34.0) + 0.5 * vn(d * 80.0), vn(d * 34.0 + 50.0) + 0.5 * vn(d * 80.0 + 50.0)) - 0.75;
        float alpha = 0.0, lit = 0.0;
        for (int i = 0; i < 20; i++) {
          float id = float(i), up = step(12.0, id);                // twelve towers on the horizon, eight small ones above
          float size = mix(mix(0.17, 0.36, h1(id + 0.1)), mix(0.07, 0.13, h1(id + 0.1)), up);
          float at = (mix(id / 12.0, (id - 12.0) / 8.0, up) + 0.05 * h1(id + 0.2)) * 6.2831853, base = mix(0.03 + 0.05 * h1(id + 0.4), 0.4 + 0.28 * h1(id + 0.4), up);
          vec2 p = vec2((mod(a - at + 3.14159265, 6.2831853) - 3.14159265) * cos(e), e - base) + rag * size * 0.075;
          if (abs(p.x) > size * 1.7 || p.y < -size * 0.06 || p.y > size * 1.5) continue;
          vec2 c = cumulus(p, id + 1.0, size);
          if (c.x > 0.0) { alpha = 1.0; lit = c.y; }
        }
        lit = smoothstep(0.02, 0.09, lit) * 0.45 + smoothstep(0.42, 0.50, lit) * 0.55; // three flat tones
        float wisp = smoothstep(0.62, 0.86, vn(vec3(d.x * 3.0, d.y * 22.0, d.z * 3.0) + 20.0)) * smoothstep(0.3, 0.55, d.y) * 0.35;
        gl_FragColor = vec4(alpha, lit, wisp, 1.0);
      }`,
  });
  const quad = new FullScreenQuad(paint), was = renderer.getRenderTarget();
  renderer.setRenderTarget(rt); quad.render(renderer); renderer.setRenderTarget(was);
  quad.dispose(); paint.dispose();

  const u = { tCloud: { value: rt.texture }, uTop: { value: new THREE.Color('#1f6fe0') }, uLow: { value: new THREE.Color('#a8e4ff') }, uSunCol: { value: new THREE.Color('#fff2cc') },
    uSun: { value: new THREE.Vector3(0, 1, 0) }, uNight: { value: 0 }, uWet: { value: 0 }, uTurn: { value: 0 } };
  const dome = new THREE.Mesh(new THREE.SphereGeometry(360, 48, 32), new THREE.ShaderMaterial({
    uniforms: u, side: THREE.BackSide, depthWrite: false, depthTest: false, fog: false,
    vertexShader: 'varying vec3 vD; void main() { vD = position; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
    fragmentShader: `
      uniform sampler2D tCloud; uniform vec3 uTop, uLow, uSunCol, uSun; uniform float uNight, uWet, uTurn; varying vec3 vD;
      void main() {
        vec3 d = normalize(vD);
        float y = max(d.y, 0.0), s = max(dot(d, uSun), 0.0);
        vec3 c = mix(uLow, uTop, 1.0 - pow(1.0 - y, 2.6));
        c += uSunCol * (pow(s, 6.0) * 0.06 + pow(s, 48.0) * 0.22) * (1.0 - uWet) * (1.0 - uNight * 0.7);
        float x = atan(d.z, d.x) / 6.2831853 + uTurn, e = asin(clamp(d.y, -1.0, 1.0)) / 1.75 + 0.12;
        vec4 k = textureGrad(tCloud, vec2(x, e), dFdx(d.xz) * 0.16, dFdy(d.xz) * 0.16); // no seam where the angle wraps
        vec3 bright = mix(vec3(0.9, 0.9, 0.89), uSunCol * 0.9, 0.3), shade = mix(uTop, vec3(0.62, 0.66, 0.92), 0.72);
        vec3 cl = mix(mix(shade, uLow, 0.25), bright, k.g);
        cl += uSunCol * pow(s, 10.0) * 0.08;
        cl = mix(cl, mix(uTop, uLow, 0.4 + 0.5 * k.g) * 1.25, uNight * 0.9);
        cl = mix(cl, vec3(dot(cl, vec3(0.33))) * vec3(0.72, 0.76, 0.86), uWet * 0.8);
        c = mix(c, cl, k.r * smoothstep(-0.02, 0.05, d.y) * (1.0 - 0.25 * smoothstep(0.12, 0.0, d.y)));
        c = mix(c, bright, k.b * (1.0 - uNight) * (1.0 - k.r) * 0.6);
        gl_FragColor = vec4(c, 1.0);
        #include <colorspace_fragment>
      }`,
  }));
  dome.frustumCulled = false; dome.renderOrder = -100;
  return { dome, uniforms: u, dispose() { rt.dispose(); dome.geometry.dispose(); dome.material.dispose(); } };
}

/** Petals falling in a box that rides with the camera: one draw call, moved entirely by the GPU. */
export function createPetals(THREE, { count = 160, color = '#ffc2dc' } = {}) {
  const g = new THREE.InstancedBufferGeometry(), seed = new Float32Array(count * 4);
  for (let i = 0; i < seed.length; i++) seed[i] = Math.random();
  g.setAttribute('position', new THREE.Float32BufferAttribute([0, -1, 0, 0.6, 0, 0.12, 0, 1, 0, -0.6, 0, 0.12], 3));
  g.setIndex([0, 1, 2, 0, 2, 3]);
  g.setAttribute('seed', new THREE.InstancedBufferAttribute(seed, 4));
  g.instanceCount = count;
  const u = { uTime: { value: 0 }, uAt: { value: new THREE.Vector3() }, uCol: { value: new THREE.Color(color) }, uK: { value: 1 } };
  const mesh = new THREE.Mesh(g, new THREE.ShaderMaterial({ uniforms: u, side: THREE.DoubleSide,
    vertexShader: `attribute vec4 seed; uniform float uTime; uniform vec3 uAt; varying float vK;
      void main() {
        vec3 box = vec3(34.0, 11.0, 34.0);
        vec3 p = seed.xyz * box + vec3(uTime * (0.7 + seed.w * 0.6) + sin(uTime * 0.8 + seed.x * 40.0) * 0.8, -uTime * (0.55 + seed.w * 0.5), sin(uTime * 0.6 + seed.y * 40.0) * 0.9);
        vec3 at = vec3(uAt.x - 17.0, 0.0, uAt.z - 17.0);
        p = at + mod(p - at, box);
        float a = uTime * (1.5 + seed.w * 2.0) + seed.z * 6.3, b = seed.x * 6.3 + uTime * 0.9;
        vec3 v = position * (0.05 + seed.w * 0.035);
        v.yz = mat2(cos(a), -sin(a), sin(a), cos(a)) * v.yz;
        v.xz = mat2(cos(b), -sin(b), sin(b), cos(b)) * v.xz;
        vK = 0.86 + 0.14 * sin(a);
        gl_Position = projectionMatrix * viewMatrix * vec4(p + v, 1.0);
      }`,
    fragmentShader: `uniform vec3 uCol; uniform float uK; varying float vK; void main() { gl_FragColor = vec4(uCol * vK * uK, 1.0); }` }));
  mesh.frustumCulled = false;
  return { mesh, uniforms: u };
}

/** A copy of a leafy tree's geometry with its greens turned to blossom; the trunk keeps its colour. */
export function sakura(THREE, geo) {
  const g = geo.clone(), src = geo.attributes.color, n = src.count, out = new Float32Array(n * 3), lo = new THREE.Color('#e0709f'), hi = new THREE.Color('#ffd3e4'), c = new THREE.Color();
  let top = 0;
  for (let i = 0; i < n; i++) if (src.getY(i) > src.getX(i)) top = Math.max(top, src.getY(i));
  for (let i = 0; i < n; i++) {
    const r = src.getX(i), gr = src.getY(i), b = src.getZ(i);
    if (gr > r * 1.02) c.copy(lo).lerp(hi, Math.min(1, Math.pow(gr / top, 0.8))); else c.setRGB(r, gr, b);
    out.set([c.r, c.g, c.b], i * 3);
  }
  g.setAttribute('color', new THREE.BufferAttribute(out, 3));
  return g;
}

/** Baked building textures come out dark and dirty next to flat cel colour: lift and clean them up. */
export function animeTexture(mat) {
  mat.onBeforeCompile = (sh) => {
    sh.fragmentShader = sh.fragmentShader.replace('#include <map_fragment>', `#include <map_fragment>
      { vec3 k = diffuseColor.rgb; float l = dot(k, vec3(0.2126, 0.7152, 0.0722)); k = pow(max(mix(vec3(l), k, 1.12), 0.0), vec3(0.74)); diffuseColor.rgb = k * 1.02; }`)
      .replace('#include <lights_fragment_end>', '#include <lights_fragment_end>\n reflectedLight.indirectDiffuse *= vec3(1.38, 1.2, 1.02);'); // shaded plaster stays plaster, not blue
  };
  mat.customProgramCacheKey = () => 'anime-texture';
  return mat;
}
