// Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
// ===========================================================================
// Tactics lane policy v9 — tactical state machine for six-player Tetris.
//
// Game facts that drive this design:
//   * rank first, survival second; bedrock adds one permanent solid row every
//     10s, so the usable height shrinks monotonically and never regenerates;
//   * garbage arrives as bottom rows with a single hole, so every uncleared
//     garbage row is permanently lost height;
//   * incoming garbage is applied on our own lock, so a lock that clears two
//     or more rows cancels pending garbage 1:1/2:1/4:1.
// Therefore: keep the usable stack low and flat, never create a hole, clear
// rows continuously, cancel pending garbage when we can, and attack only when
// the board is safe.
// ===========================================================================

const ATTACK = [0, 0, 1, 2, 4];
const TYPES = ['I', 'O', 'T', 'S', 'Z', 'J', 'L'];

const BASE_MATRIX = {
  I: [[0, 0, 0, 0], [1, 1, 1, 1], [0, 0, 0, 0], [0, 0, 0, 0]],
  J: [[1, 0, 0], [1, 1, 1], [0, 0, 0]],
  L: [[0, 0, 1], [1, 1, 1], [0, 0, 0]],
  O: [[1, 1], [1, 1]],
  S: [[0, 1, 1], [1, 1, 0], [0, 0, 0]],
  T: [[0, 1, 0], [1, 1, 1], [0, 0, 0]],
  Z: [[1, 1, 0], [0, 1, 1], [0, 0, 0]],
};

const ROTS = (() => {
  const out = {};
  for (let t = 0; t < TYPES.length; t++) {
    const name = TYPES[t];
    let m = BASE_MATRIX[name];
    const list = [];
    for (let r = 0; r < 4; r++) {
      const n = m.length;
      const cells = [];
      let maxCx = 0;
      for (let y = 0; y < n; y++) {
        for (let x = 0; x < n; x++) if (m[y][x]) cells.push([x, y]);
      }
      for (let i = 0; i < cells.length; i++) if (cells[i][0] > maxCx) maxCx = cells[i][0];
      list.push({ cells, maxCx });
      const nm = [];
      for (let y = 0; y < n; y++) {
        const row = [];
        for (let x = 0; x < n; x++) row.push(m[n - 1 - x][y]);
        nm.push(row);
      }
      m = nm;
    }
    out[name] = list;
  }
  return out;
})();

// Weights (survival oriented; tuned on local solo simulations).
const P = {
  holes: -15,
  holeDepth: -0.3,
  maxH: -0.74,
  sumH: 0,
  bump: -0.45,
  std: -0.57,
  landing: -1,
  lines: 6,
  attack: 1.5,
  fillHoles: 2,
  tetris: 2,
  danger: 2.0,
  slackWarn: 8,
  roomGuard: 1,
  roomMargin: 5,
  lethal: 400,
  look: 1,
  lookK: 3,
  moveCost: 0,
  wStatic: 0.5,
  budgetMs: 12,
  // mode bonuses
  digFill: 1.0,
  digHoles: -2,
  cancelAttack: 2.0,
  cancelLines: 0.5,
  critMax: -0.5,
  critHoles: -3,
  atkAttack: 1.0,
  atkTetris: 1.0,
  wellKeep: 0,
  digKeep: 3,
};

function bedrockTop(bd, cols, rows) {
  let bt = rows;
  while (bt > 0 && bd[(bt - 1) * cols] === 9) bt--;
  return bt;
}

function hitAt(bd, cells, x, y, cols, rows) {
  for (let i = 0; i < cells.length; i++) {
    const bx = x + cells[i][0];
    const by = y + cells[i][1];
    if (bx < 0 || bx >= cols || by < 0 || by >= rows) return true;
    if (bd[by * cols + bx] !== 0) return true;
  }
  return false;
}

function enumerate(bd, type, cols, rows, spawnY) {
  const list = ROTS[type];
  const res = [];
  for (let r = 0; r < 4; r++) {
    const entry = list[r];
    const cells = entry.cells;
    for (let x = -entry.maxCx - 1; x <= cols; x++) {
      if (hitAt(bd, cells, x, spawnY, cols, rows)) continue;
      let y = spawnY;
      while (!hitAt(bd, cells, x, y + 1, cols, rows)) y++;
      let ok = true;
      const abs = [];
      for (let i = 0; i < cells.length; i++) {
        const bx = x + cells[i][0];
        const by = y + cells[i][1];
        if (bx < 0 || bx >= cols || by < 0 || by >= rows) { ok = false; break; }
        abs.push([bx, by]);
      }
      if (!ok) continue;
      res.push(abs);
    }
  }
  return res;
}

