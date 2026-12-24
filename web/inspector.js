'use strict';
const $ = id => document.getElementById(id);
const canvas = $('view'), stage = $('stage');
const gl = canvas.getContext('webgl2', { antialias: true });
const css = name => getComputedStyle(document.documentElement).getPropertyValue(name).trim();
const rgb = hex => [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16) / 255);
const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
let model = null, cam = null, frame = 0, move = null;

const program = (vs, fs) => {
  const p = gl.createProgram();
  for (const [type, src] of [[gl.VERTEX_SHADER, vs], [gl.FRAGMENT_SHADER, fs]]) {
    const s = gl.createShader(type); gl.shaderSource(s, '#version 300 es\nprecision highp float;\n' + src); gl.compileShader(s);
    if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s));
    gl.attachShader(p, s);
  }
  gl.bindAttribLocation(p, 0, 'pos'); gl.bindAttribLocation(p, 1, 'flag'); gl.linkProgram(p);
  const u = {}; for (let i = 0; i < gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS); i++) { const n = gl.getActiveUniform(p, i).name; u[n] = gl.getUniformLocation(p, n); }
  return { p, u };
};
let solid, line, buffers;
if (gl) {
  const vs = 'in vec3 pos;in float flag;uniform mat4 m;out vec3 w;flat out float f;void main(){w=pos;f=flag;gl_Position=m*vec4(pos,1.);}';
  solid = program(vs, `in vec3 w;flat in float f;uniform vec3 fault,eye;uniform float limit,bed,cut,ghost;out vec4 o;
    void main(){ if(w.z>cut)discard; vec3 n=normalize(cross(dFdx(w),dFdy(w))); if(dot(n,eye)<0.)n=-n;
    vec3 real=gl_FrontFacing?n:-n; vec3 c=gl_FrontFacing?vec3(.71,.75,.73):vec3(.86,.66,.42);
    if(limit<1.&&real.z<-limit&&w.z>bed)c=vec3(.95,.68,.13);
    if(f>1.5)c=vec3(.13,.55,.78);else if(f>.5)c=fault; float l=.42+.42*max(dot(n,normalize(eye+vec3(0,0,.9))),0.)+.2*max(dot(n,eye),0.);
    if(ghost>0.){ if(f<.5||f>1.5)discard; o=vec4(fault*ghost,ghost);}else o=vec4(c*l,1.); }`);
  line = program('in vec3 pos;uniform mat4 m;uniform vec2 shift;out float z;void main(){z=pos.z;gl_Position=m*vec4(pos,1.);gl_Position.xy+=shift;gl_Position.z-=.002;}',
    'in float z;uniform vec3 fault;uniform float cut;out vec4 o;void main(){if(z>cut)discard;o=vec4(fault,1.);}');
  buffers = { pos: gl.createBuffer(), flag: gl.createBuffer(), open: gl.createBuffer(), bed: gl.createBuffer() };
} else $('nogl').hidden = false;

