---
id: D-20261125-1923-corsi-run-views
title: CO-RSI 运行视图与终端进度
type: D
slug: corsi-run-views
status: in-development
stage: active
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
reviewers: []
created: '2026-11-25'
updated: '2026-11-25'
domain: tooling
modules: [src/corsi/views, src/corsi/run, plugins/rsi-lab]
related: [D-20261109-1053-corsi-readable-experiments]
files: []
---

# CO-RSI 运行视图与终端进度

实施任务交接明确授权本方案。本文记录交接中的方案范围，接续实验阅读层设计的终端进度章节。

由 `corsi.views` 在消费方进程内解释运行归档，CLI 与 RSI Lab 使用同一结构化信息，自行渲染。归档与已校验引用决定正式结果，RunEvents 的观察游标提供执行过程，丢失过程事件后从持久 plan、item 和 report 恢复可核实的题量。实际评测计划决定题数和采样数。题目完成全部有效评分后计入已评题数，有效采样与失败分别统计。终端展示当前实际执行阶段及可确认的轮次、版本、划分、成绩与裁决理由，TTY 原地更新，管道追加，JSON 结果单独输出到 stdout，详细诊断保存在运行日志。

保留原报告入口、导入、部署方式与 RSI Lab 详情字段。题量属于评测，不改变算子调用计数。兼容历史归档，读取不得写运行事实。验收覆盖配置、Recipe、显式评测及恢复，以可控慢替身在 3/8 中断再恢复，核对两端计数及归档。用相同详情 API 数据比较已发布前端布局和关键字段。
