// ミニカーの3D表示。アプリと同じモデル（retro-car.toymesh）を WebGL で描く。外部ライブラリは使わない。
// 対応していないブラウザでは何もせず、HTML にある画像をそのまま見せる。

const PAINTS = {
  mint: { body: [0.55, 0.79, 0.68], roof: [0.95, 0.92, 0.83], wheel: [0.95, 0.92, 0.83], seat: [0.62, 0.35, 0.19] },
  red: { body: [0.70, 0.09, 0.10], roof: [0.95, 0.92, 0.83], wheel: [0.95, 0.92, 0.83], seat: [0.80, 0.60, 0.40] },
  sky: { body: [0.50, 0.74, 0.92], roof: [0.97, 0.96, 0.93], wheel: [0.97, 0.96, 0.93], seat: [0.16, 0.21, 0.38] },
  cream: { body: [0.98, 0.88, 0.55], roof: [0.98, 0.96, 0.90], wheel: [0.86, 0.74, 0.50], seat: [0.45, 0.10, 0.14], gold: true },
};

// 素材名 → [色, 粗さ, 金属, つや]。値はアプリの RetroCarToy と同じ考え方
function materials(p) {
  const chrome = p.gold ? [0.90, 0.78, 0.55] : [0.93, 0.93, 0.95];
  return {
    paint: [p.body, 0.32, p.gold ? 0.3 : 0.1, 1], roof: [p.roof, 0.3, 0, 1],
    accent: p.gold ? [p.wheel, 0.16, 1, 0] : [p.wheel, 0.32, 0, 0.8],
    seat: [p.seat, 0.5, 0, 0.3], trim: [p.seat, 0.55, 0, 0.2], seat_roll: [[0.94, 0.89, 0.79], 0.45, 0, 0.3],
    chrome: [chrome, 0.12, 1, 0], mirror: [[0.86, 0.89, 0.93], 0.04, 1, 0], seal: [[0.05, 0.05, 0.055], 0.6, 0, 0],
    black: [[0.05, 0.05, 0.055], 0.45, 0, 0], under: [[0.11, 0.11, 0.12], 0.8, 0, 0], carpet: [[0.25, 0.19, 0.16], 0.95, 0, 0],
    dash_pad: [[0.17, 0.13, 0.11], 0.55, 0, 0], headliner: [[0.93, 0.90, 0.83], 0.85, 0, 0], gauge: [[0.97, 0.95, 0.89], 0.35, 0, 0],
    needle: [[0.88, 0.18, 0.12], 0.4, 0, 0], knob: [[0.95, 0.92, 0.84], 0.25, 0, 0.7], tire: [[0.06, 0.06, 0.065], 0.82, 0, 0],
    whitewall: [[0.94, 0.94, 0.92], 0.6, 0, 0], engine: [[0.36, 0.37, 0.40], 0.42, 0.75, 0], valve: [[0.82, 0.14, 0.11], 0.3, 0, 0.8],
    reservoir: [[0.93, 0.92, 0.87], 0.35, 0, 0], toolbox: [[0.84, 0.20, 0.13], 0.35, 0.2, 0.7], tail: [[0.74, 0.05, 0.06], 0.12, 0, 1],
    amber: [[0.98, 0.56, 0.12], 0.12, 0, 1], plate: [[1, 1, 1], 0.4, 0, 0.4], bulb: [[0.96, 0.94, 0.88], 0.2, 0, 0],
    reflector: [[0.95, 0.95, 0.96], 0.08, 1, 0], glass: [[0.16, 0.22, 0.25], 0.04, 0, 1, 0.42], lens: [[0.96, 0.97, 0.99], 0.06, 0, 1, 0.35],
  };
}

const VERT = `attribute vec3 aPos; attribute vec3 aNor; attribute vec2 aUV;
uniform mat4 uProj, uModel; varying vec3 vPos, vNor; varying vec2 vUV;
void main(){ vec4 p = uModel * vec4(aPos, 1.0); vPos = p.xyz; vNor = mat3(uModel) * aNor; vUV = aUV; gl_Position = uProj * p; }`;

