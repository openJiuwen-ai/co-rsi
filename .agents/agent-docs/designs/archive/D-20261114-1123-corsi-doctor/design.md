---
id: D-20261114-1123-corsi-doctor
title: CO-RSI 环境预检设计方案
slug: corsi-doctor
type: D
status: superseded
stage: archive
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
reviewers: []
created: '2026-11-14'
updated: '2026-11-23'
domain: tooling
modules:
- src/corsi/run
- src/corsi/kernel
tags:
- doctor
- preflight
- environment
scope: 环境检查体系、显式探测、结果协议及启动预检接入，不定义进程终止算法
related:
- D-20261114-1126-corsi-usage-skills
- D-20261105-1541-recipe-assembly
- D-20261105-1721-unified-cli
- D-20261105-1420-kernel-runtime
files: []
archived-date: '2026-11-23'
superseded-by: D-20261105-1541-recipe-assembly
---

# CO-RSI 环境预检设计方案

> 2026-11-23 维护位置调整。整理前阶段为 active，状态为 in-development。归档保留原方案和当时的评审依据。

- 静态预检、可选探测与失败边界。[CLI、Compose、Doctor 与使用 Skill](../../active/D-20261105-1541-recipe-assembly/design.md#clicomposedoctor-与使用-skill)

本文为运行者提供“机器 + 配置能否开始”的诊断方案。doctor 组织检查和解释结果，Recipe 负责组件校验，Runtime 负责进程范围及终止确认。本文只规定目标行为与验证计划，不表示命令已经实现或环境已经验证。

## 1. 设计定位与阅读说明

doctor 是可独立使用的环境诊断入口，也为启动入口提供必需检查子集。先阅读检查边界和入口，再核对状态、异常与验证条件。进程终止算法由关联 Runtime 设计唯一维护，本文只消费其结果。

## 2. 背景、目标与范围

已核实源码事实（HEAD 12cdf868）：`CO-RSI/v1_mvp/src/corsi/kernel/assembly.py:407` 在装配前创建目录；`CO-RSI/v1_mvp/src/corsi/kernel/execution.py:136` 使用 `ps` 观察进程。上述源码只说明现有顺序和观察手段，不证明目标预检已经具备。

设计约束：预检判断启动条件，不判断效果。默认只读，不创建运行目录、不下载、不写归档、不调用模型、不主动创建进程。非目标包括自动修复环境、数据准备、正式运行和质量评判。显式主动选项仅授权对应探测，不扩大为正式运行。

## 3. 约束、假设与待决问题

用户对话确认：启动预检第一批强制执行，不提供 `--skip-preflight`，独立 doctor 的历史结果不能作为启动许可。设计约束：组件校验前执行最小范围自检；Windows 第一批在 Linux 容器内运行，原生 Windows 单独评估。

设计推断：只读权限和可用性检查无法排除检查后环境变化，实际资源打开失败仍按原运行错误处理。主动探测参数已由本次开发授权记录确定；各 Agent 后端按所选解释器、安装元数据、资源及能力进行只读检查；这些参数不能放宽以下要求：无法确认时按失败处理，并完成清理。

## 4. 总体方案与取舍

输入配置及操作类型后，检查器形成有依赖关系的检查计划，执行允许的检查，返回统一结果。doctor 选取诊断集合；init/run/prepare 按“数据 → 最小范围自检 → 组件 → 完整环境 → 资源准备”执行，最小范围自检是组件阶段前置条件，不另计阶段。启动 preflight 包含组件前的范围自检及组件后的完整环境检查，均在业务目录创建前执行。公共装配控制调用顺序，doctor 不维护另一套初始化状态。

“完整观测”沿用 [Runtime §3.3](../../active/D-20261105-1420-kernel-runtime/design.md#33-监督进程与结束证据) 的定义。下表比较进程能力检查的候选依赖，后端和终止策略的决定仍归 Runtime。采用其平台探针能力，比 doctor 自行启动另一套观察器更容易保持检查和运行的一致性。

| 候选 | 取舍 | 重新评估条件 |
| --- | --- | --- |
| 仅用 `ps` | 外部命令及文本输出带来权限、截断和解析风险；默认检查不能为此主动创建进程，只保留显式探测时的 Runtime 回退路径 | 原生后端不可用且回退能给出完整观测证据 |
| `psutil` | 提供统一 API，但新增依赖，不能天然证明范围关闭及完整终止；第一批不作为必需依赖 | 安装成本和平台覆盖有明确收益 |
| cgroup / Job 强隔离 | 可提供不同的约束能力，但涉及权限、部署和原生 Windows 支持，超出本次有界进程保证 | 单独确认强隔离需求 |
| Runtime 平台探针 | 复用 Linux `/proc`、macOS `libproc` 与其回退契约；doctor 只报告可用性和主动自检结果 | 按 Runtime 平台验证更新 |

## 5. 详细设计

### 5.1 入口与副作用授权

默认 `corsi doctor` 只运行无需插件 import、无需子进程的静态和环境检查。可选项明确增加工作；未选检查以 skip 表示，不伪装 pass。选项可组合，但每个检查只执行一次。

| 入口 / 选项 | 增加的检查及完成条件 |
| --- | --- |
| `doctor` | 检查配置结构、本机可读环境和已存在资源；不 import 所选组件 |
| `doctor --active` | 使用 Runtime 启动短命子进程，确认可观察、可终止、可回收；确认范围为空后清理探测资源，清理失败按整体失败处理 |
| `--deep` | 显式创建并删除测试容器，不下载镜像；本地镜像缺失则报告失败和人工准备建议 |
| `--probe-model` | 明示可能产生费用后发送一次最小模型请求；仅覆盖所选服务，不自动重试或扩展为任务评估 |
| `--components` | 执行最小范围自检、Recipe 组件校验和非侵入式适用环境检查；组件校验执行可信第三方代码，信任边界由 Recipe 维护；不进入资源准备 |
| `--format json` | 输出结构化结果；诊断与费用提示走 stderr |
| `--strict` | 按 CLI §4.1 的严格模式退出规则汇总，不改变检查原始状态 |

`--components` 的适用环境检查仅使用 host.python、container.runtime 的静态镜像/运行时信息、data.cache、model.credentials 是否存在、model.prices、run.directory、agent.backend 这些默认只读检查项。不得为这些检查启动外部命令行、拉取镜像或调用模型。未显式给出 --deep 或 --probe-model 时，对应主动探测保持 skip/warn，不执行容器创建/删除或模型请求。

启动 preflight 按“数据 → 最小范围自检 → 组件 → 完整环境 → 资源准备”执行。最小范围自检是组件阶段前置条件，不另计阶段；init/run/prepare 在数据校验后、组件校验前执行与 `doctor --active` 相同的短命子进程自检，确认可观察、可终止、可回收和清理完成，失败即阻断组件检查。默认 doctor 仍只读，不执行自检；启动 preflight 不自动继承 deep 或 probe-model 的副作用授权。

### 5.2 检查目录与判定

以下 ID 是目标稳定标识。每个结果都带检查内容、适用性、必需性和修复建议；同一能力在 doctor 和 preflight 使用同一 ID。只读检查不足以证明主动能力时返回 warn 或 skip，不声称完成主动自检。

| 检查 ID / 类别 | 检查内容 | 判定示例 | 修复建议 |
| --- | --- | --- | --- |
| `host.python` 主机/Python | 操作系统、Python 与项目声明要求、所选解释器位置 | 满足为 pass；不支持为 fail | 切换到受支持解释器或 Linux 容器 |
| `process.scope` 进程范围 | 默认检查 Runtime 后端可用性；active、components 及启动 preflight 执行最小范围自检，完整观测定义沿用 Runtime §3.3 | 不可用为 fail；不完整为 fail；依赖它的组件检查 blocked | 修复权限或换用受支持平台；按 Runtime 诊断处理残留 |
| `container.runtime` 容器 | 所选配置是否需要容器、运行时/本地镜像信息；deep 时创建及删除 | 不需要为 skip；必需资源缺失为 fail；未主动验证连接可为 warn | 启动容器服务、人工准备指定镜像 |
| `config.data` 配置 | 字段、类型、模式、路径规则；委托 Recipe 数据校验 | 错误为 fail，按配置错误汇总 | 按字段路径修订配置 |
| `config.components` 组件 | 仅 components 时委托 Recipe 校验 | 默认 skip；探针不可用 blocked；组件非法 fail | 修复模块引用/参数/能力，或先恢复探针 |
| `data.cache` 数据 | 所选数据缓存及已存在清单可读性，离线输入可用性 | 可用 pass；离线必需缺失 fail；prepare 允许后续获取的缺失按操作给出 warn | 显式准备缓存或提供有效离线数据 |
| `model.credentials` 模型 | 所需凭据变量是否存在，引用是否完整；probe-model 时实际最小请求 | 必需变量缺失 fail；未探测服务明确标注；主动失败 fail | 在本地配置所需环境变量或修订服务引用 |
| `model.prices` 价格 | 价格源是否可读、所需模型价格是否存在 | 完整 pass；缺项 warn，若所选预算契约要求完整则 fail | 提供匹配价格表，不在检查阶段捕获副本 |
| `run.directory` 运行目录 | 目标路径、最近存在父目录权限、冲突及恢复输入可读性 | 冲突/必需权限不足 fail；只读预估通过不代表未来写入必成功 | 选择新目录或正确恢复入口，修复权限 |
| `agent.backend` Agent 后端 | 声明的后端、解释器、现有资源与所需能力 | 不使用 skip；必需资源缺失 fail；组件相关依赖未满足 blocked | 安装/配置已支持后端，修复所需资源 |

没有配置时，主机检查仍运行；配置相关项目列为 skip 并提示提供输入，不能总结为“该配置可运行”。容器连接若只能通过外部 CLI 查询，默认不启动该 CLI；能力结论留给显式主动检查。

### 5.3 状态、输出与退出码

pass 表示该检查的目标已满足；warn 表示非阻断风险；fail 表示检查失败；skip 表示不适用或未请求；blocked 表示因依赖失败未能判断。必需检查 blocked 在总结果中按 fail 处理；输出仍保留 blocked 和依赖 ID。

doctor 默认 text，`--format json` 输出 JSON，二者使用同一检查结果。text 展示检查 ID、状态、原因和修复建议；JSON 顶层包含 `schema_version`、`operation`、`checks`、`exit_code`；检查项包含 `id`、`status`、`required`、`reason`、`remediation`、`blocked_by` 和脱敏证据。JSON 模式 stdout 只包含一个可解析结果，诊断、组件输出及费用提示不能混入。所有通道均脱敏，只报告凭据变量名及是否存在，不打印值或原始配置；插件输出不能原样转发。

命令退出码、组合错误优先级和 strict 规则唯一引用 [CLI §4.1](../D-20261105-1721-unified-cli/design.md#41-命令错误与输出)，现行契约及后续同步归 S_12；配置错误分类归 Recipe。本设计只拥有检查状态，不重复命令映射；结果须保留残留、未确认及 blocked 依赖。

### 5.4 异常、清理与恢复

探针不可用时组件检查为 blocked，不启动插件。平台不支持必须在业务目录创建前报告环境失败，退出码按 CLI §4.1。Windows 宿主提示进入 Linux 容器，在容器内执行完整 preflight；宿主检查不能替代容器内证据。

主动检查发生超时或取消时交由 Runtime 收尾；只有终止确认后才删除本次归属明确的临时资源。未确认或清理失败报告范围 ID、残留和修复建议，不删除未知归属资源，不自动重试可能残留的探测。doctor 不写业务归档，重试重新检查环境；正式启动也不复用旧报告。

## 6. 影响面与实施顺序

先由 Runtime 提供探针和终止确认，再由 Recipe 提供校验结果接口，随后实现检查目录及汇总，最后接入 CLI 和 init/run/prepare。检查器独立于业务目录和 Archive；操作入口负责选择必需子集，避免把不相关后端变成全局依赖。

文档同步计划：S_10 维护进程能力，S_11 维护校验及准备顺序，S_12 维护 doctor 命令和输出；相关 Spec 已同步为目标契约（待实现），仍待评审/实施，不表示批准。开发记录应分别提交默认只读和显式主动探测证据。现有入口新增强制失败条件，必须向调用者解释环境原因，不能静默绕过。

## 7. 验证设计与通过条件

下列为待实施验收计划。只读检查使用文件树前后对比、子进程/网络/模型调用计数；平台保证必须有真实平台证据，FakeScope 只验证状态分支。

| ID | 操作与故障条件 | 通过条件 |
| --- | --- | --- |
| DOC-V01 | 默认 doctor，插件 import 设置可观测哨兵 | 无业务文件、归档、下载、模型或子进程调用，插件未 import |
| DOC-V02 | active 正常、超时、取消、清理失败 | 自检调用 Runtime；确认结束才清理；失败和残留不被成功结果覆盖 |
| DOC-V03 | 独立配置/环境错误、两者并存、warn、strict、取消 | 状态符合 §5.3，退出码符合 CLI §4.1；blocked 列出依赖 |
| DOC-V04 | 默认 text 与显式 JSON，注入凭据、插件输出和诊断 | 默认文本可读且检查结果与 JSON 一致；JSON stdout 单个有效对象；stderr 诊断；所有通道不出现凭据值 |
| DOC-V05 | Recipe/Experiment 的 init/run/prepare，记录检查顺序并在 doctor 后破坏环境 | 数据之后、组件之前实际启动并回收自检进程，随后完整环境检查；仅查后端不算通过；失败不创建业务目录，无 skip-preflight |
| DOC-V06 | 探针不支持、权限不足或观测不完整 | 必需检查失败，组件 blocked，插件不启动 |
| DOC-V07 | Windows 宿主及 Linux 容器内运行 | 原生不支持时目录创建前失败；进入容器后由容器内检查决定结果 |
| DOC-V08 | deep 与 probe-model，镜像缺失及服务失败 | 不下载镜像；容器归属/删除可核对；模型恰好一次最小请求，事前费用提示可见 |

## 8. 风险与限制

静态权限检查存在检查与使用之间的竞态；缺少主动探测不能证明模型或容器真实可用。本次文档任务未复测 macOS `libproc`，不据此宣称平台全覆盖。组件 import 的第三方副作用按 Recipe 信任边界处理，进程探针不提供 OS 文件隔离。

## 9. 按日期记录的评审与设计修订

2026-11-14，用户对话确认第一批文档归属；本稿的设计补充为：doctor 独立维护检查体系，进程算法留 Runtime，配置校验留 Recipe，启动强制 preflight。本文据此形成 draft；不记录额外评审人或批准，不将设计确认写成实现结果。

## 10. 参考与交接

- [D-20261105-1541-recipe-assembly](../../active/D-20261105-1541-recipe-assembly/design.md)：组件信任边界、校验核心及准备顺序。
- [D-20261105-1420-kernel-runtime](../../active/D-20261105-1420-kernel-runtime/design.md)：ProcessProbe 与终止确认；doctor 只消费该结果。
- [D-20261105-1721-unified-cli](../D-20261105-1721-unified-cli/design.md)：命令接线与通道约束。
- [S_10](../../../specs/corsi/S_10_managed-execution.md)、[S_11](../../../specs/corsi/S_11_recipe-assembly.md)、[S_12](../../../specs/corsi/S_12_unified-cli.md)：现行契约，目标新增点已按 §6 同步为目标契约（待实现）。

开发交接覆盖 DOC-V01–DOC-V08 和 §3 待确认参数；关联实施归档尚无。使用 Skill 方案作为本能力的流程消费者，通过 [D-20261114-1126-corsi-usage-skills](../D-20261114-1126-corsi-usage-skills/design.md) 定位，不把未交付命令当作当前工具。

### 2026-11-14 开发授权与参数确认

用户审查并完善当前 Design/Spec 后明确授权开始实现。主动范围自检和组件检查各 5 秒，独立清理期限 5 秒；容器探测 30 秒并显式指定已有本地镜像；模型探测 30 秒、最多 16 个输出 token、单次无重试，多个模型引用时显式选择。实际实施及验证另归 feature 记录。
