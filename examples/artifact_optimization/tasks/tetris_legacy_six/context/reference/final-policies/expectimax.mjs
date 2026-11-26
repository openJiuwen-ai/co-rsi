// Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
// Expectimax chance-node policy for six-player Tetris.
//
// Board state is COLS column bitmasks (bit y = row y occupied, y = 0 at the top of
// the 24 row buffer). Root moves are the engine legal placements; future pieces are
// enumerated with a straight vertical hard drop over every distinct rotation.
//
// The search is a chance-node expectimax: at every node the next piece type is a
// chance event whose probability comes from a 7-bag belief (a type already seen in
// the current bag cannot repeat), so the expectation is much sharper than uniform.
// Incoming garbage is applied at the end of the lock that cancels it, exactly as the
// engine does, and a bedrock pulse that falls inside the horizon is applied too.
//
// All plies use the same positional reward, so values are comparable across depths.
// The work is bounded by a deterministic operation budget plus a wall clock guard.

let COLS = 10;
let ROWS = 24;
let BEDROCK_TOP = 24; // rows >= BEDROCK_TOP are permanent solid bedrock rows
let CLEAR_MASK = (1 << 24) - 1;
let BED_MASK = 0;
let PULSE = false;

const DEATH = -1e7;
const MAXP = 40; // hard cap on enumerated placements per piece
const BUDGET1 = 6000; // placement evaluations for the wide pass
const BUDGET2 = 14000; // total placement evaluations per decision
const HARD_MS = 30; // wall clock guard for slow machines
const BEDROCK_TICKS = 600;
const PULSE_WINDOW = 70;
const DEPTH = 3; // lookahead pieces (root piece included)
const REFINE_ROOTS = 3; // top root moves re-scored with a third ply
const K2 = 3; // placements kept per piece at depth 2
const UNSEEN_PRIOR = 0.18;

// attackForLines from the engine: 1 -> 0, 2 -> 1, 3 -> 2, 4 -> 4, 5+ -> 0
function atk(c) {
  if (c === 2) return 1;
  if (c === 3) return 2;
  if (c === 4) return 4;
  return 0;
}

/* ---------------------------------------------------------------- shapes */

const BASE = {
  I: [[0, 0, 0, 0], [1, 1, 1, 1], [0, 0, 0, 0], [0, 0, 0, 0]],
  J: [[1, 0, 0], [1, 1, 1], [0, 0, 0]],
  L: [[0, 0, 1], [1, 1, 1], [0, 0, 0]],
  O: [[1, 1], [1, 1]],
  S: [[0, 1, 1], [1, 1, 0], [0, 0, 0]],
  T: [[0, 1, 0], [1, 1, 1], [0, 0, 0]],
  Z: [[1, 1, 0], [0, 1, 1], [0, 0, 0]],
};
const TYPES = ['I', 'J', 'L', 'O', 'S', 'T', 'Z'];

function rotCW(m) {
  const n = m.length;
  const o = [];
  for (let y = 0; y < n; y++) o.push(new Array(n).fill(0));
  for (let y = 0; y < n; y++) {
    for (let x = 0; x < n; x++) o[y][x] = m[n - 1 - x][y];
  }
  return o;
}

// FORMS[type] = [{ cells: [[dx,dy]...], cols: [[dx, lo, hi]...], size, minDy, maxDy }]
const FORMS = {};
const SPAWN_FORMS = {};
for (const type of TYPES) {
  const list = [];
  const seen = {};
  let m = BASE[type];
  for (let r = 0; r < 4; r++) {
    const cells = [];
    let minDy = 99;
    let maxDy = -99;
    const colMap = {};
    for (let y = 0; y < m.length; y++) {
      for (let x = 0; x < m[y].length; x++) {
        if (!m[y][x]) continue;
        cells.push([x, y]);
        if (y < minDy) minDy = y;
        if (y > maxDy) maxDy = y;
        const c = colMap[x];
        if (!c) colMap[x] = [x, y, y];
        else {
          if (y < c[1]) c[1] = y;
          if (y > c[2]) c[2] = y;
        }
      }
    }
    const colList = [];
    for (const k in colMap) colList.push(colMap[k]);
    const key = cells.map((c) => `${c[0]},${c[1]}`).sort().join(';');
    if (!seen[key]) {
      seen[key] = 1;
      list.push({ cells, cols: colList, size: m.length, minDy, maxDy });
    }
    m = rotCW(m);
  }
  FORMS[type] = list;
  SPAWN_FORMS[type] = list[0];
}