function features(bd, cols, rows, landY) {
  const bt = bedrockTop(bd, cols, rows);
  let holes = 0;
  let holeDepth = 0;
  let sumH = 0;
  let maxH = 0;
  const tops = new Int32Array(cols);
  for (let x = 0; x < cols; x++) {
    let seen = 0;
    let top = bt;
    for (let y = 0; y < bt; y++) {
      if (bd[y * cols + x] !== 0) {
        if (!seen) { seen = 1; top = y; }
      } else if (seen) {
        holes++;
        holeDepth += y - top;
      }
    }
    tops[x] = top;
    const h = bt - top;
    sumH += h;
    if (h > maxH) maxH = h;
  }
  const mean = sumH / cols;
  let varSum = 0;
  for (let x = 0; x < cols; x++) {
    const d = (bt - tops[x]) - mean;
    varSum += d * d;
  }
  let bump = 0;
  for (let x = 1; x < cols; x++) {
    const d = tops[x - 1] - tops[x];
    bump += d < 0 ? -d : d;
  }
  return {
    bt, tops, holes, holeDepth, sumH, maxH, bump,
    std: Math.sqrt(varSum / cols),
    landing: bt - landY,
  };
}

// Place the piece, clear full rows, and report what was removed.
function settle(bd, cols, rows, cells) {
  const nb = new Uint8Array(bd.length);
  nb.set(bd);
  let minY = rows;
  let filledHoles = 0;
  for (let i = 0; i < cells.length; i++) {
    const bx = cells[i][0];
    const by = cells[i][1];
    if (by < minY) minY = by;
    const idx = by * cols + bx;
    if (nb[idx] === 0) {
      for (let yy = by - 1; yy >= 0; yy--) {
        if (nb[yy * cols + bx] !== 0) { filledHoles++; break; }
      }
    }
    nb[idx] = 1;
  }
  let cleared = 0;
  for (let y = 0; y < rows; y++) {
    const o = y * cols;
    let full = true;
    for (let x = 0; x < cols; x++) if (nb[o + x] === 0) { full = false; break; }
    if (full && nb[o] !== 9) cleared++;
  }
  if (!cleared) return { board: nb, cleared: 0, filledHoles, minY };
  const out = new Uint8Array(rows * cols);
  let w = rows - 1;
  for (let y = rows - 1; y >= 0; y--) {
    const o = y * cols;
    let full = true;
    for (let x = 0; x < cols; x++) if (nb[o + x] === 0) { full = false; break; }
    if (full && nb[o] !== 9) continue;
    out.set(nb.subarray(o, o + cols), w * cols);
    w--;
  }
  return { board: out, cleared, filledHoles, minY };
}

function scoreState(f, cleared, filledHoles, pendingAfter, extra) {
  let s = P.lines * cleared + P.attack * ATTACK[cleared] + P.fillHoles * filledHoles;
  if (cleared === 4) s += P.tetris;
  s += P.holes * f.holes + P.holeDepth * f.holeDepth;
  s += P.maxH * f.maxH + P.sumH * f.sumH + P.bump * f.bump + P.std * f.std;
  s += P.landing * f.landing;
  if (extra) s += extra;
  const room = f.bt - P.roomMargin - pendingAfter;
  const over = f.maxH - room;
  if (over > 0) s -= P.lethal * over;
  if (pendingAfter >= f.bt) s -= P.lethal * 50;
  const slack = f.bt - f.maxH;
  if (slack < P.slackWarn) {
    const t = P.slackWarn - slack;
    s -= P.danger * t * t;
  }
  return s;
}

// --- tactical state machine -------------------------------------------------
let mode = 'BUILD';
let dwell = 0;
let lastTick = -1;
let wellCol = -1;

function pickMode(slack, holes, pending) {
  const propose =
    slack <= 6 ? 'CRIT'
      : pending >= 2 ? 'CANCEL'
        : holes >= 3 && slack <= 14 ? 'DIG'
          : slack >= 13 && holes <= 1 ? 'ATTACK'
            : 'BUILD';
  if (propose === mode) { dwell++; return mode; }
  if (propose === 'CRIT') { mode = 'CRIT'; dwell = 0; return mode; }
  if (mode === 'CRIT' && slack < 9) { dwell++; return mode; }
  if (dwell < 2) { dwell++; return mode; }
  mode = propose;
  dwell = 0;
  return mode;
}

