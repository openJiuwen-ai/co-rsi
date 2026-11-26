// Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
// Trained distillation policy: linear student scorer distilled from a search
// teacher, wrapped in a bag-aware one-piece expectimax over the unseen pieces of
// the current seven-bag. Chance weights come from the recovered bag contents.

const NF = 33;
const ATTACK = [0, 0, 1, 2, 4];

const heights = new Int32Array(10);
const work = new Uint8Array(240);

function clears(board, cols, rows) {
  let n = 0, write = rows - 1;
  for (let y = rows - 1; y >= 0; y--) {
    let full = true, bedrock = false;
    for (let x = 0; x < cols; x++) {
      const v = board[y * cols + x];
      if (v === 0) full = false;
      else if (v === 9) bedrock = true;
    }
    if (full && !bedrock) { n++; continue; }
    if (write !== y) board.copyWithin(write * cols, y * cols, y * cols + cols);
    write--;
  }
  for (let y = write; y >= 0; y--) board.fill(0, y * cols, y * cols + cols);
  return n;
}

function actionFeatures(s, cells) {
  const cols = s.cols, rows = s.rows;
  const pending = s.pendingGarbage || 0;
  const out = new Array(NF);
  work.set(s.board);
  let topY = rows;
  for (let k = 0; k < cells.length; k++) {
    const x = cells[k][0], y = cells[k][1];
    work[y * cols + x] = 1;
    if (y < topY) topY = y;
  }
  const landing = rows - topY;
  let lineCells = 0;
  for (let y = 0; y < rows; y++) {
    let full = true, bedrock = false;
    for (let x = 0; x < cols; x++) {
      const v = work[y * cols + x];
      if (v === 0) { full = false; break; }
      if (v === 9) bedrock = true;
    }
    if (!full || bedrock) continue;
    for (let k = 0; k < cells.length; k++) if (cells[k][1] === y) lineCells++;
  }
  const lines = clears(work, cols, rows);
  let floor = rows;
  for (let y = rows - 1; y >= 0; y--) {
    let has = false;
    for (let x = 0; x < cols; x++) if (work[y * cols + x] === 9) { has = true; break; }
    if (!has) break;
    floor = y;
  }
  let holes = 0, deepHoles = 0, holeDepth = 0, sumH = 0, maxH = 0, wells = 0;
  let maxWell = 0, rowTrans = 0, colTrans = 0;
  for (let x = 0; x < cols; x++) {
    let top = floor;
    for (let y = 0; y < floor; y++) if (work[y * cols + x] !== 0) { top = y; break; }
    const h = floor - top;
    heights[x] = h;
    sumH += h;
    if (h > maxH) maxH = h;
    let below = 0;
    for (let y = top + 1; y < floor; y++) {
      if (work[y * cols + x] === 0) { holes++; below++; holeDepth += y - top; }
    }
    if (below > 1) deepHoles += below - 1;
    let depth = 0;
    for (let y = top; y < floor; y++) {
      if (work[y * cols + x] !== 0) { depth = 0; continue; }
      const left = x === 0 ? 1 : (work[y * cols + x - 1] !== 0 ? 1 : 0);
      const right = x === cols - 1 ? 1 : (work[y * cols + x + 1] !== 0 ? 1 : 0);
      if (left && right) {
        depth++;
        wells += depth;
        if (depth > maxWell) maxWell = depth;
      } else depth = 0;
    }
  }
  for (let y = 0; y < floor; y++) {
    let prev = 1;
    for (let x = 0; x < cols; x++) {
      const cur = work[y * cols + x] !== 0 ? 1 : 0;
      if (cur !== prev) rowTrans++;
      prev = cur;
    }
    if (prev === 0) rowTrans++;
  }
  for (let x = 0; x < cols; x++) {
    let prev = 1;
    for (let y = 0; y < floor; y++) {
      const cur = work[y * cols + x] !== 0 ? 1 : 0;
      if (cur !== prev) colTrans++;
      prev = cur;
    }
    if (prev === 0) colTrans++;
  }
  let bump = 0;
  for (let x = 1; x < cols; x++) bump += Math.abs(heights[x] - heights[x - 1]);
  let varSum = 0;
  const mean = sumH / cols;
  for (let x = 0; x < cols; x++) varSum += (heights[x] - mean) * (heights[x] - mean);
  let filledTop = 0;
  const topLimit = floor - 4 < 0 ? 0 : floor - 4;
  for (let y = topLimit; y < floor; y++) {
    for (let x = 0; x < cols; x++) if (work[y * cols + x] !== 0) filledTop++;
  }
  const full = lines > 4 ? 4 : lines;
  const attack = ATTACK[full];
  const leftover = pending > attack ? pending - attack : 0;
  const freeRows = floor - 1 - maxH;
  const over = maxH - (floor - 1) + 9;
  const danger = over > 0 ? over * over : 0;
  out[0] = 1;
  out[1] = lines / 4;
  out[2] = attack / 4;
  out[3] = holes / 10;
  out[4] = deepHoles / 10;
  out[5] = wells / 20;
  out[6] = rowTrans / 60;
  out[7] = colTrans / 40;
  out[8] = sumH / (cols * rows);
  out[9] = maxH / rows;
  out[10] = bump / 30;
  out[11] = (landing + lines) / rows;
  out[12] = (lines * lineCells) / 16;
  out[13] = leftover / 8;
  out[14] = danger / 25;
  out[15] = freeRows / rows;
  out[16] = Math.sqrt(varSum / cols) / 12;
  out[17] = filledTop / 40;
  out[18] = maxWell / 8;
  out[19] = pending / 8;
  out[20] = holeDepth / 60;
  out[21] = (over > 0 ? over : 0) / 12;
  out[22] = (lines * 4) / 16;
  for (let x = 0; x < 10; x++) out[23 + x] = heights[x] / 12;
  return out;
}


