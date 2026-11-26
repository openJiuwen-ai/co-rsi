---
id: F_20261125_1745_jiuwenswarm-harness-unification
title: JiuwenSwarm 统一 Harness 接入实施与验证
type: F
author: longyongliu
author_email: longyongliu@huawei.com
modules: [src/corsi/agents, src/corsi/adapters/workers, src/corsi/adapters/targets/harness, src/corsi/run, src/corsi/substrate/sandbox]
files:
  - src/corsi/agents/registry.py
  - src/corsi/agents/jiuwenswarm/source/build.py
  - src/corsi/agents/jiuwenswarm/container_entry.py
  - src/corsi/adapters/workers/jiuwenswarm/broker.py
  - src/corsi/adapters/shared/native_options.py
  - src/corsi/run/harness.py
  - tests/run/test_jiuwenswarm_worker_execution.py
  - tests/integration/sandbox/test_jiuwenswarm_unified_harness.py
designs: [D-20261125-1721-jiuwenswarm-harness-unification]
---

# JiuwenSwarm 统一 Harness 接入实施与验证

## 依据与当前范围

设计见 [D-20261125-1721-jiuwenswarm-harness-unification](../designs/active/D-20261125-1721-jiuwenswarm-harness-unification/design.md)，用户于 2026-11-25 确认按设计实施。基线为 e43b35d9 加用户原有未提交 Diagnose、doctor 和研究设计修改。本记录仅归档统一接入任务，不把这些既有改动计为本特性产出。实际契约维护在 S_15_agent-components 与 S_11_recipe-assembly。

这是对官方四 Harness 接入的补充，不替代已有 JiuwenSwarm profile、连续会话或算法设计。原有源码演进可行性研究文档保持独立。

## 开发单元与状态

| 单元 | 当前状态 | 依据与剩余工作 |
| --- | --- | --- |
| I-01 能力、配置与身份 | 实现及验证完成 | 五后端选择、历史 process 兼容、身份冻结及公开配置回归通过。 |
| I-02 Broker Worker | 实现及验证完成 | 原生读取/创建/修改、候选配置隔离、取消无回写、计量与清理通过。 |
| I-03 源码 Target | 实现及验证完成 | POSIX 并发、发布中断恢复、损坏拒绝、真实入口 A/B/A 和基线保护通过。 |
| I-04 资源与交付 | 实现及验证完成，待用户确认交付 | Hello World、wheel 资源、仓外 CLI 评分/恢复、公开说明与契约已同步。 |

本表是本特性的唯一开发进展位置。设计保留目标与确认记录，不写入本轮测试结果。完成口径沿用设计 V-01 至 V-09，不以 Windows 离线通过代替 Linux 原生验收。

## 实现与决策

旧 NativeAgentClient 在执行时查询 Harness 注册表，直接更换注册项会改变历史 Recipe 的 Worker。现保留 JiuwenSwarmWorker，并在 create_worker 中以缺省/显式 process 选择旧类，显式 broker 才选 JiuwenSwarmBrokerWorker。新 Experiment 使用 agent.worker.execution，装配为内部 worker_execution；公开 Experiment 不接受内部字段。流式网关分支按实际冻结执行方式判断，不能仅看 Harness 是否具备 Broker 能力。

Broker Worker 在控制端无需本地 JiuwenSwarm 环境；其 Task 镜像持有固定依赖。Task 使用可信 Worker 模板，将候选 agent.yaml、Skill 等只当工作区数据。原生文件工具支持读取、创建和修改，未开放删除，回执列出支持操作；Scope 继续检查真实差异。原 process Worker 默认仍禁止创建和删除。现有研究配置显式选择 process，AHE 的 MiniAgent editor 保持原选择。

固定内核身份由来源清单、依赖锁、平台、受信 runtime/Task/Worker 代码摘要派生，新容器配置在准备时冻结，Task 调用模型前比对。历史没有新 runtime_identity 的固定 Target 不强行补发空字段，以保持旧 Task 请求形态。Broker 新增 Jiuwen Worker 与源码产物能力声明。

jiuwenswarm-source 只提供 Target。显式 setup 复用固定后端准备，将跟踪源码复制为仓外私有基线，候选仅开放 Process CLI 的 machine_entry.py。该文件在锁定 Swarm 提交中存在，runtime/entry.py 明确导入；真实任务 A/B/A 已证明该文件进入原生模型请求路径。Core/依赖保留在固定 Task 环境，不通过邻居路径推断候选 Core。

