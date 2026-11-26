---
id: F_20261110_1610_cannbench-profiling-api
title: CANNBench 代表性 profiling 与受管 Agent 探针
type: F
author: guoyork
author_email: yongkang_guo@pku.edu.cn
modules:
- library/operators
- src/corsi/adapters/benchmarks/cannbench
- src/corsi
files:
- src/corsi/adapters/benchmarks/cannbench/profiling.py
- src/corsi/adapters/benchmarks/cannbench/profile_summary.py
- src/corsi/adapters/benchmarks/cannbench/probe_service.py
- library/operators/optimize/cannbench_probe.py
- src/corsi/adapters/benchmarks/cannbench/probe_sitecustomize.py
- src/corsi/adapters/benchmarks/cannbench/experiment.py
- src/corsi/adapters/benchmarks/cannbench/experiment_runner.py
- containers/cannbench/probe.Dockerfile
- tests/adapters/benchmarks/cannbench/test_cannbench_experiments.py
- src/corsi/adapters/benchmarks/cannbench/product.py
- src/corsi/kernel/execution/supervisor.py
- examples/cannbench_operator/cannbench_product.py
- tests/adapters/benchmarks/cannbench/test_cannbench_profiling.py
designs: []
design_note: 延续用户按明确要求直接开发的授权；本轮明确要求代表性采集、评分侧快速探针和双 Agent 接口，保持平台独占服务器执行。
---

# CANNBench 受管性能探针

## 决策关系与实施

