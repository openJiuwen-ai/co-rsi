---
id: F_20261119_1130_codex-python-harness
title: Codex Python Target 接入与冒烟
type: F
author: gxh_1995
author_email: aldPqlD8pFlEMl6X.gxh_1995@noreply.gitcode.com
date: '2026-11-19'
modules:
- src/corsi/agents
- src/corsi/adapters
- src/corsi/run
files:
- src/corsi/agents/registry.py
- src/corsi/agents/codex/__init__.py
- src/corsi/agents/codex/runner.py
- src/corsi/agents/codex/resources.yaml
- src/corsi/agents/codex/container_entry.py
- src/corsi/adapters/broker/responses_gateway.py
- library/operators/filter/codex.py
- tests/test_codex_harness.py
designs:
- D-20261119-1107-codex-python-harness
---

# Codex Python Target 接入与冒烟

## 依据与范围

依据 [D-20261119-1107-codex-python-harness](../designs/archive/D-20261119-1107-codex-python-harness/design.md)；当前契约见 [S_15](../specs/corsi/S_15_agent-components.md) 与 [S_11](../specs/corsi/S_11_recipe-assembly.md)。用户确认复用 FlashRSI Python 核心、兼容现有行为、冒烟后提交新分支且不推送。仓库基线为 `3f92457`，开发分支 `feat/codex-python-harness`。

本次是新 Target 接入，不替代此前 MiniAgent/JiuwenSwarm 实施记录。已盘点注册、配置、容器桥、网关、快照执行、Scope/Filter、Worker 装配；只验证本文场景，不扩写为所有 Agent/方法组合已通过。

## 实现与决策

1. 复制 FlashRSI `78f8252dcdc275c4279418833e108f773353264e` 的 Codex Python 核心及资源（对应官方参考 `be6e8eac029b183056b7e4402879f15d2c85f61b`）。核心逐文件保持原样，附许可证、NOTICE 与哈希清单；不依赖 FlashRSI 框架，不调用官方 Rust CLI。
2. 新增 Codex Target、资源准备/校验、固定子进程入口、CodexGuard、配置和可选依赖。所选快照决定真实执行的 loop/工具/prompt；固定框架入口在任务容器内加载，母本不原地修改。
3. 共享框架补齐默认可选注册字段，容器桥、doctor、模型协议与 Scope 校验消费登记元数据；避免继续堆叠两种 Agent 的硬编码白名单。原有 MiniAgent/JiuwenSwarm 默认协议、配置与策略保持。
4. Responses 网关复用既有 Broker 的生命周期、物理请求预算、账单和清理机制。真实凭据只存在网关，Task 自报 Token 不作为正式账单；没有完整终态 usage 时失败。核心可重试，但任一次审计错误都会使该题最终失败；保留失败账单，不能冒称自动恢复所有上游错误。
5. Worker 沿用现有 `type: llm`，Target 和 Worker 使用同一 DeepSeek 模型。新 Codex Worker、完整四方法实验矩阵不在本次范围；不因为 Target 接入就重新实现编排、评分或验收器。
6. 九类资源使用上游声明，冒烟以 modules 约束代表文件。初始 AGENTS.md 保持空，原生内置提示保留；不额外添加短答案技巧。全部目录开放、OPRO/ACE/GEPA 的指令对象选择仍需独立配置与验收。

拒绝的方案：直接调用官方 CLI 会改变双方比较对象；整体引入 FlashRSI 框架会增加另一套编排依赖；修改演进候选之外的宿主核心会破坏快照语义；绕过可信网关会失去外部计量和凭据隔离。因此复用固定核心，在现有 Target/资源/配置扩展上接入并小幅补齐共享能力。

## 实现中发现的边界与修正

- 原 Filter 按组件大范围检查必需文件，modules 缩小后会把不可见的 `python_core/__init__.py` 误判为缺失。修正为按最终可见 Scope 检查，固定隐藏入口由完整快照校验；新增回归。首次演进记录保留为失败证据，不能当作链路验收。
- 固定核心的内层 workspace-write shell 沙箱只支持 macOS；Linux 工具真实执行被拒绝。只在可信 Broker 容器入口覆盖为原生 danger-full-access，外层仍实施无宿主挂载、模型网关网络及密钥隔离。宿主直调保持原生默认。这是必要的运行环境适配，不修改核心；后续 FlashRSI 对比需对齐此容器/内层模式。
- 新工作树首次打包受 macOS AppleDouble 元数据污染，`._*.py` 触发编译失败；后续仅打包 Git 变更清单并关闭 xattrs/COPYFILE。原始失败目录保留，最终镜像不含这些元数据。
- 未引入新实验状态机。恢复和镜像身份约束沿用公共 Broker；镜像更新后用新实验目录/run_id，不能混用旧账单与新镜像。

## 验证与证据

服务端：`/home/xhgong/project/CO-RSI-codex-smoke`，从同一基线建立隔离工作树；原 `/home/xhgong/project/CO-RSI` 保持不动。Docker 项目 `corsi-codex-smoke`，Rootless 用户 socket 由忽略的本机 override 配置。模型为真实 `DeepSeek-V4.1-Flash-1017`，使用已有 API，不是 Codex 模拟。

