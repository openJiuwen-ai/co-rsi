---
id: F_20261117_1252_corsi-flashrsi-miniagent-alignment
title: FlashRSI MiniAgent 主表条件与固定集适配
type: F
author: longyongliu
author_email: longyongliu@huawei.com
created: '2026-11-17'
updated: '2026-11-17'
designs: [D-20261117-1140-corsi-flashrsi-miniagent-alignment]
modules:
- src/corsi/run
- src/corsi/adapters/benchmarks/fixed_dataset
- src/corsi/adapters
- src/corsi/agents/miniagent
- src/corsi/kernel
- experiments
files:
- src/corsi/adapters/benchmarks/fixed_dataset/data.py
- src/corsi/adapters/benchmarks/fixed_dataset/benchmark.py
- src/corsi/adapters/workers/miniagent/instructions.py
- src/corsi/adapters/workers/miniagent/worker.py
- src/corsi/adapters/workers/workspace/staging.py
- src/corsi/adapters/workers/native/client.py
- src/corsi/agents/miniagent/resources/runtime/editor.py
- src/corsi/agents/miniagent/profiles/benchmark_runtime/native_editor.py
- src/corsi/run/experiment.py
- src/corsi/run/harness.py
- src/corsi/run/evolution.py
- src/corsi/reports/comparison.py
- src/corsi/reports/catalog.py
- src/corsi/reports/reading.py
- src/corsi/run/experiment_run.py
- src/corsi/reports/usage.py
- tools/verify_experiment_pair.py
- compose.yaml
- config/broker.yaml
- src/corsi/kernel/assembly.py
---

# FlashRSI MiniAgent 主表条件与固定集适配

## 范围与依据

用户确认[设计](../designs/archive/D-20261117-1140-corsi-flashrsi-miniagent-alignment/design.md)，并明确允许仅为零演进 Sealed-only 初始化做最小 A 兼容修正。其他实现位于 C；不修改 A 的算法、runtime、权限、评分或计量，不修改 B。并行 JiuwenSwarm 修改予以保留，不能把整个工作区差异都归本特性。

FlashRSI 参考为 cbba2e081108ae98dad0477d147a36c1499086df；配置取 examples/experiments 的 MiniAgent SearchQA/HotpotQA 八份 YAML，结合公开历史资源和父子关系核验，不使用 quickstart/default 替代。用户模型沿现有环境变量，不读取、修改或提交根 .env。

固定数据为 RSI/code/rsi-experiment 的 gxh_experiment 分支 b464e6931189d5da74bd644fc564fed54faf4823。manifest SHA256：14a81c76d302c66aa786f44da48f01f9b0cba8e1419d631b2526b1959c7735c5。Windows checkout 的换行转换曾破坏哈希，已获取 Git blob 原件；运行导入仍严格检查原始字节，不忽略校验。

## 已实现

