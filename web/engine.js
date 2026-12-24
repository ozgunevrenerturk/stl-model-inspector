// STL parsing and mesh checks for the browser. Mirrors stl_model_inspector.core;
// tests/test_web_engine.py keeps both engines in agreement.
(function (root) {
  'use strict';
  const MAX_FACES = 2000000;

  function parseAscii(text) {
    const out = [];
    let solid = false, blocks = 0, facet = null;
    const lines = text.split(/\r\n|\r|\n/);
    const fail = (i, why) => { throw new Error(`Line ${i + 1}: ${why}`); };
    for (let i = 0; i < lines.length; i++) {
      const words = lines[i].trim().split(/\s+/);
      if (!words[0]) continue;
      const key = words[0].toLowerCase();
      if (key === 'vertex') {
        if (!facet || words.length !== 4) fail(i, 'unexpected vertex');
        for (let k = 1; k < 4; k++) {
          const v = Number(words[k]);
          if (!Number.isFinite(v)) fail(i, 'invalid coordinate');
          facet.push(v);
        }
      } else if (key === 'facet') {
        if (!solid || facet) fail(i, 'unexpected facet');
        facet = [];
      } else if (key === 'endfacet') {
        if (!facet || facet.length !== 9) fail(i, 'a facet needs three vertices');
        for (const v of facet) out.push(v);
        facet = null;
        if (out.length / 9 > MAX_FACES) throw new Error('More than 2 million triangles.');
      } else if (key === 'solid') {
        if (solid) fail(i, 'nested solid');
        solid = true;
      } else if (key === 'endsolid') {
        if (!solid || facet) fail(i, 'unexpected endsolid');
        solid = false; blocks++;
      } else if (key !== 'outer' && key !== 'endloop') fail(i, `unknown keyword "${words[0].slice(0, 20)}"`);
    }
    if (solid || !blocks || !out.length) throw new Error('The text STL is incomplete.');
    return Float64Array.from(out);
  }

  function parse(buffer) {
    const bytes = new Uint8Array(buffer);
    if (!bytes.length) throw new Error('This file is empty.');
    const start = new TextDecoder('latin1').decode(bytes.subarray(0, 84));
    const looksText = /^(\xef\xbb\xbf)?\s*solid/i.test(start);
    let textError = null;
    if (looksText) {
      try { return parseAscii(new TextDecoder('utf-8').decode(bytes)); } catch (e) { textError = e; }
      if (!/[\x00-\x08\x0e-\x1f]/.test(start)) throw textError;
    }
    if (bytes.length < 84) throw new Error('This is not an STL file.');
    const view = new DataView(buffer), n = view.getUint32(80, true);
    if (!n || 84 + n * 50 > bytes.length) throw new Error(n && n <= MAX_FACES ? 'This STL is cut off before its last triangle.' : 'This is not an STL file.');
    if (n > MAX_FACES) throw new Error('More than 2 million triangles.');
    const out = new Float64Array(n * 9);
    for (let i = 0; i < n; i++) for (let k = 0; k < 9; k++) {
      const v = view.getFloat32(84 + i * 50 + 12 + k * 4, true);
      if (!Number.isFinite(v)) throw new Error('This STL contains invalid coordinates.');
      out[i * 9 + k] = v;
    }
    return out;
  }

  function rint(x) { const r = Math.round(x); return r - x === 0.5 && r % 2 ? r - 1 : r; }

  // Open-addressing map from integer tuples to ids, without per-key objects.
  function table(expected, width) {
    let size = 16; while (size < expected * 2) size *= 2;
    const slots = new Int32Array(size).fill(-1), keys = new Float64Array(expected * width);
    let count = 0;
    return {
      get size() { return count; }, keys,
      id(a, b, c) {
        let h = (Math.imul(a | 0, 73856093) ^ Math.imul(b | 0, 19349663) ^ Math.imul(c | 0, 83492791));
        h ^= h >>> 15; h = Math.imul(h, 0x2c1b3c6d); h ^= h >>> 13; h &= size - 1;
        for (;;) {
          const s = slots[h];
          if (s < 0) {
            slots[h] = count; const o = count * width;
            keys[o] = a; keys[o + 1] = b; if (width > 2) keys[o + 2] = c;
            return count++;
          }
          const o = s * width;
          if (keys[o] === a && keys[o + 1] === b && (width < 3 || keys[o + 2] === c)) return s;
          h = (h + 1) & (size - 1);
        }
      }
    };
  }

  function inspect(t, tolerance = 1e-5) {
    const n = t.length / 9, min = [Infinity, Infinity, Infinity], max = [-Infinity, -Infinity, -Infinity];
    for (let i = 0; i < t.length; i++) { const k = i % 3, v = t[i]; if (v < min[k]) min[k] = v; if (v > max[k]) max[k] = v; }
    const verts = table(n * 3, 3), v = new Int32Array(n * 3);
    for (let i = 0; i < n * 3; i++) v[i] = verts.id(rint((t[i * 3] - min[0]) / tolerance), rint((t[i * 3 + 1] - min[1]) / tolerance), rint((t[i * 3 + 2] - min[2]) / tolerance));
    let area = 0, volume = 0;
    const degenerate = [], duplicate = [], usable = new Uint8Array(n), seen = table(n, 3);
    for (let i = 0; i < n; i++) {
      const o = i * 9, ax = t[o] - min[0], ay = t[o + 1] - min[1], az = t[o + 2] - min[2];
      const bx = t[o + 3] - min[0], by = t[o + 4] - min[1], bz = t[o + 5] - min[2], cx = t[o + 6] - min[0], cy = t[o + 7] - min[1], cz = t[o + 8] - min[2];
      const ux = bx - ax, uy = by - ay, uz = bz - az, wx = cx - ax, wy = cy - ay, wz = cz - az;
      const a = Math.hypot(uy * wz - uz * wy, uz * wx - ux * wz, ux * wy - uy * wx) / 2;
      area += a;
      volume += (ax * (by * cz - bz * cy) + ay * (bz * cx - bx * cz) + az * (bx * cy - by * cx)) / 6;
      const p = v[i * 3], q = v[i * 3 + 1], r = v[i * 3 + 2];
      if (a <= tolerance * tolerance || p === q || q === r || r === p) { degenerate.push(i); continue; }
      usable[i] = 1;
      const lo = Math.min(p, q, r), hi = Math.max(p, q, r), before = seen.size;
      seen.id(lo, p + q + r - lo - hi, hi);
      if (seen.size === before) duplicate.push(i);
    }
    const edges = table(n * 3, 2), edgeOf = new Int32Array(n * 3).fill(-1);
    const uses = new Int32Array(n * 3), forward = new Int32Array(n * 3), first = new Int32Array(n * 3).fill(-1);
    const parent = new Int32Array(n).map((_, i) => i);
    const find = i => { while (parent[i] !== i) { parent[i] = parent[parent[i]]; i = parent[i]; } return i; };
    let parts = 0;
    for (let i = 0; i < n; i++) {
      if (!usable[i]) continue;
      parts++;
      for (let k = 0; k < 3; k++) {
        const a = v[i * 3 + k], b = v[i * 3 + (k + 1) % 3], e = edges.id(Math.min(a, b), Math.max(a, b), 0);
        edgeOf[i * 3 + k] = e; uses[e]++; if (a < b) forward[e]++;
        if (first[e] < 0) first[e] = i; else { const x = find(i), y = find(first[e]); if (x !== y) { parent[x] = y; parts--; } }
      }
    }
    const kind = e => uses[e] === 1 ? 1 : uses[e] > 2 ? 2 : uses[e] === 2 && forward[e] !== 1 ? 3 : 0;
    const count = [0, 0, 0, 0];
    for (let e = 0; e < edges.size; e++) count[kind(e)]++;
    const faces = [null, [], [], []], open = [];
    for (let i = 0; i < n; i++) {
      if (!usable[i]) continue;
      const hit = [0, 0, 0, 0];
      for (let k = 0; k < 3; k++) {
        const c = kind(edgeOf[i * 3 + k]); hit[c] = 1;
        if (c === 1) { const a = (i * 3 + k) * 3, b = (i * 3 + (k + 1) % 3) * 3; open.push(t[a], t[a + 1], t[a + 2], t[b], t[b + 1], t[b + 2]); }
      }
      for (let c = 1; c < 4; c++) if (hit[c]) faces[c].push(i);
    }
    const closed = parts > 0 && !count[1] && !count[2] && !count[3] && !degenerate.length && !duplicate.length;
    return {
      triangle_count: n, bounds_min: min, bounds_max: max, surface_area: area,
      edge_connected_components: parts, closed_consistent_edges: closed, signed_volume_candidate: closed ? volume : null,
      boundary_edges: count[1], non_manifold_edges: count[2], winding_conflict_edges: count[3],
      issues: { degenerate_faces: degenerate, duplicate_faces: duplicate, boundary_faces: faces[1], non_manifold_faces: faces[2], winding_conflict_faces: faces[3] },
      open_edges: open
    };
  }

  // Downward area steeper than `angle` from vertical-wall safe range, bed contact excluded.
  function overhangArea(t, angle, bed, height) {
    const limit = Math.sin(angle * Math.PI / 180), eps = Math.max(height * 1e-9, 1e-8); let sum = 0;
    for (let o = 0; o < t.length; o += 9) {
      const ux = t[o + 3] - t[o], uy = t[o + 4] - t[o + 1], uz = t[o + 5] - t[o + 2], wx = t[o + 6] - t[o], wy = t[o + 7] - t[o + 1], wz = t[o + 8] - t[o + 2];
      const x = uy * wz - uz * wy, y = uz * wx - ux * wz, z = ux * wy - uy * wx, len = Math.hypot(x, y, z);
      if (len > 0 && z < -len * limit && Math.max(t[o + 2], t[o + 5], t[o + 8]) > bed + eps) sum += len / 2;
    }
    return sum;
  }

  const api = { parse, inspect, overhangArea };
  if (typeof module !== 'undefined') module.exports = api; else root.Engine = api;
})(typeof globalThis !== 'undefined' ? globalThis : this);
