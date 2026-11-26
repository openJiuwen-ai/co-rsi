// Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
/* Learned evaluator + bag-aware two-ply search.
 * Weights come from CPU distillation/self-play training (model.pt).
 */
const COLS = 10;
const ROWS = 24;
const SPAWN_Y = 3;
const TYPES = ['I', 'O', 'T', 'S', 'Z', 'J', 'L'];
const ATTACK = [0, 0, 1, 2, 4];
const NET = {"skip": [0.3501068242350857, -0.6202462318377397, -0.9795395175751574, -0.8223595451244929, -0.7205932117215116, -1.0719275991302775, -0.6149238266498259, -0.5254995041680801, -0.5438863895814621, -0.39293916383671557, -4.828828087885791e-15, 0.30711755135422203, -0.5687446256620841, -0.984274867286193, 2.2773811646431367e-10], "hidden_weight": [[-0.09154338745329955, 0.43839740315905223, 1.9894621259769534, 1.5817749089399606, 1.3503861851791006, 2.0939863086625663, 0.9820775594720687, 0.11260016969209014, -0.8952883290928156, 0.007812593491858498, 0.7093642696120549, 0.0029911229437416306, 0.47313946838578186, -0.09341052093268888, -0.2811569730946658], [-0.2181282682162648, 0.4470145760658647, 1.7723378134314045, 1.4985001461600953, 1.450848197652311, 2.011685497622913, 1.1360118269546986, -0.1211880215470032, -0.9240787828281024, 0.08779205905489101, 0.5165290082237282, -0.07554152550484848, 0.14400593142201365, -0.11697200605330403, -0.3925145002679787], [0.013584939375835674, -0.36904520826622295, -1.9656013076841845, -1.3562188105483137, -1.3012033131241447, -1.9744763458215455, -0.9192331083251735, 0.01679846487380592, 0.8584516228611624, -0.1048061283493575, -0.42356206495977466, -0.08883281830482521, -0.10720607088802604, 0.008589576156956973, 0.3812772199752779], [0.0006255934163025296, 0.2813792196593418, 1.9064213965675294, 1.6088997874650373, 1.349960595675275, 1.9546768719515015, 0.9286237918759296, 0.03387445434667787, -0.900957141646779, 0.10854176612841555, 0.23111314856823986, -0.027765850201254633, -0.0059407818438896925, 0.013653098001739493, -0.40825223387497367], [-0.021101562985308114, -0.5109617793993209, -1.984951704388357, -1.527668313330113, -1.2985506786256238, -1.9435244418000137, -0.9690791698611829, 0.16169101035597888, 0.9007163639996015, -0.11060370458452669, -0.5787172859059269, 0.004513307821526484, -0.060589822313663236, 0.0056217736119514895, 0.37730591721844176], [-0.018222871152672633, 0.5185349009403737, 1.9003695584720524, 1.6319158605566095, 1.5062552803012184, 2.155609634763499, 1.0507205138469125, -0.16683116698515785, -1.1656838880510143, 0.00035689661228392386, 0.3729464664128699, -0.055709069133228276, 0.04979937823363511, 0.006168060503107608, -0.2790551596847779], [0.13855581644611356, -0.4670200874276677, -1.924481253590758, -1.5146562438339095, -1.7591152604405573, -1.8961840094597815, -1.3412650565046738, -0.27701581196681757, 0.605154240119536, -0.5036067380402675, 0.5050557398047163, -0.05934533418643215, -0.22297265185511744, -0.29597152815070166, 0.38333923597881786], [0.2692787388540471, -0.4588196689157006, -1.7918064690325812, -1.5770847886164394, -1.310919977224138, -1.9280972053421181, -1.1156231210927803, 0.1938018455089447, 0.7728385346160775, 0.009732554072524881, -0.17467213103053902, 0.10331091985754244, 0.06387744105385297, 0.006024887534584984, 0.38949948720346717], [-0.22332106297767082, 0.5623308540280062, 1.9177501977394076, 1.4337023198672554, 1.294647620186622, 1.8326965917804965, 0.7345837186475942, 0.09017017223871729, -0.915595849881822, -0.011183182981308203, 0.565448062215765, -0.17038228963121946, 0.3307177293688208, -0.1022304060510824, -0.337245387896587], [-0.4723142154951924, 0.5373829634804147, 1.5924909838903778, 1.325219248246889, 1.367844537833819, 1.739508633553807, 1.063956937591655, 0.03503819367937576, -0.9737759192706531, 0.31566278323094904, 0.34744984169523024, -0.28263954164970273, 0.43683146199149553, -0.14579190054262453, -0.4596732177528677], [0.16936454572754941, -0.3777326421832549, -1.8359272579855006, -1.4775437434268197, -1.3773922725080325, -1.9010324496060147, -0.9121979348063631, -0.01205512405645609, 0.8821807650636156, -0.28535630274302165, -0.5036509666657226, 0.1019362635212598, -0.4532948791690059, 0.15711054453907783, 0.4599417068706581], [-0.3544306535221674, 0.3657730588586363, 1.7572713880637298, 1.3551006398100207, 1.3793133475216677, 1.6079562713084838, 0.9632872653600149, 0.23873530321543962, -0.8684873352225403, 0.3040160946886014, 0.5270399031809434, -0.12225938257164506, 0.5836403543260926, -0.15492547125891024, -0.4468877682486047], [-0.3621623357420693, 0.5546716601391073, 1.7957591798361645, 1.3635266044975134, 1.5264503095296023, 1.782043381993598, 0.8947117417089163, 0.0926884309996209, -0.9848441850373832, 0.23021201985994696, 0.46769779808729484, -0.1790101915370577, 0.6200519924292739, -0.16895010254337933, -0.4966879509074056], [0.06328455180775536, 0.4984549417887467, 1.9313427049651408, 1.5843369084749812, 1.2208304880900984, 1.9110838573158937, 1.0853559779207715, 0.11408860888643328, -0.9449265924019933, 0.13317178661828197, 0.7249463482159553, -0.025383116067985295, 0.4723297699179384, -0.06311025261092568, -0.42243438717230425], [-0.1004778791536681, 0.5602425718467823, 1.9889259503702954, 1.381090584647968, 1.2622899690735538, 1.9661868135531597, 0.8597597730714335, -0.05958855064221798, -1.0066325187740077, 0.12350266060981324, 0.6842793026138707, -0.12597236331020567, 0.21020529005909952, -0.050327966090993013, -0.3621036492184874], [-0.38546842669454806, 0.444790263883603, 1.632819809847204, 1.2698202473084055, 1.641388616709637, 1.7846987875159532, 0.8396638027405511, 0.09073797219038818, -0.9315850859090449, 0.6232038412586132, 0.14563246884670158, -0.2922220446494325, 0.8327742757401554, -0.16729831248928553, -0.5428325360676376], [-0.10069871925261782, 0.5964455932943785, 1.7741255457423124, 1.4769487162206607, 1.2498516947957803, 1.8414459270024062, 0.9776727148249119, 0.05699553923675264, -0.7850805641460464, 0.2913985850033225, -0.06477503627128121, 0.02234759351737004, 0.19437531658544513, 0.09146138935571674, -0.24354941651613063], [0.09547255005973139, -0.5526894985194725, -1.911890654562044, -1.5074367460237654, -1.3654747689576048, -2.107833274024295, -0.8061074736737253, 0.1257614743774839, 1.0505958652083418, -0.06725160705144377, -0.32257462753192573, 0.04279418971435672, -0.09940420057616675, -0.0029282539725718707, 0.2620796140193901], [-0.22888592178373346, 0.3799177546879421, 1.8612003759789695, 1.5083543231790835, 1.4421132387972357, 1.6981370366077457, 0.8475958254087337, -0.02457837287053714, -0.7178068952407961, 0.08584032326831628, 0.8296623474520147, -0.09400328846566802, 0.19136959329558711, -0.1238783347768921, -0.384485166380241], [-0.1352383733391545, -0.4615755447780237, -2.0297872624447595, -1.5676366395899444, -1.4528542961579085, -2.0003471216457744, -1.066064952873421, 0.10152128822831157, 1.1774750901613997, -0.09907804636450243, -0.20731506920059342, -0.014486208752014548, -0.090537025069533, -0.08682883872001403, 0.36110069553333324], [-0.0007712792798062942, -0.2936108138675118, -2.027536998072522, -1.4791487934170435, -1.4046551910991323, -2.178289617894053, -1.1416363799706293, 0.15625096619279474, 0.9900585698399773, 0.020304586967144614, -0.08457976164231551, -0.0580622497393798, -0.25399911088093186, -0.048877841339008056, 0.25207639224304323], [-0.007820799102569437, 0.4111803291577276, 1.8254324758822917, 1.5299916281818848, 1.2276017487630015, 1.9104535182105922, 0.9186754325226538, 0.01928677957349275, -0.9477583469441978, 0.26964321777532424, 0.6224255547116371, -0.07087346855450105, 0.23951527209584716, -0.037230913816936904, -0.3261018546459154], [-0.12354961213395584, 0.41442406124389375, 1.7298854913946125, 1.4963374696826126, 1.308745115532998, 1.9019405982917164, 0.9517391545234396, 0.1140835295397096, -0.7777626469159147, 0.09791744051062097, 0.040344018745100796, -0.10444918898084864, 0.15297762920437338, 0.051591116648955965, -0.38325638185632255], [0.19401969465152125, 0.18275054577209957, 2.072125393147339, 1.7511715198694835, 1.5236525253261066, 2.2641791937039137, 1.2268933716187167, -0.26884897316447165, -1.128047712801364, -0.03277217730359804, 0.11525535817607296, 0.1255387525842743, -0.05741890006023496, 0.07107468741212813, -0.4294430547442902]], "hidden_bias": [-0.33919334879203505, -0.3401183981967395, 0.31731393332143465, -0.31132533403882323, 0.3038746450959366, -0.43751222700505105, 0.38535636296773595, 0.3420025445614202, -0.343469885787474, -0.4038098680005267, 0.32000079160195294, -0.4198490823630611, -0.32485843672125814, -0.21522600793835514, -0.29591255250190557, -0.46287140304840324, -0.4544774363580364, 0.44681582254867297, -0.33398827589050956, 0.41501493131741285, 0.5443377474192509, -0.36726171018440734, -0.3557489858826636, -0.43827058428123833], "head": [-1.3135050879963894, -1.2890296409719835, 1.3857015328897675, -1.3895951156506532, 1.3804299076035613, -1.4698219465353342, 1.534074632035902, 1.2837242819357186, -1.3050568560669988, -1.2058187064489803, 1.2544508010730477, -1.201312515233605, -1.2121639421914248, -1.3691342413458514, -1.3541210057425623, -1.1347134628610436, -1.3533146250240689, 1.4366253190957663, -1.26521556108718, 1.5634343593079516, 1.6004592978045755, -1.3291582383397775, -1.3408728643460173, -1.636039160542658]};