const W = [0,54.71967315673828,100.00070190429688,-79.00086212158203,9.504273066340829e-7,-19.999771118164062,-193.2014923095703,-373.9960021972656,-6.984409992583096e-7,-7.519190035054635e-7,9.964043101717834e-7,-107.99858856201172,6.813705795138958e-7,-47.997413635253906,-25.000019073486328,7.51918776131788e-7,-9.355151178169763e-7,-9.249955610357574e-7,7.387522487078968e-7,0,8.726494797883788e-7,-5.471562758430082e-8,0.0001277935953112319,-4.5468959797290154e-7,4.5330097009355086e-8,8.169428156179492e-7,7.729502158326795e-7,-8.192804301643264e-8,-7.523377121287922e-7,8.523524002157501e-7,4.5121484504306864e-7,-9.202989872392209e-7,-9.971446388590266e-7];
const SHAPES = {"I":[[[0,1],[1,1],[2,1],[3,1]],[[2,0],[2,1],[2,2],[2,3]],[[0,2],[1,2],[2,2],[3,2]],[[1,0],[1,1],[1,2],[1,3]]],"O":[[[0,0],[1,0],[0,1],[1,1]],[[0,0],[1,0],[0,1],[1,1]],[[0,0],[1,0],[0,1],[1,1]],[[0,0],[1,0],[0,1],[1,1]]],"T":[[[1,0],[0,1],[1,1],[2,1]],[[1,0],[1,1],[2,1],[1,2]],[[0,1],[1,1],[2,1],[1,2]],[[1,0],[0,1],[1,1],[1,2]]],"S":[[[1,0],[2,0],[0,1],[1,1]],[[1,0],[1,1],[2,1],[2,2]],[[1,1],[2,1],[0,2],[1,2]],[[0,0],[0,1],[1,1],[1,2]]],"Z":[[[0,0],[1,0],[1,1],[2,1]],[[2,0],[1,1],[2,1],[1,2]],[[0,1],[1,1],[1,2],[2,2]],[[1,0],[0,1],[1,1],[0,2]]],"J":[[[0,0],[0,1],[1,1],[2,1]],[[1,0],[2,0],[1,1],[1,2]],[[0,1],[1,1],[2,1],[2,2]],[[1,0],[1,1],[0,2],[1,2]]],"L":[[[2,0],[0,1],[1,1],[2,1]],[[1,0],[1,1],[1,2],[2,2]],[[0,1],[1,1],[2,1],[0,2]],[[0,0],[1,0],[1,1],[1,2]]]};
const SIZES = {"I":[4,4,4,4],"O":[2,2,2,2],"T":[3,3,3,3],"S":[3,3,3,3],"Z":[3,3,3,3],"J":[3,3,3,3],"L":[3,3,3,3]};
const TYPES = ["I","O","T","S","Z","J","L"];
const K = 16;
const GAMMA = 0.3;
const BUDGET = 45;
const CHILD_PENDING = 1;
const SPAWN_Y = 3;
const childBoard = new Uint8Array(240);
const absCells = [[0, 0], [0, 0], [0, 0], [0, 0]];
const childView = { cols: 10, rows: 24, board: childBoard, pendingGarbage: 0 };

