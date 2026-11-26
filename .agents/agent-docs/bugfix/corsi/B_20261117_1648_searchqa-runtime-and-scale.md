---
id: B_20261117_1648_searchqa-runtime-and-scale
title: SearchQA 算子运行兼容性与完整题池
type: B
author: guoyork
author_email: yongkang_guo@pku.edu.cn
modules:
- src/corsi
files:
- library/operators/optimize/llm_patch_mutator.py
- library/orchestrators/ace/orchestrator.py
- library/orchestrators/ahe/orchestrator.py
- library/orchestrators/gepa/config.py
- src/corsi/run/experiment.py
- src/corsi/run/native_methods.py
designs: []
design_note: 将已确认的算子兼容性与完整题池配置迁移到当前 GitCode 的编排结构。
---

# SearchQA 算子运行兼容性与完整题池

ACE 反思重试保留原题评分身份，另外记录公共执行输入摘要。AHE 从编排运行时取得归档运行 ID，并传给隔离变异。文件变异算子兼容原生模型字典响应，并拒绝错误响应。

固定来源的官方数据适配器支持三个角色同时指定 all。AIME Train 来自 2025，Gate 与 Sealed 对 2026 题池做互斥分区。SearchQA 四个完整题池模板默认三轮，无 Token 上限。GEPA 的一轮仍按其算法抽取 Train 小批次。ACE 的一次学习步骤可以包含反思重试。原有小样本对照使用各自的匹配题量。
