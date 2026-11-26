---
id: B_20261117_2317_worker-readonly-precedence
title: Worker staging 重叠规则遵守 readonly 优先级
type: B
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
modules:
- src/corsi/adapters/workers
files:
- src/corsi/adapters/workers/workspace/staging.py
- tests/adapters/workers/workspace/test_worker_scope_permissions.py
designs: []
design_note: 按用户本次明确确认的 Scope 优先级修复，没有独立 D；现行契约为 S_03。
---

# Worker staging 重叠规则遵守 readonly 优先级

Worker 原型暂存入口曾允许同时匹配 editable 与 observable 的文件被修改并写回。本次仅修复这个权限行为差异，独立于 [术语迁移](../../features/F_20261117_2201_terminology-migration.md)；新名称与当前契约见 [S_03](../../specs/corsi/S_03_surface-permissions.md)。

## 现象与根因

在 `ea3abfb7` 上，将同一文件同时声明为 editable 与 observable，并由受管 Worker 回调修改它，旧 `edit_existing` 返回该文件为合法变更且原文件发生写回。期望 readonly 高于 editable，原文件应保持不变。

根因是暂存入口的 editable 集合只扣除了 protected，没有扣除 observable。ScopeGuard 本身已经遵守保护优先级、禁止读取和默认拒绝，本次不将其既有行为误记为新增修复。

## 修复决策与边界

暂存可写集合改为 `selected(editable) - selected(no_access) - selected(readonly)`；可见集合继续排除 no_access，未匹配文件不提供给回调。修改只读文件时，写回审计拒绝结果，原文件不变。

权限检查留在底座，Filter 不承担强制授权。仍沿用暂存与导入审计；这不是宿主 OS 沙箱，也不增加新的隔离后端或运行时模块。

## 独立回归证据

使用主检出的 Python 3.13，在临时目录分别加载未修改的 `ea3abfb7` 与 worktree。基线最小复现确认了非法只读写回；新实现执行 `PYTHONPATH=src:. python -m pytest tests/test_worker_scope_permissions.py -q`，完整结束，2 passed。

两项测试分别覆盖重叠规则和默认隐藏，以及越权修改拒绝、原文件不变；no_access 规则还包含不属于现有文件集合的合法路径。该行为也包含于最终模块回归的 1676 passed 中。基线复现日志为 `/tmp/corsi-worker-permission-baseline.log`，定向结果为 `/tmp/corsi-worker-permission.log`。

## 同步与遗留

权限修复已独立提交为 `47574bc7`，保留原术语并包含两项行为测试；该独立提交的临时源码副本执行两项测试均通过。后续术语迁移提交再更新字段和测试名称，权限行为不再次改变。

S_03 已同步 staging 优先级，术语迁移记录引用本记录，不重复维护权限根因。没有扩大权限策略；`process` 后端的可信执行与宿主访问边界保持既有约定，容器和真实模型未在本次权限对照中验证。