/* ------------------------------------------------------------- utilities */

const PC = new Uint8Array(1 << 13);
for (let i = 1; i < PC.length; i++) PC[i] = (i & 1) + PC[i >> 1];
function pc(v) {
  return PC[v & 0x1fff] + PC[(v >> 13) & 0x1fff];
}

function topRow(mask) {
  return 31 - Math.clz32(mask & -mask);
}

/* -------------------------------------------------------------- weights */

const W = {"attack":2.962,"bump":0.2686,"colTrans":0.0,"holes":7.9401,"lines":2.6736,"maxH":1.4717,"sumH":0.0914,"topRisk":7.6529,"wells":0.0};

/* ---------------------------------------------------------- bag belief */

// bagLeft[i] = 1 while type i can still appear in the current bag.
const bagLeft = new Float64Array(7).fill(1);
let bagTick = -1;
const typeWeight = new Float64Array(7);

function observePiece(type, tick) {
  if (tick === bagTick) return;
  bagTick = tick;
  const idx = TYPES.indexOf(type);
  if (idx < 0) return;
  if (bagLeft[idx] > 0) bagLeft[idx] = 0;
  else {
    for (let i = 0; i < 7; i++) bagLeft[i] = 1;
    bagLeft[idx] = 0;
  }
}

/* ---------------------------------------------------------------- core */

const heights = new Int32Array(16);

// Board quality only (no per-ply rewards), so plies can be summed consistently.
function positional(cols) {
  let holes = 0;
  let sumH = 0;
  let maxH = 0;
  let colTrans = 0;
  for (let x = 0; x < COLS; x++) {
    const m = cols[x];
    let h = 0;
    if (m !== 0) {
      h = ROWS - topRow(m);
      holes += h - pc(m);
      colTrans += pc(m ^ (m >> 1));
    }
    sumH += h;
    if (h > maxH) maxH = h;
    heights[x] = h;
  }
  let bump = 0;
  for (let x = 1; x < COLS; x++) {
    const d = heights[x] - heights[x - 1];
    bump += d < 0 ? -d : d;
  }
  let wells = 0;
  if (W.wells !== 0) {
    for (let x = 0; x < COLS; x++) {
      const left = x === 0 ? ROWS : heights[x - 1];
      const right = x === COLS - 1 ? ROWS : heights[x + 1];
      const low = left < right ? left : right;
      if (low > heights[x]) wells += low - heights[x];
    }
  }
  let s = -W.holes * holes - W.bump * bump - W.maxH * maxH - W.sumH * sumH
    - W.colTrans * colTrans - W.wells * wells;
  const over = maxH - (ROWS - 7);
  if (over > 0) s -= W.topRisk * over * over;
  return s;
}

// One bedrock pulse: the stack rises one row and a solid row is added at the
// bottom. False when a cell would be pushed out of the buffer.
function bedrockRise(cols) {
  for (let x = 0; x < COLS; x++) {
    const c = cols[x];
    if (c & 1) return false;
    cols[x] = (c >> 1) | (1 << (ROWS - 1));
  }
  return true;
}

