---
id: D-20261119-1507-neutral-runtime-names
title: 实验运行代码按职责命名并兼容历史配置
slug: neutral-runtime-names
status: superseded
stage: archive
author: longyongliu
author_email: longyongliu@huawei.com
reviewers: []
approved-date: '2026-11-19'
created: '2026-11-19'
updated: '2026-11-23'
domain: harness
modules:
- src/corsi/run
- src/corsi/agents
- src/corsi/adapters
- src/corsi/migration
tags:
- naming
- compatibility
- evolution
scope: 内部FlashRSI命名迁移、配置兼容、测试工具与冻结运行边界
related:
- D-20261117-1140-corsi-flashrsi-miniagent-alignment
- D-20261105-1541-recipe-assembly
- D-20261105-1420-kernel-runtime
type: D
files: []
archived-date: '2026-11-23'
---

# 实验运行代码按职责命名并兼容历史配置

> 2026-11-23 维护位置调整。整理前阶段为 active，状态为 in-development。归档保留原方案和当时的评审依据。

- 按职责命名、窄范围兼容与冻结身份。[历史名称、冻结配置与恢复](../../active/D-20261105-1541-recipe-assembly/design.md#历史名称冻结配置与恢复)
- 旧运行身份与恢复义务。[中断恢复与记录迁移](../../active/D-20261105-1420-kernel-runtime/design.md#中断恢复与记录迁移)

## 1. 定位、依据与范围

用户要求去除v1_mvp内部文件中的flashrsi命名，名称由开发方确定；随后明确同意先形成精简设计，并于2026-11-19确认本方案进入实施。本文独立处理命名迁移，不替代既有算法对齐、隔离、评分或资源权限设计。

已核对本地HEAD 3f92457及当前工作区：四个生产Python文件、一个含五份资源文件的profile目录、五个测试文件、两份旧配置及一个工具的路径包含flashrsi；Worker装配、Bootstrap、网关导入、Prompt摘要和runtime_identity实际引用这些路径。它们不是无调用者的废弃文件。数据来源flashrsi_fixed_v1、评分grader_id及FlashRSI源码对照路径具有出处语义，不能当作内部前缀批量删除。

远端corsi/co-rsi-architecture已前进到2ab8b2f，包含AgentTarget及Jiuwen后端目录重构；本方案命名实施需在其实际布局上复核消费者，不能把旧Jiuwen Target实现重新复制回来。本地另有诊断与产物归档/报告改动，保留原文件、作者及验证边界，不归入本次命名实现。设计阶段不合并、提交或改写这些代码。

## 2. 目标与约束

生产文件、资源目录、主要类名和新装配出的内部标识表达职责；行为仍由现有Runner、Broker、Scope、快照、评分和编排实现。请求内容、模型配置、工具权限、输出提取、计量和算法参数保持原语义。

保留真实FlashRSI来源、版权NOTICE、源码版本、上游对照参数、数据/评分协议标识以及历史记录。旧设计/F/B、local_runs、数据缓存、uv.lock及正在运行的冻结镜像不做全量替换。无付费实验、格式化、静态检查、提交或推送的新增授权。

## 3. 名称映射

以下路径除特别标明外，相对src/corsi；正式实施以已整合版本的实际调用链为准。

| 当前名称 | 拟采用名称 | 职责 |
| --- | --- | --- |
| adapters/flashrsi_worker_client.py | adapters/evolution_worker_client.py | 演进文本/Agent Worker客户端 |
| FlashRSITextClient / FlashRSIAgentClient | EvolutionTextClient / EvolutionAgentClient | 两种Worker角色 |
| adapters/workers/flashrsi_container.py | adapters/workers/miniagent_worker_entry.py | MiniAgent Worker容器入口 |
| adapters/workers/flashrsi_instructions.py | adapters/workers/evolution_instructions.py | ask/edit角色指令 |
| adapters/operators/_flashrsi_prompts.py | adapters/operators/_instruction_prompts.py | 指令提案模板与回复解析 |
| agents/miniagent/profiles/flashrsi_searchqa/ | agents/miniagent/profiles/benchmark_runtime/ | 任务/Worker使用的工具、模型网关及编辑支持 |
| flashrsi-miniagent | miniagent-worker | 新Worker资源选择标识 |
| flashrsi-searchqa-initial / flashrsi-searchqa-evolution | benchmark-initial / benchmark-evolution | 新MiniAgent资源profile选择标识 |
| flashrsi_gepa / flashrsi_opro / flashrsi_ahe | benchmark_gepa / benchmark_opro / benchmark_ahe | C专用编排注册标识 |
| register_flashrsi_entries | register_benchmark_entries | C扩展注册入口 |

benchmark_runtime保留现有五个文件的职责名，不因目录改名改变其资源内容或工具描述。角色指令中的平台自称改为CO-RSI，出处说明仍写FlashRSI。

配套路径相对v1_mvp：

| 当前路径 | 拟采用路径 |
| --- | --- |
| tests/test_flashrsi_worker_client.py | tests/test_evolution_worker_client.py |
| tests/test_flashrsi_orchestration.py | tests/test_benchmark_orchestration.py |
| tests/test_flashrsi_configuration.py | tests/test_benchmark_configuration.py |
| tests/integration/test_flashrsi_worker_broker.py | tests/integration/test_evolution_worker_broker.py |
| tests/integration/test_flashrsi_baseline.py | tests/integration/test_reference_baseline.py |
| tools/verify_flashrsi_baseline.py | tools/verify_reference_baseline.py |
| experiments/_legacy/flashrsi.yaml | experiments/_legacy/reference-baseline.yaml |
| tests/fixtures/native-baseline/_base/flashrsi.yaml | tests/fixtures/native-baseline/_base/reference-baseline.yaml |

工具仍保留--flashrsi参数，因为它指向真实上游仓库；本次不另造等价参数。旧YAML路径不保留同名实体文件，也不通过通用文件读取器静默猜测不存在的extends；受跟踪调用方与fixture同步更新。外部脚本使用这些旧文件路径时须按README映射更新，原冻结输入仍由原环境读取。

## 4. 调用链和兼容策略

新配置经C装配选择EvolutionTextClient或EvolutionAgentClient；Agent客户端通过既有Broker启动miniagent_worker_entry，使用evolution_instructions和benchmark_runtime。指令提案方法导入_instruction_prompts。现有快照与Task/Worker职责不变。

1. 新装配写规范名称；旧Worker资源profile、编排名和注册函数作为明确的兼容别名继续接收，别名必须选择同一受限实现。旧配置与新字段/名称发生歧义时明确拒绝。
2. 旧module/class引用仅在C装配/参考解析边界显式映射，不新增保留flashrsi文件名的空壳模块、不引入全局sys.modules魔法。裸Python脚本中的旧import及旧工具路径须更新；文档说明此迁移范围，不宣称任意旧脚本无修改兼容。
3. 原始YAML、Archive、runtime记录键、grader_id和已有SHA不批量替换。历史记录读取继续兼容原键；新运行的C内部编排记录使用规范标识。不能把来源、用户文字或候选文件中的flashrsi当作待替换字符串。
4. runtime_identity继续摘要实际模块、Bootstrap、资源及依赖。路径变动后新运行生成新身份；不得剔除文件、复用旧SHA或关闭校验来制造兼容。旧冻结运行只能使用匹配的原镜像恢复；新代码遇到不匹配身份应按现有机制拒绝，不能自动升级。
5. 活跃实验已经使用已安装的冻结镜像及快照，重命名宿主源码不得热更新镜像/tag、覆盖local_runs配置、重跑或取消实验。开发验证使用独立镜像和临时目录。

## 5. 取舍与实施边界

仅改四个文件会留下profile目录、注册及测试命名的不一致，故选择覆盖相关内部名称并保留窄兼容入口。全局替换flashrsi则会损坏真实数据出处和冻结协议，故拒绝。

本次不搬迁Worker职责到新执行内核，不更换上游MiniAgent工具，也不借命名清理删除_legacy目录。实施若发现不能在C侧保留既定旧配置义务，须先报告具体差异并修订方案，不能自行改A/B公共契约。

开发顺序：固定候选及其他窗口改动；复核远端布局；移动文件并同步导入、字符串路径和打包；更新配置选择及兼容映射；补回归并验证wheel；更新README和当前S11/S15及F记录。历史设计名称及标识不改。

## 6. 验收标准

- 受管生产代码、内部profile目录及列出的测试/工具/模板路径不再带flashrsi；余留字符串逐项归为出处、协议、历史兼容或受保护历史资产，不能仅以搜索零命中验收。
- 新旧未冻结配置编译到相同资源字节、工具集合、权限、预算和评分器；新配置生成规范Worker和编排引用。旧配置兼容不能扩大权限。
- 实际文本Worker、Agent ask/edit、容器Bootstrap、流式网关、原生工具读取及AHE/GEPA/OPRO调用链通过离线行为回归。仅import成功不算完成。
- 构建wheel后在无源码挂载的Linux独立镜像验证资源打包和入口；旧名字实体文件不能因遗漏打包继续残留。
- 原冻结报告可读；相同原环境的恢复入口保持原样；新身份与旧冻结身份混用应明确拒绝。用负例验证，不新增付费调用。
- 活跃实验镜像ID及其冻结配置哈希在重命名前后保持一致；其他窗口代码不被还原或覆盖。
- 不运行格式化或静态检查；不打印、修改或提交根.env；不自动提交或推送。

## 7. 评审与待确认

2026-11-19：用户已明确同意进入精简设计。上表的新命名、配置别名及外部旧import/文件路径迁移策略尚未批准，reviewers保持空列表。确认本方案后进入jw-dev；实际执行、结果和偏差写入F记录，不回填为已验证事实。

2026-11-19确认：用户明确回复“确认方案，进入实施”，批准第3至6节的命名、兼容和验收方案。设计转active/in-development；前文待确认表述保留为成稿时记录。