- 固定包校验28份管理文件、1080条成员、有序 ID、原生别名与评分协议，直接复制五字段 JSONL，不重抽、不重渲染、不删题。原生 JSON 的行序与 loader 输出不同，校验按 task_id 联结，保持 JSONL/manifest 顺序。
- SearchQA、HotpotQA 为100/50/300；NQ、TriviaQA、MuSiQue 仅75、75、30 Sealed。公共准备仅对零演进的纯 Sealed 放宽；搜索仍须 Train/Gate，无 Gate 的 run/显式 Gate 评估拒绝。
- GEPA/OPRO 为直接文本 Worker、单次提案，无额外 MiniAgent Prompt/强制最终轮；ACE/AHE 为10轮隔离 MiniAgent Worker，ask/edit 均走现有 Broker，绝不回退客户端 shell。
- GEPA 复用 A 的 population；ACE 复用 A 的 offline 流。OPRO 的独立 C 编排按每轮 Train 最佳父本、同轮先提案后评分、完整可比历史选优；空/重复提案不补采样，失败不伪装完成。
- AHE 复用 A 的 _step，保留合法学习编辑及归因，最后对初始和 retained 版本 Gate 选优；按完整文件内容及 executable 去重，平分保留较早者。未完成选择不交付、不执行最终 Sealed。
- AHE modules 支持声明目录/** 和文件增删，edit_budget:null 取消额外文件数限制；完整 Surface 贯通 Worker、工具、staging、manifest 与公共候选提交。可新建切换 Prompt 并删除旧文件。仅过滤新增运行副产物并审计，不隐藏既有文件修改。
- 所有方法的角色、参数、Task/Worker输出及超时由 YAML 声明；按真实预算分组共享初始基线，SearchQA GEPA/NQ/TriviaQA的32k条件有单独基线，其他同条件不重复。
- 报告与CLI共用实际模型和迁移证据核验；不依赖旧 pair-audit。未测完时模型身份标为待核验；完成比较要求各方实际 provider/model 唯一一致。确定性固定评分的 none 计量不误报为模型漏账。
- Train标签反馈由C评分适配在私有身份校验后显式提供，反馈协议摘要参与身份；Gate/Sealed绝不发布。OPRO按原证据范围排除标签。AHE只在agent.worker保存权威预算，在继承归一化前派生编辑参数，冻结重载保持幂等。

## 关键决策与兼容

新主表流程仅由显式 agent.worker.type 启用；无 type 的旧流程和 JiuwenSwarm 专用流程不被静默替换。C 追加独立编排名，Experiment 在准备、运行、恢复前注册；裸 Recipe 的 Python 调用者需显式 bootstrap。没有修改 Library 原编排映射。

AHE 的内部 _step 依赖、C 入口、提示及 Worker runtime/资源/脚本摘要均进入身份；控制端和Task镜像不匹配会在执行前拒绝。恢复复用已提交事实，未知远端执行沿原保护处理，不能承诺网络物理调用恰好一次。

Broker许可扩大为65536 Tokens/900秒，实际Task/Worker仍受YAML较低预算约束；10轮含可能追加forced-final的合法请求。没有沿用任意6小时/24小时整轮限制；完整阶段期限按固定成员与单题上限推导。

本次A变更仅 kernel/assembly.py：纯Sealed零演进准入及错误入口拒绝。C固定数据与Worker接入未改变公共权限、评分、计量和容器协议。

## 验证

- 已验证：实际固定包manifest/28份文件/1080成员与别名；五个Benchmark均完成真实离线 Experiment prepare，模型调用0。
- 已验证：Linux/Docker真实Worker四例，raw shell隔离、授权增删、Protected优先级、运行副产物审计、11次forced-final计量、content_filter保留已知用量；每项Task/Gateway/Network独立GET均404且cleanup_confirmed。
- 已验证：Sealed-only初始化/恢复及主表YAML首组19项；包含真正公共Runner，不以空split元数据代替任务。
- 最终Linux冻结候选回归：272 passed、4 skipped、6 subtests passed（240.13秒），收据 .cache/validation/flashrsi-alignment-final.xml。原跳过的FlashRSI指标协议已挂载参考单独补测1 passed；剩余3项为需Jiuwen专用镜像/socket/cache的可选迁移，不据此声称通过。
- 新增可执行资源闭环补测：1 passed（29.08秒），真实MiniAgent Worker文件工具新增middleware、修改agent.yaml，经公共候选/Guard/快照后实际影响Target，Gate终选、Sealed、恢复及冻结迁移均通过；收据 .cache/validation/flashrsi-new-code-transfer.xml。此用例无Prompt/Skill修改，不能用仅文本变化代替代码执行证据。
- 最终安装包镜像为corsi-flashrsi-alignment:dev，manifest 6902822ef7a8a6977d0607761421b3f7c7c71df37e12fe0fd533c3f54c2e5859。已安装wheel的GEPA/AHE doctor --components均exit0；仅占位模型价格及未主动探测Broker/image为预期提示，没有真实模型请求。

开发中曾由旧测试假设（GEPA与16k共基线、SearchQA默认Hard）、本地Worker替身未剥离runtime_identity和测试夹具错误触发失败；分别修正用例/夹具。实际发现的AHE预算派生晚于继承绑定导致冻结重载冲突已修复，增加完整config roundtrip与公共resume回归。失败不当作通过，上述最终收据覆盖修复后的候选。

使用既有 pyproject.toml、uv.lock 和 Linux/Docker；测试使用本地HTTP模型替身，不注入真实凭据、不运行付费演进。没有运行格式化/静态检查，没有提交或推送。

最终只读检视已复查数据/标签隔离、Sealed-only最小A例外、模型配对、新旧Worker路由、预算派生与候选终选，未发现尚未解决的实际P1/P2。该结论不等于真实模型验收或用户交付确认。

## 限制与交接

官方未公开完整历史 Worker 初始目录和全部迁移 test 配置；采用有资源哈希的内置 Worker，不声称字节级或主表数字完整复现。agent.yaml 的资源选择白名单继续是C的额外边界。

已确认保留的A契约差异：GEPA尾批补齐在既有GEPAMinibatchSampler中折叠同批重复Task ID，RolloutPlan仍要求唯一ID。本轮不为此扩大A授权或改写任务身份，不能声称原始重复执行序列完全相同。

日常使用集中于 README.md；详细复现与收据续 local_runs/C_开发与验证记录.md。当前spec为S_11的Sealed-only入口和S_15 §10的固定集/方法；旧小批量运行要求原冻结输入与镜像，不能据新协议刷新成新测量。

## 数据方式说明补全

用户要求固定分割与原小批量抽样同时保留，由使用者选择。本次仅补 README 的选择表、独立 YAML 样例、缓存及恢复说明，不改数据装配或算法：固定集仍使用现有主线，抽样从无 benchmark 的公共配置完整声明旧来源，避免深合并残留固定包 options。NQ 去重后16/10/32，其余四项32/16/32；数据抽样与 Train epoch 遍历独立。

已有 Linux 镜像 corsi-flashrsi-alignment:dev（与上文同摘要）、network:none、占位模型引用下，从 README 提取样例经正式 Experiment prepare 完成六项：五个 QA 抽样及 SearchQA 基线。均模型调用0，基线与演进完整 manifest 相同；五项固定 YAML 解析保持原规模；只覆盖 fixed source 且保留 options 的非法配置明确拒绝。收据为 CO-RSI/v1_mvp/.cache/validation/readme-data-modes.json；脚本与复现命令续本地开发记录。没有新增运行配置文件或修改 A/B。

## 固定集批次前的 GEPA 审计预算修复

用户授权按固定集和已对齐参数重新运行主表矩阵。启动前发现公共GEPA搜索题次限制可能误阻断最后300题Sealed；按现有C扩展机制注册flashrsi_gepa，完整委托A的PopulationOrchestrator，仅在搜索正常返回后通过公共runtime能力清除搜索限制，prepare初始上限也不阻断已结束恢复后的首次审计。1954题次、34步、候选选择及Token/费用/期限保护不变，普通population与Jiuwen流程不变；迁移方法身份接线同步。原因、精确文件与回归见B_20261117_1934_gepa-final-audit-budget，不新增A/B修改。

Linux真实Kernel/Archive、100/50/300近耗尽搜索后首次审计及恢复首次审计通过；相关回归102 passed、8参考skip，挂载参考后8项补验通过。固定集批次18个初始作业prepare、10组输入配对及真实合成Worker编辑冒烟通过后，已启动最多3并发。源正常结束才开放迁移，初始版本迁移仅核验后引用匹配基线，不把失败源当初始。完整测量仍在运行，旧32题结果不覆盖；新矩阵、模型、镜像和费用分组见本地C记录第90节及自动批次首页。

## 本批本地定时监督

用户随后明确授权定时检查、诊断异常与安全恢复。仅在本批local_runs目录新增monitor.py/config/prompt及监督产物，通过Windows任务CO-RSI-MiniAgent-Fixed-20261117-1915每10分钟运行；不改生产Runner、原run_batch、数据或算法。正常只读元数据并更新HEALTH，异常才用本机已登录Codex、workspace-write/自动审批启动诊断，同类异常1800秒冷却。独占监控锁和Task IgnoreNew防重入，全部33作业成功时禁用本任务，失败不当完成。

本地健康判定13项合成检查通过，真实只读检查及Windows计划实际触发均通过（2026-11-17 21:00，LastTaskResult=0）。后台Codex直接应答与经自动审批的Docker只读访问验收通过；首次默认沙箱隐藏Docker路径导致只读验收失败，保留证据并补显式权限提示后通过，没有关闭审批或更改执行策略。本批未遇真实异常，不能把这些验证表述为已经完成过自动修复或续跑。恢复需确认旧控制器与CLI停止、保留身份与期限；终态不完整必须保留失败并建立补充测量，不删除业务锁/终态，不旁路突破3并发。实际配置和复查命令见C记录第91节。


## 2026-11-18：组件批次调整

用户明确将100题组件演进调整为batch20。公共component.yaml改为20、epoch仍1，README及S_11同步；100题推导5次候选。既有固定批次仍冻结batch8/13次，不改其身份或原始产物。新配置用于后续准备的实验，未自动重跑。当前两个SearchQA执行因ExecutionUncertain停止、四条依赖迁移阻断；巡检诊断为评分执行结束证明超时，底层诱因未确认，不能删锁或直接重派。


## 2026-11-18：已授权收尾窗口修复与补跑

用户允许公共执行层最小修复，见B_20261118_1646_execution-cleanup-windows。公共实现只改execution.py收尾窗口，不改恢复证明、算法、评分或计量。离线回归、真实1题合成评分通过，补跑已在新目录准备；component batch20，GEPA保留原参数，原Task/Worker和匹配基线复用。旧控制器存活时禁止第二队列派发，自动监督负责安全接管。旧失败和成本保留，不宣称物理延迟诱因已确认；没有提交推送。

### 2026-11-18：停止旧 batch8 组件运行并重排 batch20

用户要求当前 batch8 全部停止并重跑。实际仍活跃的只有 HotpotQA component；核对 CLI 输出路径后发送 SIGINT，旧执行最终以130退出（2026-11-18T09:24:21Z），未终止 GEPA/ACE。取消后曾观察到主进程 D/p9_client_rpc，等待其退出，没有重启 Docker 或删除锁。已失败 SearchQA component 与已取消 HotpotQA component 均在新目录采用 batch20、1epoch/max_attempts5；旧证据和累计用量保留。HotpotQA补做 doctor、offline prepare、初始资源/数据配对通过；扩展后的16项补跑计划只读检查通过，model_calls0，沿用原真实冒烟及修复镜像，8基线只读引用、3源实验、5迁移。正式补跑仍由原自动准入等待旧控制器退出后启动；本次没有更改公共执行或评分契约。

### 2026-11-19：新增计量失败的只读巡检

原控制器及3个正式CLI仍有持续进度，补跑保持deferred。HotpotQA GEPA已完成所选版本Sealed 300/300，因先前Train HTTP502的一次已知请求Token未知而未通过批次验收；可信网关审计usage=null、执行清理已确认，本地不能补全供应商计量，不重评完整Sealed。该项及其MuSiQue迁移不在16项恢复计划内，原准入会阻断，未放宽验收或扩大计划。三个源的输入配对均通过；仅修正恢复说明的2组计数为3组。本轮无代码或模型调用，证据及后续处置续local_runs/C_开发与验证记录.md的2026-11-19 MiniAgent巡检条目、原批次monitor/diagnosis.json。