// 写真スタジオのような明るい部屋を式で作り、映り込みと拡散光に使う
const FRAG = `precision highp float;
varying vec3 vPos, vNor; varying vec2 vUV;
uniform vec3 uColor, uEye; uniform vec4 uSurf; uniform float uAlpha, uGlow; uniform sampler2D uTex; uniform float uUseTex;
float box(vec3 d, vec3 c, float size, float soft){ return smoothstep(size - soft, size + soft, dot(d, c)); }
vec3 room(vec3 d, float r){
  float s = 0.04 + r * 0.5;
  vec3 c = mix(vec3(0.42, 0.38, 0.40), vec3(0.80, 0.83, 0.88), smoothstep(-0.25 - s, 0.35 + s, d.y));
  c = mix(c, vec3(0.30, 0.28, 0.32), smoothstep(0.02 + s, -0.5 - s, d.y));
  float k = 1.0 / (1.0 + r * 3.0);
  c += vec3(1.55, 1.50, 1.42) * box(d, normalize(vec3(0.35, 1.0, 0.45)), 0.86, s) * k;
  c += vec3(0.70, 0.76, 0.86) * box(d, normalize(vec3(-0.9, 0.55, 0.3)), 0.90, s) * k;
  c += vec3(0.60, 0.55, 0.50) * box(d, normalize(vec3(0.95, 0.35, -0.2)), 0.93, s) * k;
  return c;
}
vec3 toLin(vec3 c){ return pow(c, vec3(2.2)); }
void main(){
  vec3 N = normalize(vNor), V = normalize(uEye - vPos);
  if (dot(N, V) < 0.0) N = -N;
  vec3 base = toLin(uColor);
  if (uUseTex > 0.5) base *= toLin(texture2D(uTex, vUV).rgb);
  float rough = uSurf.x, metal = uSurf.y, coat = uSurf.z, nv = max(dot(N, V), 0.0);
  vec3 L = normalize(vec3(0.45, 1.0, 0.55));
  float sun = max(dot(N, L), 0.0);
  float ground = mix(0.55, 1.0, smoothstep(0.0, 0.55, vPos.y + 0.12));
  vec3 amb = mix(vec3(0.36, 0.33, 0.36), vec3(0.74, 0.76, 0.80), N.y * 0.5 + 0.5) * ground;
  vec3 diff = base * (1.0 - metal) * (amb + vec3(0.62, 0.59, 0.55) * sun);
  vec3 R = reflect(-V, N), H = normalize(L + V);
  vec3 f0 = mix(vec3(0.04), base, metal);
  vec3 F = f0 + (max(vec3(1.0 - rough), f0) - f0) * pow(1.0 - nv, 5.0);
  vec3 spec = room(R, rough) * F * ground;
  float a = max(rough * rough, 0.004), nh = max(dot(N, H), 0.0);
  float D = a * a / (3.14159 * pow(nh * nh * (a * a - 1.0) + 1.0, 2.0));
  spec += F * min(D * 0.12, 1.6) * sun;
  float Fc = (0.04 + 0.96 * pow(1.0 - nv, 5.0)) * coat;
  vec3 c = (diff + spec) * (1.0 - Fc) + room(R, 0.05) * Fc * ground;
  c += coat * min(pow(nh, 700.0) * 1.2, 1.0) * sun;
  c += vec3(1.0, 0.86, 0.56) * uGlow;
  c = c * (1.0 + c / 6.0) / (1.0 + c * 0.45) * 1.12;
  gl_FragColor = vec4(pow(clamp(c, 0.0, 1.0), vec3(1.0 / 2.2)), min(uAlpha + Fc * 0.5 + uGlow * 0.4, 1.0));
}`;

const SHADOW_FRAG = `precision mediump float; varying vec2 vUV; uniform vec3 uColor; uniform float uAlpha;
void main(){ float d = length(vUV); float a = smoothstep(1.0, 0.15, d); gl_FragColor = vec4(uColor, a * a * uAlpha); }`;

// ---- モデルの読み込み（形式はアプリの ToyMeshPackage と同じ） ----

