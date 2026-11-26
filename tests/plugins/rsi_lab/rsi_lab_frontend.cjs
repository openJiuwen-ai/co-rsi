// Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
/* Behavioral tests run the shipped script in a minimal DOM, without a browser. */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');

function app() {
  const elements = new Map();
  function element(id) {
    if (!elements.has(id)) elements.set(id, {
      value: '', innerHTML: '', textContent: '', hidden: false, dataset: {},
      classList: { add() {}, remove() {}, toggle() {} },
      addEventListener() {}, querySelectorAll() { return []; },
      replaceChildren(...options) { this.options = options; },
      add(option) { this.options.push(option); },
      appendChild(child) { (this.options ??= []).push(child); },
    });
    return elements.get(id);
  }
  const sandbox = {
    document: { getElementById: element, createElement: () => ({
      options: [], appendChild(child) { this.options.push(child); },
    }), querySelectorAll: () => [], addEventListener() {},
      body: { classList: { remove() {} } } },
    window: { addEventListener() {}, rsiLabHost: { defaultRoot: () => new Promise(() => {}) } },
    localStorage: { getItem: () => null }, location: { search: '', hash: '#/new' },
    Option: function Option(text, value) { this.text = text; this.value = value; },
    URLSearchParams, URL, Intl, setTimeout, clearTimeout, performance,
    requestAnimationFrame() {}, console,
  };
  const context = vm.createContext(sandbox);
  vm.runInContext(fs.readFileSync(path.join(__dirname, '../../../plugins/rsi-lab/frontend/dist/app.js'), 'utf8'), context);
  return { element, run: (source) => vm.runInContext(source, context) };
}

test('artifact operator fields expose task choices instead of a locked binding', () => {
  const {element, run} = app();
  run(`state.catalog = {stages:[{stage:'optimize',label:'优化'}], operators:[],
    experiments:[{path:'artifact:cannbench_operator',optimization_objects:['artifact'],
      operators:{optimize:'CANNBenchMutator'},operator_choices:{optimize:['CANNBenchMutator','artifact_agent']}}]};`);
  element('baseSelect').value = 'artifact:cannbench_operator';
  run('renderOperatorFields()');
  assert.match(element('operatorFields').innerHTML, /value="artifact_agent"/);
  assert.match(element('operatorFields').innerHTML, /<option value="">CANNBenchMutator<\/option>/);
  assert.match(element('operatorFields').innerHTML, /恢复默认/);
  assert.doesNotMatch(element('operatorFields').innerHTML, / disabled/);
});

test('initial connection returns before the expensive catalog is ready', async () => {
  const {element, run} = app();
  element('rootInput').value = '/platform';
  run(`
    localStorage.setItem = () => {};
    renderedCatalog = 0;
    routeShown = 0;
    renderAgentBackends = syncSettingsToForm = renderHealth = defaultExperimentName = startTimers = () => {};
    renderExperimentSelectors = () => { renderedCatalog++; };
    showRoute = async () => { routeShown++; };
    api = async (url) => url.includes('light=1')
      ? {catalog_pending:true,settings:{},experiments:[]}
      : new Promise(resolve => { finishCatalog = resolve; });
  `);
  await run('connect({startup:true})');
  assert.equal(run('state.catalog.catalog_pending'), true);
  assert.equal(run('routeShown'), 1);
  assert.equal(run('renderedCatalog'), 0);
  run('finishCatalog({experiments:[],recent_templates:[],health:{}})');
  await run('state.catalogReady');
  assert.equal(run('renderedCatalog'), 1);
});

test('API reports malformed JSON from a successful HTTP response', async () => {
  const { run } = app();
  run(`fetch = async () => ({
    ok: true, status: 200, json: async () => JSON.parse('{"broken":'),
  });`);
  await assert.rejects(run('api("/api/bootstrap")'), /无法解析 API 响应/);
});

test('API returns valid JSON and preserves server and HTTP errors', async () => {
  const { run } = app();
  run('fetch = async () => ({ok: true, status: 200, json: async () => ({success: true, count: 2})});');
  assert.equal((await run('api("/api/bootstrap")')).count, 2);
  run(`fetch = async () => ({
    ok: true, status: 200,
    json: async () => ({success: false, code: "TEMPLATE_YAML", error: "模板无法解析"}),
  });`);
  await assert.rejects(run('api("/api/experiment")'), { message: '模板无法解析', code: 'TEMPLATE_YAML' });
  run(`fetch = async () => ({
    ok: false, status: 502, json: async () => JSON.parse('<html>'),
  });`);
  await assert.rejects(run('api("/api/bootstrap")'), /HTTP 502/);
});

