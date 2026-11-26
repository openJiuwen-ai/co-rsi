---
id: D-20261109-1945-corsi-flashrsi-baselines
title: FlashRSI 对照基线
type: D
slug: corsi-flashrsi-baselines
status: superseded
stage: archive
author: longyongliu
author_email: longyongliu@huawei.com
reviewers: []
created: '2026-11-09'
updated: '2026-11-23'
approved-date: '2026-11-09'
domain: tooling
modules:
- experiments/harness-method-comparison
- src/corsi/adapters/benchmarks
related:
- D-20261106-1015-corsi-agent-integration
scope: 六基准初始基线；历史无工具文本对照与原生工具隔离对齐，复用公共内核
files: []
archived-date: '2026-11-23'
---

# FlashRSI 对照基线

> 2026-11-23 维护位置调整。整理前阶段为 active，状态为 in-development。归档保留原方案和当时的评审依据。

- 基线实验条件、模型覆盖、证据限制。[FlashRSI 对照与可比性](../../../../../experiments/harness-method-comparison/README.md#flashrsi-对照与可比性)

用户确认“同意，先对齐基线”，授权核验六基准数据、评分及初始资源，独立 YAML、离线验证和少量真实题。详细实施续写 C 记录，不新增日常指南。

## 边界与方案

本地主表只有汇总数值，没有逐单元格绑定的配置、模型与运行证据。SearchQA DeepSeek 复现另有配置，不能据此推断主表模型。HotpotQA 主表标注 Joint F1，而当前实现为 context answer EM/F1；主表对比状态必须保持未对齐，不伪造未知条件。

先建立可执行的受控未演进基线：两边同题、同短答案协议、同 stock system Prompt、同模型/请求限额，均关闭 Target 工具和技能（不引入 shell 权限或新沙箱）。这是两框架的 supplied-context/no-tools 对照，不等同原生全工具主表。保留现有中性 Prompt 与演进实验。

1. 新增 experiments/baselines/flashrsi 六个独立评测 YAML，零候选、固定 seed、同一组明确限额。每个默认小规模，扩大题量仍使用派生 YAML，不隐式启动全量。
2. 对原有任务模板不同的 AIME 增加显式 prompt_protocol=flashrsi-v1 数据选项；写入 manifest、init 重建验证及身份。旧配置和旧 manifest 保持原含义。其余数据/评分若已一致不复制实现。
3. 离线工具读取准备输入和只读本地 FlashRSI，逐题调用其原生 task mapper/scorer 比对题面、别名和边界评分，保存源码摘要与差异。MRQA 使用发布适配接口；SearchQA 区分 text 与 SkillOpt extraction，当前受控对照选择 text。工具不负责模型循环或晋升。
4. 对两题真实输入分别通过 CO-RSI 公共 Runner 与 FlashRSI 原生 MiniAgent 调用，记录两侧结果及用量；同模型不保证答案相同。两侧结果只作为对照链路证据，不作为复现主表分数。

## 验证计划

离线覆盖六基准题面/评分、模板变化身份、防止配置绕过与旧配置回归；真实样本核验相同输入、角色与请求选项。所有数据和参考答案留在私有准备/评分域，Worker 不执行。不更改根 .env、总体规划、其他保护设计或 figures，不提交/推送，不修改依赖锁。

## 2026-11-09 确认

用户明确批准先形成方案并实施基线对齐。未知主表条件作为限制公开，不将受控对照重命名为主表复现。备选的直接开放原生 shell/工具需新环境边界且超出当前标准文本接口，因此本轮使用两边一致的无工具配置。

## 2026-11-10：按可追踪实验初始配置对齐

用户明确同意以 examples/searchqa_deepseek/miniagent.yaml 及 run_searchqa_experiment.py 的 initial-test 路径为依据，只运行 CO-RSI 六基准子集。此决定替代当前 comparison 配置的单轮/无工具假设；旧运行与冻结输入保留。该配置是可追踪的 SearchQA 实验初始条件，不冒称已找到主表六单元格的原始运行配置。

Target 使用 10 轮、16384 输出、300 秒、reasoning_effort=high、llm_max_retries=1；模型优先 deepseek-v4-flash，不默换模型。保留原始 agent.yaml 的 shell/main，main.md 采用 create_seed 中 INITIAL_SKILL。无演进/Worker、无评测恢复和预算扩大；失败计零，配置/认证故障仍停止。其余五基准沿用相同 harness 条件；SearchQA 使用该实验 official_metrics 对应 SkillOpt Hard/F1，其余保持显式独立评分协议。

YAML 增加已登记资源 profile，模型参数透传至现有 runtime；缺省仍是原文本 profile，既有非对照实验含义不变。原生 shell 只在独立任务容器中执行：仅上传候选资源、当前题面和模型参数，不挂载父实验、数据、答案、凭据文件或 Docker socket；父侧仍由公共 Runner 评分、计量与恢复。使用标准库 Docker Engine API，不增加 Python 依赖或另一个演进循环。容器限内存/进程数、丢弃 capabilities，超时/取消强制清理，记录实际镜像 ID。仅可选 native 服务挂载 daemon socket，任务子容器不继承。运行必须保留原父/任务镜像。

验收：从独立 FlashRSI 源码提取初始 Skill/参数并比对；本地 HTTP 的初始请求与工具后续请求逐字段一致；任务容器不能看到父侧 canary/挂载与 socket，超时/取消无残留；既有无工具配置回归；离线准备/独立评分通过后，一题真实冒烟，成功再跑批次。若模型或参数被服务拒绝，保存失败和可复现命令并停止，不降低条件以获得分数。详细实施与结果续写 C 开发记录。

用户后续明确确认“改用此前可用的 DeepSeek-V4.1-Flash-1017 继续运行”。实际模型采用该显式覆盖，参考模型仍单独记录为 deepseek-v4-flash；其余初始参数、资源及既定数据选集不变。结论必须说明模型差异，不将替代模型包装为与参考模型相同。

### 完整 supplied-context 入口的补充

参考范围还包括 integrations/supplied_context.py → _container.py → MiniAgent.run(working_dir=...)。该入口隐式追加 list_files/read_file/write_file/delete_file 和工作区指令，使用仅允许模型来源的网络代理；不能以不带工作目录的直接调用代替此入口的参数核验。

显式 enable_file_tools/model_only_network 只用于 Target，原始 editor.py 和 model proxy 保留到独立 profile。文件权限限临时任务工作区，候选演进面仍为 prompts/system.md；native profile 继续要求零演进。内网任务容器经原始模型代理连接允许的模型 origin，不能直连外网；任务内存/PIDs 对齐原集成默认 2 GiB/512，代理 128 MiB/128。公共设施期限 420 秒为启动/清理留空间，不改变原生 300 秒。已有显式配置试跑记录保留且标注非最终；最终独立批次每项 8 题，固定新镜像和输入，不混入旧批次。

验收增加带工作目录时的有效 Prompt/全部五个工具/后续请求一致、真实文件读写、非模型出口拒绝，以及监督器 SIGTERM 清理任务/代理/网络与信号处理权恢复。只有通过这些检查后才进入最终真实批次。
