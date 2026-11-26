---
id: F_20261119_2019_rsi-lab-cannbench-product
title: RSI Lab 接入 CANNBench 算子源码优化
type: F
author: guoyork
author_email: yongkang_guo@pku.edu.cn
modules:
- plugins/rsi-lab
- src/corsi
files:
  - plugins/rsi-lab/tools/rsi_lab_core.py
  - plugins/rsi-lab/tools/rsi_lab_cannbench.py
  - plugins/rsi-lab/tools/rsi_lab_cannbench_runtime.py
  - plugins/rsi-lab/frontend/dist/app.js
  - examples/cannbench_operator/rsi-lab-artifact.yaml
  - tests/integration/pipelines/test_rsi_lab_cannbench.py
  - examples/cannbench_operator/cannbench_product.py
  - examples/cannbench_operator/task
  - examples/cannbench_operator/checks.py
  - examples/cannbench_operator/gate.py
  - library/operators/filter/task_function.py
  - library/operators/gate/task_function.py
  - src/corsi/adapters/benchmarks/cannbench/probe_mailbox.py
  - src/corsi/adapters/benchmarks/cannbench/probe_client.py
  - containers/cannbench/Dockerfile
  - containers/cannbench/compose.yaml
  - tests/library/test_cannbench_task_functions.py
  - tests/library/test_task_function_identity.py
  - tests/integration/pipelines/test_cannbench_product.py
designs: [D-20261119-1954-rsi-lab-cannbench-product]
specs: [S_01_artifact-recipes, S_17_cannbench-product-tuning, S_08_basic-operators]
updated: '2026-11-25'
---

# RSI Lab 接入 CANNBench 算子源码优化

现有产物目录注册了 CANNBench level1/exp 双 Agent 模板。插件预览固定的源码范围、阶段算子及轮数，读取本机配置进行预检，并通过既有专用镜像启动原 CLI。每次运行使用独立命名卷。宿主仅保存公开阶段和数值评分，导出经断网容器从同一卷物化选中源码。日志呈现容器退出状态，评测原始日志留在卷内。原产物和 Harness 继续使用各自既有启动入口。

本机两处插件目录已安装。真实 WorkSwarm 页面选中了新增场景并预览两轮配置，论文和卷积模板仍列在目录。启动预检未报告缺失依赖。相关回归 15 项通过，2 项因缺少通用产物运行镜像跳过。断网容器读取已有 level1/exp 归档，投影两条正式评测记录，选中快照导出为 25 个条目的 ZIP 并通过压缩包完整性检查。本次没有新建真实模型和远端 NPU 作业。

## 会合当前目录布局

`aa3f8425` 的 Lab 启动、公开归档投影和列表读取改动移植到仓库根目录布局。CANNBench 模板通过官方案例清单发现。启动与导出使用 `examples.cannbench_operator.cannbench_product`，保持 MiniAgent 诊断和 WorkSwarm 实施。Lab 部署包含绑定工具，容器只读挂载当前用例入口及知识模块。

## 2026-11-24 启动镜像 ID 换行修复

本地运行 `rsi-lab-20261124-1735` 在容器启动前退出 125。`docker image inspect --format {{.Id}}` 返回的镜像 ID 含行尾换行，CANNBench 启动器把原始 stdout 同时用作 Docker 镜像参数、冻结身份和输入指纹，导致 `invalid reference format`。启动处现在先去除首尾空白，再统一用于这三处；保留共用 `_docker_text` 的原始输出行为，避免影响日志等其他消费者。本项是既有装配的局部修复，无新增设计或公共契约变更，不覆盖本文原有设计关联。

回归通过前端插件配置、保存和启动入口，分别覆盖无换行、LF、CRLF，断言启动镜像参数与冻结镜像身份均无换行：`tests/plugins/rsi_lab/test_artifact_jobs.py -k cannbench`，3 项通过。本机已安装插件同步同一行修复并保留备份；该模块由每次请求动态加载。使用已安装插件组装挂载及本地真实镜像，替换归档卷为临时文件系统，断网启动仅打印标记的 Python 进程，输出 `CANNBENCH_DOCKER_LAUNCH_OK`，退出 0；不挂载凭据、不调用模型或 NPU。

