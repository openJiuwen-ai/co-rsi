---
id: B_20261118_1732_rsi-lab-dataset-validation-handoff
title: RSI Lab 数据集接入减少环境探测与重复验证
type: B
author: guoyork
author_email: yongkang_guo@pku.edu.cn
modules:
- plugins/rsi-lab
files:
- plugins/rsi-lab/tools/rsi_lab_dataset.py
- plugins/rsi-lab/tools/rsi_lab_dataset_structured.py
- plugins/rsi-lab/frontend/dist/app.js
- tests/plugins/rsi_lab/test_rsi_lab_dataset_validation.py
designs: []
design_note: 校正既有数据集接入任务和宿主 Docker 验证的分工，兼容运行入口。
updated: 2026-11-19
---

# RSI Lab 数据集接入减少环境探测与重复验证

BFCL 单轮工具调用冒烟任务于 16:55 开始，17:21 取消，插件尚未进入验证。会话有 85 次工具调用，第一项文件写入前已有 51 次，后续有多次 Python 路径、依赖、准备命令和 pytest 检查。工作区复制与登记约半秒。任务已生成的适配器及配置符合文件边界。独立复查复制产物和核对差异耗时 0.61 秒，断网 Docker 实验准备耗时 25.48 秒，未调用模型。

接入任务中明确给出可复用的注册、数据与模板路径。Agent 核对少量实际数据并生成文件，插件统一执行预检和准备。修复分支运行层改名后仍调用旧方法的问题，覆盖两种接口。两份源码的相关用例各通过 6 项。已取消的原任务保留，暂存验证结果未应用。尚未以真实 Agent 重跑衡量新指令的耗时。

仅缩短提示后，真实 BFCL 复测在 600 秒时取消，Agent 已调用 49 次工具并下载两份源文件，尚未生成适配器。11 月 18 日版本的 BFCL v4 simple_python 单函数调用小样本使用可复用的结构化调用模板。Agent 将任务需求映射为划分和种子，插件下载题目与答案、按记录 ID 对齐，生成基线、基准及评分配置，并独立执行离线 Docker 准备。特殊评分或划分走原接入流程。

真实 WorkSwarm 重测从提交到可启用用时 69.22 秒，从提交到启用并出现在目录用时 74.77 秒。实际本机 WorkSwarm 插件页面可选择 bfcl_time_check 及 bfcl_time_check/baseline.yaml，优化对象为 Harness。测试在独立工作区启用。另验证了新版组合式配置的本地数据计划、模板解析及单函数评分。两份插件源码的相关用例各通过 7 项。十分钟验收覆盖本次 BFCL 样本。

## 2026-11-19 通用结构化接入

移除上一版的 BFCL 来源和字段特判。快速接入根据文件格式与可访问性选择，读取本地 JSON、JSONL、CSV、TSV 或受支持公开托管的直接下载文件。WorkSwarm 根据字段结构和自然语言需求输出受校验的映射。宿主展开并行数组、关联独立答案，检查公开字段与参考答案边界，固定划分并生成基准和 Harness 模板。可选择文本精确、JSON 精确或单函数调用评分。映射无法通过校验时允许原会话修正一次。需要交互环境、自定义评分或自定义适配器的任务继续使用既有路径。预览、离线 Docker 准备、启用与任务配置目录沿用现有接口。

使用同一个隔离工作区和真实 WorkSwarm Agent 依次接入两个公开数据集。ToolAlpaca 模拟评测原始文件为嵌套 JSON，公开 API 工具说明和任务指令，从每条单工具调用的参考中取得名称作为私有答案，按工具名称精确匹配。4/4/4 样本从提交到可启用 52.91 秒，到启用和目录可用 59.84 秒。BFCL 双文件按 ID 关联，保留函数名和参数匹配，完成一次同会话映射修正后到可启用 105.33 秒，到目录可用 108.84 秒。真实插件新建实验页同时可选两者及对应的 Harness 模板。计时包括 Docker 准备和启用，不包括实际跑分。

两份源码各通过 9 项相关回归。独立检查同时验证了新版组合式平台的两个本地数据计划及既有 SearchQA 计划。
