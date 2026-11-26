// Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
// monte-carlo lane, version 12 (softer rollout weight: alpha=0.3, K=10, S=4).
// Garbage in flight is applied physically: the board is raised by `g` rows whose hole
// columns come from one common sample per decision, so every candidate is scored on the
// same garbage draw (common random numbers).
// Deterministic work budget: at most EVAL_CAP placement evaluations per decision.
// Bounded rollout: score every legal placement, then deepen the best candidates with a
// one-piece sampled rollout that shares the same future-piece sample across candidates
// (common random numbers). Garbage still in flight is folded into every score.
const BASE = {
  I: [[0, 0, 0, 0], [1, 1, 1, 1], [0, 0, 0, 0], [0, 0, 0, 0]],
  J: [[1, 0, 0], [1, 1, 1], [0, 0, 0]],
  L: [[0, 0, 1], [1, 1, 1], [0, 0, 0]],
  O: [[1, 1], [1, 1]],
  S: [[0, 1, 1], [1, 1, 0], [0, 0, 0]],
  T: [[0, 1, 0], [1, 1, 1], [0, 0, 0]],
  Z: [[1, 1, 0], [0, 1, 1], [0, 0, 0]],
};
const TYPES = ['I', 'O', 'T', 'S', 'Z', 'J', 'L'];
const IDX = { I: 1, O: 2, T: 3, S: 4, Z: 5, J: 6, L: 7 };
const ATTACK = [0, 0, 1, 2, 4];

function rotCW(m) {
  const n = m.length;
  const out = [];
  for (let y = 0; y < n; y++) {
    const row = new Array(n).fill(0);
    for (let x = 0; x < n; x++) row[x] = m[n - 1 - x][y];
    out.push(row);
  }
  return out;
}
function cellsOf(m) {
  const c = [];
  for (let y = 0; y < m.length; y++) for (let x = 0; x < m[y].length; x++) if (m[y][x]) c.push([x, y]);
  return c;
}
const SHAPES = {};
for (const t of TYPES) {
  const arr = [];
  let m = BASE[t];
  for (let r = 0; r < 4; r++) {
    arr.push({ cells: cellsOf(m), size: m.length });
    m = rotCW(m);
  }
  SHAPES[t] = arr;
}

const W = {
  landing: -5.5,
  eroded: 3.42,
  rowTrans: -3.22,
  colTrans: -9.35,
  holes: -9.5,
  wells: -3.39,
  attack: 2.0,
  clear: 0.0,
  height: -0.6,
  danger: 9.0,
};

const POOL = [];
const CAND = [];
const CELLBUF = new Int32Array(8);
const EVAL_CAP = 800;
let evalCount = 0;

function buf(i, n) {
  let b = POOL[i];
  if (b === undefined) { b = new Uint8Array(n); POOL[i] = b; }
  return b;
}
function cand(i, n) {
  let b = CAND[i];
  if (b === undefined) { b = new Uint8Array(n); CAND[i] = b; }
  return b;
}

function collides(b, cols, rows, sh, x, y) {
  const cs = sh.cells;
  for (let i = 0; i < cs.length; i++) {
    const bx = x + cs[i][0];
    const by = y + cs[i][1];
    if (bx < 0 || bx >= cols || by < 0 || by >= rows) return true;
    if (b[by * cols + bx] !== 0) return true;
  }
  return false;
}

const GHOLE = new Int32Array(8);
// Raise `board` by g garbage rows (one hole per row, column taken from GHOLE).
// Returns a scratch board or null when the raise overflows.
function raiseGarbage(board, cols, rows, g, depth) {
  let top = rows;
  while (top > 0) {
    let bed = false;
    for (let x = 0; x < cols; x++) if (board[(top - 1) * cols + x] === 9) { bed = true; break; }
    if (!bed) break;
    top--;
  }
  if (g >= top) return null;
  for (let y = 0; y < g; y++) {
    for (let x = 0; x < cols; x++) if (board[y * cols + x] !== 0) return null;
  }
  const out = buf(depth, cols * rows);
  out.fill(0);
  for (let y = top; y < rows; y++) {
    const b0 = y * cols;
    for (let x = 0; x < cols; x++) out[b0 + x] = board[b0 + x];
  }
  for (let y = g; y < top; y++) {
    const from = y * cols, to = (y - g) * cols;
    for (let x = 0; x < cols; x++) out[to + x] = board[from + x];
  }
  for (let i = 0; i < g; i++) {
    const row = (top - g + i) * cols;
    const hole = GHOLE[i];
    for (let x = 0; x < cols; x++) out[row + x] = x === hole ? 0 : 8;
  }
  return out;
}