test('zero attempts and explicit concurrency survive the shipped form collector', () => {
  const { element, run } = app();
  run('state.root = "/platform"; state.catalog = {scale_defaults:{max_attempts:3}, experiments: [{path:"base.yaml",benchmark:"aime"}]};');
  for (const [id, value] of Object.entries({ baseSelect: 'base.yaml', expName: 'test',
    maxAttempts: '0', counts: '1/1/1', tokenLimit: '2048', maxOperatorCalls: '2', maxActiveWorkers: '3' })) {
    element(id).value = value;
  }
  const payload = run('collectForm()');
  assert.equal(payload.max_attempts, 0);
  assert.equal(payload.max_operator_calls, 2);
  assert.equal(payload.max_active_workers, 3);
  element('maxOperatorCalls').value = '0';
  assert.throws(() => run('collectForm()'), /正整数/);
});

test('same-stage calls render separately and preserve the completed result', () => {
  const { element, run } = app();
  run(`renderCalls({calls:[{call_id:"A",stage:"diagnose",status:"completed",result:{summary:"saved"},workers:[],events:[]},
    {call_id:"B",stage:"diagnose",status:"interrupted",workers:[],events:[]}]});`);
  assert.match(element('callList').innerHTML, /data-call-id="A"/);
  assert.match(element('callList').innerHTML, /data-call-id="B"/);
  assert.match(element('callList').innerHTML, /saved/);
  assert.match(element('callList').innerHTML, /执行已中断/);
  run('renderPipeline({calls:[{call_id:"A",stage:"diagnose",finished_at:"done"},{call_id:"B",stage:"diagnose",status:"running"}]})');
  assert.match(element('pipeline').innerHTML, /1 运行 · 1\/2 完成/);
});

test('host bridge forwards resume and event pagination over the registered RPC', async () => {
  const requests = [];
  class Socket {
    constructor() { this.readyState = 1; this.listeners = {}; queueMicrotask(() => this.listeners.open()); }
    addEventListener(name, handler) { this.listeners[name] = handler; }
    send(text) {
      const request = JSON.parse(text);
      requests.push(request);
      queueMicrotask(() => this.listeners.message({data: JSON.stringify({type:'res',id:request.id,ok:true,payload:{success:true}})}));
    }
  }
  const sandbox = { URL, URLSearchParams, setTimeout, clearTimeout, WebSocket: Socket,
    window: { location: {href:'http://127.0.0.1:1234/plugin/index.html'} },
    document: {getElementById: () => null}, console };
  vm.runInNewContext(fs.readFileSync(path.join(__dirname, '../../../plugins/rsi-lab/frontend/dist/host-bridge.js'), 'utf8'), sandbox);
  await sandbox.window.fetch('/api/resume', {method:'POST',body:JSON.stringify({name:'same',confirm:true})});
  await sandbox.window.fetch('/api/events?name=same&stream=observations&limit=100');
  await sandbox.window.fetch('/api/call-record?name=same&call_id=A&part=logs&offset=0');
  assert.equal(requests[0].method, 'plugin.rsi_lab.http');
  assert.equal(requests[0].params.path, '/api/resume');
  assert.equal(requests[1].params.path, '/api/events');
  assert.equal(requests[2].params.path, '/api/call-record');
});