| 最终版本验证 | 结果 | 已知模型调用 / Token |
| --- | --- | --- |
| SearchQA 独立基线 `baseline-03` | Test 1/1 正确，Hard/F1 100%，无执行失败 | 1 / 10,160 |
| SearchQA 单轮演进 `evolution-03` | Train 2/2 执行；生成1候选，Filter通过，父/候选各验证1题，最终Test 1/1正确；晋升0 | 8 / 217,418 |
| 真实工具 `tool-probe-artifact.json` | 两次 exec_command 写入并读取文件；经 Broker result_paths 独立回收 probe.txt，与本地 SHA256 预期相同；清理已确认 | 3 / 29,066 |
| 本地定向回归 | 201 passed、6 subtests passed、1 deselected（下述基线已有失败） | 无真实模型调用 |

最终镜像为 `sha256:f794b1a4d29abb2ea5aa6ca398bbdf58cccebcfdd15bfbc32029a911da434d89`。模型价格未配置，金额未知。

实际候选修改了 `python_core/assets/prompt.md`、`python_core/loop.py` 和 `python_core/tools.py`：加入上下文短答案提示、短答案外围引号清理、默认关闭交互提问。候选经过真实执行和验证，父本与候选 Hard 均为100%，`require_strict_improvement: true` 因而拒绝晋升（quality_ok=False；retention=1；token_ratio_ok=True）；最终保留初始版本。不是没有执行修改，也不是通过冒烟就必须晋升。资源变化见 `evolution-03/changes.md`，运行核心源码仍是原样初值，模型修改只存在候选快照中。

最终定向命令（在 `CO-RSI/v1_mvp`）：

```sh
.venv/bin/python -m pytest -q tests/test_codex_harness.py tests/test_experiment_broker.py tests/test_jiuwenswarm_broker.py tests/test_formal_agent_components.py tests/test_model_gateway.py tests/test_experiment_composition.py tests/test_jiuwenswarm_gateway_stream.py tests/test_native_agent_operators.py tests/integration/test_doctor.py tests/test_experiment_composition_runtime.py tests/test_component_evolution.py -k 'not test_public_yaml_strategy_and_full_epoch'
```

`tool_artifact_probe.py` 仅在诊断脚本中增加 Broker 既有 result_paths 回收声明，用于独立核验文件，不改变正式 Target、模型、执行核心或评分。先前工具测试未回收工件，最终验收使用上述独立回收版本。

复现入口见项目 README 的 Codex 段及 `experiments/codex/`。运行原始账本、快照、冻结配置位于服务器 `CO-RSI/v1_mvp/local_runs/codex-searchqa-smoke/`，本机同步在相对同名目录；原始实验目录不提交。报告摘要纳入本文，工具探针脚本保存在本机 local_runs。

定向测试涵盖：配置组合和旧默认、所选候选 core 改变行为且母本不变、真实 HTTP/SSE 协议与执行 shell 后将读取内容传回模型（确定性服务 fixture）、缺失/错误 usage、截断流、物理调用预算、资源可见范围、上游文件哈希，以及既有 Broker/Jiuwen/配置/算子回归。fixture 不是实际 DeepSeek 结果，实际模型证据单独列出。

已有问题：`tests/test_component_evolution.py::test_public_yaml_strategy_and_full_epoch` 预期默认 batch=8，但仓库基线配置已为20。在未修改的 `3f92457` 归档副本上复现相同失败，故本次不改公共方法参数；最终定向集显式排除这一个测试。原始日志 `/tmp/corsi-before-codex-test.log`；不能把排除项说成通过。

## 检视与限制

对注册→配置→Broker→选定核心→事件/账单→Filter/Gate 的变更自检，未进行独立第三方评审。未运行仓库禁止的格式化/静态检查。更新 README、S_11/S_15 和 D/F 索引。

本次证明最小 Target 接入和一次候选闭环，不证明效果提升、论文结果复现或多轮稳定性。只验证 SearchQA 2/1/1；远程 compact、全 MCP/子代理、其他 benchmark/方法、Codex Worker 均未验收。Responses 重试后的最终失败策略较保守，后续若改变需同时验证账单、评分和恢复。

交付代码、测试、文档分别提交同一新分支；不推送远程。设计保持 active，待用户验收后再按流程归档。


## 对齐主线统一 Harness 规范（2026-11-19）

用户确认按 `co-rsi-architecture` 最新规范调整后重新冒烟，并按需重启前端。合并主线 `2ab8b2f`，接入代码为 `6d60be3`、测试为 `8924546`；本节替代上文旧文件布局和资源上限扩展方式，不覆盖旧版本验证事实。