扩展验证 `test_artifact_jobs.py` 为 7 通过、1 失败，失败是论文单体方法断言访问不存在的 `diagnose.use`；旧 `test_rsi_lab_cannbench.py` 的 fixture 缺少 `operator_options.json`，目录和启动测试在进入本次修复路径前失败，未据此宣称整套回归通过。真实模型/NPU 演进未重跑。失败旧运行没有准备归档，仍须按既有规则新建运行名；本次不修改旧记录、身份或恢复语义。

随后前端运行在容器内退出 1。使用相同镜像和当前源码挂载，断网执行 `run --help` 复现 `No module named corsi.scenarios`：本机旧镜像的 `corsi-launch.py` 仍调用迁移前入口，经验客户端也引用旧模块。仅挂载新的用例模块不足以更新镜像启动脚本；改为同时只读挂载当前 `containers/cannbench/launch.py` 和 `examples/__init__.py`，后者使当前用例包优先于镜像中的同名包。修复后同一断网初始化命令正常输出 CLI 帮助、退出 0，覆盖经验配置加载，不调用模型或 NPU。启动回归补充两项挂载断言，3 项通过。本机安装插件已同步对应挂载并保留备份；其他旧镜像资源与真实评分链路尚未据此宣称通过。

运行 `rsi-lab-20261124-1750` 随后在配方归一化退出，Diagnose/Optimize 均报告组件检查失败或超时，尚未进入正式基线。只读对比同一知识包：Linux 卷内副本校验 1.37 秒，Windows bind mount 在 5 秒内未完成。按用户要求，Recipe 加载、组件归一化、内置编排归一化的默认 `validation_timeout` 统一从 5 秒提高为 20 秒，显式传入值继续优先。源码产物 CLI 在 prepare_seed 成功后使用其 `context/knowledge` 副本装配 Recipe，保留摘要与符号链接检查，避免组件校验重新扫描 Windows 挂载。已有运行恢复仍沿用冻结配方；新运行采用卷内路径，需保留 seed 目录。实际 Linux 镜像断网执行 CLI 定向回归，1 项通过，未运行模型或 NPU。初次输入校验与复制仍访问 Windows，准备耗时尚未优化，也不能据此将前文估计视为实测耗时。

运行 `rsi-lab-20261124-1822` 已越过配方校验，在 `_open_run -> write_current` 创建归档时因 `importlib.metadata.PackageNotFoundError: corsi` 失败。原 CANNBench Dockerfile 仅复制源码，没有安装框架分发包，源码导入可用不等于版本元数据可用。镜像构建现在通过只读绑定 pyproject.toml 和官方 examples，以 `pip install --no-deps /opt/corsi` 构建并安装真实 wheel；不在归档代码伪造版本或吞掉缺包异常。本机重新构建 `corsi-cannbench-runtime:local`，旧镜像保留为 `before-package-install-20261124`。新镜像断网定向检查真实分发版本与临时 `write_current` 写入；后续实验使用新镜像身份，旧运行保留原身份，不据此恢复到新镜像。完整模型与 NPU 演进未重跑。

随后新镜像在执行 `/usr/local/bin/corsi-product` 时报告 FileNotFoundError。镜像内文件存在且有执行权限，但三个 shell 入口从 Windows 工作区 COPY 后带 CRLF，shebang 是 `#!/bin/sh\r`，导致内核无法定位解释器。Dockerfile 在 chmod 前将 product、cannforge-agent 和 agent-dispatch 三个 shell 文件统一转换为 LF。重建后使用默认镜像入口断网执行 `run --help`，正常输出帮助并退出 0；此验证覆盖真实 shell 启动，不代替后续模型/NPU 验证。