async function loadModel(url) {
  const res = await fetch(url);
  if (!res.ok) throw new Error(`model ${res.status}`);
  const buf = await new Response(res.body.pipeThrough(new DecompressionStream('deflate-raw'))).arrayBuffer();
  const view = new DataView(buf), text = new TextDecoder();
  let o = 0;
  const u32 = () => { const v = view.getUint32(o, true); o += 4; return v; };
  const f3 = () => { const v = [view.getFloat32(o, true), view.getFloat32(o + 4, true), view.getFloat32(o + 8, true)]; o += 12; return v; };
  const str = () => { const n = view.getUint16(o, true); const s = text.decode(new Uint8Array(buf, o + 2, n)); o += 2 + n; return s; };
  const copy = (Type, n) => { const size = n * Type.BYTES_PER_ELEMENT; const a = new Type(buf.slice(o, o + size)); o += size; return a; };
  if (u32() !== 0x4d594f54 || u32() !== 1) throw new Error('unknown model format');
  // Blender の座標（z が上）→ 画面の座標（y が上）
  const pivots = {};
  for (let n = u32(); n > 0; n--) { const name = str(), p = f3(); pivots[name] = [p[0], p[2], -p[1]]; }
  const batches = new Map();
  for (let n = u32(); n > 0; n--) {
    str();
    const group = str(), material = str(), lo = f3(), hi = f3();
    const vertices = u32(), count = u32(), wide = view.getUint8(o++) !== 0;
    const q = copy(Uint16Array, vertices * 3), m = copy(Int16Array, vertices * 3), index = copy(wide ? Uint32Array : Uint16Array, count);
    if (material === 'collision') continue;
    const data = new Float32Array(vertices * 8);
    for (let i = 0; i < vertices; i++) {
      const p = [0, 1, 2].map((k) => lo[k] + q[i * 3 + k] * (hi[k] - lo[k]) / 65535);
      data.set([p[0], p[2], -p[1], m[i * 3] / 32767, m[i * 3 + 2] / 32767, -m[i * 3 + 1] / 32767], i * 8);
      if (material === 'plate') {
        const u = (p[1] - lo[1]) / (hi[1] - lo[1]);
        data[i * 8 + 6] = lo[0] > 0 ? u : 1 - u;
        data[i * 8 + 7] = 1 - (p[2] - lo[2]) / (hi[2] - lo[2]);
      }
    }
    const key = `${group}/${material}`;
    if (!batches.has(key)) batches.set(key, { group, material, parts: [] });
    batches.get(key).parts.push({ data, index });
  }
  return { pivots, batches: [...batches.values()] };
}

// ---- 行列（列優先） ----

function mul(a, b) {
  const r = new Float32Array(16);
  for (let c = 0; c < 4; c++) for (let i = 0; i < 4; i++) for (let k = 0; k < 4; k++) r[c * 4 + i] += a[k * 4 + i] * b[c * 4 + k];
  return r;
}
const move = (x, y, z) => new Float32Array([1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, x, y, z, 1]);
const turnY = (a) => { const c = Math.cos(a), s = Math.sin(a); return new Float32Array([c, 0, -s, 0, 0, 1, 0, 0, s, 0, c, 0, 0, 0, 0, 1]); };
const turnZ = (a) => { const c = Math.cos(a), s = Math.sin(a); return new Float32Array([c, s, 0, 0, -s, c, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]); };

function plateImage() {
  const c = document.createElement('canvas');
  c.width = 512; c.height = 160;
  const g = c.getContext('2d');
  g.fillStyle = '#f7f7f0'; g.fillRect(0, 0, 512, 160);
  g.strokeStyle = g.fillStyle = '#295c4d'; g.lineWidth = 7;
  g.strokeRect(14, 14, 484, 132);
  g.font = '800 78px "Hiragino Maru Gothic ProN", "Hiragino Sans", "Noto Sans JP", sans-serif';
  g.textAlign = 'center'; g.textBaseline = 'middle';
  g.fillText('かんじ日和', 256, 84, 440);
  return c;
}