const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
function axes() {
  const cp = Math.cos(cam.pitch), eye = [Math.cos(cam.yaw) * cp, Math.sin(cam.yaw) * cp, Math.sin(cam.pitch)];
  const right = [-Math.sin(cam.yaw), Math.cos(cam.yaw), 0]; return { eye, right, up: cross(eye, right) };
}
function draw() {
  frame = 0; if (!gl || !model) return;
  if (move) {
    const k = Math.min(1, (performance.now() - move.start) / move.time), e = 1 - (1 - k) ** 3;
    for (const key of ['yaw', 'pitch', 'zoom']) cam[key] = move.from[key] + (move.to[key] - move.from[key]) * e;
    cam.at = move.from.at.map((v, i) => v + (move.to.at[i] - v) * e);
    if (k === 1) move = null;
  }
  const dpr = Math.min(devicePixelRatio || 1, 2), w = Math.round(canvas.clientWidth * dpr), h = Math.round(canvas.clientHeight * dpr);
  if (!w || !h) return;
  if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
  const { eye, right, up } = axes(), r = model.radius, s = cam.zoom / r, ax = w > h ? h / w : 1, ay = w > h ? 1 : w / h, d = v => v[0] * cam.at[0] + v[1] * cam.at[1] + v[2] * cam.at[2];
  const depth = .3 / r;
  const m = new Float32Array([right[0] * s * ax, up[0] * s * ay, -eye[0] * depth, 0, right[1] * s * ax, up[1] * s * ay, -eye[1] * depth, 0, right[2] * s * ax, up[2] * s * ay, -eye[2] * depth, 0, -d(right) * s * ax, -d(up) * s * ay, d(eye) * depth, 1]);
  const back = rgb(css('--stage')), fault = rgb(css('--fault'));
  gl.viewport(0, 0, w, h); gl.clearColor(...back, 1); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT); gl.enable(gl.DEPTH_TEST);
  const cut = $('cut').checked ? model.low + model.height * $('cutAt').value / 100 : 1e30;
  gl.useProgram(solid.p); gl.uniformMatrix4fv(solid.u.m, false, m); gl.uniform3fv(solid.u.fault, fault); gl.uniform3fv(solid.u.eye, eye);
  gl.uniform1f(solid.u.limit, $('over').checked ? Math.sin($('angle').value * Math.PI / 180) : 2); gl.uniform1f(solid.u.bed, model.low + model.height * 1e-4); gl.uniform1f(solid.u.cut, cut); gl.uniform1f(solid.u.ghost, 0);
  gl.bindBuffer(gl.ARRAY_BUFFER, buffers.pos); gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 3, gl.FLOAT, false, 0, 0);
  gl.bindBuffer(gl.ARRAY_BUFFER, buffers.flag); gl.enableVertexAttribArray(1); gl.vertexAttribPointer(1, 1, gl.UNSIGNED_BYTE, false, 0, 0);
  gl.drawArrays(gl.TRIANGLES, 0, model.count * 3);
  if (model.flagged) { // faint second pass so faults behind other walls stay visible
    gl.disable(gl.DEPTH_TEST); gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA); gl.uniform1f(solid.u.ghost, .28);
    gl.drawArrays(gl.TRIANGLES, 0, model.count * 3); gl.disable(gl.BLEND); gl.enable(gl.DEPTH_TEST);
  }
  if (model.open) {
    gl.useProgram(line.p); gl.uniformMatrix4fv(line.u.m, false, m); gl.uniform3fv(line.u.fault, fault); gl.uniform1f(line.u.cut, cut); gl.disableVertexAttribArray(1);
    gl.bindBuffer(gl.ARRAY_BUFFER, buffers.open); gl.vertexAttribPointer(0, 3, gl.FLOAT, false, 0, 0);
    for (const [x, y] of [[0, 0], [1, 0], [0, 1], [1, 1]]) { gl.uniform2f(line.u.shift, x * 2 / w, y * 2 / h); gl.drawArrays(gl.LINES, 0, model.open); }
  }
  if (model.bed) { // printer bed outline and 10 mm grid
    gl.useProgram(line.p); gl.uniformMatrix4fv(line.u.m, false, m); gl.uniform3fv(line.u.fault, rgb(css('--grid'))); gl.uniform1f(line.u.cut, 1e30); gl.uniform2f(line.u.shift, 0, 0); gl.disableVertexAttribArray(1);
    gl.bindBuffer(gl.ARRAY_BUFFER, buffers.bed); gl.vertexAttribPointer(0, 3, gl.FLOAT, false, 0, 0); gl.drawArrays(gl.LINES, 0, model.bed);
  }
  if (move) redraw();
}
const redraw = () => { if (!frame) frame = requestAnimationFrame(draw); };
const home = () => ({ yaw: -.95, pitch: .5, zoom: .92, at: [0, 0, 0] });
function fly(to) { if (still) { cam = to; move = null; } else move = { from: { ...cam, at: [...cam.at] }, to, start: performance.now(), time: 550 }; redraw(); }

