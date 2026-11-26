---
id: F_20261117_1945_rsi-lab-yaml-editor
title: 新建实验的高级 YAML 编辑器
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
designs: [D-20261117-1936-rsi-lab-yaml-editor]
---

# 新建实验的高级 YAML 编辑器

「只生成配置」左侧打开由当前表单生成的 YAML 草稿。校验由平台 Python 环境执行，应用后生成和运行共用编辑后的原文。开始真实运行继续使用原确认流程。

验证覆盖当前和新版 CO-RSI 配置结构、草稿不写实验、语法与字段校验、禁止凭证和越界继承、保留原文及模板、无权覆盖检查，以及表单切换和提交数据。已部署到本机插件。

复查后将初始草稿改为展开所选模板的继承字段，并应用表单覆盖。配置引用文件的相对路径以生成位置计算，自动派生的算子由平台规则装配。切换任务或方法模板会读取对应草稿。两个编排结构的标准模板及四种方法都通过展开前后有效配置相等的验证。
