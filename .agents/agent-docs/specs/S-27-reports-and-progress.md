---
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
title: 运行报告、发布与进度契约
type: S
id: S-27-reports-and-progress
modules:
- run-views
files:
- src/corsi/views/reporting.py
- src/corsi/views/publication.py
- src/corsi/views/progress.py
- src/corsi/views/comparison.py
- src/corsi/run/terminal_progress.py
---

# 运行报告、发布与进度契约

由 CLI 报告条款迁入，保留原署名；运行视图解释已提交事实，显式刷新只写派生产物。

## 只读报告

`report --output DIR` 展示准备／运行状态、停止原因、版本、尝试、评估引用与指标，以及累计用量。未结束的尝试和失败记录一并保留。已登记但没有正式报告的手动评估显示为 `pending`，不据此推断进程存活。失败计分、覆盖率和提醒分别展示，不为缺失数据推算分数。

读取期间只呈现已提交事实。若末尾存在无法解析的尾行，返回完整前缀并标明不完整及位置；中间损坏或完整记录不符合契约时失败。报告不执行修复。输出 JSON 为对象，终端摘要包含上述结果的可读表示。

运行摘要读取所需的运行身份、预算、终态和评估字段。已提交的调用输入与完整逐题轨迹继续通过归档引用访问，摘要构造仅保留计数、结果与失败标签。

## 实验报告与比较

`report --refresh --output DIR` 刷新单实验派生阅读文件，`report --index --output DIR` 刷新总目录、批次或直接实验目录的导航与比较页。两者只读取已提交事实，不调用模型或执行评分，不修改 `input/`、`run/`，也不改变候选选择。普通 `report --output DIR` 仅读取归档。显式 `report --output DIR --compare BASELINE` 复用相同配对校验，双方归档只读。

summarize 返回 `directory`、`readme`、`summary`、`status`、`reason`、`final_complete`、`metrics`、`usage` 和 `report_error`。index 返回 `directory`、`readme`、`experiments`、`comparisons`、`unreadable` 和 `model_calls=0`；输入为单实验目录时还保留 summarize 字段。机器 JSON 保持兼容，首页和明细路径由返回结果提供。

index 中的错误实验须在导航明示，并使命令返回 1。

实验目录、首页、资源差异、CSV 及配对规则由[运行视图设计](../designs/D-20261109-run-views/design.md)维护。页面从 Archive 派生，不能作为第二份运行事实或 Worker 反馈。

配对核验入口为 [verify_experiment_pair.py](../../../src/corsi/reports/verify_experiment_pair.py)，其输出不改变公共 CLI 的返回契约。

自动对比按同批次、同benchmark分组，基线必须唯一，分别与同组各演进实验配对；复用experiment_comparison的配对输入检查，核验配置、成员、Task配置、初始资源及归档初始快照。要求正常终态、一次所选版本完整Test、可比执行模式（允许独立零演进基线对完整演进）和账本中唯一且一致的实际Task模型身份；否则只显示不可比原因，不计算差值。通过后显示主指标百分点差值，明确为单次观察，不声称稳定收益。迁移不自动算常规演进收益，保留显式source-run核验工具。批次刷新对每个实验只读取一次公开运行报告，阅读页和比较使用同一已提交前缀；不以派生JSON替代Archive，也不改变summarize/index的CLI返回字段。

## 报告发布与完成标记

报告刷新按一次已提交归档读取边界重建页面与结果，读取或发布失败时可显式重试刷新，运行记录保持只读。尾部不完整时仅展示已提交前缀；无法读取时返回 `report_error` 并标明暂无可信最终成绩。历史实验的 `reports/summary.md` 链接由刷新保留并指向当前实验首页。人工维护的 README 保留，生成内容写到受管理的 `EXPERIMENT.md`。

Experiment 的 run/evaluate 在 `RunSession` 关闭且最终派生报告发布之后，才写 `logs/last-command.json` 的 `completed`。发布抛错时该阶段标记 `failed`。阶段标记表示命令阶段结束；调用方仍核对退出码、`report_error` 和需要时的 `final_complete` 来判断是否有可用最终成绩。失败或取消后的报告刷新尽力完成，不能替代原失败。 [发布顺序回归](../../../tests/system_tests/run/experiments/test_experiment_output.py) · [相关设计](../designs/D-20261109-run-views/design.md)

## 运行进度

`run`、`evaluate` 和恢复命令通过只读运行视图获取正式事件、观察事件和实际评测计划。终端在 stderr 显示阶段及评测进度，TTY 就地更新，管道逐行追加。一题的全部计划采样均产生有效评分后计入已评题数。有效零分属于有效评分。有效采样、失败与未处理另计，正式报告沿用同一口径。历史多采样报告缺少逐项身份时，显示可核实的有效采样及失败数。阶段与评测可附带已知轮次、版本、划分及正式提交的成绩和裁决理由。观察缺失时从连续的持久计划与明细重建进度，已提交的报告通过产物引用校验给出正式数量。只读查询不创建文件、不修复归档，也不触发任何模型调用。

RSI Lab 使用共享结构化视图，并在现有详情中呈现已评题数、重复采样数和失败数。阶段卡片保留其算子调用计数。旧运行缺少评测证据时仍可显示原有字段。公开报告保留原命令、旧 `corsi.reports` 及 `corsi.substrate.reporting` 导入。显式 `report --refresh` 和 `report --index` 继续发布派生产物。