// Writes the 4 cells starting at flat[off] into cols, then clears full rows.
// Clearing row y: the block above y slides down one row, rows below keep their
// index, the top row becomes empty.
function placeFlat(cols, flat, off) {
  for (let i = 0; i < 4; i++) {
    const x = flat[off + i * 2];
    const y = flat[off + i * 2 + 1];
    if (x < COLS) cols[x] |= 1 << y;
  }
  let full = cols[0];
  for (let x = 1; x < COLS; x++) full &= cols[x];
  full &= CLEAR_MASK;
  if (full === 0) return 0;
  let cleared = 0;
  let f = full;
  while (f !== 0) {
    const lo = f & -f;
    const y = 31 - Math.clz32(lo);
    f ^= lo;
    const low = (1 << y) - 1;
    const keep = ~((1 << (y + 1)) - 1);
    for (let x = 0; x < COLS; x++) {
      const c = cols[x];
      cols[x] = ((c & low) << 1) | (c & keep);
    }
    cleared++;
  }
  return cleared;
}

// Inserts k garbage rows just above the bedrock block; false on top-out.
// The hole columns are not observable. The engine draws one column per row, so a
// burst of k rows leaves k distinct holes instead of one clean well: model them
// in the k shortest columns, which is the least damaging distinct assignment.
const holeCols = new Int32Array(24);
const holeBits = new Int32Array(24);
function insertGarbage(cols, k) {
  if (k <= 0) return true;
  if (k >= BEDROCK_TOP) return false;
  const low = (1 << k) - 1;
  for (let x = 0; x < COLS; x++) {
    const c = cols[x];
    if ((c & CLEAR_MASK & low) !== 0) return false;
  }
  // k shortest distinct columns
  for (let i = 0; i < k; i++) holeCols[i] = -1;
  for (let i = 0; i < k; i++) {
    let bi = -1;
    let bh = 1e9;
    for (let x = 0; x < COLS; x++) {
      let used = false;
      for (let j = 0; j < i; j++) if (holeCols[j] === x) { used = true; break; }
      if (used) continue;
      const m = cols[x];
      const h = m === 0 ? 0 : ROWS - topRow(m);
      if (h < bh) {
        bh = h;
        bi = x;
      }
    }
    holeCols[i] = bi;
    holeBits[i] = 1 << (BEDROCK_TOP - k + i);
  }
  for (let x = 0; x < COLS; x++) {
    const c = cols[x];
    let g = 0;
    for (let i = 0; i < k; i++) if (holeCols[i] !== x) g |= holeBits[i];
    cols[x] = ((c & CLEAR_MASK) >> k) | g | (c & BED_MASK);
  }
  return true;
}

function copyCols(src, dst) {
  for (let x = 0; x < COLS; x++) dst[x] = src[x];
}

/* ------------------------------------------------------------- search */

const enumBuf = [null, new Int32Array(MAXP * 8), new Int32Array(MAXP * 8), new Int32Array(MAXP * 8)];
const selBuf = [null, null, new Int32Array(K2 * 8), new Int32Array(K2 * 8)];
const childBuf = [null, new Int32Array(16), new Int32Array(16), new Int32Array(16)];
const scratch = new Int32Array(16);
const selScore = new Float64Array(MAXP);
const selKeep = new Int32Array(MAXP);
const rootCols = new Int32Array(16);
const order = new Int32Array(64);
const staticVal = new Float64Array(64);
const rootFlat = new Int32Array(64 * 8);

let ops = 0;

// Enumerates hard-drop placements of every distinct rotation of the type into buf.
function enumerateInto(cols, type, buf) {
  const forms = FORMS[type];
  let n = 0;
  for (let fi = 0; fi < forms.length; fi++) {
    const shape = forms[fi];
    const sc = shape.cols;
    const cells = shape.cells;
    const size = shape.size;
    for (let x = -size; x <= COLS; x++) {
      let y = 1e9;
      let ok = true;
      for (let i = 0; i < sc.length; i++) {
        const scx = x + sc[i][0];
        if (scx < 0 || scx >= COLS) {
          ok = false;
          break;
        }
        const m = cols[scx];
        const top = m === 0 ? ROWS : topRow(m);
        const cand = top - 1 - sc[i][2];
        if (cand < y) y = cand;
      }
      if (!ok) continue;
      if (y + shape.minDy < 0) continue;
      if (y + shape.maxDy >= ROWS) continue;
      const off = n * 8;
      for (let i = 0; i < cells.length; i++) {
        buf[off + i * 2] = x + cells[i][0];
        buf[off + i * 2 + 1] = y + cells[i][1];
      }
      n++;
      if (n >= MAXP) return n;
    }
  }
  return n;
}

