---
id: F_20261109_1928_server-handoff
title: RSI 对比实验迁移交接与历史证据归档
type: F
author: gxh_1995
author_email: aldPqlD8pFlEMl6X.gxh_1995@noreply.gitcode.com
date: 2026-11-09
modules:
  - RSI/comparison_experiments
files:
  - HANDOFF.md
  - RSI/comparison_experiments/README.md
  - RSI/comparison_experiments/results/handoff-2026-11-09/manifest.json
designs: []
design_note: 用户要求迁移现有工作、清理并提交远程；不改变演进机制，没有独立设计。
---

# RSI 对比实验迁移交接与历史证据归档

用户将转到服务器继续工作，需要可恢复的依赖、明确的实验边界，以及无需原会话上下文的交接入口。当时的交接入口为 `HANDOFF.md`，可从研究归档或历史提交 `da8610ea` 查阅。详细指标见该快照中的原始结果。

实际决策：普通 merge 保留远程新增 CO-RSI MVP 与本地对比实验两条提交历史；原样纳入用户已暂存的 Harness 调研。只删除结束/中止实验的可再生环境与字节码，约 1008 MiB；保留本机原始日志，另将历史证据压缩提交，附逐文件哈希。IDE 配置仅忽略，不删除。适配器与两个上游源码均未因迁移修改。

未采用直接复制工作目录：Mac Python 环境与绝对路径无法作为 Linux 可运行工作区；同时携带 Git 内部目录和重复依赖会增大传输。也未只交一份结果摘要：它不足以核查原生 debugger、核对反馈和失败成本。采用“锁定上游 + 新建工作区 + 离线结果 + 原始证据归档”，排除凭据、符号链接及 Git 内部目录，明确归档不可直接续跑。

2026 年 11 月 9 日在 macOS 上完成离线交接验证。论文变更检查 4 项、代码 Harness 适配检查 7 项、QA 适配检查 6 项，合计 17 项通过。固定 QA 样本在新临时目录中完成准备，期间模型调用和数据下载均为 0。另核验了 10 个证据归档和其中 7,474 个文件，归档及文件的 SHA-256 均匹配。

遗留：服务器凭据及依赖需独立配置；下一轮应优先处理 QA 原始 JSON 传输与评分答案的诊断歧义、初版满分导致无区分度、正式等预算与多次重复协议。CO-RSI MVP 的历史运行只见远程文档，未取得其被忽略的 local_runs 原始证据。相关限制和启动命令见交接入口。