const BASE = {
  I: [[0, 0, 0, 0], [1, 1, 1, 1], [0, 0, 0, 0], [0, 0, 0, 0]],
  J: [[1, 0, 0], [1, 1, 1], [0, 0, 0]],
  L: [[0, 0, 1], [1, 1, 1], [0, 0, 0]],
  O: [[1, 1], [1, 1]],
  S: [[0, 1, 1], [1, 1, 0], [0, 0, 0]],
  T: [[0, 1, 0], [1, 1, 1], [0, 0, 0]],
  Z: [[1, 1, 0], [0, 1, 1], [0, 0, 0]],
};

function rotCW(m) {
  const n = m.length;
  const out = [];
  for (let y = 0; y < n; y++) {
    const row = [];
    for (let x = 0; x < n; x++) row.push(m[n - 1 - x][y]);
    out.push(row);
  }
  return out;
}

function cellsOf(m) {
  const cells = [];
  for (let y = 0; y < m.length; y++)
    for (let x = 0; x < m[y].length; x++) if (m[y][x]) cells.push([x, y]);
  return cells;
}

const PIECE = {};
const PIECE_UNIQ = {};
for (const t of TYPES) {
  const rots = [];
  let m = BASE[t];
  for (let r = 0; r < 4; r++) { rots.push(cellsOf(m)); m = rotCW(m); }
  PIECE[t] = rots;
  const seen = [];
  const uniq = [];
  for (let r = 0; r < 4; r++) {
    const cells = rots[r];
    let mx = 9;
    for (const [cx] of cells) if (cx < mx) mx = cx;
    let sig = '';
    for (const [cx, cy] of cells) sig += (cx - mx) + ',' + cy + ';';
    if (seen.indexOf(sig) >= 0) continue;
    seen.push(sig);
    uniq.push(cells);
  }
  PIECE_UNIQ[t] = uniq;
}