function spawnBlocked(cols, type) {
  const shape = SPAWN_FORMS[type];
  const x0 = Math.floor((COLS - shape.size) / 2);
  for (let y = 3; y >= 2; y--) {
    let ok = true;
    for (let i = 0; i < shape.cells.length; i++) {
      const cx = x0 + shape.cells[i][0];
      const cy = y + shape.cells[i][1];
      if (cx < 0 || cx >= COLS || cy < 0 || cy >= ROWS) {
        ok = false;
        break;
      }
      if ((cols[cx] >> cy) & 1) {
        ok = false;
        break;
      }
    }
    if (ok) return false;
  }
  return true;
}

function weightOf(t, mask) {
  if (mask & (1 << t)) return UNSEEN_PRIOR;
  return bagLeft[t] > 0 ? 1 + UNSEEN_PRIOR : UNSEEN_PRIOR;
}

// Expected value of the state before a piece, `depth` pieces included.
function node(cols, depth, mask) {
  if (depth <= 0) return positional(cols);
  let sum = 0;
  let wsum = 0;
  const eb = enumBuf[depth];
  for (let t = 0; t < 7; t++) {
    const w = weightOf(t, mask);
    const type = TYPES[t];
    let best = DEATH;
    if (!spawnBlocked(cols, type)) {
      const m = enumerateInto(cols, type, eb);
      if (depth === 1) {
        for (let j = 0; j < m; j++) {
          ops++;
          copyCols(cols, childBuf[1]);
          const cleared = placeFlat(childBuf[1], eb, j * 8);
          let v;
          if (PULSE && !bedrockRise(childBuf[1])) v = DEATH;
          else v = W.lines * cleared + W.attack * atk(cleared) + positional(childBuf[1]);
          if (v > best) best = v;
        }
      } else {
        // keep only the most promising placements for the deeper ply
        const k = K2 < m ? K2 : m;
        for (let j = 0; j < m; j++) {
          copyCols(cols, scratch);
          const cleared = placeFlat(scratch, eb, j * 8);
          selScore[j] = W.lines * cleared + positional(scratch);
          selKeep[j] = 0;
        }
        const sb = selBuf[depth];
        for (let pick = 0; pick < k; pick++) {
          let bi = -1;
          let bv = -Infinity;
          for (let j = 0; j < m; j++) {
            if (selKeep[j]) continue;
            if (selScore[j] > bv) {
              bv = selScore[j];
              bi = j;
            }
          }
          selKeep[bi] = 1;
          for (let c = 0; c < 8; c++) sb[pick * 8 + c] = eb[bi * 8 + c];
        }
        for (let j = 0; j < k; j++) {
          ops++;
          copyCols(cols, childBuf[depth]);
          const cleared = placeFlat(childBuf[depth], sb, j * 8);
          const reward = W.lines * cleared + W.attack * atk(cleared);
          const v = reward + node(childBuf[depth], depth - 1, mask | (1 << t));
          if (v > best) best = v;
        }
      }
    }
    sum += w * best;
    wsum += w;
  }
  return sum / wsum;
}

/* --------------------------------------------------------------- decide */