用户随后授权实际启动并跟进到诊断。通过已加载 Gateway 的 `/api/experiment` 注册单轮 `cann-diagnose-check-20261124-1835`，预检 ready=true 后使用 `/api/start` 启动，实际开始时间为 2026-11-24 18:34:36（Asia/Singapore）。正式 run_id 为 `corsi-30eb0135b87e45948ebfb56430801261`。本次不更改实验代码，真实基线评分完成，correct=1.0、score=57.02072598981416；Train 反馈完成，correct=1.0、score=48.06695852548535，包含代表性 profiling，远端观察到 case 9 的实际采集构建进程。`attempt-0:diagnose` 在 18:45:46 进入执行，从启动至诊断执行约 11 分 9 秒；MiniAgent 临时 trace 已有多条 model_usage、assistant、tool_call，模型为 DeepSeek-V4.1-Flash-1017，证明模型响应与工具交互真实发生。Gateway `/api/run` 同时成功返回阶段、基线分数和无错误状态。观察到的差异分数来自独立测量，不代表源码变化或优化收益。此次验证范围截至正常进入诊断；诊断交付、实施、候选评分和终态未据此声明完成。运行保持单轮配置继续推进，前端按同名记录查看。

该轮随后在诊断阶段因模型输出达到 8192 token 结束，回执记录 reasoning_tokens=8192、finish_reason=length；未进入实施，唯一尝试结束后运行 reason=attempt_limit，保留初始版本。按用户明确要求，诊断 `model_max_tokens` 默认由 8192 改为 None，归一化支持 null 并保留正整数配置；复用 MiniAgent 已有的 null 省略输出字段语义，不取消推理。`test_cannbench_diagnosis.py` 5 项通过，包含缺省、显式 null 和正整数配置到实际模型选项的传递。另只读核对本地 WorkSwarm 模型配置及镜像内请求构造：当前实施配置未设置 token 上限，平台启动不注入，底层请求配置默认 None，因此实施无需新增限额调整。新实验加载挂载的当前代码，旧冻结运行保留 8192。本次未再次启动真实实验；服务端模型上限、上下文、阶段时限与轮数继续有效。

用户明确要求临时替换当前任务为轻量模式、直接实现且不修改前端。任务 runtime.yaml 默认 profile=smoke，CLI 新建时读取，full 可显式恢复；不改变前端插件或页面。轻量装配复用两个通用隔离 Artifact Agent，以任务上下文和短 objective 要求少读文件、单个最小修改、立即交付，诊断/实施时限最多 180/300 秒，跳过知识库导入和 profiling，经验采用 facts_only。Gate 增加默认 false 的 correctness_only，轻量模式显式启用，完整官方正确性通过即可接受，即使分数下降；正式默认仍要求增益。任务目录加入 wheel 资源清单。WorkSwarm 实际 --help 确认支持 --timeout，不使用其不支持的 --max-turns CLI 参数。必要验证：Gate 9 项通过；Linux 轻量配方 1 项通过、正式 CLI 卷内资源传递 1 项通过；其中首次配方测试仅因断言误用归一化前 use 字段失败，修正为检查无经验模型后通过。未启动新的真实模型/NPU 实验。官方评分仍含性能测量和多次父本/候选评分，轻量模式不承诺秒级完成，也不将正确性准入结果报告为性能改进。


## 2026-11-24：正式 CANN 通用算子迁移与真实闭环

用户明确选择按论文既有模式直接迁移，不新增独立设计；本节替代前文临时 smoke 默认与专用双 Agent 的当前入口决定，历史测试事实保留。任务只保留正式模式，删除 runtime.yaml 和 smoke 材料。task/operators.yaml 绑定内置通用注册项；task.json、KNOWLEDGE.md、DIAGNOSIS.md、IMPLEMENT.md 及完整知识包冻结到 context。领域说明不再由专用算子拼接，ArgMax 的索引、tie/NaN、int64 比较和归约边界要求也移到任务文件。

诊断和实施分别使用 ArtifactAgentDiagnoser / ArtifactAgent，经原 WorkSwarm Worker 独立会话执行，统一镜像保留 UID 10001 和凭据隔离。诊断交付 Markdown Report，不再依赖 CANN JSON plan。平台 Benchmark 的全量官方验证、公开反馈和代表性 profiling 保留；通用 Agent 不自动获得旧 measure/query_history/mailbox 工具。静态任务说明不把缺失测量包装成证据。

TaskFunctionFilter / TaskFunctionGate 调用案例 checks.py / gate.py：检查工程入口、范围、源码变化与二进制交付；准入要求相同条件、完整非空评价、全量正确、有限分数，以及默认至少 1.5% 的严格相对增益。仅说明文件变更不是优化，正确性恢复例外保留。通用调用器声明所选函数模块为 implementation_dependencies，任务函数源码变化参与冻结身份，防止只检查 wrapper 而漏掉准入规则变化。