// >>>FEAT-BEGIN
const FH = new Int32Array(COLS);
const FEAT_N = 15;
const FOUT = new Float64Array(FEAT_N);

function feat(b, cleared, landing, remain, attack) {
  let holes = 0, holeSq = 0, maxH = 0, sumH = 0, top = ROWS, nearFull = 0;
  for (let x = 0; x < COLS; x++) {
    let y = 0;
    while (y < ROWS && b[y * COLS + x] === 0) y++;
    const hh = ROWS - y;
    FH[x] = hh;
    if (y < top) top = y;
    if (hh > maxH) maxH = hh;
    sumH += hh;
    let col = 0;
    for (let z = y + 1; z < ROWS; z++) if (b[z * COLS + x] === 0) { holes++; col++; }
    if (col > 0) holeSq += col * col;
  }
  let colTrans = 0;
  for (let x = 0; x < COLS; x++) {
    let prev = 0;
    for (let z = top; z < ROWS; z++) {
      const v = b[z * COLS + x] !== 0 ? 1 : 0;
      if (v !== prev) colTrans++;
      prev = v;
    }
    if (prev === 0) colTrans++;
  }
  let rowTrans = 0;
  for (let y = top; y < ROWS; y++) {
    const b0 = y * COLS;
    let prev = 1, any = false, filled = 0, rock = false;
    for (let x = 0; x < COLS; x++) {
      const raw = b[b0 + x];
      const v = raw !== 0 ? 1 : 0;
      if (v) { any = true; filled++; }
      if (raw === 9) rock = true;
      if (v !== prev) rowTrans++;
      prev = v;
    }
    if (any && prev === 0) rowTrans++;
    if (!rock && filled >= 8) nearFull += filled - 7;
  }
  let wells = 0;
  for (let x = 0; x < COLS; x++) {
    const left = x > 0 ? FH[x - 1] : ROWS;
    const right = x < COLS - 1 ? FH[x + 1] : ROWS;
    const edge = left < right ? left : right;
    if (FH[x] < edge) { const d = edge - FH[x]; wells += (d * (d + 1)) >> 1; }
  }
  let bump = 0;
  for (let x = 1; x < COLS; x++) {
    const d = FH[x] - FH[x - 1];
    bump += d < 0 ? -d : d;
  }
  const danger = maxH + remain > 20 ? (maxH + remain - 20) / 4 : 0;
  const out = FOUT;
  out[12] = danger;
  out[13] = nearFull / 2;
  out[14] = 1;
  out[0] = cleared / 4;
  out[1] = landing / ROWS;
  out[2] = holes / 20;
  out[3] = holeSq / 200;
  out[4] = rowTrans / 60;
  out[5] = colTrans / 50;
  out[6] = wells / 40;
  out[7] = maxH / ROWS;
  out[8] = sumH / 240;
  out[9] = bump / 30;
  out[10] = remain / 8;
  out[11] = attack / 4;
  return out;
}

