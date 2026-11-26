---
id: F_20261117_1739_rsi-lab-package
title: CO-RSI 仓库内的 RSI Lab 插件
type: F
author: guoyork
author_email: yongkang_guo@pku.edu.cn
modules:
- plugins/rsi-lab
- src/corsi/run
files:
- plugins/rsi-lab
- README.md
- src/corsi/run/experiment.py
- tests/plugins
designs: [D-20261116-1028-evolution-orchestrator]
design_note: 最初按用户确认纳入插件；2026-11-17 续写同一插件的读取、展示与控制实现，关联 D 的 Lab 消费补充。
updated: '2026-11-17'
---

# CO-RSI 仓库内的 RSI Lab 插件

安装包包含前端资源、后端桥接、原生数据集任务、内置技能和安装脚本。平台目录由用户设置；安装包排除凭证文件、日志和本地实验。已公开的字体许可随字体提供。

插件读取当前编排结构及旧版六阶段配置。临时安装验证覆盖凭证和日志排除、重复安装，以及 SearchQA 四个方法与标准模板的全量三轮配方编译。

## 运行信息与恢复实施（2026-11-17）

本次按用户确认的顺序，将正式运行记录接入原页面，再接通运行控制。契约由 [RSI Lab S_04](../specs/rsi-lab/S_04_run-control.md)（原框架 S_14 第 7 节的产品条款） 维护；并发配置入口见 [S_11](../specs/corsi/S_11_recipe-assembly.md#71-并发名称与运行事件生命周期)。没有新建前端应用或更换布局，原启动、评估卡片、Gate 折线、Sealed 表格／散点图及实验对比继续使用原入口。

新增 rsi_lab_records 负责只读分页与投影。调用以 call_id 保存，阶段用于分组；Journal identity／attempt／terminal、Worker execution 与过程事件关联。阶段结果早于后处理完成时显示处理中，正式调用终态保留结果。实验终态、执行状态、同步时间分别返回；中断和刷新失败保留已完成调用。用量只取正式 usage_recorded 引用并按模型调用身份去重，缺失、未计量和调用数未知分别展示。旧六阶段仍可读取，不补造历史并发。

前端只新增两个可选并发输入、调用展开和恢复按钮，调整必要的状态与刷新提示。实际并发值在正式配置身份建立后显示；Experiment 原先拒绝 loop.concurrency，现通过框架原校验传入 Recipe，空项继续继承模板。恢复只提交原目录及框架入口，不重做 prepare 或补写运行事实。停止先记录 stopping，核对容器与客户端退出后转 stopped，后台退出不会覆盖停止意图。

用户复查后，将新建表单和详情中的并发名称调整为“算子并发上限”和“活跃 Worker 上限”，配置字段名保留在输入悬停说明中；最大尝试的悬停说明补充 0 表示不做演进尝试，但初始版本评估仍可能调用模型。仅改文案，字段、默认值与执行行为不变。本轮重新运行前端行为测试，3 passed、退出 0；未重新执行 Docker、在线模型或宿主页面验收。

后续整理保留两个实验 Skill：corsi-experiment 面向仓库 CLI，rsi-lab 面向 WorkSwarm 页面及插件工具；各自携带常规操作所需资料，不依赖另一 Skill 必须安装。corsi-experiment 增加本地配置与执行规则，补充并发、调用截止时间和冻结迁移；rsi-lab 将操作步骤移入运行操作引用，重写平台记录说明，明确页面恢复／事件分页与现有对话工具的能力差异。提交前核对当前工具 schema、命令和记录读取实现，两个 Skill 的 quick_validate 均通过，9 处本地 Markdown 引用与锚点通过，前端行为测试再次 3 passed、退出 0；这些检查不代表模型行为或宿主端到端复验。

### 验证结果与独立依据

验证环境为本机 macOS、OrbStack 的 Linux ARM64 Docker，以及现有 JiuwenSwarm 源码／已构建 Web 宿主；使用独立数据目录和 23170–23173 端口，未修改日常宿主配置。镜像 corsi-rsi-lab:acceptance 由仓库框架 Dockerfile 构建。以下结果分别限定自动化、真实 Docker、实际宿主页面和在线模型，不以其中一项代替其他层级。

| 验证 | 实际结果 |
| --- | --- |
| 最终定向 Python 回归 | 171 passed、1 skipped，退出 0；覆盖 Lab、Experiment 配置／报告／进度、Durable 并发、Worker 传输与事件基础读取，45.53 秒。跳过项为缺少本地 FlashRSI 参考检出。包含真实 Docker 的 Lab 测试，不是全仓测试。 |
| 发布前端脚本的行为测试 | node --test tests/plugins/rsi_lab_frontend.cjs，3 passed，退出 0；零值与并发采集、同阶段分开展示及完成结果保留、恢复／分页经宿主桥转发。没有运行格式化或静态检查。 |
| 固定运行记录 | 超过 40,000 条记录仍可读到末尾；过滤空页继续推进；重复事件／用量不重复累计；阶段完成而后处理未完成、缺过程事件、缺用量、摘要不符、同步失败与主动停止竞争均有断言。 |
| 真实 Docker 并发恢复 | lab-concurrent-v5 中 A 完成、B 运行时注入协调者异常，真实执行器完成终止证明；页面保留 A 并提交恢复。A 共执行一次，B 两次；两项最终完成。CLI report 与 Lab 均为 75 个已知 Token，用量完整性标记一致。重复读取没有增加用量。 |
| Gateway 重启 | B 恢复运行时关闭 Gateway；修复后的 Docker 容器保持运行。新 Gateway 无原 Popen／线程状态，仍通过容器重新发现 B，并完成后续查看和控制。 |
| 主动停止 | 实际页面先显示停止中；容器退出且客户端回收后显示已停止。独立 docker ps 确认无该执行；A 保留，B 显示中断。最终候选另确认外部容器的停止。 |
| 外部容器／卷 | corsi-lab-external-runs 中的正式记录同步后，A/B、Worker、过程事件及 75 Token 齐全。临时移开该测试卷的 runtime 引用，强制刷新失败后仍保留 A/B、75 Token 和原最后成功时间；恢复测试引用后可继续刷新。 |
| 串行与对比 | 最终 lab-serial-v6 完成、已知 Token 75，实际并发上限 1／2。原对比页实际展示并发与串行实验的 Sealed 表、Token 图及 Gate 曲线；部分用量仍标注部分。 |
| 少量真实模型 | 从原新建页面经 prepare → experiment run 启动 MiniAgent／AIME 小样本。实际使用 DeepSeek-V4.1-Flash-1017，共 3 次正式模型调用、2,125 Token，因 2,048 软预算结束；无完整 Sealed。页面显示 budget_exhausted、已完成调用、关联 Worker 与事件，未将缺少 Sealed 当作零分。 |

最终 Python 命令从 CO-RSI/v1_mvp 运行，使用已有 JiuwenSwarm 环境的解释器、PYTHONPATH=src:. 和 CORSI_LAB_TEST_IMAGE=corsi-rsi-lab:acceptance，选择 tests/plugins/test_rsi_lab.py、tests/plugins/test_rsi_lab_docker.py、tests/test_experiment_config.py、tests/test_experiment_reading.py、tests/test_experiment_progress.py、tests/test_experiment_output.py、tests/integration/test_durable_concurrency.py、tests/kernel/test_worker_events.py、tests/substrate/test_run_events.py，参数 -q -o addopts=''。可复现的确定性适配器在 tests/support/rsi_lab_acceptance.py；真实 Docker 测试不读取模型凭据。

入口覆盖需要区分：受控 A/B 主线从真实 Gateway 的启动 RPC 提交，后续查看、恢复和停止使用实际宿主页面；原新建页面的生成并运行入口由下述真实模型冒烟覆盖。本次尚未把受控适配器接入新建模板并完成“从页面首次启动 A/B”的同一条主线，不能将这两段证据描述为完整单次全页面验收。

在线冒烟原计划零轮、两次调用，原生 UI 自动化赋值未落成 0，实际生成了三轮配置；预算使其在第一轮诊断后结束。保留该实际配置和报告，不改写为原计划。之后只生成配置核对：实际键入 0 保存为 max_attempts: 0，前端行为测试同样通过；没有追加在线调用。费用没有匹配价格，保持未知，known_cost 的 0 不代表免费。本次不作题目性能或完整实验成功的结论。

### 已修问题与恢复限制

首次直接 docker kill 整个容器的负向测试缺少 Worker 终止证明，框架拒绝恢复。Lab 不补造 finished 记录；该结果保留为恢复限制。正向主线注入协调者异常，由真实框架关闭父进程管道、回收 Worker 并保存证明后恢复，两者覆盖不同中断条件。

重启验收发现原附着式 Docker 客户端会转发 Gateway 的退出信号。实际修复为独立客户端进程组与 --sig-proxy=false，重新验证 B 跨 Gateway 重启继续运行。停止检查同时覆盖客户端退出后的容器复查，避免停止与 Docker 创建竞争；未知 Docker 状态保持未知／停止中。外部容器只接受可识别的原框架 run 入口；任意 shell 命令、缺少原入口的卷副本不提供自动恢复。

证据保存在本地忽略的 .agents/local/artifacts/rsi-lab-acceptance/，包含固定候选摘要、实际 API 返回、独立 CLI 报告、必要运行记录与脱敏检查结果；宿主任务日志继续保存在 .agents/local/artifacts/logs/rsi-lab-host-*。未验证 Windows 桌面安装包、其他 Docker 平台及全仓测试。已完成当前范围的差异检视，提交、人工验收与合并另行判断。

收尾时再次以只读 CLI report 核对保存后的运行副本，结果仍为 attempt_limit／75 已知 Token。已结束全部本次 tmux 宿主任务及其遗留 Front／Worker，确认专用端口与实验容器退出，删除本次外部测试容器和卷；临时安装、凭据副本、虚拟环境与辅助脚本清理，保留验收镜像供离线复验。用户确认将本次 Gateway、必要前端、Experiment 并发透传、测试及相关文档合为一个提交；主检出原有 AGENTS.md 与 GEAR 材料不纳入。不将本次自动化与自查当作人工代码审查。
