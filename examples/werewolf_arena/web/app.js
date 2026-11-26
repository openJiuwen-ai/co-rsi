// Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
const $ = id => document.getElementById(id);
const directions = ['evidence','planning'];
const labels = ['证据推理','博弈规划'];
const icons = ['eye','plan'];
const descriptions = ['整理发言与投票中的事实、矛盾和身份概率。','推演行动后果，比较反事实局面与阵营收益。'];
const roleNames = {wolf:'狼人',seer:'预言家',witch:'女巫',guard:'守卫',villager:'村民'};
const phases = {night:'天黑请闭眼',speech:'请开始发言',vote:'放逐投票',finished:'本局已结束'};
const escape = text => String(text ?? '').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const icon = name => `<svg aria-hidden="true"><use href="#${name}"/></svg>`;
let state, replay, replayIndex=0, eventSignature='', busy=false, toastTimer;
function toast(text){$('toast').textContent=text;$('toast').hidden=false;clearTimeout(toastTimer);toastTimer=setTimeout(()=>$('toast').hidden=true,6500);}
async function api(path, body){const r=await fetch(path,body===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});const data=await r.json();if(!r.ok)throw new Error(data.error||'请求失败');return data;}
function config(){return {mode:$('mode').value,games:+$('games').value,decision_seconds:+$('decision-seconds').value,rounds:+$('rounds').value,optimize_seconds:+$('optimize-seconds').value,evaluation_games:+$('evaluation-games').value,game_seconds:3600};}
for(let i=0;i<6;i++){const option=document.createElement('option');option.value=i;option.textContent=`${i+1}号玩家视角`;$('view').append(option);}
$('direction-cards').innerHTML=directions.map((d,i)=>`<article class="panel direction-card">${icon(icons[i])}<h3>${labels[i]}</h3><p>${descriptions[i]}</p><div class="lane-result"><span>Jiuwen · ${labels[i]}</span><strong id="metric-jiuwenswarm-${d}">—</strong></div><div class="lane-result mini"><span>Mini · ${labels[i]}</span><strong id="metric-miniagent-${d}">—</strong></div><div class="lane-result"><span>Codex · ${labels[i]}</span><strong id="metric-codex-${d}">—</strong></div></article>`).join('');
function renderRoster(s){for(const [backend,id] of [['jiuwenswarm','jw-roster'],['miniagent','mini-roster'],['codex','codex-roster']]){$(id).innerHTML=s.players.filter(p=>p.backend===backend).map(p=>`<div class="roster-row ${backend==='miniagent'?'mini':''} ${s.actor===p.seat?'active':''} ${!p.alive?'dead':''}"><span class="roster-number">${String(p.seat+1).padStart(2,'0')}</span><span class="roster-icon">${icon(icons[directions.indexOf(p.direction)])}</span><span class="roster-text"><strong>${labels[directions.indexOf(p.direction)]}</strong><small>${p.backend==='codex'?'Codex':p.backend==='miniagent'?'Mini Agent':'JiuwenSwarm'}</small></span><span class="roster-state"></span></div>`).join('');}}
function renderTable(s){$('seats').innerHTML=s.players.map(p=>`<div class="seat ${p.backend==='miniagent'?'mini':''} ${p.seat===s.actor?'active':''} ${!p.alive?'dead':''}"><div class="avatar-wrap"><span class="avatar">${icon(icons[directions.indexOf(p.direction)])}</span><span class="seat-number">${p.seat+1}</span></div><span class="name">${escape(p.name)}</span><span class="role ${p.role?'known':''}">${p.role?roleNames[p.role]:'身份未公开'}</span></div>`).join('');
const ready=!replay&&s.status==='ready';$('phase-overline').textContent=ready?'THE NIGHT IS YOUNG':`DAY ${String(s.day).padStart(2,'0')} / ${s.phase==='night'?'NIGHT':'DAYLIGHT'}`;
$('phase-title').textContent=s.winner?{wolf:'狼人获胜',village:'好人获胜',draw:'本局未分胜负'}[s.winner]:ready?'静候入夜':phases[s.phase]||'夜间行动';
$('phase-description').textContent=ready?'六个席位已准备就绪':s.winner?'对局已归档，可查看完整身份与回放':s.actor!=null?`${s.actor+1}号玩家 · ${s.players[s.actor].name}`:s.phase==='night'?'夜间行动不对公开观战者展示':'等待玩家提交行动';
$('stage-badge').textContent=s.winner?'完整复盘已解锁':s.phase==='vote'?'同时提交 · 统一公开':'身份隐藏 · 独立决策';
$('alive-count').textContent=`${s.players.filter(p=>p.alive).length} / ${s.players.length} 存活`;
$('decision-countdown').textContent=s.remaining_seconds!=null&&!replay?`${Math.ceil(s.remaining_seconds)}s 剩余`:'';
$('live-tag').innerHTML=`<i></i> ${replay?'终局回放':({ready:'等待开局',playing:s.paused?'对局已暂停':'对局进行中',optimizing:'Harness 演进中',completed:'对局已完成',cancelled:'任务已停止',failed:'运行失败'}[s.status]||'连接中')}`;}
function renderTimeline(s){const events=s.events.filter(e=>!['start','decision'].includes(e.kind));const sig=JSON.stringify(events)+$('view').value;if(sig===eventSignature)return;eventSignature=sig;
const el=$('timeline'),atBottom=el.scrollHeight-el.scrollTop-el.clientHeight<65;
if(!events.length){el.innerHTML=`<div class="empty-log">${icon('moon')}<h3>故事还未开始</h3><p>开局后，发言、投票与昼夜事件<br>将在这里按时间展开。</p></div>`;return;}
el.innerHTML=events.map(e=>{let details='';if(e.kind==='votes')details=Object.entries(e.ballots).map(([s,t])=>`${+s+1}号 → ${t+1}号`).join('　');return `<article class="log-item ${e.kind==='speech'?'':'system'} ${['end','exile','dawn'].includes(e.kind)?'result':''}"><div class="log-meta"><span>${e.kind==='speech'?escape(s.players[e.seat].name):e.visibility!=='public'?'私有信息':'裁判记录'}</span><span>第${e.day}天 · #${e.seq+1}</span></div><p>${escape(e.text||'')}</p>${details?`<small>${escape(details)}</small>`:''}</article>`;}).join('');
if(atBottom||replay)el.scrollTop=el.scrollHeight;$('event-count').textContent=`${events.length} EVENTS`;
$('private-label').textContent=$('view').value===''?'视角已隔离':$('view').value==='reveal'?'终局全知':'含自身私有信息';}
function percent(value){return value==null?'—':`${(value*100).toFixed(1)}%`;}
function renderEvolution(report){if(!report)return;$('evolution-status').textContent=report.status==='completed'?'已完成':report.status==='failed'?'运行失败':report.status==='cancelled'?'已停止':'运行中';const active=report.active;$('evolution-progress').textContent=active?`第 ${active.round} 轮 · ${active.lane||'全部席位'} · ${{warmup:'基线热身对局',optimizing:'限时优化',evaluating_parents:'父版本评测',evaluating_candidate:'候选评测'}[active.phase]||active.phase}${active.budget?` · 剩余 ${Math.max(0,Math.ceil(active.budget-(Date.now()/1000-(active.started_at||Date.now()/1000))))}秒 / ${active.budget}秒`:''}`:'';
const last=report.rounds?.at(-1);if(!last)return;const decisions=last.decisions;
$('evolution-report').className='';$('evolution-report').innerHTML=`<table class="results-table"><thead><tr><th>第${last.round}轮 / 席位</th><th>父版本</th><th>候选</th><th>狼 / 好人胜率</th><th>结果</th></tr></thead><tbody>${Object.entries(decisions).map(([id,d])=>{const s=d.score;const p=state?.players.find(p=>p.id===id);return `<tr><td>${escape(p?.name||id)}</td><td>${percent(d.baseline?.balanced_win_rate)}</td><td>${percent(s?.balanced_win_rate)}</td><td>${percent(s?.rates?.wolf)} / ${percent(s?.rates?.village)}</td><td class="${d.promoted?'promoted':'retained'}">${d.promoted?'晋升':'保留父版本'}<br><small>${escape(d.delivery?.status||'')}</small></td></tr>`;}).join('')}</tbody></table>`;
for(const [id,d]of Object.entries(decisions)){const target=$(`metric-${id}`);if(target)target.textContent=percent((d.promoted?d.score:d.baseline)?.balanced_win_rate??last.scores?.[id]?.balanced_win_rate);}}
function render(s){renderRoster(s);renderTable(s);renderTimeline(s);if(!replay)renderEvolution(s.optimization);}
async function poll(){try{const value=$('view').value;const query=value==='reveal'?'?reveal=1':value!==''?`?seat=${value}`:'';state=await api('/api/state'+query);$('server-status').textContent='LOCAL SERVER CONNECTED';const running=['playing','optimizing'].includes(state.status);$('start').disabled=running||busy;$('optimize').disabled=running||busy;$('pause').disabled=!running||state.status==='optimizing';$('stop').disabled=!running;$('pause').textContent=state.paused?'▶ 继续':'Ⅱ 暂停';$('mode-label').textContent=state.config.mode==='native'?'真实 Jiuwen + Mini · 独立运行':'本地规则预览 · 不调用模型';
if($('replays').options.length!==state.history.length+1){$('replays').innerHTML='<option value="">选择已完成对局</option>'+state.history.map(h=>`<option value="${h.id}">第${h.id+1}局 · ${{wolf:'狼人胜',village:'好人胜',draw:'未分胜负'}[h.winner]}</option>`).join('');}
if(!replay)render(state);if(state.error&&state.error!==poll.lastError){toast(`运行失败：${state.error}。请查看本地运行记录。`);poll.lastError=state.error;}}
catch(e){$('server-status').textContent='本地服务未连接';}finally{setTimeout(poll,700);}}
async function action(path,body){busy=true;try{await api(path,body);}catch(e){toast(e.message);}finally{busy=false;}}
$('start').onclick=()=>{replay=null;$('replay-controls').hidden=true;action('/api/start',config());};
$('pause').onclick=()=>action('/api/pause',{});$('stop').onclick=()=>action('/api/stop',{});$('speed').onchange=()=>action('/api/speed',{speed:+$('speed').value});
$('view').onchange=()=>{eventSignature='';if(replay)renderReplay();};
$('mode').onchange=()=>{if($('mode').value==='native'&&!state?.native_available)toast('当前仅配置了本地预览。真实后端需要从 Docker 启动并加载已有模型配置。');};
$('optimize').onclick=()=>{if(!state?.native_available){toast('联合优化需要真实模型。请通过随场景提供的 Docker 启动脚本加载模型配置。');return;}action('/api/optimize',{...config(),mode:'native'});switchTab('evolution');};
function switchTab(tab){for(const button of document.querySelectorAll('[data-tab]'))button.classList.toggle('active',button.dataset.tab===tab);$('arena-tab').hidden=tab!=='arena';$('evolution-tab').hidden=tab!=='evolution';}
document.querySelectorAll('[data-tab]').forEach(b=>b.onclick=()=>switchTab(b.dataset.tab));
$('replays').onchange=async()=>{if($('replays').value==='')return;try{replay=await api(`/api/replay?id=${$('replays').value}`);replayIndex=replay.events.length-1;$('replay-range').max=replayIndex;$('replay-range').value=replayIndex;$('replay-controls').hidden=false;renderReplay();}catch(e){toast(e.message);}};
function renderReplay(){const all=replay.events.slice(0,replayIndex+1);const last=all.at(-1);const seat=$('view').value;const full=seat==='reveal';const alive=new Set([...Array(replay.lineup.length).keys()]);for(const e of all){if(e.kind==='dawn')e.deaths.forEach(s=>alive.delete(s));if(e.kind==='exile')alive.delete(e.seat);}
const self=seat!==''&&seat!=='reveal'?+seat:null;const events=all.filter(e=>full||e.visibility==='public'||e.visibility===self);const ended=last?.kind==='end';const s={...state,game_id:replay.view.game_id,day:last?.day||1,phase:ended?'finished':last?.phase?.startsWith('night_')?'night':last?.phase||'night',actor:null,winner:ended?replay.winner:null,remaining_seconds:null,
players:replay.lineup.map((p,i)=>({...p,seat:i,alive:alive.has(i),role:full||i===self||(self!=null&&replay.roles[self]==='wolf'&&replay.roles[i]==='wolf')?replay.roles[i]:null})),events};render(s);$('replay-position').textContent=`${replayIndex+1} / ${replay.events.length}`;}
$('replay-range').oninput=()=>{replayIndex=+$('replay-range').value;renderReplay();};$('leave-replay').onclick=()=>{replay=null;$('replay-controls').hidden=true;$('replays').value='';eventSignature='';if(state)render(state);};
poll();