真实验证在清理旧实现和同步安装插件之前完成。cann-generic-e2e-20261124-123634（run_id corsi-ee5f2764966f452c8aa9ff8c83c5a51f）于 Asia/Singapore 20:36:35 启动、21:37:02 退出，进程退出码 0，reason=attempt_limit。Select、Rollout、Diagnose、Optimize、Filter、Gate 六阶段全部完成；诊断交付约 46 KB 报告，实际实施输入已核对包含该报告与 IMPLEMENT.md 入口。实施修改 exp_kernel.cpp、exp_launch.h、exp_plugin.cpp，并明确声明等待平台验证。

候选官方 20/20 正确，完整 Validation correct=1.0。Gate 同条件父本/候选分数为 57.09966371534893 / 56.39583406128895，相对增益 -1.2326%，故正常 rejected_gate 并保留父本 a1fea852bb31d739f71e96660b29a089b0cfbbfef0d7d2c46c8c86c48b5803b4。初始 baseline 54.19334854601406 和 Train 56.90560676168031 属于另外两次测量，不用于替换 Gate 的父本分数。测试运行于用户允许的共享卡，有干扰，不宣称性能提升。证据：local_runs/cannbench-generic-migration-e2e/real-e2e-summary.json；正式原始归档保存在 rsi-cannbench-51c32f40f00484e01388-runs 卷。

闭环确认后删除 8 个专用实现文件：Diagnose、Optimize、plan、probe 原算子脚本、Node delivery/guidance、Filter、Gate；移除专用 catalog 和指向已删除实现的兼容映射、过时专用测试。独立测量 mailbox/client 移到 Benchmark 适配器，不删除正式评分能力。旧运行的原始记录和源码继续保留；引用退役实现的旧冻结运行不支持直接恢复，应新建实验。

实际验证：清理后注册/任务函数/资源检查 57 passed，宿主未指定安装解释器的用例 1 skipped；插件入口 6 passed；随后重建镜像，在仓外实际安装包运行 6 passed，覆盖正式绑定、两轮接受/拒绝、诊断中断恢复不重放及安装资源。迁移的 Benchmark mailbox 2 passed。实际安装包检查确认旧专用实现不可导入，task 与 operator_options.json 存在；真实 shell run --help 退出 0。初次 Windows 插件测试因沙箱临时路径过长失败，使用仓内短临时路径后通过；mailbox 容器初次缺少 CHOWN，按生产 UID 交接权限复测通过。这些环境失败不作为业务通过证据。

插件仅同步 rsi_lab_cannbench.py，保留已安装文件备份；本次不改前端页面。只读加载已安装插件，确认新默认六阶段为通用绑定、missing=[]。当时 Gateway 19000/19001 未监听，公开 bootstrap 请求无法连接，因此不声明在线页面验收；打开 WorkSwarm 后新建实验会加载新绑定。未重启宿主、未手写 jobs.json、未增加真实实验或提交代码。安装包验证对应镜像 sha256:217f5a19b37bced500b1f0c46f175c392b0e114f4dd678cfd2dd52babb297db4，原镜像另存 before-generic-migration-20261124。


## 2026-11-25：Gateway 实测与探针闭环纠正（进行中）

用户启动 Gateway 后，公共 bootstrap、配置预览、创建、预检和启动成功，cann-gateway-e2e-20261125-01 已出现在运行列表，详情按阶段刷新。基线/Train 正确性均为 1。用户随后指出诊断须有具体验证计划、实现须先测试公开用例再交付；旧任务文件禁止测试，与此要求不符。经 /api/stop 停止旧轮，等待 Gateway stopped 且容器退出，不热改该轮冻结输入，也不将此前先交付后验证的成功说成验证后交付。

用户指示查其他分支，定位 codex/ascend-operator-runtime 的 723daf29。采用其受管普通 case、独立 A/B、编译/正确性诊断和源码摘要门槛，适配当前包路径；不切换工作区、不整体合并研究分支、不恢复 CANN 专用 Operator。通用 Agent 配置可信 session_service 工厂，复用 benchmark_measurement 上下文，增加可选交付核验和公开 sidecar 信任目录。任务文件保存方向、验证计划、修复复测与交付要求。Benchmark 保留独立微工程协议；当前新客户端开放普通用例与 A/B，不虚称任意工程已自动接入。