test('scope rendering consumes the fixed path and ignores responses from the previous template', async () => {
  const { element, run } = app();
  run(`
    state.root = "/platform";
    state.catalog = {scope_control: true, scale_defaults: {max_attempts: 3}, experiments: [
      {path: "first.yaml", benchmark: "searchqa"}, {path: "second.yaml", benchmark: "searchqa"}
    ]};
    const requests = [];
    post = (path, body) => new Promise((resolve) => requests.push({path, body, resolve}));
  `);
  element('optimizationObject').value = 'harness';
  element('baseSelect').value = 'first.yaml';
  element('methodSelect').value = 'opro';
  const first = run('renderEditableScope()');
  run(`requests[0].resolve({selection:{available:true,kind:"instruction",
    rules:[{path:"prompts/lesson.md",component:"prompt",modules:["instruction"]}]}})`);
  await first;
  assert.match(element('scopePaths').innerHTML, /prompts\/lesson\.md/);
  assert.doesNotMatch(element('scopePaths').innerHTML, /prompts\/system\.md/);
  assert.doesNotMatch(element('scopePaths').innerHTML, /checkbox/);

  element('methodSelect').value = 'ahe';
  const stale = run('renderEditableScope()');
  element('baseSelect').value = 'second.yaml';
  const fresh = run('renderEditableScope()');
  assert.equal(element('scopePaths').innerHTML, '');
  element('expName').value = 'scope-test';
  element('maxAttempts').value = '1';
  assert.throws(() => run('collectForm()'), /等待当前编辑范围/);
  run(`requests[2].resolve({selection:{available:true,kind:"files",files:[
    {path:"skills/team/brief/SKILL.md",component:"skill",modules:["writing"]},
    {path:"skills/team/rank/SKILL.md",component:"skill",modules:["research"]}
  ]}})`);
  await fresh;
  run(`requests[1].resolve({selection:{available:true,kind:"files",
    files:[{path:"skills/stale/SKILL.md",component:"skill",modules:["old"]}]}})`);
  await stale;
  assert.match(element('scopePaths').innerHTML, /writing/);
  assert.match(element('scopePaths').innerHTML, /skills\/team\/rank\/SKILL\.md" checked/);
  assert.doesNotMatch(element('scopePaths').innerHTML, /skills\/stale/);
  element('scopePaths').querySelectorAll = () => [{value: 'skills/team/rank/SKILL.md'}];
  const payload = run('collectForm()');
  assert.equal(payload.base, 'second.yaml');
  assert.deepEqual(Array.from(payload.editable_paths), ['skills/team/rank/SKILL.md']);
});

test('method options use backend availability and explain disabled methods', () => {
  const { element, run } = app();
  element('optimizationObject').value = 'harness';
  run(`
    state.catalog = {method_templates:[{id:"gepa",label:"GEPA"},{id:"ahe",label:"AHE"}]};
    applyMethod = () => {};
    renderMethodOptions({path:"fixture.yaml",scope:{rules:[{path:"skills/**"}]},method_availability:{
      gepa:{available:false,reason:"模板未开放 Target 注册的指令文件"},ahe:{available:true}}});
  `);
  const [inherit, gepa, ahe] = element('methodSelect').options;
  assert.equal(inherit.value, '');
  assert.equal(gepa.disabled, true);
  assert.match(gepa.text, /模板未开放/);
  assert.equal(ahe.disabled, false);
  assert.equal(ahe.text, 'AHE');
});

test('launching an unchanged research preset uses its original YAML', async () => {
  const { element, run } = app();
  run(`state.root = "/platform";
    state.catalog = {scale_defaults:{max_attempts:3}, experiments:[{
      path:"experiments/harness-method-comparison/miniagent-searchqa-ace-full.yaml",
      benchmark:"searchqa", research_group:"harness-method-comparison", method:"ace",
      counts:{train:"all",val:"all",test:"all"}, max_attempts:3, token_limit:null,
    }]};
    localStorage.setItem = () => {};
    toast = () => {};
    requests = [];
    post = async (route, payload) => { requests.push({route, payload}); return {commands:[]}; };
  `);
  element('baseSelect').value = 'experiments/harness-method-comparison/miniagent-searchqa-ace-full.yaml';
  element('expName').value = 'research';
  element('maxAttempts').value = '3';
  element('agentBackend').value = 'miniagent';
  await run('createAndRun()');
  assert.equal(run('requests.length'), 1);
  assert.equal(run('requests[0].route'), '/api/start');
  assert.equal(run('requests[0].payload.experiment'), element('baseSelect').value);
});

test('the pipeline displays the frozen AHE Gate and only configured or observed stages', () => {
  const { element, run } = app();
  run(`renderPipeline({config:{operators:{rollout:"sampler",diagnose:"debugger",optimize:"editor",
    filter:"paths",gate:"AHEAttributionGate"},fixed_operator_stages:["gate"]}, calls:[]})`);
  assert.doesNotMatch(element('pipeline').innerHTML, /SELECT/);
  assert.match(element('pipeline').innerHTML, /GATE（固定）/);
  assert.match(element('pipeline').innerHTML, />AHEAttributionGate<\/code>/);
  run(`renderPipeline({config:{operators:{rollout:"ace",diagnose:"reflect",optimize:"library.operators.optimize.ace_playbook_updater.ACEPlaybookUpdater",filter:"guard"}},
    calls:[{stage:"select",finished_at:"recorded before upgrade"}]})`);
  assert.match(element('pipeline').innerHTML, /SELECT/);
  assert.doesNotMatch(element('pipeline').innerHTML, /GATE/);
  assert.match(element('pipeline').innerHTML, />ACEPlaybookUpdater<\/code>/);
});


test('generic artifact form renders group parameters and file-defined goals', () => {
  const {element, run} = app();
  run(`state.catalog={stages:[{stage:'optimize',label:'优化'}],operators:[],experiments:[{
    path:'artifact:tetris_group',optimization_objects:['artifact'],operators:{optimize:'artifact_single_session'},
    operator_choices:{optimize:['artifact_single_session','artifact_single_agent']},
    operator_configs:{optimize:{timeout:1900}},orchestrator_config:{num_agents:6},
    task_agents:[{id:'self-play',objective_file:'context/objectives/self-play.md'}]}]};`);
  element('baseSelect').value='artifact:tetris_group';
  run('renderOperatorFields()');
  assert.match(element('operatorFields').innerHTML,/artifactFlowConfig/);
  assert.match(element('operatorFields').innerHTML,/artifactOperatorConfig/);
  assert.match(element('operatorFields').innerHTML,/context\/objectives\/self-play.md/);
});

test('file-defined Harness form preserves independent rollout settings', () => {
  const {element, run} = app();
  run(`state.root='/platform';state.catalog={scale_defaults:{max_attempts:1},stages:[{stage:'optimize',label:'优化'}],operators:[],experiments:[{
    path:'artifact:werewolf_arena',configuration_kind:'file_recipe',optimization_objects:['harness'],
    operators:{optimize:'artifact_single_agent'},operator_choices:{optimize:['artifact_single_agent']},
    operator_configs:{optimize:{timeout:1920}},orchestrator_config:{rollout_workers:4,optimization_workers:6},
    task_agents:[{id:'codex-evidence',objective_file:'context/objectives/codex-evidence.md'}]}]};`);
  element('baseSelect').value='artifact:werewolf_arena';
  element('optimizationObject').value='harness';
  element('expName').value='werewolf';
  element('maxAttempts').value='1';
  run('renderOperatorFields()');
  assert.match(element('operatorFields').innerHTML,/artifactFlowConfig/);
  assert.match(element('operatorFields').innerHTML,/context\/objectives\/codex-evidence.md/);
  element('artifactFlowConfig').value='{"rollout_workers":4,"optimization_workers":6}';
  element('artifactOperatorConfig').value='{"optimize":{"timeout":1920}}';
  const payload=run('collectForm()');
  assert.equal(payload.optimization_object,'harness');
  assert.equal(payload.orchestrator_config.rollout_workers,4);
  assert.equal(payload.orchestrator_config.optimization_workers,6);
});


test('group chart renders independent continuous retained-policy lines', () => {
 const {element,run}=app(); element('chartScore').setAttribute=()=>{};
 const buttons = [];
 element('chartScoreLegend').querySelectorAll = () => buttons;
 for (const id of ['a','b','c']) buttons.push({dataset:{groupAgent:id},addEventListener(_event,handler){this.click=handler;}});
 run(`renderGroupScoreChart(document.getElementById('chartScore'),[
  {id:'a',label:'a',metric:'rank',points:[{round:0,score:3.5,status:'baseline'},{round:1,score:1.5,status:'promoted'}]},
  {id:'b',label:'b',metric:'rank',points:[{round:0,score:3.5,status:'baseline'},{round:1,score:3.5,candidate_score:5,status:'rejected_gate'}]},
  {id:'c',label:'c',metric:'rank',points:[{round:0,score:3.5,status:'baseline'},{round:1,score:1.5,status:'promoted'}]}
 ]);`);
 const html=element('chartScore').innerHTML;
 assert.equal((html.match(/class="group-score-line"/g)||[]).length,3);
 assert.match(html,/保留父本/); assert.match(html,/候选 5/);
 assert.match(element('chartScoreLegend').innerHTML,/rank/);
 assert.doesNotMatch(html,/stroke-dasharray/);
 assert.match(html,/stroke-opacity="0.55"/);
 buttons[2].click();
 assert.equal((element('chartScore').innerHTML.match(/class="group-score-line"/g)||[]).length,1);
 assert.match(element('chartScore').innerHTML,/data-agent="c"/);
 assert.match(element('chartScore').innerHTML,/stroke-opacity="1"/);
 assert.match(element('chartScoreLegend').innerHTML,/data-group-agent="c" aria-pressed="true"/);
 buttons[2].click();
 assert.equal((element('chartScore').innerHTML.match(/class="group-score-line"/g)||[]).length,3);
});


test('parallel CANN form forwards independent exploration and evaluation counts', () => {
  const {element, run} = app();
  run(`state.root='/platform';state.catalog={scale_defaults:{max_attempts:1},experiments:[{path:'artifact:cannbench_operator', runner:'cannbench-product', optimization_objects:['artifact']}], method_templates:[{id:'tree_exploration',optimization_objects:['artifact']}]};`);
  for (const [id,value] of Object.entries({baseSelect:'artifact:cannbench_operator',methodSelect:'tree_exploration',optimizationObject:'artifact',expName:'parallel',maxAttempts:'1',cannExplorationWorkers:'6',cannEvaluationWorkers:'2'})) element(id).value=value;
  const payload=run('collectForm()');
  assert.equal(payload.exploration_workers,6);
  assert.equal(payload.evaluation_workers,2);
  element('cannEvaluationWorkers').value='0';
  assert.throws(() => run('collectForm()'), /正整数/);
});


test('shipped HTML contains every parallel CANN form control', () => {
  const html=fs.readFileSync(path.join(__dirname,'../../../plugins/rsi-lab/frontend/dist/index.html'),'utf8');
  for (const id of ['cannParallelFields','cannExplorationWorkers','cannEvaluationWorkers']) {
    assert.match(html,new RegExp('id="'+id+'"'));
  }
});


test('evolution chart positions by round and score and connects only actual parents', () => {
 const {element,run}=app(); for(const id of ['chartScore','scoreVal','scoreTrain']) element(id).setAttribute=()=>{};
 run(`state.detail={optimization_flow:'tree_exploration',evolution_tree:{primary_metric:'score',selected_version:'a',nodes:[
 {node_id:'root',snapshot_id:'a',status:'root',committed:true,evaluations:[{split:'val',metrics:{score:50}}]},
 {node_id:'attempt-0-branch-0',snapshot_id:'b',parent_node_id:'root',status:'admitted',committed:true,evaluations:[{split:'val',metrics:{score:49}}]},
 {node_id:'attempt-0-branch-1',snapshot_id:'c',parent_node_id:'root',status:'admitted',committed:true,evaluations:[{split:'val',metrics:{score:51}}]},
 {node_id:'attempt-2-branch-0',snapshot_id:'d',parent_node_id:'root',status:'running',committed:false,evaluations:[{split:'val',metrics:{score:49}}]},
 {node_id:'attempt-2-branch-1',parent_node_id:'attempt-0-branch-0',status:'running',committed:false,
  evaluations:[{split:'val',snapshot_id:'b',metrics:{score:100}}]}
 ]}}; renderDetailScore([]);`);
 const html=element('chartScore').innerHTML;
 assert.equal((html.match(/data-tree-node=/g)||[]).length,4);
 assert.equal((html.match(/class="evolution-edge"/g)||[]).length,3);
 const points=[...html.matchAll(/<circle cx="([^"]+)" cy="([^"]+)"/g)].map(m=>({x:Number(m[1]),y:Number(m[2])}));
 assert.equal(points[1].x,points[2].x); // same round
 assert.ok(points[2].y < points[0].y && points[0].y < points[1].y); // higher score is higher
 assert.equal(points[1].y,points[3].y); // equal scores, different rounds
 assert.ok(points[3].x > points[1].x);
 assert.match(html,/data-parent="root" data-child="attempt-2-branch-0"/); // skip generations
 assert.doesNotMatch(html,/data-child="attempt-2-branch-1"/); // no invented zero score
 assert.match(html,/轮次（0 为初始父本）/);
 assert.match(html,/evolution-node selected/);
 assert.match(html,/evolution-node pending/);
 assert.doesNotMatch(element('chartScoreLegend').innerHTML,/data-tree-node|button/);
 assert.match(html,/aria-label="[^"]*父代：/);
 assert.match(html,/--lineage-color:var\(--chart-1\)/);
 assert.match(html,/--lineage-color:var\(--chart-2\)/);
 run(`selectedScoreSplit='train';renderDetailScore([])`);
 assert.match(element('chartScore').innerHTML,/暂无 train 成绩/);
 assert.doesNotMatch(element('chartScore').innerHTML,/<circle/);
});