// Recovered seven-bag state. A repeated type can only appear after the bag reset,
// so seeing a type twice means we are in a new bag.
const bagSeen = [0, 0, 0, 0, 0, 0, 0];
let bagCount = 0;
let lastType = -1;
let calls = 0;

function notePiece(type) {
  const t = TYPES.indexOf(type);
  if (t < 0) return;
  if (bagSeen[t]) {
    for (let i = 0; i < 7; i++) bagSeen[i] = 0;
    bagCount = 0;
  }
  bagSeen[t] = 1;
  bagCount++;
}

function scoreCells(view, cells) {
  const x = actionFeatures(view, cells);
  let v = 0;
  for (let i = 0; i < x.length; i++) v += x[i] * W[i];
  return v;
}

function bestContinuation(board, cols, rows, pending) {
  let total = 0, weight = 0;
  childBoard.set(board);
  childView.cols = cols;
  childView.rows = rows;
  childView.pendingGarbage = pending;
  for (let t = 0; t < 7; t++) {
    const weightT = bagSeen[t] ? 0 : 1;
    if (!weightT) continue;
    const type = TYPES[t];
    let best = -Infinity;
    for (let rot = 0; rot < 4; rot++) {
      const shape = SHAPES[type][rot];
      const size = SIZES[type][rot];
      for (let x = -size; x <= cols; x++) {
        let fits = true;
        for (let k = 0; k < 4; k++) {
          const bx = x + shape[k][0];
          if (bx < 0 || bx >= cols) { fits = false; break; }
          const by = SPAWN_Y + shape[k][1];
          if (by < 0 || by >= rows || childBoard[by * cols + bx] !== 0) { fits = false; break; }
        }
        if (!fits) continue;
        let y = SPAWN_Y;
        for (;;) {
          let blocked = false;
          for (let k = 0; k < 4; k++) {
            const bx = x + shape[k][0], by = y + 1 + shape[k][1];
            if (by >= rows || childBoard[by * cols + bx] !== 0) { blocked = true; break; }
          }
          if (blocked) break;
          y++;
        }
        let ok = true;
        for (let k = 0; k < 4; k++) {
          const bx = x + shape[k][0], by = y + shape[k][1];
          if (bx < 0 || bx >= cols || by < 0 || by >= rows) { ok = false; break; }
          absCells[k][0] = bx;
          absCells[k][1] = by;
        }
        if (!ok) continue;
        const value = scoreCells(childView, absCells);
        if (value > best) best = value;
      }
    }
    if (best === -Infinity) return -1e9;
    total += best * weightT;
    weight += weightT;
  }
  if (!weight) return -1e9;
  return total / weight;
}

export function decide(s, actions) {
  if (!actions || !actions.length) return 0;
  if (s.current) {
    notePiece(s.current.type);
  }
  calls++;
  const cols = s.cols, rows = s.rows;
  const n = actions.length;
  const pending = s.pendingGarbage || 0;
  const base = new Array(n);
  const order = [];
  for (let i = 0; i < n; i++) {
    base[i] = scoreCells(s, actions[i].cells);
    order.push(i);
  }
  let greedy = 0;
  for (let i = 1; i < n; i++) if (base[i] > base[greedy]) greedy = i;
  if (n === 1 || K <= 0) return greedy;
  order.sort((a, b) => base[b] - base[a]);
  const started = Date.now();
  let best = order[0], bestScore = -Infinity;
  const limit = K < n ? K : n;
  const full = 7 - bagCount;
  for (let r = 0; r < limit; r++) {
    const i = order[r];
    if (r > 0 && Date.now() - started > BUDGET) break;
    childBoard.set(s.board);
    let topY = rows;
    for (const [x, y] of actions[i].cells) {
      childBoard[y * cols + x] = 1;
      if (y < topY) topY = y;
    }
    const lines = clears(childBoard, cols, rows);
    const attack = lines <= 1 ? 0 : (lines === 2 ? 1 : (lines === 3 ? 2 : 4));
    const leftover = pending > attack ? pending - attack : 0;
    const continuation = bestContinuation(childBoard, cols, rows, CHILD_PENDING ? leftover : 0);
    const total = base[i] + GAMMA * continuation;
    if (total > bestScore) { bestScore = total; best = i; }
  }
  return best;
}
