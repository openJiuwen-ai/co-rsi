---
title: RSI Lab 使用框架编辑范围查询
type: F
modules:
- src/corsi/agents
- src/corsi/run
- plugins/rsi-lab
files:
- src/corsi/run/experiment_scope.py
- src/corsi/run/evolution.py
- plugins/rsi-lab/tools/rsi_lab_core.py
- plugins/rsi-lab/tools/rsi_lab_api.py
- plugins/rsi-lab/frontend/dist/app.js
- tests/plugins/rsi_lab/test_rsi_lab.py
- tests/plugins/rsi_lab/rsi_lab_frontend.cjs
designs: []
design_note: 按用户在任务对话中确认的四步实施方案执行。
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
id: F_20261119_1119_rsi-lab-harness-scope
---

# RSI Lab 使用框架编辑范围查询

RSI Lab 以 CO-RSI 生成 Recipe 时使用的权限为依据，展示模板的路径规则、指令方法的实际指令路径和 AHE 的文件选项。规则的正式契约见 [Experiment 装配规约](../specs/corsi/S_11_recipe-assembly.md#373-组件授权与策略装配)。

本次承接[初次 Scope 交付](F_20261117_2030_rsi-lab-editable-scope.md)，保留模板筛选、固定指令范围和 AHE 文件选择。框架查询替代插件自行推断候选集合及旧版 AHE 的类别门槛。例如受支持的组合可以只选 Skill，完整候选仍由 Target 验证。

## 从模板到 Recipe

目录批量查询模板规则，选中组合后才读取所用种子清单。目录没有遍历每份种子，选择详情以实际匹配的文件为准。配置变更使前一个模板或方法的返回结果失效。迁移模板与初始基线显示各自的冻结评估说明，以删除线标出不可编辑的文件路径，并使用独立评估入口。普通模板临时设为零次时仍显示其规则。未注册文件清单的 Harness 可使用指令方法，AHE 在目录、详情和保存时均报告同一不可用原因。

表单预览和保存使用同一个服务端入口。沿用模板时，生成的 YAML 保存原策略和通配规则。指令方法使用 Target 注册的指令路径。AHE 在后端将用户选中的具体路径转成类别和模块，再核对生成的 YAML 编译结果。保存后的 YAML 展开版本 1 模板的继承关系。版本 2 迁移配置保留方法引用，运行时用它核对来源。

## 决策与验证

浏览器只提交 AHE 文件路径。框架重新检查清单、模块、候选权限和方法约束，因此无需在 Lab 中维护一套 Harness 规则，也无需准备实验来枚举文件。只选 Skill 时，看不到系统 Prompt 的 AHE Filter 接收本次可见范围，完整资源继续由 Target 校验。

离线验证覆盖 JiuwenSwarm Target 与独立的 MiniAgent Worker、自定义指令路径、嵌套 Skill、一级 Skill 通配规则、目录延迟枚举、过期前端响应、越界提交，以及预览、保存与 Recipe 的范围一致性。真实 WorkSwarm 桌面环境和原生模型未在本轮执行。