test('call input and log pages load only on demand and reuse completed pages', async () => {
 const {run}=app();
 run(`state.root='/platform';state.selected='example';pageReads=0;
 api=async()=>{pageReads++;return {text:'input archive',size:100,has_more:false}};
 content={textContent:''};next={};node={dataset:{},querySelector:s=>s==='.call-record-content'?content:next};`);
 assert.equal(run('pageReads'),0);
 await run(`loadCallRecord(node,'A','input')`);
 assert.equal(run('pageReads'),1);
 assert.equal(run('content.textContent'),'input archive');
 await run(`loadCallRecord(node,'A','input')`);
 assert.equal(run('pageReads'),1);
 await run(`loadCallRecord(node,'A','logs')`);
 assert.equal(run('pageReads'),2);
});


test('descendants inherit lineage colors and nodes expose hover details without a list', () => {
 const {element,run}=app();for(const id of ['chartScore','scoreVal','scoreTrain']) element(id).setAttribute=()=>{};
 run(`renderEvolutionTree(document.getElementById('chartScore'),{nodes:[
 {node_id:'root',snapshot_id:'a',status:'root',committed:true,evaluations:[{split:'val',metrics:{score:50}}]},
 {node_id:'attempt-0-branch-0',parent_node_id:'root',status:'admitted',committed:true,evaluations:[{split:'val',metrics:{score:51}}]},
 {node_id:'attempt-0-branch-1',parent_node_id:'root',status:'admitted',committed:true,evaluations:[{split:'val',metrics:{score:49}}]},
 {node_id:'attempt-1-branch-0',parent_node_id:'attempt-0-branch-0',status:'admitted',committed:true,evaluations:[{split:'val',metrics:{score:52}}]}
 ]})`);
 const html=element('chartScore').innerHTML;
 assert.equal((html.match(/style="--lineage-color:var\(--chart-1\)"/g)||[]).length,2);
 assert.equal((html.match(/style="--lineage-color:var\(--chart-2\)"/g)||[]).length,1);
 assert.match(html,/父代：第 1 轮 · 分支 1/);
 assert.doesNotMatch(element('chartScoreLegend').innerHTML,/button|evolution-node-list/);
});


