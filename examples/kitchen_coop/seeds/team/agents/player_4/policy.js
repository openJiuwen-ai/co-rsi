// Cooperative kitchen baseline: one deterministic global planner shared by all
// four seats (identical public state => identical plan; each seat runs its slice).
// Loop: crate -> board chop -> vessel -> stove -> plate -> pass, plus plate
// washing/reuse, belt or hatch hand-off on split maps, and burn rescue.
const DIRS = [[1, 0], [-1, 0], [0, 1], [0, -1]];
const CODE_OF = { tomato: 'T', onion: 'O', mushroom: 'M', cabbage: 'L', shrimp: 'S', rice: 'R' };
const PLATE_VEG = { tomato: 'tomato:chopped', cabbage: 'cabbage:chopped' };
const VESSEL_ING = {
  tomato_soup: { vessel: 'pot', ing: { tomato: 3 } },
  onion_mushroom_soup: { vessel: 'pot', ing: { onion: 2, mushroom: 1 } },
  'rice:cooked': { vessel: 'pot', ing: { rice: 1 } },
  'shrimp:fried': { vessel: 'pan', ing: { shrimp: 1 } },
};
const VESSEL_COMPS = ['tomato_soup', 'onion_mushroom_soup', 'rice:cooked', 'shrimp:fried'];
const isVesselComp = c => VESSEL_COMPS.indexOf(c) >= 0;

let CACHE = { id: null };
let BLOCK = {};          // item id -> tick until which this seat will not re-take it
let MEMLEVEL = null;

function intended(kind, contents, exact) {
  const cnt = {};
  for (const n of contents) cnt[n] = (cnt[n] || 0) + 1;
  if (!contents.length) return null;
  for (const comp of VESSEL_COMPS) {
    const r = VESSEL_ING[comp];
    if (!r || r.vessel !== kind) continue;
    let ok = true, total = 0;
    for (const n in cnt) {
      if (!r.ing[n] || cnt[n] > r.ing[n]) { ok = false; break; }
      total += cnt[n];
    }
    if (!ok) continue;
    if (exact) {
      let need = 0;
      for (const n in r.ing) need += r.ing[n];
      if (total !== need) continue;
    }
    return comp;
  }
  return null;
}
function doneComp(v) {
  if (!v || (v.kind !== 'pot' && v.kind !== 'pan') || v.state !== 'done') return null;
  return intended(v.kind, v.contents || [], true);
}
function sameSet(a, b) {
  if (!a || !b || a.length !== b.length) return false;
  const x = a.slice().sort(), y = b.slice().sort();
  for (let i = 0; i < x.length; i++) if (x[i] !== y[i]) return false;
  return true;
}
function canAdd(plate, comp) {
  const c = plate.contents || [];
  if (!plate.clean || c.length >= 3 || c.indexOf(comp) >= 0) return false;
  if (c.length && (comp.indexOf('soup') >= 0 || c.some(v => v.indexOf('soup') >= 0))) return false;
  return true;
}
function count(xs) { const m = {}; for (const x of xs) m[x] = (m[x] || 0) + 1; return m; }

function statics(o) {
  const L = o.level;
  if (CACHE.id === L.id) return CACHE;
  const rows = L.rows, tiles = {};
  for (let y = 0; y < L.height; y++) {
    for (let x = 0; x < L.width; x++) {
      const ch = rows[y][x];
      (tiles[ch] = tiles[ch] || []).push([x, y]);
    }
  }
  CACHE = { id: L.id, rows: rows, W: L.width, H: L.height, tiles: tiles, pairs: L.pairs || {}, ret: L.ret };
  return CACHE;
}