- Codex 采用公共 `AgentTarget`，登记 `resource_manifest`、`resource_inventory`、`candidate_check`；后端 `resources.yaml` 是类别上限，实验仅收窄。删去旧 `resource_roots/resource_files/required_resources` 注册字段。
- 初值移至 `seed/`，核心与资源字节未变，仍通过上游 SHA256 清单核验。执行器迁至 `runner.py`，固定入口和配置部署在 `runtime/`，容器入口为 `container_entry.py`，资源 Filter 为 `guard.py`。旧 CodexAdapter/CodexGuard 导入保留兼容转发。
- 完整候选由 `candidate_check` 校验必需入口、原生系统提示词非空和 TOML 保留字段；Filter 只验证当前可见资源。没有将后端加载逻辑复制到公共 Target。
- 注册的 instruction_file 改为实际加载的 `python_core/assets/prompt.md`，`AGENTS.md` 保持上游空初值。空实验 system_prompt 保留原生指令；显式非空覆盖仍按既有扩展。四方法正式运行尚未验证，不把前端方法可选视为算法验收。
- Codex 不登记 Worker（值为 None），实验继续显式复用 LLM Worker。必要的 Responses 协议、原生循环参数和 Broker 入口注册扩展保留；主线尚未提供这些 Codex 能力，不能只移动文件后删除。
- RSI Lab 直接使用主线模板展开与编辑范围查询，不再依赖旧预览的配置缓存替换。候选权限查询与 Recipe 一致。当前示例为 LLM Worker，ACE/AHE 在前端会按实际 Worker 不兼容给出不可选原因；这是配置约束，不代表已支持对应正式矩阵。

### 本版验证

本地：核心定向组 66 passed、4 subtests passed、1 deselected；其余相关回归 217 passed、2 subtests passed；补齐范围查询测试后 Codex 专项 13 passed（包含前组重复项）。合计覆盖 284 个不同测试、6 个子测试，排除项仍为上述已确认的 batch 默认值断言。未运行静态检查。离线 A/B 用公共 AgentTarget、真实子进程和本地 HTTP 协议 fixture 验证各快照标记进入模型请求，非法 TOML 经 SnapshotStore 完整候选检查在新增调用前拒绝。原生工具、截断/缺用量、物理预算和既有 MiniAgent/Jiuwen/Broker/Lab 回归通过。

服务器同一工作树、同一 API/模型，控制端与 Task 镜像统一更新为 `sha256:d3180c9df82dfc44ed0e04862eb02a69eb65ce5e53c2f608e0f1d98852f1021b`。新目录使用 `*-04`，没有续写旧实验。

| 本版真实冒烟 | 结果 | 已知请求 / Token |
| --- | --- | --- |
| `baseline-04` | 独立 Test 1/1 正确，Hard/F1 100%，无执行失败 | 1 / 10,148 |
| `evolution-04` | 2 Train / 1 Validation / 1 Test，1候选完成诊断、修改、Filter和验证，Test 1/1正确，晋升0 | 8 / 204,090 |
| `tool-probe-artifact-04.json` | 实际 shell 写入/读取；独立回收 probe.txt 与预期 SHA256 一致，账单完整 | 3 / 29,047 |

本轮候选仅修改 `python_core/assets/prompt.md`。父/候选 Validation 同为100%，严格提升规则拒绝晋升（quality_ok=False、retention=1、token_ratio_ok=True）。各 split 文件与 `*-03` 逐字节相同。生成 Recipe 明确使用 AgentTarget；原生提示词初值和空 AGENTS 保持。模型价格仍未知，不能推断费用为零。任务和网关容器已清理，只有本次 Broker 与只读预览常驻，其他项目容器未修改。

日志出现 `observation sink unavailable; formal facts remain independent` 提示；正式评分、候选记录、账单和报告均完成。这是尚未定位的观测提示，不能据此宣称所有实时事件均完整。doctor 在未指定实际缓存路径的预检查中报告默认缓存缺失；实际实验显式使用已有 SearchQA 缓存并成功离线准备。

### 前端与交付

试用地址仍为 `http://127.0.0.1:18765/`，经原 SSH 隧道访问。服务器 `corsi-lab-preview` 使用本版框架镜像，仓库只读挂载，不挂载 Docker socket 或模型密钥，仅发布服务器回环端口。原宿主临时进程已停止。预览只允许读取与 `action=scope` 查询，不允许保存/启动/恢复实验或调用助手。页面显示 Docker/API 未配置是该只读预览的运行边界，不代表正式冒烟缺少运行环境。

真实 Chromium 验证 Codex 下的10个代表文件展示、最新结果详情和对比页面，未发现 pageerror。`codex-baseline-final` / `codex-evolution-final` 预览链接已指向 `*-04`。临时服务脚本、截图及启动说明位于忽略的 `local_runs/lab-preview/`，没有把临时 HTTP 桥写入框架源码。原始结果已同步回本地 `local_runs/codex-searchqa-smoke/`。主线与 Codex 接入只在当前特性分支合并；没有推送 Git 远程。

## 开源布局迁移

Codex Target 继续使用固定的 Python 核心和 Responses 网关。Harness 配置随 `src/corsi/agents/codex/` 保存，网关归 `adapters/broker/`，CodexGuard 归 `library/operators/filter/`。这一版的冒烟配置后来移入官方示例，当前入口见 [SearchQA 的 Codex 后端自检](../../../examples/searchqa_harness/README.md#codex-后端自检)。Worker 使用 `agent.worker.backend: miniagent`，与当前 Recipe 装配和发布配置一致。