// Score the placement held in CELLBUF (4 flat x,y pairs) on `board`.
// pending = garbage rows in flight; this placement's attack cancels part of it.
// Optional `dest` receives the resulting (post-clear) board.
function evalCells(board, cols, rows, val, pending, depth, dest) {
  evalCount++;
  const n = cols * rows;
  const src = buf(depth, n);
  src.set(board);
  let minY = rows, maxY = 0;
  for (let i = 0; i < 8; i += 2) {
    const x = CELLBUF[i], y = CELLBUF[i + 1];
    if (x < 0 || x >= cols || y < 0 || y >= rows || src[y * cols + x] !== 0) return -1e9;
    src[y * cols + x] = val;
    if (y < minY) minY = y;
    if (y > maxY) maxY = y;
  }
  let cleared = 0;
  for (let y = 0; y < rows; y++) {
    const base = y * cols;
    let full = true, bed = false;
    for (let x = 0; x < cols; x++) {
      const v = src[base + x];
      if (v === 0) { full = false; break; }
      if (v === 9) bed = true;
    }
    if (full && !bed) cleared++;
  }
  let bd = src;
  let eroded = 0;
  if (cleared > 0) {
    const out = dest !== undefined ? dest : buf(depth + 1, n);
    out.fill(0);
    let w = rows - 1;
    for (let y = rows - 1; y >= 0; y--) {
      const base = y * cols;
      let full = true, bed = false;
      for (let x = 0; x < cols; x++) {
        const v = src[base + x];
        if (v === 0) { full = false; break; }
        if (v === 9) bed = true;
      }
      if (full && !bed) {
        for (let i = 1; i < 8; i += 2) if (CELLBUF[i] === y) eroded++;
        continue;
      }
      const wb = w * cols;
      for (let x = 0; x < cols; x++) out[wb + x] = src[base + x];
      w--;
    }
    bd = out;
  } else if (dest !== undefined) {
    dest.set(src);
    bd = dest;
  }
  let holes = 0, colTrans = 0, wells = 0, maxH = 0, rowTrans = 0;
  for (let x = 0; x < cols; x++) {
    let top = rows;
    for (let y = 0; y < rows; y++) if (bd[y * cols + x] !== 0) { top = y; break; }
    const h = rows - top;
    if (h > maxH) maxH = h;
    let prev = 0;
    for (let y = top; y < rows; y++) {
      const v = bd[y * cols + x] !== 0 ? 1 : 0;
      if (v !== prev) colTrans++;
      prev = v;
      if (!v) holes++;
    }
    if (prev === 0) colTrans++;
  }
  for (let y = 0; y < rows; y++) {
    const base = y * cols;
    let prev = 1;
    for (let x = 0; x < cols; x++) {
      const v = bd[base + x] !== 0 ? 1 : 0;
      if (v !== prev) rowTrans++;
      prev = v;
    }
    if (prev === 0) rowTrans++;
  }
  for (let x = 0; x < cols; x++) {
    let d = 0;
    for (let y = rows - 1; y >= 0; y--) {
      const v = bd[y * cols + x];
      if (v !== 0) { d = 0; continue; }
      d++;
      const l = x === 0 || bd[y * cols + x - 1] !== 0;
      const r = x === cols - 1 || bd[y * cols + x + 1] !== 0;
      if (l && r) wells += d;
    }
  }
  const att = ATTACK[cleared];
  const g = pending > att ? pending - att : 0;
  if (g > 0) {
    const raised = raiseGarbage(bd, cols, rows, g, depth + 2);
    if (raised === null) return -1e6 * (1 + g);
    bd = raised;
    holes = 0; colTrans = 0; wells = 0; maxH = 0; rowTrans = 0;
    for (let x = 0; x < cols; x++) {
      let top = rows;
      for (let y = 0; y < rows; y++) if (bd[y * cols + x] !== 0) { top = y; break; }
      const h = rows - top;
      if (h > maxH) maxH = h;
      let prev = 0;
      for (let y = top; y < rows; y++) {
        const v = bd[y * cols + x] !== 0 ? 1 : 0;
        if (v !== prev) colTrans++;
        prev = v;
        if (!v) holes++;
      }
      if (prev === 0) colTrans++;
    }
    for (let y = 0; y < rows; y++) {
      const base = y * cols;
      let prev = 1;
      for (let x = 0; x < cols; x++) {
        const v = bd[base + x] !== 0 ? 1 : 0;
        if (v !== prev) rowTrans++;
        prev = v;
      }
      if (prev === 0) rowTrans++;
    }
    for (let x = 0; x < cols; x++) {
      let d = 0;
      for (let y = rows - 1; y >= 0; y--) {
        const v = bd[y * cols + x];
        if (v !== 0) { d = 0; continue; }
        d++;
        const l = x === 0 || bd[y * cols + x - 1] !== 0;
        const r = x === cols - 1 || bd[y * cols + x + 1] !== 0;
        if (l && r) wells += d;
      }
    }
  }
  const hMax = maxH;
  const landingH = rows - ((minY + maxY) >> 1);
  let v =
    W.landing * landingH +
    W.eroded * eroded * cleared +
    W.rowTrans * rowTrans +
    W.colTrans * colTrans +
    W.holes * holes +
    W.wells * wells +
    W.attack * att +
    W.clear * cleared +
    W.height * hMax;
  const free = rows - hMax;
  if (free < 8) v -= W.danger * (8 - free) * (8 - free);
  if (free <= 1) v -= 1e6;
  return v;
}