export async function mountCar(root) {
  const canvas = root.querySelector('canvas');
  const gl = canvas.getContext('webgl', { antialias: true, alpha: true, premultipliedAlpha: false });
  if (!gl || typeof DecompressionStream === 'undefined' || !gl.getExtension('OES_element_index_uint')) return false;

  const program = (vs, fs) => {
    const p = gl.createProgram();
    [[gl.VERTEX_SHADER, vs], [gl.FRAGMENT_SHADER, fs]].forEach(([type, src]) => {
      const s = gl.createShader(type);
      gl.shaderSource(s, src); gl.compileShader(s);
      if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s));
      gl.attachShader(p, s);
    });
    ['aPos', 'aNor', 'aUV'].forEach((n, i) => gl.bindAttribLocation(p, i, n));
    gl.linkProgram(p);
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p));
    const u = {};
    for (let i = 0, n = gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS); i < n; i++) {
      const name = gl.getActiveUniform(p, i).name; u[name] = gl.getUniformLocation(p, name);
    }
    return { p, u };
  };
  const main = program(VERT, FRAG), shade = program(VERT, SHADOW_FRAG);
  const model = await loadModel(root.dataset.model);

  const upload = (data, index) => {
    const v = gl.createBuffer(), e = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, v); gl.bufferData(gl.ARRAY_BUFFER, data, gl.STATIC_DRAW);
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, e); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, index, gl.STATIC_DRAW);
    return { v, e, count: index.length };
  };
  for (const b of model.batches) {
    const data = new Float32Array(b.parts.reduce((n, p) => n + p.data.length, 0));
    const index = new Uint32Array(b.parts.reduce((n, p) => n + p.index.length, 0));
    let d = 0, i = 0;
    for (const p of b.parts) {
      const base = d / 8;
      data.set(p.data, d); d += p.data.length;
      for (const k of p.index) index[i++] = k + base;
    }
    b.mesh = upload(data, index);
    delete b.parts;
  }
  const floor = upload(new Float32Array([[-1, -1], [1, -1], [1, 1], [-1, 1]].flatMap(([x, z]) => [x * 2.5, 0, z * 1.55, 0, 1, 0, x, z])), new Uint32Array([0, 1, 2, 0, 2, 3]));
  const tex = gl.createTexture();
  gl.bindTexture(gl.TEXTURE_2D, tex);
  gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, plateImage());
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);

  // ---- 状態 ----
  const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const state = { yaw: -0.95, pitch: 0.36, spin: calm ? 0 : 0.22, open: 0, openTo: 0, light: 0, lightTo: 0, wheel: 0, visible: true, dragging: false };
  let mats = materials(PAINTS.mint), frame = 0, last = 0;

  const bind = (mesh) => {
    gl.bindBuffer(gl.ARRAY_BUFFER, mesh.v); gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, mesh.e);
    [[0, 3, 0], [1, 3, 12], [2, 2, 24]].forEach(([loc, size, off]) => { gl.enableVertexAttribArray(loc); gl.vertexAttribPointer(loc, size, gl.FLOAT, false, 32, off); });
  };

  // グループごとの置き場所。ドア・ボンネット・トランクはヒンジで開き、タイヤは同じ形を4か所に置く
  const places = (group) => {
    const at = (name) => move(...(model.pivots[name] || [0, 0, 0]));
    // 頂点は車全体の座標なので、支点を原点に移してから回して戻す
    const hinge = (turn) => { const [x, y, z] = model.pivots[group]; return [mul(mul(move(x, y, z), turn), move(-x, -y, -z))]; };
    const k = state.open;
    switch (group) {
      case 'door_L': return hinge(turnY(-1.1 * k));
      case 'door_R': return hinge(turnY(1.1 * k));
      case 'hood': return hinge(turnZ(0.8 * k));
      case 'trunk': return hinge(turnZ(-1.0 * k));
      case 'wheel': return ['wheel_FL', 'wheel_RL', 'wheel_FR', 'wheel_RR'].map((w) => {
        const m = mul(at(w), turnZ(-state.wheel));
        return w.endsWith('R') ? mul(m, turnY(Math.PI)) : m;
      });
      default: return [move(0, 0, 0)];
    }
  };

  function draw() {
    const dpr = Math.min(devicePixelRatio || 1, 2);
    const w = Math.round(canvas.clientWidth * dpr), h = Math.round(canvas.clientHeight * dpr);
    if (!w || !h) return;
    if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
    gl.viewport(0, 0, w, h);
    gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);

    // 縦長の画面では離れて、車の全長がいつも入るようにする
    const fov = 0.5, aspect = w / h, f = 1 / Math.tan(fov / 2);
    const dist = Math.max(2.3 / (Math.tan(fov / 2) * aspect), 1.75 / Math.tan(fov / 2));
    const target = [0, 0.55, 0], cp = Math.cos(state.pitch), sp = Math.sin(state.pitch);
    const eye = [0, target[1] + dist * sp, dist * cp];
    const near = 1, far = dist + 8;
    const proj = new Float32Array([f / aspect, 0, 0, 0, 0, f, 0, 0, 0, 0, (far + near) / (near - far), -1, 0, 0, 2 * far * near / (near - far), 0]);
    const viewM = new Float32Array([1, 0, 0, 0, 0, cp, sp, 0, 0, -sp, cp, 0, 0, 0, 0, 1]);
    const vp = mul(mul(proj, viewM), move(-eye[0], -eye[1], -eye[2]));
    const world = turnY(state.yaw);

    gl.enable(gl.BLEND);
    gl.blendFuncSeparate(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA, gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
    gl.useProgram(shade.p); gl.disable(gl.DEPTH_TEST);
    gl.uniformMatrix4fv(shade.u.uProj, false, vp); gl.uniformMatrix4fv(shade.u.uModel, false, world);
    gl.uniform3f(shade.u.uColor, 0.36, 0.22, 0.06); gl.uniform1f(shade.u.uAlpha, 0.62);
    bind(floor); gl.drawElements(gl.TRIANGLES, floor.count, gl.UNSIGNED_INT, 0);

    gl.useProgram(main.p); gl.enable(gl.DEPTH_TEST);
    gl.uniformMatrix4fv(main.u.uProj, false, vp); gl.uniform3fv(main.u.uEye, eye);
    const pass = (transparent) => {
      gl.depthMask(!transparent);
      for (const b of model.batches) {
        const m = mats[b.material] || mats.paint;
        if ((m[4] !== undefined) !== transparent) continue;
        bind(b.mesh);
        gl.uniform3fv(main.u.uColor, m[0]); gl.uniform4f(main.u.uSurf, m[1], m[2], m[3], 0);
        gl.uniform1f(main.u.uAlpha, m[4] ?? 1); gl.uniform1f(main.u.uUseTex, b.material === 'plate' ? 1 : 0);
        const glow = b.group.startsWith('lamp_') ? { lens: 0.9, bulb: 2, reflector: 0.7 }[b.material] || 0 : 0;
        gl.uniform1f(main.u.uGlow, glow * state.light);
        for (const place of places(b.group)) {
          gl.uniformMatrix4fv(main.u.uModel, false, mul(world, place));
          gl.drawElements(gl.TRIANGLES, b.mesh.count, gl.UNSIGNED_INT, 0);
        }
      }
      gl.depthMask(true);
    };
    pass(false); pass(true);
  }

  function tick(now) {
    frame = 0;
    const dt = Math.min((now - last) / 1000, 0.05); last = now;
    const ease = calm ? 1 : 1 - Math.exp(-dt * 7);
    state.open += (state.openTo - state.open) * ease;
    state.light += (state.lightTo - state.light) * ease;
    if (!state.dragging) state.yaw += state.spin * dt;
    draw();
    const moving = Math.abs(state.openTo - state.open) > 0.001 || Math.abs(state.lightTo - state.light) > 0.001 || (state.spin && !state.dragging);
    if (moving) wake();
  }
  // 動いているあいだ・見えているあいだだけ描く
  function wake() {
    if (frame || !state.visible) return;
    if (performance.now() - last > 100) last = performance.now();
    frame = requestAnimationFrame(tick);
  }

  // ---- 操作 ----
  let px = 0, py = 0;
  canvas.addEventListener('pointerdown', (e) => { state.dragging = true; state.spin = 0; px = e.clientX; py = e.clientY; canvas.setPointerCapture(e.pointerId); });
  canvas.addEventListener('pointermove', (e) => {
    if (!state.dragging) return;
    state.yaw += (e.clientX - px) * 0.009;
    // 指の縦の動きはページのスクロールに使うので、上下の角度はマウス・ペンだけで変える
    if (e.pointerType !== 'touch') state.pitch = Math.min(1.1, Math.max(0.06, state.pitch + (e.clientY - py) * 0.006));
    px = e.clientX; py = e.clientY; wake();
  });
  const release = () => { state.dragging = false; };
  canvas.addEventListener('pointerup', release);
  canvas.addEventListener('pointercancel', release);
  canvas.addEventListener('keydown', (e) => {
    const step = { ArrowLeft: [-0.2, 0], ArrowRight: [0.2, 0], ArrowUp: [0, 0.1], ArrowDown: [0, -0.1] }[e.key];
    if (!step) return;
    e.preventDefault(); state.spin = 0;
    state.yaw += step[0]; state.pitch = Math.min(1.1, Math.max(0.06, state.pitch + step[1])); wake();
  });
  root.querySelectorAll('[data-paint]').forEach((input) => {
    const apply = () => { if (input.checked) { mats = materials(PAINTS[input.dataset.paint]); wake(); } };
    input.addEventListener('change', apply); apply();
  });
  const toggle = (name, key) => {
    const button = root.querySelector(`[data-action="${name}"]`);
    button.addEventListener('click', () => {
      state[key] = state[key] ? 0 : 1;
      button.setAttribute('aria-pressed', String(Boolean(state[key]))); wake();
    });
  };
  toggle('open', 'openTo'); toggle('light', 'lightTo');
  canvas.addEventListener('webglcontextlost', () => { root.classList.remove('is-ready'); state.visible = false; });
  new IntersectionObserver(([e]) => { state.visible = e.isIntersecting; wake(); }).observe(canvas);
  new ResizeObserver(wake).observe(canvas);
  root.classList.add('is-ready');
  draw(); wake();
  return true;
}
