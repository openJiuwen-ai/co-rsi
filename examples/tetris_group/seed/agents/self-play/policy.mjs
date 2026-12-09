// Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
// Seed strategy from the game's SimpleAI. The policy owns its implementation.
const PIECES = 'IOTSZJL';

function scorePlacement({ board, cols, rows, current }, { cells }) {
  const placed = board.slice();
  for (const [x, y] of cells) placed[y * cols + x] = PIECES.indexOf(current.type) + 1;

  const retained = [];
  let cleared = 0;
  for (let y = 0; y < rows; y++) {
    const row = placed.slice(y * cols, (y + 1) * cols);
    if (row.every(Boolean) && !row.includes(9)) cleared++;
    else retained.push(row);
  }

  const heights = [];
  let holes = 0;
  for (let x = 0; x < cols; x++) {
    const top = retained.findIndex(row => row[x] !== 0);
    heights.push(top === -1 ? 0 : retained.length - top);
    if (top === -1) continue;
    for (let y = top + 1; y < retained.length; y++) {
      if (retained[y][x] === 0) holes++;
    }
  }
  const mean = heights.reduce((sum, height) => sum + height, 0) / cols;
  const spread = Math.sqrt(heights.reduce((sum, height) => sum + (height - mean) ** 2, 0) / cols);
  let bumpiness = 0;
  for (let x = 1; x < cols; x++) bumpiness += Math.abs(heights[x] - heights[x - 1]);
  return 6 * cleared - 7.5 * holes - 0.45 * bumpiness - 0.55 * Math.max(...heights) - 0.85 * spread;
}

export function decide(snapshot, legalActions) {
  let best = 0;
  let bestScore = -Infinity;
  for (const [index, action] of legalActions.entries()) {
    const score = scorePlacement(snapshot, action);
    if (score > bestScore) {
      best = index;
      bestScore = score;
    }
  }
  return best;
}

// CO-RSI game/1 submission entry.
export function act(observation, actionSpace) {
  return {action: {index: decide(observation, actionSpace.actions)}};
}