function bfs(start, walk, S) {
  let s = start;
  if (!walk(s[0], s[1])) {
    let best = null, bd = 1e9;
    for (let y = 0; y < S.H; y++) for (let x = 0; x < S.W; x++) {
      if (!walk(x, y)) continue;
      const d = Math.abs(x - start[0]) + Math.abs(y - start[1]);
      if (d < bd) { bd = d; best = [x, y]; }
    }
    s = best || start;
  }
  const dist = new Map(), prev = new Map();
  const k = (x, y) => x * 1000 + y;
  dist.set(k(s[0], s[1]), 0);
  const q = [s];
  for (let i = 0; i < q.length; i++) {
    const x = q[i][0], y = q[i][1], d = dist.get(k(x, y));
    for (const dd of DIRS) {
      const nx = x + dd[0], ny = y + dd[1];
      if (!walk(nx, ny)) continue;
      const nk = k(nx, ny);
      if (dist.has(nk)) continue;
      dist.set(nk, d + 1);
      prev.set(nk, [x, y]);
      q.push([nx, ny]);
    }
  }
  return { dist: dist, prev: prev };
}
const key1 = (t) => t[0] * 1000 + t[1];

function endpoint(R, tile) {
  let best = null, bd = 1e9;
  const own = R.dist.get(key1(tile));
  if (own !== undefined) { best = tile; bd = own; }
  for (const d of DIRS) {
    const p = [tile[0] + d[0], tile[1] + d[1]];
    const v = R.dist.get(key1(p));
    if (v !== undefined && v < bd) { bd = v; best = p; }
  }
  return best ? { end: best, cost: bd } : null;
}
function costOf(R, tile) {
  const e = endpoint(R, tile);
  return e ? e.cost : Infinity;
}
function pathOf(R, tile) {
  const e = endpoint(R, tile);
  if (!e) return null;
  const path = [e.end];
  let cur = e.end, guard = 0;
  while (guard++ < 4096) {
    const pr = R.prev.get(key1(cur));
    if (!pr) break;
    path.unshift(pr); cur = pr;
  }
  return path;
}
function inReach(c, tile) {
  const dx = c.x - Math.max(tile[0], Math.min(c.x, tile[0] + 1));
  const dy = c.y - Math.max(tile[1], Math.min(c.y, tile[1] + 1));
  return Math.hypot(dx, dy) <= 0.62;
}