const number = (v, digits = 4) => Number(v.toPrecision(digits)).toLocaleString('en', { maximumFractionDigits: 6 });
const KINDS = [
  ['boundary_faces', 'boundary_edges', 'open edge', 'open edges (holes)'],
  ['non_manifold_faces', 'non_manifold_edges', 'edge shared by 3+ faces', 'edges shared by 3+ faces'],
  ['winding_conflict_faces', 'winding_conflict_edges', 'edge with a flipped neighbour', 'edges with a flipped neighbour'],
  ['duplicate_faces', null, 'duplicate face', 'duplicate faces'],
  ['degenerate_faces', null, 'zero-area face', 'zero-area faces']
];
function show(name, t, ready) {
  const r = Engine.inspect(ready ? ready.model : t), mid = r.bounds_min.map((v, i) => (v + r.bounds_max[i]) / 2), size = r.bounds_min.map((v, i) => r.bounds_max[i] - v);
  model = { t, r, mid, name, bed: 0, count: t.length / 9, radius: Math.hypot(...size) / 2 || 1, low: -size[2] / 2, height: size[2], open: r.open_edges.length / 3, flagged: 0 };
  if (gl) {
    const pos = new Float32Array(t.length), flag = new Uint8Array(t.length / 3), open = new Float32Array(r.open_edges.length);
    for (let i = 0; i < t.length; i++) pos[i] = t[i] - mid[i % 3];
    for (let i = 0; i < open.length; i++) open[i] = r.open_edges[i] - mid[i % 3];
    // Highlight faulty faces; for holes only the rim line, unless nothing else marks it.
    for (const key of ['non_manifold_faces', 'winding_conflict_faces', 'duplicate_faces', 'degenerate_faces']) for (const i of r.issues[key]) { flag.fill(1, i * 3, i * 3 + 3); model.flagged++; }
    if (ready) { flag.fill(0); flag.fill(2, ready.model.length / 3); model.flagged = 0; model.open = 0; }
    {
      const [bx, by] = ready ? ready.bed.map(v => v / 2) : size.slice(0,2).map(v => Math.max(v, model.radius) * .65), z = model.low, g = [], add = (a, b, c, d) => g.push(a, b, z, c, d, z);
      for (let x = -Math.floor(bx / 10) * 10; x <= bx; x += 10) add(x, -by, x, by); for (let y = -Math.floor(by / 10) * 10; y <= by; y += 10) add(-bx, y, bx, y);
      add(-bx, -by, bx, -by); add(bx, -by, bx, by); add(bx, by, -bx, by); add(-bx, by, -bx, -by);
      gl.bindBuffer(gl.ARRAY_BUFFER, buffers.bed); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(g), gl.STATIC_DRAW); model.bed = g.length / 3;
    }
    for (const [b, data] of [[buffers.pos, pos], [buffers.flag, flag], [buffers.open, open]]) { gl.bindBuffer(gl.ARRAY_BUFFER, b); gl.bufferData(gl.ARRAY_BUFFER, data, gl.STATIC_DRAW); }
  }
  if (ready) { cam = home(); move = null; redraw(); return; }
  const inside = r.signed_volume_candidate !== null && r.signed_volume_candidate < 0, good = r.closed_consistent_edges && !inside;
  $('name').textContent = name; $('verdict').textContent = good ? 'Watertight' : inside ? 'Inside out' : 'Needs repair'; $('verdict').className = good ? 'ok' : 'bad';
  $('explain').textContent = good ? 'Every edge joins exactly two faces and all faces point outward.' : inside ? 'The surface is closed, but every face points inward.' : 'A slicer may guess wrong here. Select a problem to see where it is.';
  const list = $('problems'); list.replaceChildren();
  for (const [key, counter, one, many] of KINDS) {
    const ids = r.issues[key], total = counter ? r[counter] : ids.length; if (!total) continue;
    const li = document.createElement('li'), b = document.createElement('button'), n = document.createElement('b'), s = document.createElement('span'), e = document.createElement('em');
    n.textContent = total.toLocaleString('en'); s.textContent = total === 1 ? one : many; e.textContent = 'Show'; b.append(n, s, e); li.append(b); list.append(li);
    let at = 0;
    b.onclick = () => {
      const o = ids[at] * 9, c = [0, 1, 2].map(k => (t[o + k] + t[o + 3 + k] + t[o + 6 + k]) / 3 - mid[k]);
      const u = [0, 1, 2].map(k => t[o + 3 + k] - t[o + k]), v = [0, 1, 2].map(k => t[o + 6 + k] - t[o + k]), nrm = cross(u, v), len = Math.hypot(...nrm) || 1;
      let yaw = Math.hypot(nrm[0], nrm[1]) > .05 * len ? Math.atan2(nrm[1], nrm[0]) + .35 : cam.yaw; yaw = cam.yaw + Math.atan2(Math.sin(yaw - cam.yaw), Math.cos(yaw - cam.yaw));
      fly({ yaw, pitch: Math.max(-1.3, Math.min(1.3, Math.asin(Math.max(-1, Math.min(1, nrm[2] / len))) * .8 + .2)), zoom: Math.max(1.4, Math.min(60, model.radius / (4 * (Math.max(Math.hypot(...u), Math.hypot(...v)) || model.radius)))), at: c });
      const step = Math.max(1, Math.floor(ids.length / 12)); at = (at + step) % ids.length;
      e.textContent = ids.length > 1 ? 'Show next' : 'Show';
    };
  }
  const facts = $('facts'); facts.replaceChildren();
  const fact = (k, v, id) => { const a = document.createElement('dt'), b = document.createElement('dd'); a.textContent = k; b.textContent = v; if (id) b.id = id; facts.append(a, b); };
  fact('Size', size.map(v => number(v)).join(' × ')); fact('Triangles', r.triangle_count.toLocaleString('en')); fact('Separate parts', r.edge_connected_components.toLocaleString('en'));
  fact('Surface area', number(r.surface_area)); fact('Volume', good ? number(r.signed_volume_candidate) : 'needs a closed surface');
  if (good) fact('PLA at 100%, if in mm', number(r.signed_volume_candidate * 1.24 / 1000, 3) + ' g');
  fact('Overhang area', '', 'overArea'); overhang();
  cam = home(); move = null; redraw();
}
function overhang() {
  $('angleOut').textContent = $('angle').value; if (!model) return;
  const a = Engine.overhangArea(model.t, +$('angle').value, model.r.bounds_min[2], model.height); $('overArea').textContent = `${number(a, 3)} (${Math.round(100 * a / model.r.surface_area)}%)`;
}
// ---- print-ready -----------------------------------------------------------
const PRINTERS = [['Bambu Lab A1, P1, X1', 256, 256, 256], ['Bambu Lab A1 mini', 180, 180, 180], ['Creality Ender 3', 220, 220, 250], ['Prusa MK4', 250, 210, 220]];
for (const [i, [name, ...s]] of PRINTERS.entries()) $('printer').add(new Option(name, i));
try { const p = localStorage.getItem('printer'); if (PRINTERS[p]) $('printer').value = p; } catch (e) { /* storage is optional */ }
Object.entries(Prep.STYLES).forEach(([key, name], i) => {
  const label = document.createElement('label'), radio = document.createElement('input'), icon = document.createElement('i'), text = document.createElement('span');
  radio.type = 'radio'; radio.name = 'style'; radio.value = key; radio.checked = !i; icon.style.backgroundPositionX = `${-56 * i}px`; text.textContent = name; label.append(radio, icon, text); $('styles').append(label);
  radio.onchange = () => { $('wantSupport').checked = true; };
});
const design = () => document.querySelector('input[name=style]:checked').value;
let source = null, ready = null, job = 0, worker = null;
function reset() { $('stop').hidden = true; job++; if (worker) { worker.terminate(); worker = null; } ready = null; $('done').hidden = true; $('go').hidden = false; $('go').disabled = false; $('go').textContent = 'Make it print-ready'; $('note').textContent = ''; }
function load(name, t) { $('units').value = '1'; source = { name, t }; reset(); show(name, t); }
function compute(t, options) {
  const here = () => new Promise((ok, no) => setTimeout(() => { try { ok(Prep.prepare(t, options)); } catch (e) { no(e); } }, 40));
  if (location.protocol === 'file:') return Promise.reject(new Error('Open through a local HTTP server for cancellable preparation.'));
  return new Promise((ok, no) => {
    try { worker = new Worker('worker.js'); } catch (e) { no(e); return; }
    worker.onmessage = e => { worker.terminate(); worker = null; if (e.data.error) no(new Error(e.data.error)); else ok(e.data.r); };
    worker.onerror = () => { worker.terminate(); worker = null; no(new Error('Preparation worker failed')); }; worker.postMessage({ t, options });
  });
}
const plural = (n, one, many) => `${n.toLocaleString('en')} ${n === 1 ? one : many}`;
async function make() {
  if (!source || worker) return; $('stop').hidden = false; const mine = ++job, bed = PRINTERS[$('printer').value].slice(1); $('go').disabled = true; $('go').textContent = 'Preparing the model';
  let r; try { r = await compute(source.t, { bed, support: $('wantSupport').checked, turn: $('wantTurn').checked, scale: +$('units').value, style: design() }); } catch (e) { if (mine === job) { reset(); $('explain').textContent = `Preparation stopped. ${e.message}`; } return; }
  if (mine !== job) return; $('stop').hidden = true;
  if (!r.ok) { reset(); $('explain').textContent = `${plural(r.repair.unfilled, 'gap', 'gaps')} could not be closed safely, so no file was made. The desktop app can rebuild the surface with Optimize, Watertight.`; return; }
  ready = { ...r, bed }; const steps = [], k = r.repair, s = r.supports, kind = Prep.STYLES[design()].toLowerCase();
  const fixed = [k.holes && plural(k.holes, 'hole filled', 'holes filled'), k.flipped && plural(k.flipped, 'face turned', 'faces turned'), k.removed && plural(k.removed, 'bad face removed', 'bad faces removed')].filter(Boolean);
  steps.push(['ok', fixed.length ? 'Repaired: ' + fixed.join(', ') : 'Surface was already closed']); steps.push(['ok', r.turned ? 'Turned to a better side and placed on the bed' : 'Placed on the bed, already on a good side']);
  const share = s.covered >= 1 ? 100 : Math.min(99, Math.floor(s.covered * 100));
  steps.push({ 'not-needed': ['ok', 'No supports needed'], 'left-to-slicer': ['warn', 'Has overhangs; turn on supports in your slicer'], missing: ['warn', 'Overhangs found, but no support fits; turn on supports in your slicer'], partial: ['warn', `${plural(s.count, 'support reaches', 'supports reach')} only ${share}% of the overhang; keep slicer supports on for the rest`], enough: ['ok', `${plural(s.count, kind + ' support reaches', kind + ' supports reach')} ${share}% of the overhang`] }[r.state]);
  if (r.crossings) steps.push(['warn', `${plural(r.crossings, 'face cuts', 'faces cut')} through others; look at the layer preview in your slicer`]); else if (r.crossings === null) steps.push(['warn', 'Too large to check for surfaces that cut through each other']);
  if (r.attention.includes('units')) steps.push(['warn', `Longest side is ${number(Math.max(...r.size), 3)} mm. If that is wrong, change the file units`]);
  if (r.brim) steps.push(['warn', 'Little of it touches the bed; turn on a brim in your slicer']);
  steps.push(r.fits ? ['ok', `Fits the printer: ${r.size.map(v => number(v, 3)).join(' × ')} mm`] : ['bad', `Too big for this printer: ${r.size.map(v => number(v, 3)).join(' × ')} mm. Scale or split it first`]);
  $('steps').replaceChildren(...steps.map(([c, text]) => { const li = document.createElement('li'); li.className = c; li.textContent = text; return li; }));
  $('note').textContent = r.state === 'enough' ? 'Review supports and layer preview in your slicer. These supports are experimental.' : 'Open it in your slicer to choose filament and print settings.';
  $('go').hidden = true; $('done').hidden = false; view(true);
}
function view(after) { const b = $('flip'); b.setAttribute('aria-pressed', String(!after)); b.textContent = after ? 'Show original' : 'Show result'; if (after) show(source.name, Prep.join(ready.model, ready.supports.t), ready); else show(source.name, source.t); if (after) { $('verdict').textContent = !ready.fits ? 'Too big' : ready.attention.length ? 'Check first' : 'Ready to slice'; $('verdict').className = ready.attention.length ? 'bad' : 'ok'; $('explain').textContent = ready.supports.count ? 'Supports are shown in blue.' : ''; $('problems').replaceChildren(); $('facts').replaceChildren(); } }
async function save(data, ext) {
  const filename = (source.name.replace(/^Example: a /, '').replace(/\.stl$/i, '').replace(/[^\p{L}\p{N}._-]+/gu, '-') || 'model') + '-ready.' + ext, blob = new Blob([data], { type: ext === 'stl' ? 'model/stl' : 'model/3mf' });
  try {
    { const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = filename; document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 60000); }
  } catch (e) { $('note').textContent = `The file was not saved. ${e.message || ''}`; }
}
$('stop').onclick = () => { reset(); if (source) show(source.name, source.t); }; $('go').onclick = make; $('flip').onclick = () => view($('flip').getAttribute('aria-pressed') === 'true');
$('save3mf').onclick = async () => save(await Prep.to3mf(ready.model, ready.supports.t, [ready.bed[0] / 2, ready.bed[1] / 2, 0]), '3mf');
$('saveStl').onclick = () => save(Prep.toStl(Prep.join(ready.model, ready.supports.t)), 'stl');
for (const id of ['printer', 'units', 'wantSupport', 'wantTurn']) $(id).onchange = () => { try { localStorage.setItem('printer', $('printer').value); } catch (e) { /* optional */ } if (ready) make(); };

