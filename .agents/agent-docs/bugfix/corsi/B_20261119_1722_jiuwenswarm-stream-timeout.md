---
id: B_20261119_1722_jiuwenswarm-stream-timeout
title: Jiuwen 原生模型隐藏超时提前结束流式调用
type: B
author: longyongliu
author_email: longyongliu@huawei.com
created: '2026-11-19'
updated: '2026-11-19'
designs: []
design_note: 明确的C侧局部修复，不新增公开字段或改变公共内核协议。
modules:
- src/corsi/agents/jiuwenswarm
files:
- src/corsi/agents/jiuwenswarm/runner.py
- tests/agents/jiuwenswarm/test_jiuwenswarm_adapter.py
---

# 现象与根因

20261119-jiuwen-diagnosis 的 repeat-prompt 在候选Validation中出现一次首Token超时。原始chat.error明确记录stage=first_token、timeout=80.0s、chunk_count=0。模型HTTP200后尚未产生用量，原生进程退出；Broker按既有30秒结算宽限等待仍未取得usage，持久化unsettled后清理。只读核对282次执行均已清理，唯一异常调用仍为未知计量。Test32题另行完整完成，不能将该运行整体当成计量完整。

runner将请求超时硬限为90秒，首Token为80秒，空闲为60秒，均独立于公开Target300秒配置；慢推理模型可能提前触发内部限制。请求失败本身不保证产生可恢复的账单usage；旧数据无法由本地证据补齐。

# 修复与边界

模型timeout取当前剩余时间与原生run_timeout的较小值；未显式指定run_timeout时沿用既有原生运行预算max(1, Target timeout-20)。首Token/空闲时限分别为该值的0.9/0.8，不再加90/80/60秒常量上限。外层执行截止时间、Broker结算宽限、计量完整性判断和Gate不变，无自动重试，无A/B修改。

旧未知记录和失败候选不改写。用户明确要求以适配验收为重点继续，使用新目录20261119-jiuwen-joint-completion、新配套镜像，先4/2/4冒烟，再32/16/32联合组4批、batch8；模型引用及Target16384/Worker32768沿用授权。新增两阶段软额度分别20万/130万Token，总150万，与旧已知1646043合计3146043，低于原350万软额度；余量为未知用量和在途调用留出规划缓冲，不宣称未知用量被精确覆盖。实现/超时变化使其成为适配验收补组，不作严格历史效果比较。

# 验证与遗留

离线构建和已安装字节核验通过，镜像及source-manifest位于local_runs/20261119-jiuwen-timeout-images-01。49项测试及19项子测试通过（230.75秒），含原生Broker/Skill真实进程、本地HTTP模拟模型，零付费调用。回归通过生成的model_client_config证明150秒原生预算产生timeout150、首Token135、空闲120，超过旧隐藏上限；同时保留调用时配置冻结与脱敏验证。收据为该目录evidence/timeout-regression.xml。真实两阶段验收进行中，结果续写本记录及local_runs/C_开发与验证记录.md。

旧调用真实Token仍未知；修复防止隐藏短超时，不承诺任何网络失败都能取得provider用量。

2026-11-19 17:57：修复后真实冒烟验收通过。SearchQA 4/2/4、一次尝试，最终Test4/4；累计134018 Token、30次请求，usage_context.incomplete_usage与unknown_call_counts均0。恢复零新增调用；Broker覆盖14次执行，全部cleanup确认且资源404，异常列表为空。收据local_runs/20261119-jiuwen-joint-completion/evidence/smoke-accepted.json。随后联合组32/16/32、batch8、4次尝试已经启动；尚无最终结论，不把启动记作验收通过。终态整理脚本finish_report.py已启动，仅读取本批终态并生成RESULTS.md及final-summary.json，不派发模型调用。