function makePlan(o, reach) {
  const S = statics(o);
  const W = S.W, H = S.H;
  const tick = o.tick;
  const codeAt = (t) => (t && t[0] >= 0 && t[1] >= 0 && t[0] < W && t[1] < H) ? S.rows[t[1]][t[0]] : '#';
  const hatchClosed = !!(o.level.hatch && o.level.hatch.state === 'closed');

  const tileItem = new Map(), held = [null, null, null, null];
  const plates = [], vessels = [], chops = [], raws = [], floors = [];
  for (const it of o.items) {
    const loc = it.loc;
    if (loc.chef !== undefined) { held[loc.chef] = it; continue; }
    if (loc.stack !== undefined) continue;
    if (loc.tile !== undefined) {
      tileItem.set(loc.tile[0] + ',' + loc.tile[1], it);
      if (it.kind === 'plate') plates.push(it);
      else if (it.kind === 'pot' || it.kind === 'pan') vessels.push(it);
      else if (it.kind === 'ingredient') { if (it.state === 'chopped') chops.push(it); else raws.push(it); }
    } else if (loc.floor !== undefined) floors.push(it);
  }
  const stacks = o.stacks || {};
  const rack = [], ret = [], sink = [];
  for (const key in stacks) {
    const at = key.indexOf('@');
    const kind = key.slice(0, at);
    const tile = key.slice(at + 1).split(',').map(Number);
    if (kind === 'rack') rack.push({ tile: tile, n: stacks[key] });
    else if (kind === 'return') ret.push({ tile: tile, n: stacks[key] });
    else sink.push({ tile: tile, n: (stacks[key] || []).length });
  }
  const rackN = rack.reduce((a, b) => a + b.n, 0);
  const retN = ret.reduce((a, b) => a + b.n, 0);
  const sinkN = sink.reduce((a, b) => a + b.n, 0);

  const recipes = o.recipes || {};
  const orders = (o.orders || []).slice().sort((a, b) => a.remaining_ticks - b.remaining_ticks || a.id - b.id);
  const compsOf = r => (recipes[r] || {}).components || [];

  // ---- pooled demand -------------------------------------------------------
  const poolComp = {}, poolVeg = {};
  const inc = (m, k) => { m[k] = (m[k] || 0) + 1; };
  for (const p of plates) if (p.clean) for (const c of p.contents || []) inc(poolComp, c);
  for (const h of held) if (h && h.kind === 'plate' && h.clean) for (const c of h.contents || []) inc(poolComp, c);
  const addVessel = v => {
    const c = doneComp(v) || intended(v.kind, v.contents || [], false);
    if (c) inc(poolComp, c);
  };
  for (const v of vessels) addVessel(v);
  for (const h of held) if (h && (h.kind === 'pot' || h.kind === 'pan')) addVessel(h);
  for (const it of chops) inc(poolVeg, it.name);
  for (const h of held) if (h && h.kind === 'ingredient' && h.state === 'chopped') inc(poolVeg, h.name);
  let riceFly = 0;
  for (const it of raws) { if (it.name === 'rice') riceFly++; else inc(poolVeg, it.name); }
  for (const h of held) if (h && h.kind === 'ingredient' && h.state !== 'chopped') { if (h.name === 'rice') riceFly++; else inc(poolVeg, h.name); }
  for (const it of floors) if (it.kind === 'ingredient') { if (it.state === 'chopped') inc(poolVeg, it.name); }

  const needVessel = {}, needDirect = {}, demanded = {}, globalNeed = {};
  // Impassable belts force tile-by-tile hand-off: a deep pipeline only creates
  // half-built parts on both sides of the wall, so keep it short there.
  const splitMap = ['>', '<', '^', 'v'].some(c => (S.tiles[c] || []).length > 0);
  const demandCap = splitMap ? 3 : 4;
  let planned = 0;
  for (const od of orders) {
    if (planned >= demandCap) break;
    planned++;
    for (const c of compsOf(od.recipe)) {
      demanded[c] = 1;
      if (isVesselComp(c)) {
        const r = VESSEL_ING[c];
        if (r) for (const n in r.ing) if (n !== 'rice') globalNeed[n] = (globalNeed[n] || 0) + r.ing[n];
      } else {
        const n = c.split(':')[0];
        globalNeed[n] = (globalNeed[n] || 0) + 1;
      }
      if ((poolComp[c] || 0) > 0) { poolComp[c]--; continue; }
      if (isVesselComp(c)) needVessel[c] = (needVessel[c] || 0) + 1;
      else needDirect[c] = (needDirect[c] || 0) + 1;
    }
  }
  const allNeed = {};
  for (const od of orders) for (const c3 of compsOf(od.recipe)) {
    if (isVesselComp(c3)) { const r3 = VESSEL_ING[c3]; if (r3) for (const n3 in r3.ing) if (n3 !== 'rice') allNeed[n3] = (allNeed[n3] || 0) + r3.ing[n3]; }
    else { const n3 = c3.split(':')[0]; allNeed[n3] = (allNeed[n3] || 0) + 1; }
  }
  const needUnits = {};
  const necessity = (name, n) => { needUnits[name] = (needUnits[name] || 0) + n; };
  // active vessel plans: fill what the vessels themselves still miss
  const plans = [];
  const reservations = Object.assign({}, needVessel);
  for (const v of vessels.concat(held.filter(h => h && (h.kind === 'pot' || h.kind === 'pan')))) {
    if (v.state === 'done' || v.state === 'burnt') continue;
    let comp = intended(v.kind, v.contents || [], false);
    if (!comp) {
      if ((v.contents || []).length) continue;
      let pick = null, best = 0;
      for (const c2 in reservations) {
        const r2 = VESSEL_ING[c2];
        if (!r2 || r2.vessel !== v.kind || reservations[c2] <= 0) continue;
        if (reservations[c2] > best) { best = reservations[c2]; pick = c2; }
      }
      if (!pick) continue;
      reservations[pick] -= 1;
      comp = pick;
    } else if (!demanded[comp]) continue;
    const r = VESSEL_ING[comp], have = count(v.contents || []);
    const miss = {};
    for (const name in r.ing) {
      const m = r.ing[name] - (have[name] || 0);
      if (m > 0) { miss[name] = m; necessity(name, m); }
    }
    plans.push({ id: v.id, tile: v.loc.tile, held: v.loc.chef !== undefined, comp: comp, miss: miss });
  }
  for (const c in needDirect) necessity(c.split(':')[0], needDirect[c]);
  for (const name in needUnits) {
    const avail = name === 'rice' ? riceFly : (poolVeg[name] || 0);
    needUnits[name] = Math.max(0, Math.min(3, needUnits[name] - avail));
  }

  // ---- station helpers -----------------------------------------------------
  const freeAt = (code, s) => {
    let best = null, bd = Infinity;
    for (const t of (S.tiles[code] || [])) {
      if (tileItem.has(t[0] + ',' + t[1])) continue;
      const c = costOf(reach[s], t);
      if (c < bd) { bd = c; best = t; }
    }
    return best;
  };
  const nearestT = (list, s) => {
    let best = null, bd = Infinity;
    for (const t of list) { const c = costOf(reach[s], t); if (c < bd) { bd = c; best = t; } }
    return best;
  };
  const nearestE = (list, s) => {
    let best = null, bd = Infinity;
    for (const e of list) { const c = costOf(reach[s], e.tile); if (c < bd) { bd = c; best = e; } }
    return best;
  };
  const passT = (S.tiles.P || []).slice(), binT = (S.tiles.X || []).slice();
  const fires = (o.fires || []).filter(f => costOf(reach[0], [f[0], f[1]]) !== Infinity ||
    costOf(reach[1], [f[0], f[1]]) !== Infinity || costOf(reach[2], [f[0], f[1]]) !== Infinity ||
    costOf(reach[3], [f[0], f[1]]) !== Infinity).map(f => ({ tile: [f[0], f[1]], hp: f[2] }));
  const deliverT = [].concat(S.tiles['>'] || [], S.tiles['<'] || [], S.tiles['^'] || [], S.tiles['v'] || []);
  if (hatchClosed) for (const t of (S.tiles['='] || [])) deliverT.push(t);
  const cratesOf = name => (S.tiles[CODE_OF[name]] || []);

  const cands = [];
  const push = (s, score, key, verb, tile, opt) => {
    if (!tile) return false;
    const c = costOf(reach[s], tile);
    if (c === Infinity) return false;
    const e = { s: s, score: score * 100 + Math.max(0, 26 - c * 3), key: key, verb: verb, tile: tile, cost: c };
    if (opt) for (const k in opt) e[k] = opt[k];
    cands.push(e);
    return true;
  };

  for (let s = 0; s < 4; s++) {
    const c = o.chefs[s], h = held[s];
    const doneV = vessels.filter(v => doneComp(v));
    const emptyPlateHolders = held.filter(x => x && x.kind === 'plate' && x.clean && !(x.contents || []).length).length;
    const freePlatesOnTiles = plates.filter(p => p.clean && !(p.contents || []).length).length;

    if (!h) {
      for (const p of plates) {
        if (!p.clean || !(p.contents || []).length) continue;
        const od = orders.find(od => sameSet(compsOf(od.recipe), p.contents));
        if (od) push(s, 1000 + ((recipes[od.recipe] || {}).base || 20), 'item:' + p.id, 'grab', p.loc.tile);
      }
      for (const it of raws) {
        if (!it.loc.tile) continue;
        if (BLOCK[it.id] && BLOCK[it.id] > tick) continue;
        if (codeAt(it.loc.tile) === 'B') push(s, 866, 'tile:' + it.loc.tile.join(','), 'use', it.loc.tile);
        else if (freeAt('B', s)) push(s, 864, 'item:' + it.id, 'grab', it.loc.tile);
        else if (it.name === 'rice' && codeAt(it.loc.tile) !== 'B') {
          const potOK = vessels.some(v => v.kind === 'pot' && v.state !== 'burnt' && v.state !== 'done' &&
            !(v.contents || []).length && v.loc.tile && costOf(reach[s], v.loc.tile) !== Infinity);
          if (potOK) push(s, 872, 'item:' + it.id, 'grab', it.loc.tile);
        }
      }
      for (const it of chops) {
        if (!it.loc.tile) continue;
        if (BLOCK[it.id] && BLOCK[it.id] > tick) continue;
        const want = (needUnits[it.name] || 0) > 0;
        const onBelt = '><^v'.indexOf(codeAt(it.loc.tile)) >= 0;
        if (want || onBelt) { push(s, 878, 'item:' + it.id, 'grab', it.loc.tile); continue; }
        if ((globalNeed[it.name] || 0) > 0 && deliverT.length) push(s, 700, 'item:' + it.id, 'grab', it.loc.tile);
      }
      for (const v of vessels) {
        if (!v.loc.tile) continue;
        if (v.state === 'cooking' && codeAt(v.loc.tile) !== 'H' && (v.contents || []).length) {
          push(s, 892, 'item:' + v.id, 'grab', v.loc.tile);
        } else if (v.state === 'done' && !doneComp(v) && codeAt(v.loc.tile) === 'H') {
          push(s, 886, 'item:' + v.id, 'grab', v.loc.tile);
        }
      }
      for (const v of doneV) {
        if (!v.loc.tile || codeAt(v.loc.tile) !== 'H') continue;
        const urgent = (v.done_age || 0) >= 40;
        const idle = rackN === 0 && freePlatesOnTiles === 0 && emptyPlateHolders === 0;
        if (!urgent && !idle) continue;
        if (!freeAt('C', s)) continue;
        push(s, urgent ? 901 : 899, 'item:' + v.id, 'grab', v.loc.tile);
      }
      for (const it of chops) {
        if (!it.loc.tile || codeAt(it.loc.tile) !== 'B') continue;
        if (BLOCK[it.id] && BLOCK[it.id] > tick) continue;
        push(s, 640, 'item:' + it.id, 'grab', it.loc.tile);
      }
      for (const name in needUnits) {
        if (needUnits[name] <= 0 || name === 'rice') continue;
        if (!freeAt('B', s)) continue;
        const t = nearestT(cratesOf(name), s);
        if (t) push(s, 806 + Math.min(18, needUnits[name] * 6), 'crate:' + t.join(','), 'grab', t);
      }
      if ((needUnits.rice || 0) > 0) {
        const potFree = vessels.some(v => v.kind === 'pot' && v.state !== 'burnt' && !(v.contents || []).length);
        if (potFree) {
          const t = nearestT(cratesOf('rice'), s);
          if (t) push(s, 810, 'crate:' + t.join(','), 'grab', t);
        }
      }
      if (doneV.length > emptyPlateHolders && rackN > 0) {
        const e = nearestE(rack, s);
        if (e) push(s, 972, 'tile:' + e.tile.join(','), 'grab', e.tile);
      }
      if (rackN > 0 && freePlatesOnTiles === 0 && emptyPlateHolders === 0 &&
          Object.keys(needDirect).length > 0 && chops.some(it => PLATE_VEG[it.name])) {
        const e = nearestE(rack, s);
        if (e) push(s, 858, 'tile:' + e.tile.join(','), 'grab', e.tile);
      }
      if (fires.length) {
        const assigned = fires[s % fires.length];
        for (const it of o.items || []) {
          if (it.kind !== 'extinguisher' || !it.loc || !it.loc.tile) continue;
          if (BLOCK[it.id] && BLOCK[it.id] > tick) continue;
          push(s, 1050, 'item:' + it.id, 'grab', it.loc.tile);
        }
        if (assigned) push(s, 1040, 'fire:' + assigned.tile.join(','), 'use', assigned.tile);
      }
      if (sinkN > 0 && (rackN === 0 || sinkN >= 3)) {
        const t = nearestT(sink.map(x => x.tile), s);
        if (t) push(s, 944, 'tile:' + t.join(','), 'use', t);
      }
      if (rackN === 0 && retN > 0) {
        const e = nearestE(ret, s);
        const openS = sink.some(x => x.n < 4);
        if (e && openS) push(s, 936, 'tile:' + e.tile.join(','), 'grab', e.tile);
      }
      for (const it of floors) {
        if (it.kind !== 'ingredient') continue;
        if (BLOCK[it.id] && BLOCK[it.id] > tick) continue;
        const t = [Math.floor(it.loc.floor[0]), Math.floor(it.loc.floor[1])];
        if (costOf(reach[s], t) === Infinity) continue;
        if ((needUnits[it.name] || 0) <= 0 && !(globalNeed[it.name] > 0)) continue;
        push(s, 838, 'floor:' + it.id, 'grab', t, { floor: true });
      }
      for (const pl of plans) {
        if (pl.held || !pl.tile) continue;
        for (const name in pl.miss) {
          for (const it of chops) {
            if (it.name !== name || !it.loc.tile) continue;
            if (BLOCK[it.id] && BLOCK[it.id] > tick) continue;
            push(s, 884, 'item:' + it.id, 'grab', it.loc.tile);
          }
        }
      }
      // Idle seat: pre-chop an ingredient every live order still needs. Lowest
      // priority, capped so it cannot crowd out planned work.
      if (!splitMap && !o.level.hatch && !cands.some(c => c.s === s) && raws.length + chops.length < 5 && freeAt('B', s)) {
        let bestN = null, bestD = 1;
        for (const name in allNeed) {
          if (name === 'rice') continue;
          const d = allNeed[name] - (poolVeg[name] || 0);
          if (d > bestD) { bestD = d; bestN = name; }
        }
        if (bestN) {
          const t = nearestT(cratesOf(bestN), s);
          if (t) push(s, 60, 'crate:' + t.join(','), 'grab', t);
        }
      }
    } else if (h.kind === 'plate') {
      if (!h.clean) {
        const openS = sink.find(x => x.n < 4);
        if (openS) push(s, 950, 'tile:' + openS.tile.join(','), 'grab', openS.tile);
      } else if ((h.contents || []).length) {
        const od = orders.find(od => sameSet(compsOf(od.recipe), h.contents));
        if (od) {
          const t = nearestT(passT, s);
          if (t) push(s, 1000 + ((recipes[od.recipe] || {}).base || 20), 'tile:' + t.join(','), 'grab', t);
        } else {
          const miss = [];
          for (const od of orders) {
            const comps = compsOf(od.recipe);
            if (comps.length <= h.contents.length) continue;
            let ok = true;
            for (const c2 of h.contents) if (comps.indexOf(c2) < 0) ok = false;
            if (!ok) continue;
            for (const c2 of comps) if (h.contents.indexOf(c2) < 0 && miss.indexOf(c2) < 0) miss.push(c2);
            if (miss.length) break;
          }
          let any = false;
          for (const m of miss) {
            for (const v of vessels) {
              if (!v.loc.tile || doneComp(v) !== m) continue;
              any = push(s, 964, 'item:' + v.id, 'grab', v.loc.tile) || any;
            }
            for (const it of chops) {
              if (!it.loc.tile || it.name + ':chopped' !== m) continue;
              any = push(s, 942, 'item:' + it.id, 'grab', it.loc.tile) || any;
            }
            for (const it of floors) {
              if (it.kind !== 'ingredient' || it.state !== 'chopped') continue;
              if (it.name + ':chopped' !== m) continue;
              const t = [Math.floor(it.loc.floor[0]), Math.floor(it.loc.floor[1])];
              any = push(s, 938, 'floor:' + it.id, 'grab', t, { floor: true }) || any;
            }
          }
          if (!any) {
            const t = nearestT(binT, s);
            if (t) push(s, 400, 'tile:' + t.join(','), 'grab', t);
          }
        }
      } else {
        let any = false;
        for (const v of vessels) {
          if (!v.loc.tile) continue;
          const comp = doneComp(v);
          if (!comp) continue;
          any = push(s, 966, 'item:' + v.id, 'grab', v.loc.tile) || any;
        }
        for (const it of chops) {
          if (!it.loc.tile) continue;
          if (!PLATE_VEG[it.name]) continue;
          if (!canAdd(h, PLATE_VEG[it.name])) continue;
          if (BLOCK[it.id] && BLOCK[it.id] > tick) continue;
          any = push(s, 944, 'item:' + it.id, 'grab', it.loc.tile) || any;
        }
        if (!any) {
          const spot = freeAt('C', s);
          if (spot) push(s, 26, 'tile:' + spot.join(','), 'grab', spot, { noPick: true });
          else {
            const t = nearestT((S.tiles.H || []), s);
            if (t) push(s, 20, 'wait:' + t.join(','), 'wait', t);
          }
        }
      }
    } else if (h.kind === 'extinguisher') {
      if (fires.length) {
        const assigned = fires[s % fires.length] || fires[0];
        push(s, 1030, 'fire:' + assigned.tile.join(','), 'use', assigned.tile);
      } else {
        const spot = freeAt('C', s);
        if (spot) push(s, 60, 'tile:' + spot.join(','), 'grab', spot, { noPick: true });
      }
    } else if (h.kind === 'pot' || h.kind === 'pan') {
      const comp = doneComp(h);
      const onStove = h.loc.tile && codeAt(h.loc.tile) === 'H';
      if (h.state === 'done' && comp) {
        let any = false;
        for (const p of plates) {
          if (!p.loc.tile || !canAdd(p, comp)) continue;
          any = push(s, 968, 'item:' + p.id, 'grab', p.loc.tile) || any;
        }
        if (!any && ((h.done_age || 0) >= 40 || (rackN === 0 && freePlatesOnTiles === 0 && emptyPlateHolders === 0))) {
          const spot = freeAt('C', s);
          if (spot) push(s, 898, 'tile:' + spot.join(','), 'grab', spot, { noPick: true });
        }
      } else if (h.state === 'done') {
        const spot = freeAt('C', s);
        if (spot) push(s, 890, 'tile:' + spot.join(','), 'grab', spot, { noPick: true });
      } else if (h.state === 'cooking') {
        const stove = freeAt('H', s);
        if (stove) push(s, 900, 'tile:' + stove.join(','), 'grab', stove, { noPick: true });
      } else if (!h.loc.tile || (codeAt(h.loc.tile) !== 'C' && codeAt(h.loc.tile) !== 'H')) {
        const spot = freeAt('C', s) || freeAt('H', s);
        if (spot) push(s, 210, 'tile:' + spot.join(','), 'grab', spot, { noPick: true });
      }
    } else if (h.kind === 'ingredient') {
      if (h.state === 'chopped') {
        const comp = h.name + ':chopped';
        let any = false;
        if (PLATE_VEG[h.name]) {
          for (const p of plates) {
            if (!p.loc.tile || !canAdd(p, comp)) continue;
            any = push(s, 890, 'item:' + p.id, 'grab', p.loc.tile) || any;
          }
        }
        for (const pl of plans) {
          if (pl.held || !pl.tile) continue;
          if (!(pl.miss[h.name] > 0)) continue;
          any = push(s, 896, 'item:' + pl.id, 'grab', pl.tile) || any;
        }
        if (!any) {
          const t = nearestT(deliverT.filter(t => !tileItem.has(t[0] + ',' + t[1])), s);
          if (t) push(s, 702, 'tile:' + t.join(','), 'grab', t, { noPick: true, deliver: true });
        }
        if (!any) {
          const spot = freeAt('C', s);
          if (spot) push(s, 150, 'tile:' + spot.join(','), 'grab', spot, { noPick: true });
        }
      } else if (h.name === 'rice') {
        let any = false;
        for (const v of vessels) {
          if (v.kind !== 'pot' || v.state === 'burnt' || !v.loc.tile) continue;
          if ((v.contents || []).length) continue;
          any = push(s, 896, 'item:' + v.id, 'grab', v.loc.tile) || any;
        }
        if (!any) {
          const t = nearestT(deliverT.filter(x => !tileItem.has(x[0] + ',' + x[1])), s);
          if (t) push(s, 704, 'tile:' + t.join(','), 'grab', t, { noPick: true, deliver: true });
        }
        if (!any) {
          const spot = freeAt('C', s);
          if (spot) push(s, 150, 'tile:' + spot.join(','), 'grab', spot, { noPick: true });
        }
      } else {
        const board = freeAt('B', s);
        if (board) push(s, 880, 'tile:' + board.join(','), 'grab', board, { noPick: true });
        else {
          const t = nearestT(deliverT.filter(t => !tileItem.has(t[0] + ',' + t[1])), s);
          if (t) push(s, 300, 'tile:' + t.join(','), 'grab', t, { noPick: true, deliver: true });
          else {
            const spot = freeAt('C', s);
            if (spot) push(s, 120, 'tile:' + spot.join(','), 'grab', spot, { noPick: true });
          }
        }
      }
    }
  }

  cands.sort((a, b) => b.score - a.score || a.s - b.s || (a.tile[0] - b.tile[0]) || (a.tile[1] - b.tile[1]));
  const usedSeat = {}, usedKey = {}, chosen = {};
  for (const c of cands) {
    if (usedSeat[c.s] || usedKey[c.key]) continue;
    usedSeat[c.s] = 1; usedKey[c.key] = 1; chosen[c.s] = c;
  }
  return chosen;
}