let rngState = 0x9e3779b9;
function rand() {
  rngState = (rngState + 0x6d2b79f5) | 0;
  let t = rngState;
  t = Math.imul(t ^ (t >>> 15), t | 1);
  t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
  return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
}
function sampleBag(k) {
  const bag = [0, 1, 2, 3, 4, 5, 6];
  for (let i = 6; i > 0; i--) {
    const j = Math.floor(rand() * (i + 1));
    const t = bag[i]; bag[i] = bag[j]; bag[j] = t;
  }
  const out = [];
  for (let i = 0; i < k; i++) out.push(bag[i]);
  return out;
}

// Best continuation value for one sampled piece on `board`.
function bestNext(board, cols, rows, type, pending, depth) {
  const rots = SHAPES[type];
  let best = -1e9;
  for (let r = 0; r < 4; r++) {
    const sh = rots[r];
    const cs = sh.cells;
    for (let x = 1 - sh.size; x < cols; x++) {
      if (collides(board, cols, rows, sh, x, 0)) continue;
      let y = 0;
      while (!collides(board, cols, rows, sh, x, y + 1)) y++;
      let ok = true;
      for (let i = 0; i < 4; i++) {
        const bx = x + cs[i][0], by = y + cs[i][1];
        if (bx < 0 || bx >= cols || by < 0 || by >= rows) { ok = false; break; }
        CELLBUF[2 * i] = bx;
        CELLBUF[2 * i + 1] = by;
      }
      if (!ok) continue;
      if (evalCount >= EVAL_CAP) return best;
      const v = evalCells(board, cols, rows, 1, pending, depth, undefined);
      if (v > best) best = v;
    }
  }
  return best;
}

export function decide(snapshot, legalActions) {
  const n = legalActions.length;
  if (!n) return 0;
  const cols = snapshot.cols, rows = snapshot.rows, board = snapshot.board;
  const pending = snapshot.pendingGarbage | 0;
  const val = IDX[snapshot.current.type] || 1;
  const t0 = Date.now();
  evalCount = 0;
  const gSample = pending > 0 ? Math.min(pending, 8) : 0;
  for (let i = 0; i < gSample; i++) GHOLE[i] = Math.floor(rand() * cols);
  const size = cols * rows;
  const scored = new Array(n);
  for (let i = 0; i < n; i++) {
    const cells = legalActions[i].cells;
    for (let k = 0; k < 4; k++) {
      CELLBUF[2 * k] = cells[k][0];
      CELLBUF[2 * k + 1] = cells[k][1];
    }
    scored[i] = evalCells(board, cols, rows, val, pending, 0, cand(i, size));
  }
  if (n === 1) return 0;
  const order = [];
  for (let i = 0; i < n; i++) order.push(i);
  order.sort((a, c) => scored[c] - scored[a]);
  const K = Math.min(10, n);
  const S = 4;
  const alpha = 0.3;
  const samples = sampleBag(S);
  const budget = 30;
  let bestFinal = -Infinity, bestIdx = order[0];
  for (let k = 0; k < K; k++) {
    const i = order[k];
    if (k > 0 && (evalCount >= EVAL_CAP || Date.now() - t0 > budget)) break;
    let next = 0;
    for (let s = 0; s < S; s++) {
      next += bestNext(cand(i, size), cols, rows, TYPES[samples[s]], pending, 2);
    }
    next /= S;
    const total = scored[i] + alpha * next;
    if (total > bestFinal) { bestFinal = total; bestIdx = i; }
  }
  return bestIdx;
}