源码环境将完整基线文件清单单独保存，只把清单摘要和小型环境身份写入 Recipe，避免大仓文件映射突破单文件配置大小限制。产物按有效源码和环境定位；每 key 使用 POSIX flock，先发布不可变 tar.gz 和独立 artifact-identities，再发布 Broker 回执。恢复可核验孤立产物并补回回执；已发布产物丢失或损坏不得静默重建。Task 只读挂载、核对摘要并解包到私有目录，Swarm 显式覆盖固定安装，Core 保持锁定，检查启动及延迟导入来源。

未选择直接修改共享安装目录，也未将 Node 构建器用于 Python。共享 SourceArtifactTarget 沿用原 NodeSourceTarget 导入别名；源码准备及打包时间计入任务时限，取消后等待打包线程停止再返回。没有声称修改源码会提高基准成绩。

## 验证记录

正式验证使用 Docker Linux x86_64、Python 3.12.12，原生 Task 镜像为 `corsi-jiuwenswarm-unification:20261125-final`；准确镜像标识以证据 environment.json 为准。控制端根目录另已按锁文件建立 Python 3.12 开发环境。早期 Windows Python 3.14 结果仅用于排障，不作为原生验收。测试使用本地 HTTP 模型替身与真实 JiuwenSwarm SDK、Broker、容器及受管归档，没有调用付费模型。

证据根目录：`.cache/validation/jiuwen-linux-evidence/`（本地未提交）。

| 范围 | 实际结果 | 证据 |
| --- | --- | --- |
| Worker、配置、源码、身份与恢复单元组 | 192 passed，15 subtests passed | unit-final.xml |
| 发布窗口故障补验及源码完整组 | 12 passed；产物提交后身份发布中断、孤立产物接续、已登记损坏拒绝 | source-publication-final.xml |
| 新增原生统一接入 | 6 passed | native-unified-final.xml |
| 五后端及连续会话兼容组 | 213 passed，2 skipped | compatibility-final.xml；两项 skip 为未配置 Rust builder 的原有 Codex 原生构建夹具 |
| 原有 Jiuwen 原生行为 | 首轮 19 passed，2 failed；修正两处过期测试入口后，两项重跑均通过 | 原始报告与 native-legacy-recheck.xml 分别保存，不宣称单次全组 21 green |
| 仓外 wheel 正式运行与恢复 | 2 passed | installed-wheel.xml；最终 wheel 另由新增原生 CLI 两例验证 |
| 公开源码环境准备与检查 | 7080 个跟踪文件，ready=true，issues=[]，model_calls=0 | source-setup-final.json、source-environment-final.json |

新增原生六例证明：可信 Worker 模板读取/创建/修改并保护只读文件；模型请求挂起时取消且无回写；公开 NativeAgentClient 无宿主后端路径运行并完成计量；真实 machine_entry.py 的 A/B/A 标记仅在 B 的模型请求出现且基线不变；已安装包的固定 Target 与源码 Target 均通过公开 Experiment CLI 得到 score=1，恢复复用归档且不增加模型调用，报告 Test=1、failure=0。独立副作用和清理摘要保存在 native-details/ 的 worker-edit、worker-cancel、worker-client、source-loading、fixed-target、source-target JSON。

POSIX 测试还覆盖可执行权限、中文跟踪文件、同 key 锁、取消等待和打包线程收尾、完整产物身份以及损坏失败。完整基线清单单独保存且摘要校验，未嵌入 Recipe。构建交付为 dist 中的 sdist 和 wheel；未运行格式化或静态检查工具。

## 检视、交付与限制

按 jw-review 对本特性差异进行有边界的只读自检，核对注册/工厂/调用链、历史 Recipe、可信 Worker 模板、产物发布/恢复及安装资源。发现的原生旧测试 extends 配置及退休导入已修正并重验；重复 YAML 键由严格 builtin 加载回归覆盖。没有独立审阅者，不虚构外部评审或用户验收。设计保留 active，交付确认后再归档。

源码演进仅开放 Process CLI 的 machine_entry.py，Core 与依赖固定；不是完整 Core 源码演进。原生文件工具提供 read/create/modify，不提供 delete，回执明确声明。模型替身验证接入与恢复契约，不证明真实模型能力或演进收益。未配置 Rust builder 的两项原有 Codex 原生构建测试未执行，其他相关共享源码兼容测试已运行。

用户原有 Diagnose、doctor、证据预算与研究设计改动保留，未作为本特性产出覆盖。未提交代码，未创建 PR。若后续要求提交，先确认三项组织计划：feat(harness) 实现与活动配置，test(harness) 回归，docs(harness) 契约与实施记录。
