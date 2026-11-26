---
id: B_20261126_1821_qa_jsonl_record_boundaries
title: 自备问答 JSONL 的记录边界
type: B
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
modules:
- src/corsi/adapters/benchmarks
files:
- src/corsi/adapters/benchmarks/searchqa
- src/corsi/adapters/benchmarks/hotpotqa
- src/corsi/adapters/benchmarks/nq
- src/corsi/adapters/benchmarks/triviaqa
- src/corsi/adapters/benchmarks/musique
- tests/integration/experiments/test_user_qa_inputs.py
designs: []
design_note: 本次返修落实已确认的自备数据顺序及题面保留契约。
---

# 自备问答 JSONL 的记录边界

自备 QA 的 JSONL 以 LF 或 CRLF 分隔记录。题面中合法的 Unicode 分隔字符属于 JSON 字符串，解码后随任务原样交给 Target。[问答数据契约](../../specs/corsi/S_15_agent-components.md#8-自备问答数据)

## 故障与修复

MuSiQue 上下文含有 `A\u2028B` 时，`str.splitlines()` 将合法的 JSON 字符串拆成两行。输入包含原字符时，公开 `corsi prepare` 在读取数据时失败。输入使用 JSON 转义时，准备阶段会把该字符写回 UTF-8 正文，随后 `corsi evaluate --resume` 在验证准备产物时失败。两种情况均报告 `Unterminated string`。

各数据集在本目录以同一套 LF 分行规则读取输入和校验准备产物。任务加载将已验证的记录编码为 ASCII 转义 JSONL，再经临时私有文件交给现有参考答案实现。这样可以沿用基类的答案隔离与任务校验，保留 UTF-8 准备文件及原摘要，并保持 SkillOpt SearchQA 的历史实现身份。

## 首次修复证据与恢复范围

- 返修前，公开 CLI 的原字符与转义用例均失败。返修后，两个用例都验证本地 HTTP 模型替身按文件顺序收到含 U+2028 的完整第一题和普通第二题。评分、私有答案隔离、清单成员和无重放恢复一并通过。[公开入口回归](../../../../tests/integration/experiments/test_user_qa_inputs.py)
- 相关源码行为测试 38 项通过。使用 `uv build --offline` 构建 wheel，在按 `uv.lock` 装好依赖的仓外环境运行七项打包测试并通过，包括五个 Benchmark 的注册、来源资源和准备入口。wheel SHA-256 为 `5e2c406fee3adacca9cb3e0a14b4a72443fd970c0cb52832488cf0e5cdc8e9b2`。
- 使用 `9084a0fa` 的源码和本地题库夹具经公开 CLI 创建 SkillOpt SearchQA 归档，再用返修后的已安装 wheel 恢复。成绩一致，模型请求总数仍为一次，`run/archive.jsonl` 字节一致。共享参考答案与 SkillOpt 评分模块的源码与基线字节一致。
- 返修更新了 `source: local` 的适配器实现身份。已有试跑归档继续遵守冻结身份检查。验证使用合成数据和本地模型替身。

输入与评分迁回各数据集后的重验结果见[实施记录](../../features/F_20261126_1815_benchmark_dataset_layout.md#审查返修)。
