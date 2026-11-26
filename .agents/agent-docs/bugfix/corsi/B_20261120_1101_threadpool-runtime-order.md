---
id: B_20261120_1101_threadpool-runtime-order
title: 线程池枚举顺序造成数值运行身份漂移
type: B
author: longyongliu
author_email: longyongliu@huawei.com
created: '2026-11-20'
updated: '2026-11-20'
designs: []
design_note: 本地交付检视发现的C侧确定性修复，保留运行条件全部字段，不变更schema或放宽身份检查。
modules:
- src/corsi/adapters
files: []
---

# 现象与根因

完整离线回归补齐uv.lock对应SciPy后，AlgoTune Recipe基线和CLI完成后幂等恢复失败，分别报告AlgoTune runtime conditions changed和Scenario configuration changed。保存与重建身份对比证明唯一差异是threadpools列表顺序：同两份NumPy/SciPy OpenBLAS库、版本、路径、架构和线程数完全相同，但枚举顺序互换。原适配器未经排序直接纳入身份，因加载顺序误判运行条件变化；不是计量缺失、权限越界或模型答错。

# 修复决策与边界

仅在C numerical.runtime_identity内按完整条目的sort_keys JSON表示稳定排序。所有线程池及全部字段均保留，不丢弃filepath、版本、线程数或架构，不把真实环境差异视作等价。既有代码摘要及旧运行身份不改写；实现变化后仍遵循原新目录/身份约束，无历史白名单扩展。没有改公共Kernel或Evaluator来绕过失败。

# 验证

新增枚举反转仍同一身份、任一库版本变化仍不同身份的正负向用例，并复测真实失败的Recipe基线和CLI完成后幂等恢复，共5 passed。收据local_runs/20261120-local-delivery/numerical-fix-regression.xml；完整回归的首次失败保留于remaining-progress.jsonl。仅使用本地数值数据，零真实模型调用。