function netScore(x) {
  let s = 0;
  for (let i = 0; i < FEAT_N; i++) s += NET.skip[i] * x[i];
  for (let k = 0; k < NET.head.length; k++) {
    const row = NET.hidden_weight[k];
    let z = NET.hidden_bias[k];
    for (let i = 0; i < FEAT_N; i++) z += row[i] * x[i];
    s += NET.head[k] * Math.tanh(z);
  }
  return s;
}
// >>>FEAT-END

const W = new Uint8Array(ROWS * COLS);
const OUT = new Uint8Array(ROWS * COLS);
const ROOT = new Uint8Array(ROWS * COLS);
const SNAP = new Uint8Array(ROWS * COLS);
const L4 = new Int32Array(8);

function copyInto(dst, src) {
  for (let i = 0; i < ROWS * COLS; i++) dst[i] = src[i] | 0;
}

function placeClear(src, count, dst) {
  copyInto(W, src);
  for (let c = 0; c < count; c++) W[L4[c * 2 + 1] * COLS + L4[c * 2]] = 1;
  let cleared = 0, write = ROWS - 1;
  for (let y = ROWS - 1; y >= 0; y--) {
    const b0 = y * COLS;
    let full = true, rock = false;
    for (let x = 0; x < COLS; x++) {
      const v = W[b0 + x];
      if (v === 0) { full = false; break; }
      if (v === 9) rock = true;
    }
    if (full && !rock) { cleared++; continue; }
    const d0 = write * COLS;
    for (let x = 0; x < COLS; x++) dst[d0 + x] = W[b0 + x];
    write--;
  }
  for (let y = write; y >= 0; y--) {
    const d0 = y * COLS;
    for (let x = 0; x < COLS; x++) dst[d0 + x] = 0;
  }
  return cleared;
}