function read(file) {
  if (!file) return;
  $('hint').textContent = `Checking ${file.name}`;
  file.arrayBuffer().then(b => new Promise(done => setTimeout(() => done(b), 30))).then(b => { load(file.name, Engine.parse(b)); $('hint').textContent = 'or drop one anywhere. It stays on this device.'; })
    .catch(e => { $('hint').textContent = `${file.name} could not be read. ${e.message}`; });
}
$('pick').onclick = () => $('file').click();
$('file').onchange = e => { read(e.target.files[0]); e.target.value = ''; };
addEventListener('dragover', e => { e.preventDefault(); stage.classList.add('drop'); });
addEventListener('dragleave', e => { if (!e.relatedTarget) stage.classList.remove('drop'); });
addEventListener('drop', e => { e.preventDefault(); stage.classList.remove('drop'); read(e.dataTransfer.files[0]); });
$('fit').onclick = () => fly(home());
let recount; $('angle').oninput = () => { $('over').checked = true; $('angleOut').textContent = $('angle').value; clearTimeout(recount); recount = setTimeout(overhang, 80); redraw(); };
$('cutAt').oninput = () => { $('cut').checked = true; redraw(); }; $('over').onchange = $('cut').onchange = redraw;

const fingers = new Map();
canvas.onpointerdown = e => { canvas.setPointerCapture(e.pointerId); fingers.set(e.pointerId, [e.clientX, e.clientY]); move = null; };
canvas.onpointerup = canvas.onpointercancel = e => fingers.delete(e.pointerId);
canvas.oncontextmenu = e => e.preventDefault();
function pan(dx, dy) { const { right, up } = axes(), k = 2 * model.radius / (cam.zoom * Math.min(canvas.clientWidth, canvas.clientHeight)); cam.at = cam.at.map((v, i) => v - right[i] * dx * k + up[i] * dy * k); }
const zoom = f => { cam.zoom = Math.max(.2, Math.min(400, cam.zoom * f)); };
canvas.onpointermove = e => {
  const old = fingers.get(e.pointerId); if (!old || !cam) return;
  const dx = e.clientX - old[0], dy = e.clientY - old[1];
  if (fingers.size === 2) {
    const other = [...fingers].find(([id]) => id !== e.pointerId)[1], far = p => Math.hypot(p[0] - other[0], p[1] - other[1]);
    zoom(far([e.clientX, e.clientY]) / (far(old) || 1)); pan(dx / 2, dy / 2);
  } else if (e.shiftKey || e.buttons > 1) pan(dx, dy);
  else { cam.yaw -= dx * .008; cam.pitch = Math.max(-1.55, Math.min(1.55, cam.pitch + dy * .008)); }
  fingers.set(e.pointerId, [e.clientX, e.clientY]); redraw();
};
canvas.addEventListener('wheel', e => { e.preventDefault(); if (!cam) return; move = null; zoom(Math.exp(-e.deltaY * (e.ctrlKey ? .01 : .0015))); redraw(); }, { passive: false });
canvas.onkeydown = e => {
  const k = { ArrowLeft: [.12, 0], ArrowRight: [-.12, 0], ArrowUp: [0, .12], ArrowDown: [0, -.12] }[e.key];
  if (k) { cam.yaw += k[0]; cam.pitch = Math.max(-1.55, Math.min(1.55, cam.pitch + k[1])); } else if (e.key === '+' || e.key === '=') zoom(1.15); else if (e.key === '-') zoom(1 / 1.15); else return;
  e.preventDefault(); move = null; redraw();
};
new ResizeObserver(redraw).observe(canvas); matchMedia('(prefers-color-scheme: dark)').addEventListener('change', redraw);
load('Example: a broken bracket', Engine.parse(Uint8Array.from(atob(SAMPLE_STL), c => c.charCodeAt(0)).buffer));