export function decide(snapshot, legalActions) {
  if (!legalActions || legalActions.length === 0) return 0;
  const cols = snapshot.cols || 10;
  const rows = snapshot.rows || 24;
  const spawnY = (snapshot.hiddenRows || 4) - 1;
  const bd = new Uint8Array(rows * cols);
  bd.set(snapshot.board);
  const pending = snapshot.pendingGarbage | 0;
  const tick = snapshot.tick | 0;
  if (tick < lastTick) { mode = 'BUILD'; dwell = 0; wellCol = -1; }
  lastTick = tick;

  // current board state drives the mode
  const cur = features(bd, cols, rows, 0);
  const slackNow = cur.bt - cur.maxH;
  const m = pickMode(slackNow, cur.holes, pending);
  let well = -1;
  if (m === 'ATTACK') {
    let bestH = 99;
    for (let x = 0; x < cols; x++) {
      const h = cur.bt - cur.tops[x];
      if (h < bestH) { bestH = h; well = x; }
    }
    if (bestH > 2) well = -1;
    wellCol = well;
  }

  // columns that currently hold a buried hole (dig targets)
  const holeCol = new Uint8Array(cols);
  for (let x = 0; x < cols; x++) {
    let seen = 0;
    for (let y = 0; y < cur.bt; y++) {
      if (bd[y * cols + x] !== 0) seen = 1;
      else if (seen) { holeCol[x] = 1; break; }
    }
  }
  const n = legalActions.length;
  const candS = new Float64Array(n);
  const candBoard = new Array(n);
  const candCells = new Array(n);
  let best = 0;
  let bestScore = -Infinity;
  const spawnX = snapshot.current ? snapshot.current.x : 3;
  const spawnRot = snapshot.current ? snapshot.current.rot : 0;
  for (let i = 0; i < n; i++) {
    const act = legalActions[i];
    const cells = act.cells;
    const r = settle(bd, cols, rows, cells);
    const f = features(r.board, cols, rows, r.minY);
    const pa = Math.max(0, pending - ATTACK[r.cleared]);
    let extra = 0;
    if (m === 'DIG') {
      extra += P.digFill * r.filledHoles + P.digHoles * f.holes;
      if (r.cleared === 0) {
        for (let k = 0; k < 4; k++) if (holeCol[cells[k][0]]) extra -= P.digKeep;
      }
    }
    else if (m === 'CANCEL') extra += P.cancelAttack * ATTACK[r.cleared] + P.cancelLines * r.cleared;
    else if (m === 'ATTACK') {
      extra += P.atkAttack * ATTACK[r.cleared] + P.atkTetris * (r.cleared === 4 ? 1 : 0);
      if (well >= 0 && r.cleared < 4) {
        for (let k = 0; k < 4; k++) if (cells[k][0] === well) extra -= P.wellKeep;
      }
    } else if (m === 'CRIT') {
      extra += P.critHoles * f.holes + P.critMax * f.maxH;
    }
    const turns = (act.rotation - spawnRot + 4) % 4;
    extra -= P.moveCost * (turns + Math.abs(act.x - spawnX));
    const s = scoreState(f, r.cleared, r.filledHoles, pa, extra);
    candS[i] = s;
    candBoard[i] = r.board;
    candCells[i] = cells;
    if (s > bestScore) { bestScore = s; best = i; }
  }

  if (P.look > 0 && n > 3) {
    const t0 = Date.now();
    const order = [];
    for (let i = 0; i < n; i++) order.push(i);
    order.sort((a, b) => candS[b] - candS[a]);
    const k = Math.min(P.lookK, order.length);
    let bestFinal = -Infinity;
    for (let oi = 0; oi < k; oi++) {
      const i = order[oi];
      let worst = Infinity;
      const board = candBoard[i];
      for (let t = 0; t < TYPES.length; t++) {
        const acts = enumerate(board, TYPES[t], cols, rows, spawnY);
        let localBest = -Infinity;
        for (let a = 0; a < acts.length; a++) {
          const rr = settle(board, cols, rows, acts[a]);
          const ff = features(rr.board, cols, rows, rr.minY);
          const ss = scoreState(ff, rr.cleared, rr.filledHoles, 0, 0);
          if (ss > localBest) localBest = ss;
        }
        if (localBest < worst) worst = localBest;
      }
      const fin = P.wStatic * candS[i] + (1 - P.wStatic) * worst;
      if (fin > bestFinal) { bestFinal = fin; best = i; }
      if (Date.now() - t0 > P.budgetMs) break;
    }
  }
  return best;
}
