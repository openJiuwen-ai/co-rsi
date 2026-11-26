---
id: B_20261123_1936_werewolf-reasoning-output-budget
title: 狼人杀推理模型输出额度截断与冻结运行入口修复
type: B
author: guoyork
author_email: yongkang_guo@pku.edu.cn
modules: [examples/werewolf_arena]
files: [examples/werewolf_arena/players.py, examples/werewolf_arena/optimize.py, examples/werewolf_arena/cli.py, examples/werewolf_arena/start.ps1, examples/werewolf_arena/run-experiment.ps1, tests/integration/test_werewolf_arena.py]
designs: [D-20261123-1607-werewolf-harness]
created: 2026-11-23
updated: 2026-11-23
---

# 狼人杀推理模型输出额度截断与冻结运行入口修复

## 现象与真实证据

用户要求先跑一轮真实E2E、发现异常修复，再运行正式10轮。原配置玩家max_tokens=2048，真实DeepSeek-V4.1-Flash-1017的一次Mini决策报length：output_tokens=2048、reasoning_tokens=1988，最终动作JSON未完成。证据为logs/werewolf-e2e-20261123-1927/run/warmup/game-0000/seat-5/audit-0001.json。该测试已停止，容器exited、Pid=0、退出143，不能将其中的故障回退成绩当作修复后成绩。

首次冻结启动另有两个入口问题：未复制examples/__init__.py，导入被其他已安装examples包遮蔽；模型文件已随分支迁到根local_runs，而旧CO-RSI路径为目录。1925、1926两次容器都在模型派发前退出，没有业务评测结果。

## 根因与修复

短JSON动作不代表推理模型只需要很少输出额度；reasoning同样占用max_tokens。提高玩家上限，并按用户明确指示把玩家与优化器统一为32000，保留120秒决策、每席1800秒优化等独立墙钟限时。output_limit读取CORSI_WEREWOLF_PLAYER_MAX_TOKENS和CORSI_WEREWOLF_OPTIMIZER_MAX_TOKENS，验证正整数，并把实际值写入config.json。没有关闭模型推理，也不把32000称为已核实的provider最大上限。

新增run-experiment.ps1，冻结src、library、config、examples父包和场景至独立Linux卷，再启动真实运行；固定镜像ID和新输出目录。ModelEnv必须是现存文件，CLI也拒绝目录。模型内容不写入运行配置或浏览器。

## 验证范围与当前运行

输出配置、候选实际生效和候选交付三项定向行为测试通过；用户随后指定32000，最终源文件与新运行config.json均已核对为32000。

corsi-werewolf-e2e-20261123-1936为修复后新运行：1优化轮、正式每版本8局、8局热身、两类输出32000、决策120秒、优化每席1800秒、单局3600秒，冻结镜像和源码。当前仍在真实E2E，尚未取得完整一轮通过结论，不启动正式10轮。最终进度、异常和通过情况按实际报告续记。

未把旧运行的已完成调用、不同参数成绩或未完成对局拼接进新运行。

## 后续真实端到端检查（20:22）

1936运行另发现模型使用弯引号作为JSON结束定界符；1945修复运行完成一局原生8人游戏，29次决策、零故障，好人胜。1958并发运行发现Jiuwen源码预检10秒过短及模型可选记忆包络缺括号等异常，均停止并确认容器退出后修复。源码预检上限调整45秒，总决策仍受120秒限制；Node进程启动上限10秒，VM函数限制仍100ms。

解析首先严格读取JSON；仅在失败时修复引号定界符、补一个明确缺失的外层括号。完整action中误嵌套的memory提升为同级。仅可选memory损坏时，只保留能逐字段严格解码的完整action，丢弃新记忆并保留旧记忆；不推测缺失动作。修复类型写入审计，原始响应仅保存在单次原生审计中。

最终24项离线回归通过；5条真实格式异常响应均可按上述边界恢复。新增有界比赛/优化并发、失败时等待同批调用清理。训练历史复用逐步重放当前裁判并核对初始产品、后端与零故障，不复用评分。

新运行corsi-werewolf-e2e-20261123-2022已进入Jiuwen/Mini两个证据方向的真实优化阶段，资源8 CPU/10 GiB，两类并发各2。使用1945已完成原生游戏作为训练历史，其终局通过当前规则重放验证。正式每版本8局重新运行。完整一轮及正式10轮均尚未取得结果。

20:26补充：2022运行进入真实优化后，Jiuwen触发未开放的tool_search，失败前原生read_file已成功读取产品和历史；另一方向尝试把目录当文件读取。已停止2022容器并确认exited/Pid=0。优化资源关闭progressive_tool_enabled/progressive_tool_optimize，任务明确三个直接文件工具、完整文件路径及write_file交付方式。真实原生进程配本地模型替身再次验证双方均3次请求完成读写，且无probe候选仍被拒绝。新外部模型运行为corsi-werewolf-e2e-20261123-2026，完整一轮仍待验证；此项工具验证不替代真实优化通过结论。

20:34补充：2026运行两个证据优化方向均在读取历史后耗尽32000输出额度，无答案/工具调用，未取得候选。该运行已停止且确认Pid=0。没有进一步提高额度或关闭推理；对优化训练投影移除重复view及决策调用审计，保留全部游戏事件、动作、身份和胜负，原始档案不变；任务要求首次仅实现一个小改进后立即probe。新增投影保真回归，25项测试通过。当前真实运行corsi-werewolf-e2e-20261123-2034；完整一轮与正式10轮仍未完成。