承接 F_20261110_1520_cannbench-two-agent-operators，局部替代“两角色没有测量接口”的旧行为。分工、精简实现上下文、950DT/Ascend C、正式全量接纳及凭据隔离继续有效。领域接口见 [S_17](../specs/corsi/S_17_cannbench-product-tuning.md#受管快速-profiling)，原 S_19 的会话服务约束由 [S_10](../specs/corsi/S_10_managed-execution.md#外部-agent-的监督与清理) 承接。

新增评分算子 measure_probe；默认 Train 返回最多两个代表性 case 的 PipeUtilization。两个 Agent 通过会话专属 Python 客户端同步获取单 case、单指标组结果；平台监督服务冻结当前源码、校验请求和 Surface、执行既有官方脚本，并记录数值反馈与源码摘要。实现 Agent 不获得历史或原始全量反馈。默认 warmup=1/repeat=3、每 Agent 四次、单次 120 秒/累计 240 秒，重复源码与请求可复用结果。

复用现有官方单 case 筛选、构建、正确性与 kernel 时间聚合，避免接入 ops-profiling 为 model.py/model_new_ascendc.py 设计的整套 runner 协议。沿用其七组指标和精确 kernel CSV 选择方法；未直接执行该 skill 的完整七组/sample-based脚本。只在探针子解释器中适配所选 profiler 枚举，保护已安装 benchmark 不变，源码 API 变化时失败关闭。结果二次白名单过滤，不返原始 CSV/日志/张量/服务器路径。服务不接受任意脚本或远程命令。

支持 kernel 边界步骤的聚合中位数、显式导出的流水忙碌时间与计数器；没有把比例换算为时间，也未声称可直接归因单个融合 kernel 内任意源码阶段。构建和传输仍计入探针预算；不保证所有工程首次调用都能在 120 秒内完成，超时返回不可用。

## 验证与限制

仅运行定向离线测试：数值投影与非法请求、探针专用导入适配、评分身份，以及真实独立 UID 会话中的自动采集/同步调用/当前源码版本/历史隔离/接受拒绝与恢复。首次本地 Windows pytest 因临时目录权限未进入测试体，转现有 Linux 镜像。首轮端到端遇到测试期间文件修改，执行身份校验按预期拒绝；定稿后五个定向测试全部通过（97.81 秒）：两个新探针测试、评分条件身份测试、双 Agent 独立 UID 完整链路及通用 command 模板回归。完整链路覆盖自动代表性采集、两角色同步接口、实现后源码计时变化、非法 case 拒绝、私有字段隔离、接受/拒绝与恢复不重派发。

未运行格式化、静态检查、全套测试、真实模型、SSH 或 NPU。950DT 上 SDK 枚举/CSV 导出能力仍需在实际运行时确认，不支持会显式报告 unavailable。


## 核内探测扩展（2026-11-10）

用户进一步明确允许类似ForgeKernel的自编最小探针。局部替代此前“只支持现有kernel边界查询”的接口限制，保留正式候选、精简上下文和平台独占执行。两角色获得工作区外实验目录和 --experiment 客户端，评分算子冻结/保存独立工程，固定构建/调用入口，预热一次采集三次，投影声明的数值指标与局部断言。支持核内打点、最小机制验证和同次作业的成对消融，不把自编断言当作官方精度证书。

因为允许自编探针的shell/Python源码，选择验证机隔离容器执行，而非在SSH宿主直接运行任意脚本。沿用评分环境初始化与锁，只替换应用入口；只挂本次工程、结果、所选设备及只读驱动，固定非root/禁网络/资源上限，平台保留凭据。提供probe.Dockerfile基础镜像契约，默认使用预装corsi-cannbench-probe:local，缺失不自动安装或退回宿主。此配置是平台能力部署前提，不宣称当前服务器已部署。Simulator/Source/指令trace采集未在本次自动接入。

必要验证：新增runner数值统计/断言/结果过滤和隔离参数契约；真实客户端邮箱覆盖工程隔离、源码留档、缓存、非法ID和共享预算；双Agent链路补充独立UID可写实验目录、接口不可用反馈及不导入正式产物。三个定向离线测试全部通过（103.55秒）。角色平台规则同步显式允许独立实验目录写探针，消除通用诊断“仅交付报告”的歧义；原父本只读/正式候选导入约束不变。未运行真实服务器、NPU、模型、全套测试或静态检查。


## 四算子真实端到端试跑（2026-11-10）

用户要求从本地已有源码选4个算子并行各优化一轮。选取submission_20261106_29796中exp、swi_glu、rms_norm、softmax的独立Ascend C工程，使用950DT的1–4号卡；共享/srv/cannbench/venv全部Python依赖。实验隔离的评测代码副本仅取消全局cann_bench卸载，并从每工程编译产出的wheel解包到私有.corsi-wheel加载；官方构建、精度和评分流程保留，不重复安装依赖。

启动阶段修正了旧镜像入口缺参和Windows绑定目录完整性检查超时（冻结资产改放Linux卷）。首次真实UID诊断准备暴露chmod/chown顺序错误，调整为先设权限后转交UID，无需添加capability，并用生产capabilities做权限/清理验证。

正式v4运行：4个父本均20/20正确，基线分数exp=59.8457378628、swi_glu=50.5067522313、rms_norm=37.4000885838、softmax=35.8860213411。exp/RMSNorm/Softmax产出了重构方案，swi_glu诊断900秒超时。exp实现交付后进入Gate，但官方报告仅记录1通过/3失败、总数20，异常结束；平台以不完整评测记0分并拒绝，不能把原报告中的部分得分当作有效性能结果。rms_norm、softmax实现1200秒超时，未形成候选评分。最终0/4接纳，全部保留原父本；没有可报告的优化收益。

完整会话证实swi_glu不是单纯分析时间不足：已完成源码/公开shape分类及搬运API核查，09:04提交case13采集，平台生成响应但umask=077令其为root:0600，Agent无法读取，随后约4分钟用于尝试恢复读取。exp、rms_norm也遭遇相同错误，只是诊断仍完成；softmax没有实际提交主动探针，故未触发该缺陷。其余实现中的同类响应所有权已在原会话内修复，数值/源码/方案/时限未改；该运行属于受基础设施问题影响的探索证据，不宣称修复后的完整重跑通过。

同时发现后端state/project在UID授权之后由launch创建，造成默认工具cwd不可访问。当前代码改为先生成backend目录，再prepare_session统一转交UID。探针响应改为临时文件完整写入、先设只读权限、转交Agent UID、最后原子rename，避免root:0600不可读及半包读取。仅跑2个必要定向回归，5.36秒全部通过：生产umask=077下真实setpriv UID客户端，以及Workswarm协议回归。之前仅同UID测试未覆盖这一生产边界，旧离线通过证据不能代表真实UID链路可用。

探针实际端到端耗时70–100秒/单case，主要为构建、评测进程启动与导出；4卡已并行，但同算子代表case串行。下一步提速应复用同源码构建、批量case请求及并行CPU准备/解析，单卡独占计时，不能用同卡并发计时制造加速。独立核内探针曾返回NO_VERDICT，具体sandbox故障仍待定位。本次没有额外优化轮次。

证据与复现入口：CO-RSI/v1_mvp/local_runs/four950dt-20261110-1640/end-to-end-result.json、summary.json、experiments.json；各算子evidence.tar.gz保存完整运行，sessions保存实际Workswarm轨迹；run_four_950dt.py是本次运行编排，repair_probe_handoff.py记录临时交接修复。新旧冻结实验、运行目录和失败记录均保留，不提交、不推送。


## 首轮根因修复与第二轮复测（2026-11-10）

实际实现会话表明RMSNorm/Softmax超时主要发生在模型分析、API查阅和反复代码检查，首次完整kernel分别在约第11/14分钟才写出。Softmax没有主动探针等待；RMSNorm匹配的工具耗时约86秒，不能将20分钟耗尽归因于测评队列。两角色增加最后120秒交付预留、尽早写交付文件、限制未决API查阅；基础设施失败记录缺口，不继续尝试权限绕过。本轮诊断限时1800秒、实现2400秒、总限时10800秒，仅一轮。

exp候选的FP32崩溃定位到显式ExpCompute<T>调用绕过float重载：实例化了低精度路径，仅8个float的scratch被用于8192元素操作。复测种子将两处调用改为重载推导，并给低精度模板增加float静态拒绝。此修正仅在复测种子中，正式接纳仍由完整评分决定；不能把首轮部分报告算作性能收益。第二轮exp起点不同，需分别报告首轮原始分数和本轮修正种子分数。

补充修复两个反馈缺陷：不可变WorkerArtifacts的探针/源码归档使用调用序号，避免第二次有效请求被重名冲突误报invalid_request；耗时报告选择排除correctness并按实际计时与final阶段优先，避免错误选取精度报告导致空指标。950DT设备发现只接受固定字符设备白名单，必需所选davinci与manager、可选devmm_svm/hisi_hdc，并加入实际设备组；当前服务器没有devmm_svm，不再强制映射不存在节点。runner工具目录显式可读可遍历。4个必要离线回归通过（2.16秒），覆盖报告选择、真实UID邮箱多次归档、沙箱设备边界和Workswarm协议；未跑全套或静态检查。

独立内核探针在实际隔离Docker中仍出现aclInit 507899/设备枚举0x7020010，固定SDK初始化验证未成功；加入硬件组、宿主SDK只读映射仍不能证明可用。没有通过privileged、宿主PID/网络或直接宿主任意执行放开访问，当前应明确NO_VERDICT。原生官方case测评接口独立于此路径。该部署缺口尚未解决，不能宣称核内探针已经在950DT验证通过。

第二轮编排local_runs/run_four_950dt_r2.py，资产four950dt-20261110-r2，4个新容器分别固定设备1–4；继续复用Python依赖和私有wheel加载。启动成功后以docker wait一次等待全部结束，不频繁查询会话。结果待本轮实际结束后续写，不预填通过。


### 第二轮完成与RMSNorm交付误拒绝

四个容器均正常退出。exp候选全量20/20，通过Gate：同轮父本56.233934337→58.057358998（+3.24%）；仍低于首轮原始父本59.845737863，不能宣称超越最初实现。swi_glu全量20/20并接纳：50.477495258→53.037360799（+5.07%）。Softmax已交付并进入评分，但首case触发507034 Vector core execution timed out，后续设备同步错误，最终0/20、0分并拒绝；这属于候选运行失败，不能表述为Agent实现超时或20例数值精度均不满足。原父本保留。

RMSNorm实现已返回，导入前报non-project path，未进行候选编译或评分。会话文件操作定位为根delivery.json被写入交付摘要；实际源文件操作只涉及project内的launch.h、kernel.cpp与DELIVERY.md。场景Surface与prompt明确将delivery.json标为editable，而prepare_delivery与ProfileService又拒绝所有非project变化，形成平台契约冲突；两次主动case探针也在这一前置检查被拒绝，并非已证实构建失败。

修复为仅额外允许既有delivery.json交付摘要，observable访问校验不变，其他工程外路径继续拒绝；仅修改摘要不算源码优化。拒绝时记录实际违规路径供平台诊断。新增导入边界回归，并在真实UID邮箱回归加入摘要已更新场景。两个必要定向测试通过（1.89秒）；首跑临时路径祖先不可遍历导致客户端未进入，改用既有UID测试要求的/tmp/corsi-tests后通过。此次修复在第二轮冻结资产之后，不能把本轮RMS失败追溯标为已通过，也未自动启动新的模型优化轮次。

第二轮结果：local_runs/four950dt-20261110-r2/summary.json、每算子result.json/evidence.tar.gz/selected；RMS实现会话在rms_norm/implementation-session。当前仍有RMS候选未评分和独立内核沙箱未初始化的缺口，保留失败证据，不宣称4/4成功。


### RMSNorm独立重评分与Softmax归因边界

用户要求对RMSNorm重新评分并检查Softmax错误。原临时workspace已清理，因此从implementation-session历史中仅重放成功的write_file/edit_file和已核对的源码字符串替换，未执行历史shell命令、未重新派发模型。10次成功源码操作恢复工程，失败edit未应用；DELIVERY后续纯说明修改未重放，不影响编译。recovery.json记录操作ID与文件SHA256。通过同一官方grade_cannbench.py及同一私有评测副本/共享依赖在3号卡评分：20/20、48.99020581535037分、耗时107.23秒，相比本轮原父本37.365477096381525约+31.1%。此为独立官方重评分，不追溯改写此前失败attempt为promoted，也未追加Gate接纳决策。

Softmax候选正式首case（1024x1024、fp16、末轴）触发507034 Vector core execution timed out，后续case设备同步错误；源码AR_BATCH分支初始化V_MTE2事件0/1，但首次inA搬入前没有Wait消费0，计算后再次Set同一事件，退出也未drain，违反事件配对要求。还使用TPipe场景硬编码事件ID。此为候选源码同步缺陷证据，具体硬件停点尚未通过指令映射或A/B实测确认，不能把推断写成已验证唯一根因。

准备了只补齐配对的隔离诊断副本，未覆盖原候选；单case探针在平台对象构造时因临时脚本未normalize配置而KeyError levels，未运行内核，不能作为实验通过或失败。随后用户明确“Agent算子错误不修，只修平台问题”，故停止该候选修改和后续验证，不再派发或全量复测Softmax。生产交付/探针对delivery.json的契约冲突修复保留。

证据：local_runs/four950dt-20261110-r2/rms_norm/rescore/result.json、grading报告、recovered-project和recovery.json；Softmax原候选保存在softmax/candidate-project，event-balanced-project仅为未验证诊断副本，不能作为正式交付。


### 远程发布整理（2026-11-10）

用户明确授权提交远程并直接合入当前CORSI开发分支。基于远程最新co-rsi-architecture建立隔离发布分支，仅纳入CANN双Agent、950DT Ascend C资源路由、反馈/profiling接口及必要通用执行衔接，不将其他未提交搜索方法或实验产物再次提交。

发布配置仅保留通用占位示例grading.ssh.example.yaml；真实连接参数使用被忽略的grading.ssh.local.yaml，由GRADING_CONFIG本地只读挂载。验证机账号密码留在被忽略的本地Windows用户加密凭据，模型API key继续留在本地模型配置。发布源码、示例、文档不含实际验证机地址/用户名/私有目录或密钥值；资源仓、运行日志、源码实验、虚拟环境均不提交。默认诊断30分钟、实现40分钟，保留交付预留提示。

发布工作区与原工作区分离。自动审批拒绝批量回拷到原工作区，因可能覆盖未提交修改；没有执行该回拷，改为仅在隔离工作区发布。原工作区仅为新建的本地私有配置增加忽略保护。

发布候选必要验证：6项定向回归全部通过（62.23秒），覆盖双Agent接受/拒绝/恢复、交付摘要边界、计时报告选择、隔离参数与真实UID邮箱、Workswarm协议。未运行全套、格式化或静态检查。对512个可见发布文件比对本地6项已知秘密，未发现秘密值；旧测试中的私有目录样例改为通用路径。真实连接配置、.env、资源与运行目录忽略规则核对通过。
