---
id: B_20261124_1533_jiuwen-image-import-cache
title: Jiuwen逐题冷启动的镜像运行缓存与历史Broker状态隔离
type: B
author: longyongliu
author_email: longyongliu@huawei.com
created: '2026-11-24'
updated: '2026-11-24'
designs: []
design_note: 用户要求定位运行过慢并修复后继续；仅镜像部署缓存及本地批次配置修复，不改变公开接口、数据结构、执行内核或模型能力，无独立设计。
modules:
- containers/agents
- local_runs/20261124-jiuwen-import-cache
- local_runs/20261123-jiuwen-remaining-smoke-r2
files:
- containers/agents/Dockerfile
- local_runs/20261124-jiuwen-import-cache/validate.py
- local_runs/20261124-jiuwen-import-cache/verify_cache.py
- local_runs/20261123-jiuwen-remaining-smoke-r2/resume_formal_opro_cache.py
- local_runs/20261123-jiuwen-remaining-smoke-r2/continue_frozen_transfers.py
---

## 现象与定位

两组正式 OPRO 每个 Task 的 Broker 生命周期约32秒，HTTP累计约2.4秒，未出现HTTP错误或未知用量。不能据此将剩余时间全部归因于Broker。
无外网、无凭据、无Docker socket的固定响应原生执行复现18.9～20.3秒；单独完整环境校验约4秒。导入计时显示SDK及原生运行依赖冷启动是主要开销之一。
Broker同时反复读取3961条约375674263字节历史执行状态，单轮只读计时0.516秒；该负载确实存在，但未证明其独自造成约30秒额外耗时。

## 修复决策

Jiuwen镜像构建时生成CPython checked-hash运行缓存，使用独立 `/opt/corsi-python-cache`，运行仍保留 `-B`。不更改锁定源码、依赖锁、逐题隔离、Prompt/Skill校验、超时、评分与计量。缓存属于部署资产，不作为环境验证的替代。
首版将缓存放进上游源码，遭agent-protocol未跟踪文件校验拒绝；该失败候选未用于真实实验。修正版外置缓存后完整环境检查通过。缓存构建排除上游tests/examples/docs/.git，保留原生运行代码，避免无关示例的既存语法错误。
新正式运行使用独立Broker状态卷，复用原runs卷以保留资源和观察路径；旧Broker停止，3961条状态全部确认清理，原卷完整保留。公共expire实现不变，跨批次持续复用状态卷的扫描复杂度仍是已知限制。

## 验证证据

`local_runs/20261124-jiuwen-import-cache/verification.json`：新旧42871个Python文件摘要完全一致，SHA256为7bebb84a14cb62f7255fe67284266b7e14148e7efc85e62c136632c616cb5ef5；独立环境完整校验通过，36614个checked-hash缓存。
新镜像 `corsi-current:20261124-jiuwen-import-cache-v2`，ID sha256:c5936d70332fb1ea5ac9b6828505e50014b5c259b7b479fc924242e0d73a2b41。
三次独立只读容器的同一原生任务分别11.514/11.288/11.285秒，固定输出42、每次1次本地模拟请求、付费调用0。相比冷启动18.895秒约减少40%；不是整批正式实验的加速承诺。
原生Skill读取/外部路径/路径穿越/符号链接拒绝/关闭全部Skill，以及Task字段、剩余deadline和Profile身份回归共9项通过，57.46秒，付费调用0。
`pause-evidence.json`记录两组SIGINT暂停、已知用量完整及受管资源清理。旧取消记录不可改写为完整结果。

## 后续与限制

恢复原32/16/32、OPRO4轮×4候选、全Train32参数，不调整算法或换常驻Agent。新部署身份使用新运行目录；已有成功来源和冻结资源继续复用，不重跑全部方法。
已恢复两组原规模OPRO，记录位于formal-opro-import-cache-plan.json，独立项目corsi-jiuwen-cache-r5-20261124，复用原runs卷并使用新broker-state/auth卷；Task与控制端均固定缓存镜像。后续迁移等待器仅在来源验收完成后继续，OPRO迁移沿用其来源Task镜像，其余已验收来源继续原镜像。
正式路径首批每组5个已结束Task：均值25.663/25.582秒，HTTP均值2.510/2.076秒，20次HTTP无错误、未知用量0。相对此前约32秒每题实际减少约20%，不是原生局部耗时约40%的等比例整批加速。
Broker早期CPU实测13.22%，此前82.86%；该短时读数不代表长期CPU上限。独立卷避免扫描旧3961条历史，未来本卷增长后的线性扫描仍保留。
stderr中的observation sink unavailable在旧r4已有32次，新r5早期6次，并非本次缓存变更新引入；当前事件文件持续增加，observability/status.json dropped=0、losses=[]，实时副本同步无错误，正式评分持续推进。它仍是观察通道的既存诊断提示，不能据此宣称所有观察事件绝无遗漏。
Task仍包含Docker创建/回收、完整环境校验和SDK执行，因此不能宣称每题缩至HTTP时间或代码无缺陷。
未提交或推送；根README和.env不修改。