function moveAlong(c, path, tile) {
  if (!path || !path.length) return { action: {} };
  if (path.length === 1) {
    const dx = tile[0] + 0.5 - c.x, dy = tile[1] + 0.5 - c.y, d = Math.hypot(dx, dy) || 1;
    return { action: { move: [dx / d, dy / d] } };
  }
  const next = path[1];
  const dx = next[0] + 0.5 - c.x, dy = next[1] + 0.5 - c.y, d = Math.hypot(dx, dy);
  if (d < 0.04) return { action: {} };
  const far = path.length > 3 && c.dash_cooldown === 0;
  return { action: { move: [dx / d, dy / d], dash: far } };
}

export function act(observation, actionSpace) {
  const o = observation;
  try {
    const S = statics(o);
    if (MEMLEVEL !== o.level.id) { BLOCK = {}; MEMLEVEL = o.level.id; }
    const walk = (x, y) => x >= 0 && y >= 0 && x < S.W && y < S.H &&
      (S.rows[y][x] === '.' || (S.rows[y][x] === '=' && !!(o.level.hatch && o.level.hatch.state === 'open')));
    const reach = [];
    for (let s = 0; s < 4; s++) reach.push(bfs([Math.floor(o.chefs[s].x), Math.floor(o.chefs[s].y)], walk, S));
    const plan = makePlan(o, reach);
    const pick = plan[o.seat];
    if (!pick) return { action: {} };
    const me = o.chefs[o.seat], tile = pick.tile;
    if (pick.noPick && me.held) BLOCK[me.held] = o.tick + 45;
    if (pick.verb === 'wait') {
      if (inReach(me, tile)) return { action: {} };
      return moveAlong(me, pathOf(reach[o.seat], tile), tile);
    }
    if (pick.floor) {
      const it = (o.items || []).find(i => i.loc && i.loc.floor &&
        Math.floor(i.loc.floor[0]) === tile[0] && Math.floor(i.loc.floor[1]) === tile[1]);
      if (it && Math.hypot(me.x - it.loc.floor[0], me.y - it.loc.floor[1]) > 0.7) {
        const dx = it.loc.floor[0] - me.x, dy = it.loc.floor[1] - me.y, d = Math.hypot(dx, dy) || 1;
        return { action: { move: [dx / d, dy / d] } };
      }
      return { action: { act: pick.verb, target: tile } };
    }
    if (inReach(me, tile)) return { action: { act: pick.verb, target: tile } };
    return moveAlong(me, pathOf(reach[o.seat], tile), tile);
  } catch (e) {
    return { action: {} };
  }
}