export function decide(snapshot, legalActions) {
  const n = legalActions.length;
  if (!n) return 0;
  if (n === 1) return 0;
  const t0 = Date.now();
  COLS = snapshot.cols || 10;
  ROWS = snapshot.rows || 24;
  const board = snapshot.board;

  for (let x = 0; x < COLS; x++) rootCols[x] = 0;
  for (let y = 0; y < ROWS; y++) {
    const off = y * COLS;
    const bit = 1 << y;
    for (let x = 0; x < COLS; x++) {
      if (board[off + x] !== 0) rootCols[x] |= bit;
    }
  }
  let bedrockTop = ROWS;
  while (bedrockTop > 0) {
    const off = (bedrockTop - 1) * COLS;
    let solid = true;
    for (let x = 0; x < COLS; x++) {
      if (board[off + x] !== 9) {
        solid = false;
        break;
      }
    }
    if (!solid) break;
    bedrockTop--;
  }
  BEDROCK_TOP = bedrockTop;
  CLEAR_MASK = (1 << bedrockTop) - 1;
  BED_MASK = ((1 << ROWS) - 1) & ~CLEAR_MASK;

  const pending = snapshot.pendingGarbage || 0;
  const tick = snapshot.tick || 0;
  PULSE = BEDROCK_TICKS - (tick % BEDROCK_TICKS) <= PULSE_WINDOW;
  observePiece(snapshot.current && snapshot.current.type, tick);
  ops = 0;

  const total = Math.min(n, 64);
  for (let i = 0; i < total; i++) {
    const cells = legalActions[i].cells;
    const off = i * 8;
    for (let c = 0; c < 4; c++) {
      rootFlat[off + c * 2] = cells[c][0];
      rootFlat[off + c * 2 + 1] = cells[c][1];
    }
    copyCols(rootCols, scratch);
    const cleared = placeFlat(scratch, rootFlat, off);
    const cancel = Math.min(atk(cleared), pending);
    let v;
    if (!insertGarbage(scratch, pending - cancel)) v = DEATH;
    else v = W.lines * cleared + W.attack * (atk(cleared) - cancel) + positional(scratch);
    staticVal[i] = v;
    order[i] = i;
  }
  for (let i = 1; i < total; i++) {
    const key = order[i];
    let j = i - 1;
    while (j >= 0 && staticVal[order[j]] < staticVal[key]) {
      order[j + 1] = order[j];
      j--;
    }
    order[j + 1] = key;
  }

  // Pass 1: every legal move with a 2 piece lookahead.
  let bestIndex = order[0];
  let bestValue = -Infinity;
  const scored = [];
  for (let oi = 0; oi < total; oi++) {
    const i = order[oi];
    if (oi > 0 && (ops > BUDGET1 || Date.now() - t0 > HARD_MS)) break;
    const off = i * 8;
    copyCols(rootCols, childBuf[2]);
    const cleared = placeFlat(childBuf[2], rootFlat, off);
    const cancel = Math.min(atk(cleared), pending);
    const reward = W.lines * cleared + W.attack * (atk(cleared) - cancel);
    let value;
    if (!insertGarbage(childBuf[2], pending - cancel)) value = DEATH;
    else value = reward + node(childBuf[2], 1, 0);
    scored.push({ index: i, value });
    if (value > bestValue) {
      bestValue = value;
      bestIndex = i;
    }
  }

  // Pass 2: refine the best few moves with the full depth.
  if (REFINE_ROOTS > 0 && scored.length > 1) {
    scored.sort((a, b) => b.value - a.value);
    const refine = Math.min(REFINE_ROOTS, scored.length);
    let refinedBest = -Infinity;
    let refinedIndex = -1;
    for (let r = 0; r < refine; r++) {
      if (r > 0 && (ops > BUDGET2 || Date.now() - t0 > HARD_MS)) break;
      const i = scored[r].index;
      const off = i * 8;
      copyCols(rootCols, childBuf[3]);
      const cleared = placeFlat(childBuf[3], rootFlat, off);
      const cancel = Math.min(atk(cleared), pending);
      const reward = W.lines * cleared + W.attack * (atk(cleared) - cancel);
      let value;
      if (!insertGarbage(childBuf[3], pending - cancel)) value = DEATH;
      else value = reward + node(childBuf[3], 2, 0);
      if (value > refinedBest) {
        refinedBest = value;
        refinedIndex = i;
      }
    }
    if (refinedIndex >= 0) bestIndex = refinedIndex;
  }
  return bestIndex;
}
