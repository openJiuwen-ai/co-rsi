---
id: B_20261118_0938_paper-terminology-integration
title: 论文优化场景适配框架术语迁移
type: B
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
modules:
- library/operators
- src/corsi/adapters/benchmarks/paper
files:
- src/corsi/adapters/benchmarks/paper/benchmark.py
- library/operators/optimize/paper.py
- library/operators/gate/paper.py
designs: []
design_note: rebase 后对既有术语兼容契约的集成修复，无新增设计。
---

# 论文优化场景适配框架术语迁移

推送前回归发现上游新增论文场景与本地术语迁移组合后失败，涉及验证器配置查找和优化方法派发。

## 根因与修复

框架 Task 将 gate/sealed 归一化为 val/test，但场景 Judge 配置仍使用旧键。适配器将规范数据集映射到现有 Judge 配置和缓存角色，保留已有任务 ID、配置字段及缓存身份。Paper Gate 接受 val，同时兼容 gate。

PaperSectionMutator 重写旧 mutate 并调用父类 mutate，兼容桥接回调自身 optimize，形成递归。改为直接实现 optimize 并调用父类 optimize，旧 mutate 入口继续使用框架兼容桥接。

## 验证范围

使用既有论文场景回归覆盖评分、权限、优化、Gate、完整一轮演进和恢复；测试中的阶段与评估 ID 断言按当前契约更新。推送前执行结果在会话交付中报告。未调用真实模型或运行完整项目测试。
