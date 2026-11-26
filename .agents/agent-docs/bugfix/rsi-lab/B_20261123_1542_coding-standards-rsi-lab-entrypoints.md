---
title: RSI Lab 模板导入、数据接入与响应解析修复
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
modules: [rsi-lab]
files:
  - plugins/rsi-lab/tools/rsi_lab_core.py
  - plugins/rsi-lab/tools/rsi_lab_dataset.py
  - plugins/rsi-lab/frontend/dist/index.html
  - plugins/rsi-lab/frontend/dist/app.js
  - tests/plugins/rsi_lab/test_rsi_lab.py
  - tests/plugins/rsi_lab/rsi_lab_frontend.cjs
designs: []
design_note: 恢复已有 RSI Lab 入口的行为，验收与范围见本轮编码规范整改要求。
id: B_20261123_1542_coding-standards-rsi-lab-entrypoints
type: B
---

# RSI Lab 模板导入、数据接入与响应解析修复

基线 `6a7e907d` 的三个故障分别发生在模板导入路径校验、数据接入请求生成和前端 API 解析。

- v2 模板的三个片段引用必须以导入文件所在目录为基准。导入校验误用保存草稿流程中的 `target_dir`，使合法引用和越界引用都得到通用错误。改用暂存和发布共用的 `imports` 目录，越界请求在写入前返回 `YAML_PARENT`。
- 自定义适配分支在 Worker 调用前使用未定义的 `references`，作业直接进入失败状态。根据暂存区中实际存在的 Benchmark 注册、SearchQA 数据模块和基线文件生成参考提示，指令中的新增文件位置与接入校验允许的目录一致。请求将 JSON 参数放在「输入数据」章节，回归从该标题定位参数，正文可独立分段。宿主仍负责校验候选并生成预览，沿用[数据集接入验证分工](B_20261118_1732_rsi-lab-dataset-validation-handoff.md)。
- 前端把 JSON 解析失败替换为空对象，HTTP 200 因而被当作成功。API 层现在拒绝这类响应并保留原始异常；已有服务错误码和非 JSON 的 HTTP 错误仍按原入口传递。

## 回归证据

在 `coding-standards` worktree 用原实现运行新增回归，四个模板用例因 `target_dir` 失败，两个自定义适配用例因 `references` 未到达 Worker 边界，前端损坏 JSON 用例因没有拒绝而失败。候选通过对应回归。模板用例经过 API 路由和真实配置解析，核对已保存的文档及三个角色的越界错误。自定义适配用例经过 API 路由、模块加载和请求生成。在子进程启动边界使用替身，核对 Docker 和 Node 查找、原生命令、请求、工件路径及成功和失败状态。候选准备校验由替身记录调用。前端用例运行随插件交付的脚本并模拟响应。自定义数据的真实 WorkSwarm 会话及 Docker 准备未在这组回归中执行。