CANNProbeSession 在私有目录保留本轮消融通过和 final-source correct-digest 标记；A/B 与源码 case 缺一、只编译通过、验证后源码改变均拒绝交付。最后普通探针须对应最终工程，DELIVERY.md 除外。A/B 限定既有 op_kernel 单因素改动；正式实现仍可重构 host/tiling 等，最终由普通 case 校验。探针和 A/B 分别按时间/成功调用预算管理，编译/正确性失败不扣成功次数但计时。固定使用用户已授权的共享卡配置，不搬入分支的空闲卡强制选择。SHA、编译/精度、聚合误差、运行故障、计时和设备回执保留；会话复用显式标注，PASS 不意味着性能改进。

必要离线证据：交付门槛/信任目录 8 项通过；CANN 定向回归 14 项通过；实际安装包的完整两轮 A/B→普通用例→交付→正式评分/接受拒绝/中断恢复、旧独立微探针回归共 13 项通过。首次集成发现 benchmark 上下文未显式 opt-in，补齐既有开关后通过；缺 CHOWN 的初次测试容器按生产权限重建。额外选中的论文预览测试存在 use 与已归一化 module/name 断言差异，未作为本次 CANN 通过证据，也未改论文任务。

修复后通过 Gateway 新建 cann-gateway-probes-e2e-20261125-02，09:38:09 Asia/Singapore 启动，单轮正式，准备完整知识，保留原诊断/实施时限及模型输出配置。已在同一运行环境用一个真实公开 case 预检探针链路：编译/正确性均 passed，1,048,576 元素、误差与不匹配为 0，返回设备 6、7.54 us kernel 中位耗时及 source/delivery 摘要，总耗时 106.215 秒。这是独立后端预检，不冒充模型已提交探针或完整正式终态。主实验与最终交付/Gate/导出证据仍待补全。


### 2026-11-25：补齐 A/B 编译失败日志

用户询问失败回执能否定位并建议直接提供日志。核对发现普通 profiling 已读取固定 _compile.log，但 A/B 调用正式 _official 时未读取，可能仅返回缺失报告错误。沿用本次探针迁移方案补齐已有日志通路，不改变评分和交付准入规则。_official 在明确编译失败时读取同一工程固定日志尾部（16 KiB，既有凭据和路径脱敏、拒绝链接），随 public_feedback 经 A/B arm.compile_log 返回；直接保留编译失败根因，不再尝试下载不存在的最终报告。原始评分 stdout/stderr 仍留在私有归档，运行失败与正确性失败仍返回受控诊断/聚合误差，未宣称全量公开日志。

验证：短路径 basetemp 下 test_official_feedback.py 与 test_operator_probe.py 共 12 passed，覆盖正式评分失败回执携带真实生成的编译日志、成功路径、脱敏、长度限制、拒绝符号链接及交付验证。初次运行使用沙箱默认长临时目录，出现 Windows 路径过长，改用仓内短路径后通过；未新增真实模型/NPU 测试。未同步已安装插件或重建镜像，本次源码修复不作为既有冻结运行已生效的证据。


### 2026-11-25：运行/正确性失败日志与早期基线重验

续写同一次通用探针迁移：用户要求补齐运行异常及正确性失败日志、重建镜像并跑一轮完整流程，允许早期算子作为 baseline。failure_log 在 stdlib summary 和平台边界两次投影，保留公开异常/调用栈帧/运行时错误与精度诊断及聚合数值，最多 16 KiB；显式 available/truncated/filtered，进程状态可获取时附带。任意打印、张量/参考输出、凭据与服务端路径不直接公开。A/B arm/case 保留对应日志；报告下载失败也保留已获取的执行诊断。通用 Agent 收到工具描述和 IMPLEMENT.md 指引，失败日志不授予验证通过。

