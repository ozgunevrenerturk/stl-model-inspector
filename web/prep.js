// One-step print preparation in the browser: repair, orient, supports, 3MF.
// Units are treated as millimetres. Output is a slicer input, not G-code.
(function (root) {
  'use strict';
  const Engine = typeof module !== 'undefined' ? require('./engine.js') : root.Engine;
  const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]], dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
  const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]], len = a => Math.hypot(a[0], a[1], a[2]);
  const at = (t, i) => [t[i], t[i + 1], t[i + 2]];
  function bounds(t) {
    const lo = [Infinity, Infinity, Infinity], hi = [-Infinity, -Infinity, -Infinity];
    for (let i = 0; i < t.length; i++) { const k = i % 3; if (t[i] < lo[k]) lo[k] = t[i]; if (t[i] > hi[k]) hi[k] = t[i]; }
    return { lo, hi, size: sub(hi, lo) };
  }

  // ---- repair -------------------------------------------------------------
  function weld(t, tolerance) {
    const { lo } = bounds(t), ids = new Map(), points = [], faces = new Int32Array(t.length / 3);
    for (let i = 0; i < faces.length; i++) {
      const p = at(t, i * 3), key = p.map((v, k) => Math.round((v - lo[k]) / tolerance)).join();
      let id = ids.get(key); if (id === undefined) { id = points.length; ids.set(key, id); points.push(p); }
      faces[i] = id;
    }
    return { points, faces };
  }

  // Flat outline: ear clipping. Curved outline: smallest total area.
  function cap(points, loop, taken) {
    const n = loop.length, p = loop.map(i => points[i]), normal = [0, 0, 0];
    for (let i = 0; i < n; i++) { const c = cross(sub(p[i], p[0]), sub(p[(i + 1) % n], p[0])); for (let k = 0; k < 3; k++) normal[k] += c[k]; }
    const size = len(normal); if (n > 200) return null;
    if (size > 0) {
      const u = normal.map(v => v / size); let span = 0, off = 0;
      for (const q of p) { const d = sub(q, p[0]); span = Math.max(span, len(d)); off = Math.max(off, Math.abs(dot(d, u))); }
      if (off < 1e-4 * span) {
        const turn = (a, b, c) => dot(cross(sub(b, a), sub(c, a)), u), left = p.map((_, i) => i), out = [], eps = 1e-10 * span * span;
        while (left.length > 2) {
          let found = false;
          for (let k = 0; k < left.length && !found; k++) {
            const a = left[(k + left.length - 1) % left.length], b = left[k], c = left[(k + 1) % left.length];
            if (turn(p[a], p[b], p[c]) <= eps) continue;
            if (left.length > 3 && taken.has(edge(loop[a], loop[c]))) continue;
            if (left.some(d => d !== a && d !== b && d !== c && turn(p[a], p[b], p[d]) >= -eps && turn(p[b], p[c], p[d]) >= -eps && turn(p[c], p[a], p[d]) >= -eps)) continue;
            out.push(loop[a], loop[b], loop[c]); left.splice(k, 1); found = true;
          }
          if (!found) break;
        }
        if (left.length === 2) return out;
      }
    }
    if (n > 100) return null;
    const best = new Float64Array(n * n).fill(Infinity), pick = new Int32Array(n * n);
    for (let i = 0; i + 1 < n; i++) best[i * n + i + 1] = 0;
    for (let gap = 2; gap < n; gap++) for (let i = 0; i + gap < n; i++) {
      const j = i + gap; if (gap < n - 1 && taken.has(edge(loop[i], loop[j]))) continue;
      for (let k = i + 1; k < j; k++) {
        const area = len(cross(sub(p[k], p[i]), sub(p[j], p[i]))); if (area < 1e-12) continue;
        const cost = best[i * n + k] + best[k * n + j] + area; if (cost < best[i * n + j]) { best[i * n + j] = cost; pick[i * n + j] = k; }
      }
    }
    if (!Number.isFinite(best[n - 1])) return null;
    const out = [], work = [[0, n - 1]];
    while (work.length) { const [i, j] = work.pop(); if (j - i < 2) continue; const k = pick[i * n + j]; out.push(loop[i], loop[k], loop[j]); work.push([i, k], [k, j]); }
    return out;
  }
  const edge = (a, b) => a < b ? a * 67108864 + b : b * 67108864 + a;

  function repair(t, tolerance = 1e-5) {
    const before = Engine.inspect(t, tolerance);
    const report = { removed: 0, flipped: 0, holes: 0, unfilled: 0 };
    if (before.closed_consistent_edges && before.signed_volume_candidate > 0) return { t, report, after: before, closed: true };
    const { points, faces: raw } = weld(t, tolerance), drop = new Set(before.issues.duplicate_faces); let faces = [];
    // A sliver that still joins three different corners closes the surface; keep it.
    for (let i = 0; i < raw.length; i += 3) if (raw[i] === raw[i + 1] || raw[i + 1] === raw[i + 2] || raw[i + 2] === raw[i]) drop.add(i / 3);
    report.removed = drop.size;
    for (let i = 0; i < raw.length; i += 3) if (!drop.has(i / 3)) faces.push(raw[i], raw[i + 1], raw[i + 2]);
    const owners = () => { const m = new Map(); for (let i = 0; i < faces.length; i++) { const k = edge(faces[i], faces[i % 3 === 2 ? i - 2 : i + 1]), o = m.get(k); if (o) o.push(i); else m.set(k, [i]); } return m; };
    let edges = owners(); const n = faces.length / 3, next = Array.from({ length: n }, () => []);
    for (const o of edges.values()) if (o.length === 2) { const same = faces[o[0]] === faces[o[1]], a = o[0] / 3 | 0, b = o[1] / 3 | 0; next[a].push(b, same); next[b].push(a, same); }
    const sign = new Int8Array(n).fill(-1), group = new Int32Array(n), groups = [];
    for (let i = 0; i < n; i++) {
      if (sign[i] >= 0) continue; const members = [i]; sign[i] = 0; group[i] = groups.length;
      for (let q = 0; q < members.length; q++) { const f = members[q]; for (let k = 0; k < next[f].length; k += 2) { const g = next[f][k]; if (sign[g] < 0) { sign[g] = sign[f] ^ next[f][k + 1]; group[g] = groups.length; members.push(g); } } }
      // The larger part of a surface keeps its direction.
      let ones = 0; for (const f of members) ones += sign[f]; if (ones * 2 > members.length) for (const f of members) sign[f] ^= 1;
      groups.push(members);
    }
    for (let f = 0; f < n; f++) if (sign[f]) { const x = faces[f * 3]; faces[f * 3] = faces[f * 3 + 2]; faces[f * 3 + 2] = x; report.flipped++; }

    edges = owners(); const rim = [], from = new Map(), into = new Map(), taken = new Set(edges.keys());
    for (const o of edges.values()) if (o.length === 1) { const i = o[0], a = faces[i], b = faces[i % 3 === 2 ? i - 2 : i + 1], k = rim.length; rim.push([i / 3 | 0, a, b]); from.set(a, [...(from.get(a) || []), k]); into.set(b, [...(into.get(b) || []), k]); }
    const follow = new Map();
    for (const [v, arrive] of into) {
      const leave = from.get(v) || []; if (leave.length !== arrive.length) continue;
      if (leave.length === 1) { follow.set(arrive[0], leave[0]); continue; }
      const turns = [];
      for (const k of arrive) { const [f, a, b] = rim[k], c = [0, 1, 2].map(j => points[faces[f * 3 + j]]), normal = cross(sub(c[1], c[0]), sub(c[2], c[0])), d = sub(points[b], points[a]), l = len(normal) || 1; for (const m of leave) { const e = sub(points[rim[m][2]], points[v]); turns.push([Math.atan2(dot(normal, cross(d, e)) / l, dot(d, e)), k, m]); } }
      turns.sort((x, y) => x[0] - y[0]); const left = new Set(leave);
      for (const [, k, m] of turns) if (!follow.has(k) && left.has(m)) { follow.set(k, m); left.delete(m); }
    }
    const seen = new Uint8Array(rim.length), loops = [];
    for (let s = 0; s < rim.length; s++) {
      if (seen[s]) continue; const path = []; let k = s; while (k !== undefined && !seen[k]) { seen[k] = 1; path.push(rim[k][1]); k = follow.get(k); }
      if (k !== s) { report.unfilled++; continue; }
      let stack = []; for (const v of path) { const i = stack.indexOf(v); if (i >= 0) { loops.push(stack.slice(i)); stack = stack.slice(0, i); } stack.push(v); } if (stack.length) loops.push(stack);
    }
    for (const loop of loops) {
      const patch = loop.length > 2 ? cap(points, loop.slice().reverse(), taken) : null; if (!patch) { report.unfilled++; continue; }
      for (let i = 0; i < patch.length; i += 3) for (let k = 0; k < 3; k++) taken.add(edge(patch[i + k], patch[i + (k + 1) % 3]));
      for (const v of patch) faces.push(v); report.holes++;
    }
    // Judged on the welded mesh itself: Engine.inspect leaves slivers out of its edge count.
    let closed = faces.length > 0; for (const o of owners().values()) if (o.length !== 2 || faces[o[0]] === faces[o[1]]) { closed = false; break; }
    const out = new Float64Array(faces.length * 3); faces.forEach((v, i) => out.set(points[v], i * 3));
    let after = Engine.inspect(out, tolerance);
    if (after.signed_volume_candidate < 0 && after.edge_connected_components === 1) { for (let i = 0; i < out.length; i += 9) for (let k = 0; k < 3; k++) { const x = out[i + k]; out[i + k] = out[i + 6 + k]; out[i + 6 + k] = x; } report.flipped = n - report.flipped; after = Engine.inspect(out, tolerance); }
    return { t: out, report, after, closed };
  }

  // ---- orientation --------------------------------------------------------
  function orient(t, angle = 45) {
    const n = t.length / 9, normals = new Float64Array(n * 4), clusters = new Map(); let total = 0;
    for (let i = 0; i < n; i++) {
      const o = i * 9, c = cross(sub(at(t, o + 3), at(t, o)), sub(at(t, o + 6), at(t, o))), l = len(c); if (!l) continue;
      const u = c.map(v => v / l); normals.set([...u, l / 2], i * 4); total += l / 2;
      const key = u.map(v => Math.round(v * 12)).join(), g = clusters.get(key) || [0, 0, 0, 0]; for (let k = 0; k < 3; k++) g[k] += c[k] / 2; g[3] += l / 2; clusters.set(key, g);
    }
    const downs = [[0, 0, -1], [0, 0, 1], [1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], ...[...clusters.values()].sort((a, b) => b[3] - a[3]).slice(0, 20).map(g => { const l = len(g); return [g[0] / l, g[1] / l, g[2] / l]; })];
    const limit = Math.sin(angle * Math.PI / 180), scored = downs.map(d => {
      let low = -Infinity, high = Infinity; for (let i = 0; i < t.length; i += 3) { const h = t[i] * d[0] + t[i + 1] * d[1] + t[i + 2] * d[2]; if (h > low) low = h; if (h < high) high = h; }
      const height = low - high, eps = Math.max(height * 1e-4, 1e-6); let over = 0, bed = 0;
      for (let i = 0; i < n; i++) {
        const s = normals[i * 4] * d[0] + normals[i * 4 + 1] * d[1] + normals[i * 4 + 2] * d[2]; if (s <= limit) continue;
        let min = Infinity; for (let k = 0; k < 9; k += 3) min = Math.min(min, t[i * 9 + k] * d[0] + t[i * 9 + k + 1] * d[1] + t[i * 9 + k + 2] * d[2]);
        if (min > low - eps) bed += normals[i * 4 + 3]; else over += normals[i * 4 + 3];
      }
      // Tall parts on a narrow or tiny base wobble and tip over.
      let slim = Infinity; const side = Math.abs(d[0]) < .7 ? cross(d, [1, 0, 0]) : cross(d, [0, 1, 0]), sl = len(side), a1 = side.map(v => v / sl), a2 = cross(d, a1);
      for (let q = 0; q < 8; q++) { const c = Math.cos(q * Math.PI / 8), s = Math.sin(q * Math.PI / 8), w = a1.map((v, k) => v * c + a2[k] * s); let p0 = Infinity, p1 = -Infinity; for (let i = 0; i < t.length; i += 3) { const h = t[i] * w[0] + t[i + 1] * w[1] + t[i + 2] * w[2]; if (h < p0) p0 = h; if (h > p1) p1 = h; } slim = Math.min(slim, p1 - p0); }
      const unstable = (bed < .02 * height * height ? .15 : 0) * total + Math.min(.4, .15 * Math.max(0, height / (slim || 1) - 1)) * total;
      return { d, over, bed, height, score: over - .5 * bed + .08 * height * Math.sqrt(total) + unstable };
    });
    const now = scored[0], best = scored.reduce((a, b) => b.score < a.score - 1e-9 ? b : a), use = best.score < now.score - .02 * total ? best : now;
    const z = use.d.map(v => -v), axis = Math.abs(z[0]) <= Math.abs(z[1]) ? [1, 0, 0] : [0, 1, 0]; let x = use === now ? [1, 0, 0] : cross(axis, z); const l = len(x); x = x.map(v => v / l); const y = cross(z, x);
    const out = new Float64Array(t.length); for (let i = 0; i < t.length; i += 3) { const p = at(t, i); out[i] = dot(p, x); out[i + 1] = dot(p, y); out[i + 2] = dot(p, z); }
    return { t: ground(out), turned: use !== now, overhang: use.over, before: now.over };
  }
  function ground(t) { const { lo, hi } = bounds(t), s = [(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]], out = new Float64Array(t.length); for (let i = 0; i < t.length; i++) out[i] = t[i] - s[i % 3]; return out; }

  // ---- supports -----------------------------------------------------------
  function index(t) {
    const { lo, size } = bounds(t), n = t.length / 9, cell = Math.max(Math.sqrt(size[0] * size[1] / Math.min(n, 40000)) || 1, 1e-3), w = Math.floor(size[0] / cell) + 1, h = Math.floor(size[1] / cell) + 1, cells = new Map(), mark = new Int32Array(n).fill(-1); let stamp = 0;
    const span = (a, b, k, m) => [Math.max(0, Math.floor((a - lo[k]) / cell)), Math.min(m - 1, Math.floor((b - lo[k]) / cell))];
    for (let i = 0; i < n; i++) { const o = i * 9, [a, b] = span(Math.min(t[o], t[o + 3], t[o + 6]), Math.max(t[o], t[o + 3], t[o + 6]), 0, w), [c, d] = span(Math.min(t[o + 1], t[o + 4], t[o + 7]), Math.max(t[o + 1], t[o + 4], t[o + 7]), 1, h); for (let y = c; y <= d; y++) for (let x = a; x <= b; x++) { const k = y * w + x, g = cells.get(k); if (g) g.push(i); else cells.set(k, [i]); } }
    return (x0, x1, y0, y1) => { const out = []; stamp++; const [a, b] = span(x0, x1, 0, w), [c, d] = span(y0, y1, 1, h); for (let y = c; y <= d; y++) for (let x = a; x <= b; x++) for (const i of cells.get(y * w + x) || []) if (mark[i] !== stamp) { mark[i] = stamp; out.push(i); } return out; };
  }
  function crosses(p, q, tri, o) { // segment p-q against one triangle
    const a = at(tri, o), e = sub(at(tri, o + 3), a), f = sub(at(tri, o + 6), a), d = sub(q, p), h = cross(d, f), det = dot(e, h); if (Math.abs(det) < 1e-14) return false;
    const s = sub(p, a), u = dot(s, h) / det; if (u < -1e-9 || u > 1 + 1e-9) return false; const r = cross(s, e), v = dot(d, r) / det; if (v < -1e-9 || u + v > 1 + 1e-9) return false; const k = dot(f, r) / det; return k > -1e-9 && k < 1 + 1e-9;
  }
  const REACH = 4, ENOUGH = .9;
  // Faces that cut through others. null means the check was not finished.
  function crossings(t, limit = 200000, budget = 2e7) {
    const n = t.length / 9; if (n > limit) return null; const near = index(t), { faces } = weld(t, 1e-5), bad = new Set();
    const box = new Float64Array(n * 6); for (let i = 0; i < n; i++) for (let k = 0; k < 3; k++) { const a = t[i * 9 + k], b = t[i * 9 + 3 + k], c = t[i * 9 + 6 + k]; box[i * 6 + k] = Math.min(a, b, c); box[i * 6 + 3 + k] = Math.max(a, b, c); }
    for (let i = 0; i < n; i++) {
      const p = i * 6, ids = near(box[p], box[p + 3], box[p + 1], box[p + 4]); if ((budget -= ids.length) < 0) return bad.size || null;
      for (const j of ids) {
        const q = j * 6; if (j <= i || box[q] > box[p + 3] || box[q + 3] < box[p] || box[q + 1] > box[p + 4] || box[q + 4] < box[p + 1] || box[q + 2] > box[p + 5] || box[q + 5] < box[p + 2]) continue;
        let shared = false; for (let a = 0; a < 3; a++) for (let b = 0; b < 3; b++) if (faces[i * 3 + a] === faces[j * 3 + b]) shared = true; if (shared) continue;
        for (let k = 0; k < 3; k++) if (pierces(at(t, i * 9 + k * 3), at(t, i * 9 + (k + 1) % 3 * 3), t, j * 9) || pierces(at(t, j * 9 + k * 3), at(t, j * 9 + (k + 1) % 3 * 3), t, i * 9)) { bad.add(i); bad.add(j); break; }
      }
    }
    return bad.size;
  }
  function pierces(p, q, tri, o) { // strictly through, so surfaces that only touch do not count
    const a = at(tri, o), e = sub(at(tri, o + 3), a), f = sub(at(tri, o + 6), a), v = cross(e, f), l = len(v), d = sub(q, p), m = len(d); if (!l || !m) return false;
    const x = dot(sub(p, a), v) / l, y = dot(sub(q, a), v) / l; if (x * y >= 0 || Math.min(Math.abs(x), Math.abs(y)) < 1e-5) return false;
    const k = x / (x - y), h = [p[0] + d[0] * k - a[0], p[1] + d[1] * k - a[1], p[2] + d[2] * k - a[2]], u = dot(cross(h, f), v) / (l * l), w = dot(cross(e, h), v) / (l * l); return u > 1e-9 && w > 1e-9 && u + w < 1 - 1e-9;
  }
  const SIDES = 12;
  function lathe(x, y, rings) { // closed solid of revolution, outward faces
    const out = [], pt = (k, i) => { const a = 2 * Math.PI * (i % SIDES) / SIDES, [z, r] = rings[k]; return [x + r * Math.cos(a), y + r * Math.sin(a), z]; }, last = rings.length - 1;
    for (let i = 0; i < SIDES; i++) {
      for (let k = 0; k < last; k++) { const a = pt(k, i), b = pt(k, i + 1), c = pt(k + 1, i + 1), d = pt(k + 1, i); out.push(...a, ...b, ...c, ...a, ...c, ...d); }
      out.push(x, y, rings[0][0], ...pt(0, i + 1), ...pt(0, i), x, y, rings[last][0], ...pt(last, i), ...pt(last, i + 1));
    }
    return out;
  }
  // Decorative bodies; support_styles.py holds the same shapes.
  const STYLES = { normal: 'Simple', 'tree-network': 'Tree', 'cathedral-network': 'Cathedral', snap: 'Snap-off', honeycomb: 'Honeycomb', spiral: 'Spiral', gyroid: 'Gyroid', origami: 'Origami', accordion: 'Accordion', ribcage: 'Ribcage', diamond: 'Diamond', hybrid: 'Hybrid' };
  const mod = (a, b) => ((a % b) + b) % b, zigzag = v => Math.abs(mod(v, 1) * 2 - 1), polygon = (n, a) => { const s = 2 * Math.PI / n; return Math.cos(s / 2) / Math.cos(mod(a, s) - s / 2); };
  const OUTLINE = {
    snap: (a, s, u, l) => l > .4 && l < 1.1 ? .45 : 1, honeycomb: a => polygon(6, a), cathedral: (a, s) => mod(s, 6) < .8 ? 1 : .62 + .3 * Math.abs(Math.cos(3 * a)),
    tree: (a, s, u) => (1 - .35 * u) * (.88 + .12 * Math.cos(5 * a + s * .4)), accordion: (a, s) => .55 + .45 * zigzag(s / 1.6), origami: (a, s) => polygon(4, a + zigzag(s / 4) * Math.PI / 4),
    ribcage: (a, s) => .5 + .5 * Math.sqrt(Math.abs(Math.sin(Math.PI * s / 1.6))), gyroid: (a, s) => .7 + .15 * Math.sin(3 * a + 1.6 * s) + .15 * Math.cos(3 * a - 1.1 * s), hybrid: (a, s, u) => (1 - .25 * u) * (.8 + .2 * Math.cos(6 * a + s)),
    spiral: (a, s) => .68 + .32 * Math.cos(2 * (a - .7 * s)), diamond: (a, s) => polygon(4, a) * (.6 + .4 * zigzag(s / 3))
  };
  function loft(x, y, rows) { // rows of [height, radius at each of 24 angles]
    const out = [], n = 24, pt = (k, i) => { const a = 2 * Math.PI * (i % n) / n, r = rows[k][1][i % n]; return [x + r * Math.cos(a), y + r * Math.sin(a), rows[k][0]]; }, last = rows.length - 1;
    for (let i = 0; i < n; i++) { for (let k = 0; k < last; k++) { const a = pt(k, i), b = pt(k, i + 1), c = pt(k + 1, i + 1), d = pt(k + 1, i); out.push(...a, ...b, ...c, ...a, ...c, ...d); } out.push(x, y, rows[0][0], ...pt(0, i + 1), ...pt(0, i), x, y, rows[last][0], ...pt(last, i), ...pt(last, i + 1)); }
    return out;
  }
  const flat = r => new Array(24).fill(r);
  function decorate(x, y, rings, style) { // the last three rings are body start, body end, contact
    const f = OUTLINE[style], n = rings.length, [z0, body] = rings[n - 3], z1 = rings[n - 2][0], span = z1 - z0, rows = rings.slice(0, n - 3).map(([z, r]) => [z, flat(r)]);
    const steps = span > 1e-9 && (!f || style === 'honeycomb') ? 1 : span > 1e-9 ? Math.min(80, Math.max(1, Math.ceil(span / (.25 * body)))) : 0;
    for (let k = 0; k <= steps; k++) { const z = steps ? z0 + span * k / steps : z0; rows.push([z, flat(0).map((_, i) => f ? body * f(2 * Math.PI * i / 24, (z - z0) / body, (z - z0) / (span || 1), (z1 - z) / body) : body)]); }
    rows.push([rings[n - 1][0], flat(rings[n - 1][1])]); return loft(x, y, rows);
  }
  function tube(p, q, r0, r1) {
    const d = sub(q, p), l = len(d), w = d.map(v => v / l); let u = cross(w, Math.abs(w[2]) < .9 ? [0, 0, 1] : [1, 0, 0]); const m = len(u); u = u.map(v => v / m); const v = cross(w, u), out = [];
    const pt = (c, r, i) => { const a = Math.PI * 2 * (i % 12) / 12; return c.map((z, k) => z + r * (Math.cos(a) * u[k] + Math.sin(a) * v[k])); };
    for (let i = 0; i < 12; i++) { const a = pt(p, r0, i), b = pt(p, r0, i + 1), c = pt(q, r1, i + 1), e = pt(q, r1, i); out.push(...a, ...b, ...c, ...a, ...c, ...e, ...p, ...b, ...a, ...q, ...e, ...c); }
    return out;
  }
  function touches(t, near, mesh) { // any crossing between two meshes
    for (let j = 0; j < mesh.length; j += 9) {
      const p = [0, 1, 2].map(k => at(mesh, j + k * 3)), lo = [0, 1, 2].map(k => Math.min(p[0][k], p[1][k], p[2][k])), hi = [0, 1, 2].map(k => Math.max(p[0][k], p[1][k], p[2][k]));
      for (const i of near(lo[0], hi[0], lo[1], hi[1])) { const o = i * 9; let apart = false; for (let k = 0; k < 3; k++) if (Math.min(t[o + k], t[o + 3 + k], t[o + 6 + k]) > hi[k] || Math.max(t[o + k], t[o + 3 + k], t[o + 6 + k]) < lo[k]) apart = true; if (apart) continue;
        for (let k = 0; k < 3; k++) if (crosses(p[k], p[(k + 1) % 3], t, o) || crosses(at(t, o + k * 3), at(t, o + (k + 1) % 3 * 3), mesh, j)) return true; }
    }
    return false;
  }
  function trees(columns, R, tip, floorAt, clear) {
    const out = [], gap = (a, b) => Math.hypot(a.x - b.x, a.y - b.y); let waiting = columns.slice();
    while (waiting.length) {
      const seed = waiting.shift(), group = [seed, ...waiting.filter(c => gap(c, seed) < 14 * R && Math.abs(c.top - seed.top) < 8 * R).sort((a, b) => gap(a, seed) - gap(b, seed)).slice(0, 6)]; let tree = null;
      while (group.length > 1 && !(tree = grow(group, R, tip, floorAt, clear))) group.pop();
      if (!tree) { out.push(seed); continue; } const used = new Set(group); waiting = waiting.filter(c => !used.has(c)); out.push(tree);
    }
    return out;
  }
  function grow(group, R, tip, floorAt, clear) {
    const x = group.reduce((s, c) => s + c.x, 0) / group.length, y = group.reduce((s, c) => s + c.y, 0) / group.length, starts = group.map(c => [c.x, c.y, c.top - Math.min(3 * R, .3 * (c.top - c.bottom))]);
    const joint = Math.min(...starts.map(s => s[2] - Math.hypot(s[0] - x, s[1] - y))) - .5 * R, base = floorAt(x, y, joint); if (!base || joint - base.z < 3 * R) return null;
    const z = base.z, h = joint - z, T = 1.3 * R, rings = base.onModel ? h > 3 * T ? [[z, tip], [z + 2 * T, T]] : [[z, tip], [z + .6 * h, .6 * T]] : [[z, 2.2 * T], [z + .6, 2.2 * T], [z + Math.min(2, .5 * h), T]]; rings.push([joint + .4 * R, .8 * T]);
    const mesh = loft(x, y, rings.map(([q, r], i) => [q, flat(r).map((v, k) => i && i < rings.length - 1 ? v * (.92 + .08 * Math.cos(5 * 2 * Math.PI * k / 24)) : v)]));
    group.forEach((c, k) => { const s = starts[k], way = sub(s, [x, y, joint]), far = len(way); mesh.push(...loft(c.x, c.y, [[s[2], flat(.6 * R)], [c.top - Math.min(1.5 * R, .7 * (c.top - s[2])), flat(.6 * R)], [c.top, flat(tip)]])); mesh.push(...tube([x, y, joint], s.map((v, j) => v + way[j] / far * .4 * R), (.75 - .012 * k) * R, .55 * R)); });
    return clear(mesh) ? { mesh, x, y, top: joint, bottom: z, onModel: base.onModel, tree: true } : null;
  }
  function arches(columns, R, clear) {
    const links = columns.map(() => 0), pairs = []; let count = 0; columns.forEach((a, i) => { for (let j = 0; j < i; j++) { const g = Math.hypot(a.x - columns[j].x, a.y - columns[j].y); if (g <= 9 * R) pairs.push([g, i, j]); } }); pairs.sort((a, b) => a[0] - b[0]);
    for (const [g, i, j] of pairs) {
      if (Math.max(links[i], links[j]) >= 3) continue; const a = columns[i], b = columns[j], high = Math.min(a.top, b.top) - 2.2 * R; if (high - Math.max(a.bottom, b.bottom) - 1.6 < g * .8) continue;
      const peak = [(a.x + b.x) / 2, (a.y + b.y) / 2, high], mesh = [];
      for (const [side, c] of [a, b].entries()) { const w9 = R * (1 - .0007 * ((2 * count + side) % 150)), foot = [c.x, c.y, high - g * .8], bend = [foot[0] * .7 + peak[0] * .3, foot[1] * .7 + peak[1] * .3, high - g * .3], w = sub(peak, bend), l = len(w); mesh.push(...tube(foot, bend, .45 * w9, .42 * w9), ...tube(bend.map((v, k) => v - (v - foot[k]) * .05), peak.map((v, k) => v + w[k] / l * .2 * R), .43 * w9, .38 * w9)); }
      if (clear(mesh)) { a.mesh = a.mesh.concat(mesh); links[i]++; links[j]++; count++; }
    }
  }
  function hits(t, near, x, y, rings) {
    const r = Math.max(...rings.map(v => v[1])), z0 = rings[0][0], z1 = rings[rings.length - 1][0];
    const ids = near(x - r, x + r, y - r, y + r).filter(i => { const o = i * 9; return Math.min(t[o + 2], t[o + 5], t[o + 8]) <= z1 && Math.max(t[o + 2], t[o + 5], t[o + 8]) >= z0 && Math.min(t[o], t[o + 3], t[o + 6]) <= x + r && Math.max(t[o], t[o + 3], t[o + 6]) >= x - r && Math.min(t[o + 1], t[o + 4], t[o + 7]) <= y + r && Math.max(t[o + 1], t[o + 4], t[o + 7]) >= y - r; });
    if (!ids.length) return false;
    const pin = lathe(x, y, rings), radius = z => { for (let k = 1; k < rings.length; k++) if (z <= rings[k][0]) { const [a, p] = rings[k - 1], [b, q] = rings[k]; return p + (q - p) * (z - a) / (b - a || 1); } return 0; };
    for (const i of ids) {
      const o = i * 9;
      for (let k = 0; k < 9; k += 3) if (t[o + k + 2] >= z0 && t[o + k + 2] <= z1 && Math.hypot(t[o + k] - x, t[o + k + 1] - y) < radius(t[o + k + 2])) return true;
      for (let k = 0; k < 3; k++) { const p = at(t, o + k * 3), q = at(t, o + (k + 1) % 3 * 3); for (let j = 0; j < pin.length; j += 9) if (crosses(p, q, pin, j)) return true; }
      for (let j = 0; j < pin.length; j += 9) for (let k = 0; k < 3; k++) if (crosses(at(pin, j + k * 3), at(pin, j + (k + 1) % 3 * 3), t, o)) return true;
    }
    return false;
  }
  function supports(t, { angle = 45, spacing = 4, radius = 1, gap = .2, tip = .3, limit = 1500, several = false, style = 'normal' } = {}) {
    if (!STYLES[style]) throw new Error('Unknown support design.');
    const kind = style === 'tree-network' ? 'tree' : style === 'cathedral-network' ? 'cathedral' : style; let columns = [];
    const n = t.length / 9, slope = Math.sin(angle * Math.PI / 180), { hi } = bounds(t), eps = Math.max(hi[2] * 1e-4, 1e-6), near = index(t), slopeOf = new Float64Array(n), points = [], samples = [];
    for (let i = 0; i < n; i++) {
      const o = i * 9, a = at(t, o), b = at(t, o + 3), c = at(t, o + 6), v = cross(sub(b, a), sub(c, a)), l = len(v); if (!l) continue; slopeOf[i] = v[2] / l;
      if (slopeOf[i] >= -slope || Math.max(a[2], b[2], c[2]) <= eps) continue;
      const height = (x, y) => a[2] - (v[0] * (x - a[0]) + v[1] * (y - a[1])) / v[2];
      const inside = (x, y) => { const s = (p, q) => (q[0] - p[0]) * (y - p[1]) - (q[1] - p[1]) * (x - p[0]), d = s(a, b), e = s(b, c), f = s(c, a); return d <= 0 && e <= 0 && f <= 0 || d >= 0 && e >= 0 && f >= 0; };
      const xs = [a[0], b[0], c[0]], ys = [a[1], b[1], c[1]];
      for (let gx = Math.ceil(Math.min(...xs) / spacing); gx * spacing <= Math.max(...xs); gx++) for (let gy = Math.ceil(Math.min(...ys) / spacing); gy * spacing <= Math.max(...ys); gy++) if (inside(gx * spacing, gy * spacing)) points.push([gx * spacing, gy * spacing, height(gx * spacing, gy * spacing), i, l + 1e9]);
      const m = [(a[0] + b[0] + c[0]) / 3, (a[1] + b[1] + c[1]) / 3, (a[2] + b[2] + c[2]) / 3, i, l]; points.push(m);
      // Split large faces, so one tip cannot vouch for a whole ceiling. The lowest layers carry themselves.
      const k = Math.min(24, Math.max(1, Math.ceil(Math.max(len(sub(b, a)), len(sub(c, b)), len(sub(a, c))) / REACH)));
      const take = (u, w) => { const p = [0, 1, 2].map(j => a[j] + u / k * (b[j] - a[j]) + w / k * (c[j] - a[j])); if (p[2] > 1.5) samples.push([...p, l / (k * k)]); };
      for (let u = 0; u < k; u++) for (let w = 0; u + w < k; w++) { take(u + 1 / 3, w + 1 / 3); if (u + w < k - 1) take(u + 2 / 3, w + 2 / 3); }
    }
    if (several) { // overlapping solids: ignore overhangs inside solid material
      const inside = p => { const x = p[0] + 1.37e-5, y = p[1] + 2.11e-5, z = p[2] - 1e-4; let depth = 0; for (const i of near(x, x, y, y)) { const o = i * 9; if (slopeOf[i] && Math.min(t[o + 2], t[o + 5], t[o + 8]) < z && crosses([x, y, z], [x, y, -1], t, o)) depth -= Math.sign(slopeOf[i]); } return depth > 0; };
      for (const list of [samples, points]) { let k = 0; for (const p of list) if (!inside(p)) list[k++] = p; list.length = k; }
    }
    if (!samples.length) return { t: new Float64Array(0), count: 0, onModel: 0, covered: 1, needed: false };
    points.sort((a, b) => b[4] - a[4]);
    const placed = [], buckets = new Map(), key = (x, y) => Math.floor(x / spacing) + ',' + Math.floor(y / spacing), close = (p, d) => { for (let i = -1; i < 2; i++) for (let j = -1; j < 2; j++) for (const q of buckets.get(key(p[0] + i * spacing, p[1] + j * spacing)) || []) if (Math.hypot(p[0] - q[0], p[1] - q[1]) < d && Math.abs(p[2] - q[2]) < 2 * spacing) return true; return false; };
    const out = []; let attempts = 0;
    const lift = (i, r) => { const s = Math.abs(slopeOf[i]); return r * Math.sqrt(1 - s * s) / s; };
    const below = (x, y, z, face) => { let floor = 0, under = -1; for (const i of near(x, x, y, y)) { const o = i * 9; if (i === face || Math.min(t[o + 2], t[o + 5], t[o + 8]) >= z) continue; if (crosses([x, y, z - 1e-6], [x, y, -1], t, o)) { const s = slopeOf[i], a = at(t, o), v = cross(sub(at(t, o + 3), a), sub(at(t, o + 6), a)); if (!s) continue; const h = a[2] - (v[0] * (x - a[0]) + v[1] * (y - a[1])) / v[2]; if (h < z - 1e-6 && h > floor) { floor = h; under = i; } } } return { floor, under }; };
    for (const p of points) {
      if (placed.length >= limit || attempts > 30000) break; if (close(p, .7 * spacing)) continue; attempts++;
      const [x, y, z, face] = p, top = z - gap - lift(face, tip), { floor, under } = below(x, y, z, face);
      if (under >= 0 && slopeOf[under] < .45) continue; // steep floor, or already inside solid material
      const bottom = under < 0 ? 0 : floor + gap + lift(under, tip), tall = top - bottom; if (tall < 4 * tip) continue;
      for (const r of [Math.max(radius, Math.min(2.5, tall / 40)), radius * .6]) {
        const cone = Math.min(2 * r, tall * (under < 0 ? .6 : .4)), body = Math.min(r, tip + cone / 2), end = [[top - cone, body], [top, tip]];
        const shapes = under >= 0 ? [[[bottom, tip], [bottom + cone, body], ...end]] : [[[0, body * 2.2], [Math.min(.6, tall * .2), body * 2.2], [Math.min(1.6, tall * .38), body], ...end], [[0, body], ...end]];
        const wide = 1 / Math.cos(Math.PI / SIDES), found = shapes.find(s => !hits(t, near, x, y, s.map(([q, w]) => [q, w * wide]))); if (!found) continue;
        columns.push({ mesh: decorate(x, y, found, kind), x, y, top, bottom, onModel: under >= 0 }); placed.push(p); const k = key(x, y); buckets.set(k, [...(buckets.get(k) || []), p]); break;
      }
    }
    const clear = mesh => !touches(t, near, mesh), floorAt = (x, y, z) => { const { floor, under } = below(x, y, z, -1); return under < 0 ? { z: 0, onModel: false } : slopeOf[under] < .45 ? null : { z: floor + gap + lift(under, tip), onModel: true }; };
    if (style === 'tree-network') columns = trees(columns, radius, tip, floorAt, clear); else if (style === 'cathedral-network') arches(columns, radius, clear);
    for (const c of columns) for (const v of c.mesh) out.push(v);
    let area = 0, good = 0; for (const s of samples) { area += s[3]; if (close(s, REACH)) good += s[3]; }
    return { t: Float64Array.from(out), count: columns.length, onModel: columns.filter(c => c.onModel).length, tips: placed.length, covered: good / area, needed: true };
  }

  // ---- output -------------------------------------------------------------
  const join = (a, b) => { const o = new Float64Array(a.length + b.length); o.set(a); o.set(b, a.length); return o; };
  function toStl(t) {
    const n = t.length / 9, b = new ArrayBuffer(84 + n * 50), v = new DataView(b); v.setUint32(80, n, true);
    for (let i = 0; i < n; i++) { const o = i * 9, c = cross(sub(at(t, o + 3), at(t, o)), sub(at(t, o + 6), at(t, o))), l = len(c) || 1; for (let k = 0; k < 12; k++) v.setFloat32(84 + i * 50 + k * 4, k < 3 ? c[k] / l : t[o + k - 3], true); }
    return new Uint8Array(b);
  }
  const CRC = new Uint32Array(256).map((_, n) => { for (let k = 0; k < 8; k++) n = n & 1 ? 0xedb88320 ^ n >>> 1 : n >>> 1; return n; });
  const crc = b => { let c = -1; for (let i = 0; i < b.length; i++) c = CRC[(c ^ b[i]) & 255] ^ c >>> 8; return (c ^ -1) >>> 0; };
  async function zip(files) {
    const parts = [], central = []; let offset = 0;
    for (const [name, text] of files) {
      const raw = new TextEncoder().encode(text), title = new TextEncoder().encode(name); let data = raw, method = 0;
      if (typeof CompressionStream !== 'undefined') try { data = new Uint8Array(await new Response(new Blob([raw]).stream().pipeThrough(new CompressionStream('deflate-raw'))).arrayBuffer()); method = 8; } catch (e) { data = raw; method = 0; }
      const head = new DataView(new ArrayBuffer(26)); head.setUint16(0, 20, true); head.setUint16(4, method, true); head.setUint16(8, 33, true); head.setUint32(10, crc(raw), true); head.setUint32(14, data.length, true); head.setUint32(18, raw.length, true); head.setUint16(22, title.length, true);
      const h = new Uint8Array(head.buffer), c = new DataView(new ArrayBuffer(14)); c.setUint32(10, offset, true);
      parts.push(new Uint8Array([80, 75, 3, 4]), h, title, data); central.push(new Uint8Array([80, 75, 1, 2, 20, 0]), h, new Uint8Array(c.buffer), title); offset += 30 + title.length + data.length;
    }
    const size = central.reduce((s, b) => s + b.length, 0), end = new DataView(new ArrayBuffer(22)); end.setUint32(0, 0x06054b50, true); end.setUint16(8, files.length, true); end.setUint16(10, files.length, true); end.setUint32(12, size, true); end.setUint32(16, offset, true);
    return new Uint8Array(await new Blob([...parts, ...central, new Uint8Array(end.buffer)]).arrayBuffer());
  }
  // Model and supports are one mesh object: slicers may drop separate objects
  // to the bed one by one, which would pull supports out of place.
  async function to3mf(model, support, shift = [0, 0, 0]) {
    const f = v => String(+v.toFixed(5)), v = [], s = []; let base = 0;
    for (const t of [model, support]) {
      if (!t.length) continue; const { points, faces } = weld(t, 1e-5);
      for (const p of points) v.push(`<vertex x="${f(p[0])}" y="${f(p[1])}" z="${f(p[2])}"/>`);
      for (let i = 0; i < faces.length; i += 3) s.push(`<triangle v1="${faces[i] + base}" v2="${faces[i + 1] + base}" v3="${faces[i + 2] + base}"/>`);
      base += points.length;
    }
    const xml = `<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02"><metadata name="Application">STL Model Inspector</metadata><resources><object id="1" name="Model" type="model"><mesh><vertices>${v.join('')}</vertices><triangles>${s.join('')}</triangles></mesh></object></resources><build><item objectid="1" transform="1 0 0 0 1 0 0 0 1 ${shift.map(f).join(' ')}"/></build></model>`;
    return zip([['[Content_Types].xml', '<?xml version="1.0" encoding="UTF-8"?>\n<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>'], ['_rels/.rels', '<?xml version="1.0" encoding="UTF-8"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>'], ['3D/3dmodel.model', xml]]);
  }

  function prepare(t, { bed = [220, 220, 250], support = true, turn = true, angle = 45, scale = 1, style = 'normal' } = {}) {
    if (scale !== 1) t = t.map(v => v * scale);
    const fixed = repair(t); if (!fixed.closed) return { ok: false, repair: fixed.report, model: fixed.t, after: fixed.after };
    const laid = turn ? orient(fixed.t, angle) : { t: ground(fixed.t), turned: false };
    let model = laid.t, { size } = bounds(model);
    const fits = s => s.every((v, i) => v <= bed[i] + 1e-6); let spun = false;
    if (!fits(size) && fits([size[1], size[0], size[2]])) { const q = new Float64Array(model.length); for (let i = 0; i < q.length; i += 3) { q[i] = -model[i + 1]; q[i + 1] = model[i]; q[i + 2] = model[i + 2]; } model = q; size = bounds(model).size; spun = true; }
    const several = Engine.inspect(model).edge_connected_components > 1, s = support ? supports(model, { angle, several, style, ...(style === 'normal' ? {} : { radius: 1.5, spacing: 5, tip: .4 }) }) : { t: new Float64Array(0), count: 0, needed: supports(model, { angle, several, limit: 0 }).needed, covered: 0 };
    const state = !s.needed ? 'not-needed' : !support ? 'left-to-slicer' : !s.count ? 'missing' : s.covered >= ENOUGH ? 'enough' : 'partial', cuts = crossings(model), longest = Math.max(...size);
    let touch = 0; for (let o = 0; o < model.length; o += 9) if (Math.max(model[o + 2], model[o + 5], model[o + 8]) < Math.max(1e-4 * size[2], 1e-6)) touch += len(cross(sub(at(model, o + 3), at(model, o)), sub(at(model, o + 6), at(model, o)))) / 2;
    const whole = s.count ? bounds(join(model, s.t)).size : size;
    const attention = []; if (!fits(whole)) attention.push('too-big'); if (state === 'missing' || state === 'partial') attention.push('supports'); if (cuts) attention.push('crossing-surfaces'); if (longest < 3 || longest > 1500) attention.push('units');
    return { ok: true, attention, state, crossings: cuts, repair: fixed.report, turned: laid.turned || spun, model, supports: s, brim: touch < .02 * size[0] * size[1], size: whole, fits: fits(whole), after: Engine.inspect(model) };
  }
  const api = { repair, orient, supports, crossings, STYLES, prepare, to3mf, toStl, join, bounds };
  if (typeof module !== 'undefined') module.exports = api; else root.Prep = api;
})(typeof globalThis !== 'undefined' ? globalThis : this);