test('each new root edge gets its own point color even in a later round', () => {
 const {element,run}=app();for(const id of ['chartScore','scoreVal','scoreTrain']) element(id).setAttribute=()=>{};
 run(`renderEvolutionTree(document.getElementById('chartScore'),{nodes:[
 {node_id:'root',status:'root',committed:true,evaluations:[{split:'val',metrics:{score:50}}]},
 {node_id:'attempt-0-branch-0',parent_node_id:'root',status:'admitted',committed:true,evaluations:[{split:'val',metrics:{score:51}}]},
 {node_id:'attempt-0-branch-1',parent_node_id:'root',status:'admitted',committed:true,evaluations:[{split:'val',metrics:{score:49}}]},
 {node_id:'attempt-1-branch-0',parent_node_id:'attempt-0-branch-0',status:'admitted',committed:true,evaluations:[{split:'val',metrics:{score:52}}]},
 {node_id:'attempt-1-branch-1',parent_node_id:'root',status:'admitted',committed:true,evaluations:[{split:'val',metrics:{score:48}}]}
 ]})`);
 const html=element('chartScore').innerHTML;
 const fills=[...html.matchAll(/<circle[^>]+style="fill:([^;]+);/g)].map(m=>m[1]);
 assert.equal(fills.length,5);
 assert.notEqual(fills[0],fills[1]);
 assert.notEqual(fills[1],fills[2]);
 assert.equal(fills[1],fills[3]);
 assert.notEqual(fills[4],fills[1]);assert.notEqual(fills[4],fills[2]);
 const shipped=fs.readFileSync(path.join(__dirname,'../../../plugins/rsi-lab/frontend/dist/index.html'),'utf8');
 assert.match(shipped,/app\.js\?v=20261126-node-tooltip-1/);
 assert.match(shipped,/styles\.css\?v=20261126-node-tooltip-1/);
});


test('custom node inspector opens on hover, escapes content and stays within viewport', () => {
 const {element,run}=app();
 for(const id of ['chartScore','scoreVal','scoreTrain']) element(id).setAttribute=()=>{};
 const handlers={};
 const point={dataset:{treeNode:'1'},setAttribute(){},getBoundingClientRect:()=>({left:600,bottom:470,width:10}),addEventListener:(name,fn)=>{handlers[name]=fn}};
 element('chartScore').querySelectorAll=()=>[point];
 const tooltip=element('evolutionTooltip');tooltip.style={setProperty(){}};tooltip.offsetWidth=300;tooltip.offsetHeight=230;
 run(`window.innerWidth=640;window.innerHeight=500;renderEvolutionTree(document.getElementById('chartScore'),{primary_metric:'score',nodes:[
 {node_id:'root',status:'root',committed:true,evaluations:[{split:'val',metrics:{score:50}}]},
 {node_id:'attempt-0-branch-0',parent_node_id:'root',snapshot_id:'abcdef1234567890',status:'admitted',committed:true,reason:'<script>bad</script>',evaluations:[{split:'val',metrics:{score:51}}]}
 ]})`);
 assert.doesNotMatch(element('chartScore').innerHTML,/<title>/);
 handlers.mouseenter({clientX:630,clientY:480});
 assert.equal(tooltip.hidden,false);
 assert.match(tooltip.innerHTML,/EVOLUTION \/ NODE/);
 assert.match(tooltip.innerHTML,/Δ PARENT/);
 assert.match(tooltip.innerHTML,/\+1/);
 assert.match(tooltip.innerHTML,/&lt;script&gt;/);
 assert.doesNotMatch(tooltip.innerHTML,/<script>/);
 assert.ok(parseFloat(tooltip.style.left)+300 <= 640-12);
 assert.ok(parseFloat(tooltip.style.top)+230 <= 500-12);
 handlers.keydown({key:'Escape'});assert.equal(tooltip.hidden,true);
 handlers.focus();assert.equal(tooltip.hidden,false);
 handlers.blur();assert.equal(tooltip.hidden,true);
});

test('workspace switch clears retained states and drops outstanding list responses', async () => {
  const {element, run} = app();
  run(`
    state.root = "/old";
    state.runs = [{name:"old"}];
    state.selected = "old";
    state.overview = {board:[{name:"old"}]};
    localStorage.setItem = () => {};
    renderAgentBackends = syncSettingsToForm = startTimers = toast = () => {};
    showRoute = async () => {};
    api = async (url) => {
      if (url.startsWith("/api/runs?root=%2Fold")) return new Promise(resolve => { oldReply = resolve; });
      if (url.startsWith("/api/runs")) throw new Error("offline");
      return {experiments:[]};
    };
  `);
  element('tickTotal').textContent = '12';
  element('chartStatusLegend').innerHTML = '旧工作区数据';
  const pending = run('loadRuns({fast:true})');
  element('rootInput').value = '/new';
  await run('connect()');
  await run('loadRuns({fast:true})');
  assert.match(element('runList').innerHTML, /状态待确认/);
  run('oldReply({runs:[{name:"stale"}]})');
  await pending;
  assert.equal(run('state.runs.length'), 0);
  assert.equal(run('state.overview'), null);
  assert.equal(run('state.selected'), null);
  assert.equal(element('detailBody').hidden, true);
  assert.equal(element('tickTotal').textContent, '—');
  assert.equal(element('chartStatusLegend').innerHTML, '');
});

test('checkpoint preview shows carry-over and invalidates after an input change', async () => {
  const { element, run } = app();
  element('checkpointPoint').value = JSON.stringify({ source_run_id: 'source-id', checkpoint_id: 'round:3' });
  element('checkpointName').value = 'branch';
  element('checkpointOverrides').value = '{"loop":{"max_attempts":8}}';
  run(`
    checkpointSource = 'source';
    post = async (route, body) => {
      checkpointRequest = {route, body};
      return {start_round:4, overrides:body.overrides, inherit:{tasks:true},
        rebuild:[], reevaluate:[], estimated_copy_bytes:200};
    };
  `);
  await run('previewCheckpoint()');
  assert.equal(run('checkpointRequest.route'), '/api/checkpoints');
  assert.equal(run('checkpointRequest.body.selection.checkpoint_id'), 'round:3');
  assert.equal(run('checkpointRequest.body.overrides.loop.max_attempts'), 8);
  assert.equal(JSON.parse(element('checkpointPreview').textContent).起始轮次, 4);
  assert.equal(element('checkpointCreate').disabled, false);
  run('resetCheckpointPreview()');
  assert.equal(element('checkpointCreate').disabled, true);
  assert.equal(run('checkpointPlan'), null);
});

test('history groups candidates and checkpoints by round and submits distinct stable selections', async () => {
  const { element, run } = app();
  run(`
    const candidates = [
      {round: 3, slot: 0, node_id:"attempt-2-candidate-0", status:"promoted", scores:{val:{score:0.8}}},
      {round: 3, slot: 1, node_id:"attempt-2-candidate-1", status:"rejected_gate"},
      {round: 4, slot: 0, node_id:"attempt-3-candidate-0", status:"no_change"},
    ].map(row => ({source_run_id:"run", snapshot_id:"same-content", ...row}));
    const checkpoints = [3, 4].map(round => ({
      source_run_id:"run", completed_round:round, checkpoint_id:"round:" + round,
    }));
    renderCheckpointPoints($("checkpointPoint"), {candidates, checkpoints});
    checkpointSource = "source";
    post = async (route, body) => {
      requests.push(body.selection);
      return {start_round:1, inherit:{}, rebuild:[], reevaluate:[]};
    };
    const requests = [];
  `);
  const menu = element('checkpointPoint');
  assert.deepEqual(menu.options.map(group => group.label), ['第 3 轮', '第 4 轮']);
  assert.match(menu.options[0].options[0].text, /val score=0.8/);
  assert.match(menu.options[1].options[0].text, /no_change/);
  for (const group of menu.options) {
    for (const option of group.options) {
      menu.value = option.value;
      await run('previewCheckpoint()');
    }
  }
  assert.deepEqual(JSON.parse(run('JSON.stringify(requests)')).map(row => row.node_id || row.checkpoint_id),
    ['attempt-2-candidate-0', 'attempt-2-candidate-1', 'round:3', 'attempt-3-candidate-0', 'round:4']);
});

test('evaluation coverage appears in the existing completeness cell', () => {
  const { element, run } = app();
  run(`renderEvaluations([
    {evaluation_id:"old", split:"val", metrics:{correct:0.5}, complete:true},
    {evaluation_id:"new", split:"test", metrics:{correct:0.75}, complete:false,
      progress:{evaluated_questions:2,question_count:8,valid_samples:9,planned:24,failed_samples:1,repetitions:3}},
  ])`);
  const html = element('evalRows').innerHTML;
  assert.match(html, /不完整或未知<\/span> · 已评 2\/8 题 · 有效采样 9\/24 · 失败 1/);
  assert.match(html, /<td>✓<\/td>/);
  assert.equal((html.match(/<td[ >]/g) || []).length, 10);
  assert.equal(run('evaluationQuantity({evaluated_questions:9, question_count:8})'), '');
  assert.equal(run('evaluationQuantity({evaluated_questions:-1, question_count:8})'), '');
  assert.equal(run('evaluationQuantity({evaluated_questions:"<script>", question_count:8})'), '');
  assert.equal(run('evaluationQuantity({evaluated_questions:null, question_count:8, repetitions:3, valid_samples:9, planned:24, failed_samples:1})'),
    '有效采样 9/24 · 失败 1');
});