旧 cann-gateway-probes-e2e-20261125-02 已完成诊断并提交真实 A/B，在本次更换代码前经 Gateway stop 确认 stopped，退出码 143，保留原卷和记录，不冒充完整闭环。最终镜像 corsi-cannbench-runtime:local 的 manifest 身份 sha256:bb500a80fc3cb0f87f0f83816d97403e3f4585623b1c79ad4fdb4726bdeba4f6（image config 2e25812349079ae37bc9216c464c375a3e4fe65e4777d4f1c78065dd10b965a0）。离线镜像闭环 26 passed；其后普通运行异常分类边界修复，最终镜像定向 23 passed，覆盖精度/运行/超时日志、调用栈、脱敏、截断、A/B 两臂日志、摘要到平台二次投影和非伪造交付门槛。分类改动不涉及已验证的阶段/恢复路径。

早期 baseline 来自 four950dt-20261110-r2-exp 的初始 snapshot 8527230307e4f6f0eb4445417c921b7e58be05239a538faa29eb51043a84337f；不是晋升版本或人为降速。复制其归档源码包到 local_runs/exp-early-baseline-20261125.tar.gz，SHA256 030de08def2bca61972862ee808d047f459255efe9d9a0b9087dabc85cf27329；原来源与既有 20/20 复测保留。更新被忽略的 .env.rsi-lab INITIAL_PROJECT，原 profile 备份到 local_runs/cann-failurelogs-e2e-20261125/profile-before.env。

通过真实 Gateway 的 preview/create/preflight/start 于 Asia/Singapore 10:36:44 启动 cann-failurelogs-early-exp-e2e-20261125-03，单轮正式、六阶段通用绑定、missing=[]，完整知识与原模型/时间配置不变。容器 rsi-cannbench-ab9f5f0accd32a566ff8，卷同名加 -runs。完整真实闭环和导出仍待验证；证据保存在 local_runs/cann-failurelogs-e2e-20261125，不将离线或旧版本证据替代本轮终态。安装插件文本待完整验证后同步，不改前端。


### 2026-11-25：真实闭环完成与用户停止

cann-failurelogs-early-exp-e2e-20261125-03 已完成 Select、Rollout、Diagnose、Optimize、Filter、Gate 六阶段。诊断交付 27,858 字节报告，实现输入摘要 ba244922ca1ab5234077e2e965f9b203245434e6ca69c5bc56b71511d2b2eebc 与原文一致。实现 Agent 提交的 ab1 两臂完整正确、取得分数并 PASS；同一请求被重复提交并实测两次，这是本轮额外耗时来源，未将其包装为两个不同方向。后续参数 ab2 在剩余探针预算内超时，真实 failure_log 明确给出 stage=timeout、exit_code=-1、timed_out=true、阶段轨迹和截断标记；Agent 回退到已验证版本。最终 case 1/15/19/5 均编译和正确性通过，delivery_source_sha256 均为 b6489f0e773d5fbc7550a2f7db03eab6290687db8f377cf359d4dc2377a590d0；平台 implementation-public-validation.passed=true，Filter 接受。额外 case17 请求因次数预算满未执行；正式候选完整评价 correct=1，不能把额外请求失败误写为额外用例已通过。

正式父本/候选分数 55.470928436566986 / 56.08120615154691，相对增益 1.10017577%，低于原任务 1.5% 要求，因此正常 rejected_gate 并保留父本 cd7823c01605a061be0b1ce026d382c0773f644dbea226f617f5dafa033fb12a。Gate 轮次终态为 2026-11-25 11:45:33 Asia/Singapore。用户随后要求停止，通过 Gateway stop 后复查 execution.status=stopped、对应容器不存在；job exit_code=0，正式终态 attempt_limit 保留。未启动新实验，未测试导出或同步安装插件；不把这些未执行项写成通过。已恢复本轮临时修改的 INITIAL_PROJECT 默认值，保留早期源码包、报告、公开回执及原卷。证据：local_runs/cann-failurelogs-e2e-20261125/final-summary.json、real-timeout-receipt.json、handoff.json、runtime-evidence。真机验收实际覆盖了超时日志；运行异常和精度失败日志的其他分支由前述最终镜像定向测试覆盖。

用户提出多父本、多方向并行探索并统一更新树的新方案，另立草案 D-20261125-1157-tree-parallel-exploration，不据此修改当前生产流程或补记批准。
