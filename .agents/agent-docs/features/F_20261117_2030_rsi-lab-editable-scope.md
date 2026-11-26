---
id: F_20261117_2030_rsi-lab-editable-scope
title: RSI Lab 选择优化对象和 AHE 编辑范围
type: F
author: guoyork
author_email: yongkang_guo@pku.edu.cn
modules:
- plugins/rsi-lab
files:
- plugins/rsi-lab/frontend/dist/index.html
- plugins/rsi-lab/frontend/dist/app.js
- plugins/rsi-lab/frontend/dist/styles.css
- plugins/rsi-lab/tools/rsi_lab_core.py
designs: [D-20261117-2021-rsi-lab-editable-scope]
---

# RSI Lab 选择优化对象和 AHE 编辑范围

按场景和优化对象筛选任务模板，再按任务的声明筛选方法。AHE 可以收窄到声明内的具体文件，旧版 AHE 需要保留工具、代码或配置中的至少一个文件。指令方法固定范围。现有通用场景无 Artifact 路由时呈现空状态。

已定向验证模板筛选和方法隐藏、AHE 与指令法的不同交互、两个编排版本的配置编译、受保护路径拒绝以及完整范围传递。高级 YAML 校验返回实际编译范围。

后续[框架 Scope 查询交付](F_20261119_1119_rsi-lab-harness-scope.md#从模板到-recipe)替代了 Lab 本地推断方法可用性和 AHE 文件类别的方式。场景与模板筛选、指令方法固定范围、AHE 选择具体文件的交互继续沿用。是否允许仅选 Skill 或其他组合，由框架按实际清单和方法规则判断。现行规则见 [RSI Lab S_02](../specs/rsi-lab/S_02_harness-base.md)。
