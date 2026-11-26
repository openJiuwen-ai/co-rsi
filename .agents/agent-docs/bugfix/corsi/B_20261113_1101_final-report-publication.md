---
id: B_20261113_1101_final-report-publication
title: 实验完成标记先于最终用量报告发布导致配对核验失败
type: B
author: longyongliu
author_email: longyongliu@huawei.com
created: '2026-11-13'
updated: '2026-11-13'
modules:
- src/corsi/run
files:
- src/corsi/run/experiment_run.py
- tests/integration/experiments/test_experiment_output.py
designs: [D-20261111-1538-corsi-readable-artifacts, D-20261112-1950-corsi-yaml-native-methods]
---

# 实验完成标记与报告发布顺序

## 现象与根因

SearchQA GEPA 正常完成搜索和最终 Sealed，但后续批次报 Cost-group report is stale or inconsistent，ACE/OPRO 未启动。GEPA 的 logs/last-command.json 在2026-11-13 10:48:59已写completed；队列10:49:43核验失败；reports/report.json和evolution.json于10:49:47才完成最终刷新（Asia/Singapore/Shanghai均UTC+8）。

execute 把最终 summarize 放在 run stage 外部，stage退出即发布completed。监听该标记的队列先读到完整归档，但派生分组报告仍为旧版本。不是Token缺失，也不是算法或评分失败。报告全部发布后，离线重放核验通过：baseline 66622Token/34调用，GEPA403813Token/152调用，分组与总量完全一致；未生成新模型请求。

## 修复与约束

将最终summarize放入run stage、RunSession退出之后。最终报告发布成功才允许completed可见；发布异常由原stage机制写failed，不能触发后续批次。保留配对一致性严格检查，不增加等待秒数、不绕过核验、不调整用量或分数。A/B内核和计量代码未改。

测试从公共CLI运行本地HTTP桩，观察最终报告刷新时的完成标记仍为started；成功后检查completed及分组总量一致；模拟报告发布失败后检查failed。详细环境、结果和复现见C记录第62节。

## 恢复

既有GEPA归档及结果不重跑、不修改。使用稳定发布的既有结果重新执行零模型配对核验，再恢复原队列；后续方法由同步CLI子进程退出后核验，不依赖提前标记。保持本批原live镜像和实验条件。金额未知仍显式保留，不计为零花费；不自动提交/推送。