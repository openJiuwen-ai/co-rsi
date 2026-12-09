// Standalone policy: the runtime keeps these globals for this seat only.
const STYLE = "collector";
let board = null;
function act(o) {
  if (o.map) board = o.map;
  const m = o.me, commands = [];
  const dirs = [[0,-1],[1,0],[0,1],[-1,0]];
  const targets = o.pickups.filter(p => p[0] === "star");
  const c = Math.floor(o.size / 2);
  let goal = targets.length ? [Math.floor(targets[0][1]),Math.floor(targets[0][2])] : [c,c];
  const rivals = o.rivals.slice().sort((a,b)=>
    Math.hypot(a.x-m.x,a.y-m.y)-Math.hypot(b.x-m.x,b.y-m.y));
  if (STYLE === "hunter" && rivals.length)
    goal = rivals[0].cell;
  if (STYLE === "guardian" && m.hp < 3) {
    const repair = o.pickups.find(p=>p[0]==="repair");
    if (repair) goal = [Math.floor(repair[1]),Math.floor(repair[2])];
  }
  if (m.skillCd === 0 && (rivals.length || STYLE === "collector"))
    commands.push({type:"skill"});
  if (rivals.length && m.ammo > 0) {
    const r = rivals[0], dx = r.x-m.x, dy = r.y-m.y;
    // Octants clockwise from north. Only legal visible rivals are targeted.
    const aim = (Math.round(Math.atan2(dx,-dy)/(Math.PI/4))+8)%8;
    commands.push({type:"aim",dir:aim},{type:"fire"});
  } else if (STYLE === "tactician" && board) {
    // Clear a destructible obstacle facing the current route.
    const d=dirs[m.hull], x=m.cell[0]+d[0], y=m.cell[1]+d[1];
    if ("bm".includes(board[y]?.[x] || "?"))
      commands.push({type:"aim",dir:m.hull*2},{type:"fire"});
  }
  if (!m.moving && board) {
    const start=m.cell, todo=[start], seen=new Set([start.join(",")]), first=new Map();
    let chosen=null, best=Infinity;
    for (let i=0;i<todo.length;i++) {
      const p=todo[i], distance=Math.abs(p[0]-goal[0])+Math.abs(p[1]-goal[1]);
      if (i && distance<best) { best=distance; chosen=first.get(p.join(",")); }
      if (distance===0) break;
      for(let k=0;k<4;k++) {
        const q=[p[0]+dirs[k][0],p[1]+dirs[k][1]], key=q.join(",");
        if(seen.has(key) || !".g".includes(board[q[1]]?.[q[0]] || "?")) continue;
        if(o.rivals.some(r=>r.cell[0]===q[0] && r.cell[1]===q[1])) continue;
        seen.add(key); first.set(key,i===0?k:first.get(p.join(","))); todo.push(q);
      }
    }
    if (chosen !== null) {
      const diff=(chosen-m.hull+4)%4;
      if(diff===1) commands.push({type:"turn",side:"right"});
      if(diff===3) commands.push({type:"turn",side:"left"});
      if(diff===2) commands.push({type:"turn",side:"right"},{type:"turn",side:"right"});
      commands.push({type:"go"});
    } else {
      commands.push({type:"turn",side:"right"},{type:"go"});
    }
  }
  const packet={commands};
  if(o.first) packet.loadout=({hunter:"pierce",collector:"boost",guardian:"shield",tactician:"repair"})[STYLE];
  return packet;
}

// CO-RSI game/1 submission entry; keep the game-specific planner above.
const gamePlanner = act;
act = function(observation, actionSpace) { return {action: gamePlanner(observation)}; };