function applyGarbage(buf, remain) {
  if (remain <= 0) return true;
  let bedrockTop = ROWS;
  while (bedrockTop > 0) {
    let rock = false;
    for (let x = 0; x < COLS; x++) if (buf[(bedrockTop - 1) * COLS + x] === 9) { rock = true; break; }
    if (!rock) break;
    bedrockTop--;
  }
  if (remain >= bedrockTop) return false;
  for (let y = 0; y < remain; y++)
    for (let x = 0; x < COLS; x++) if (buf[y * COLS + x] !== 0) return false;
  for (let y = 0; y + remain < bedrockTop; y++) {
    const src = (y + remain) * COLS, dst = y * COLS;
    for (let x = 0; x < COLS; x++) buf[dst + x] = buf[src + x];
  }
  for (let i = 0; i < remain; i++) {
    const row = bedrockTop - remain + i;
    for (let x = 0; x < COLS; x++) buf[row * COLS + x] = 8;
  }
  return true;
}

const enumX = new Int32Array(96), enumY = new Int32Array(96), enumRot = new Int32Array(96);
let enumCount = 0;

function enumerate(src, type) {
  enumCount = 0;
  const uniq = PIECE_UNIQ[type];
  for (let rot = 0; rot < uniq.length; rot++) {
    const cells = uniq[rot];
    const cl = cells.length;
    for (let x = -3; x < COLS; x++) {
      let ok = true;
      for (let c = 0; c < cl; c++) {
        const bx = x + cells[c][0], by = SPAWN_Y + cells[c][1];
        if (bx < 0 || bx >= COLS || by >= ROWS || src[by * COLS + bx] !== 0) { ok = false; break; }
      }
      if (!ok) continue;
      let y = SPAWN_Y;
      for (;;) {
        let blocked = false;
        for (let c = 0; c < cl; c++) {
          const bx = x + cells[c][0], by = y + 1 + cells[c][1];
          if (by >= ROWS || src[by * COLS + bx] !== 0) { blocked = true; break; }
        }
        if (blocked) break;
        y++;
      }
      let valid = true;
      for (let c = 0; c < cl; c++) {
        const bx = x + cells[c][0], by = y + cells[c][1];
        if (bx < 0 || bx >= COLS || by < 0 || by >= ROWS) { valid = false; break; }
      }
      if (!valid) continue;
      enumX[enumCount] = x; enumY[enumCount] = y; enumRot[enumCount] = rot;
      enumCount++;
      if (enumCount >= LEAF_CAP) return enumCount;
    }
  }
  return enumCount;
}

const SEARCH = {"rootK": 8, "mix": 0.12, "attack": 1.5, "leafCap": 96, "deadlineMs": 14};
const LEAF_CAP = SEARCH.leafCap || 96;
const bagState = { bag: null };

function bagFresh() {
  return { I: 1, O: 1, T: 1, S: 1, Z: 1, J: 1, L: 1 };
}

function notePiece(type) {
  if (!bagState.bag || !bagState.bag[type]) bagState.bag = bagFresh();
  bagState.bag[type] = 0;
  let left = 0;
  for (const t of TYPES) if (bagState.bag[t]) left++;
  if (!left) bagState.bag = bagFresh();
}

