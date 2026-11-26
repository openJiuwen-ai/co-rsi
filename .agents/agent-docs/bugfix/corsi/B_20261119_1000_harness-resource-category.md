---
id: B_20261119_1000_harness-resource-category
title: Harness 资源类别授权校验
type: B
modules:
- src/corsi/agents
files:
- src/corsi/agents/components.py
- tests/adapters/targets/harness/test_harness_agent_target.py
- tests/run/test_yaml_resources.py
designs: []
design_note: 用户确认按后端注册的同名类别核验显式声明。
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
---

# Harness 资源类别授权校验

## 现象与根因

JiuwenSwarm 实验可将 `prompts/system.md` 声明为 `skill`，随后在选择 Skill 时获得系统提示词的编辑权限。`backend_rules()` 将各类别的路径合并后再检查覆盖关系，丢失了路径与类别的绑定。

## 修复与回归

显式声明逐类与后端的同名类别比较。Experiment 计划接受 `skill: [skills/strict_output/SKILL.md]`，拒绝 Prompt 与 Skill 互换及未注册类别，诊断包含类别和路径。文件分组继续使用 `evolution.modules`。规则见 [S_15](../../specs/corsi/S_15_agent-components.md#接入不变量)。

Experiment 计划回归在修复前复现了三个错误接受的组合，修复后均通过。另验证 `components_file` 可缩小已注册类别的路径范围。