export function decide(snapshot, legalActions) {
  if (!legalActions || legalActions.length === 0) return 0;
  const n = legalActions.length;
  const cur = snapshot.current;
  const pending = snapshot.pendingGarbage | 0;
  notePiece(cur ? cur.type : 'I');

  copyInto(SNAP, snapshot.board);
  const scores = new Float64Array(n);
  for (let i = 0; i < n; i++) {
    const cells = legalActions[i].cells;
    for (let c = 0; c < cells.length; c++) {
      L4[c * 2] = cells[c][0];
      L4[c * 2 + 1] = cells[c][1];
    }
    let landing = 0;
    for (let c = 0; c < cells.length; c++) {
      const hh = ROWS - cells[c][1];
      if (hh > landing) landing = hh;
    }
    const cleared = placeClear(SNAP, cells.length, OUT);
    const remain = pending - Math.min(ATTACK[cleared] || 0, pending);
    scores[i] = netScore(feat(OUT, cleared, landing, remain, ATTACK[cleared] || 0));
  }

  const order = [];
  for (let i = 0; i < n; i++) order.push(i);
  order.sort((a, b) => scores[b] - scores[a]);

  if (SEARCH.rootK <= 1) return order[0];

  const nextTypes = [];
  if (bagState.bag) for (let k = 0; k < TYPES.length; k++) if (bagState.bag[TYPES[k]]) nextTypes.push(TYPES[k]);
  if (nextTypes.length === 0) for (let k = 0; k < TYPES.length; k++) nextTypes.push(TYPES[k]);
  const nTypes = nextTypes.length;

  let best = order[0];
  let bestScore = -Infinity;
  const limit = Math.min(SEARCH.rootK, n);
  const budgetMs = SEARCH.deadlineMs || 0;
  const t0 = budgetMs > 0 ? Date.now() : 0;
  let stop = false;
  for (let r = 0; r < limit && !stop; r++) {
    if (budgetMs > 0 && r > 0 && Date.now() - t0 > budgetMs) break;
    const i = order[r];
    const a = legalActions[i];
    const cells = a.cells;
    for (let c = 0; c < cells.length; c++) {
      L4[c * 2] = cells[c][0];
      L4[c * 2 + 1] = cells[c][1];
    }
    let landing = 0;
    for (let c = 0; c < cells.length; c++) {
      const hh = ROWS - L4[c * 2 + 1];
      if (hh > landing) landing = hh;
    }
    const cleared = placeClear(SNAP, cells.length, ROOT);
    const remain = pending - Math.min(ATTACK[cleared] || 0, pending);
    const ok = applyGarbage(ROOT, remain);
    let total;
    if (!ok) {
      total = -1e7;
    } else {
      const staticVal = scores[i];
      let acc = 0;
      let aborted = false;
      for (let k = 0; k < nTypes && !aborted; k++) {
        const ty = nextTypes[k];
        const m = enumerate(ROOT, ty);
        let bestLeaf = -Infinity;
        for (let j = 0; j < m; j++) {
          const cells2 = PIECE_UNIQ[ty][enumRot[j]];
          for (let c = 0; c < cells2.length; c++) {
            L4[c * 2] = enumX[j] + cells2[c][0];
            L4[c * 2 + 1] = enumY[j] + cells2[c][1];
          }
          let land2 = 0;
          for (let c = 0; c < cells2.length; c++) {
            const hh = ROWS - L4[c * 2 + 1];
            if (hh > land2) land2 = hh;
          }
          const cl2 = placeClear(ROOT, cells2.length, OUT);
          const v = netScore(feat(OUT, cl2, land2, 0, ATTACK[cl2] || 0));
          if (v > bestLeaf) bestLeaf = v;
          if (budgetMs > 0 && (j & 7) === 7 && Date.now() - t0 > budgetMs) {
            aborted = true;
            stop = true;
            break;
          }
        }
        if (aborted) break;
        acc += bestLeaf === -Infinity ? -6 : bestLeaf;
      }
      if (aborted) break;
      const expVal = acc / nTypes;
      const turns = (a.rotation - cur.rot + 4) % 4;
      const dist = Math.abs(a.x - cur.x);
      total = SEARCH.mix * staticVal + (1 - SEARCH.mix) * expVal
        + SEARCH.attack * (ATTACK[cleared] || 0)
        - 0.05 * Math.min(turns, 4 - turns) - 0.02 * dist;
    }
    if (total > bestScore) { bestScore = total; best = i; }
  }
  return best;
}
