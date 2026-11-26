# Ascend950DT / Ascend C 读取路由

本文件是当前交付任务的资源入口。仅实现 Ascend C；平台负责构建、执行、精度、profiling 和接纳。Agent 可在会话指定的独立目录编写核内最小探针、插桩或消融工程，仅通过 PLATFORM PROFILING API 请求平台执行；这不授权自行上板、SSH、安装或运行资料中的脚本。资料里的旧自测/审批编排与里程碑不进入编码会话。这里的静态核对指人工阅读源码，不运行静态检查工具。

## 每轮先读

1. 题目公开规格、父本源码、平台公开反馈、此前 HISTORY.md。
2. `kb/index.md`、`kb/arch-950.md` 和 `skills/ascendc-perf-optimize/SKILL.md`。
3. 根据实际计算图（包括融合算子内部计算）选下表中的资料；不要一次读完整知识库。

| 问题 | 阅读入口 | 应产出的判断 |
|---|---|---|
| 找最高收益方向、数据流重构 | `skills/ascendc-perf-optimize/SKILL.md`、`kb/perf-ladder.md` | 候选比较、主瓶颈假设、覆盖范围、收益空间与风险 |
| 归约/逐元素/广播/转置/索引 | `skills/ascendc-tiling-design/SKILL.md` 后进入对应 `references/` | 多核/核内切分、尾部、UB 生命周期；混合代际资料仅取 950 适用部分 |
| Cube/融合内 MatMul | `skills/ascendc-perf-optimize/references/tiling/matmul/index.md`、`skills/ascendc-blaze-best-practice/SKILL.md` | L1/L0 与 Cube/Vector 数据流，不按外层算子名忽略内部 MatMul |
| Vector 实现与寄存器 | `skills/ascendc-regbase-best-practice/SKILL.md`、`skills/ascendc-tensor-api-best-practice/SKILL.md` | 目标版本支持、寄存器活跃范围与 spill 风险 |
| 不规则寻址，向量 tile 不适合 | `skills/ascendc-simt-best-practices/SKILL.md` | 先证明 SIMT 路线适用，不默认替换 Vector/Cube |
| API 签名、模板参数、版本 | `skills/ascendc-docs-search/SKILL.md`、知识卡检索 | 准确变体与头文件证据，找不到则记录缺口 |
| 数据错乱、死锁、跨核依赖 | `skills/ascendc-sync-audit/SKILL.md`、`kb/pipeline.md` | 手工 producer→buffer→consumer→sync 生命周期表 |
| 精度/运行失败 | `skills/ascendc-precision-debug/SKILL.md`、`skills/ascendc-runtime-debug/SKILL.md`、`skills/ascendc-crash-debug/SKILL.md` | 反馈支持的根因候选，不猜测原始输出 |
| 性能数据解读 | `skills/ops-profiling/SKILL.md` | 只解释平台已有数据，缺少流水指标不宣称实测 bound |

## 知识卡检索

运行只读资料检索：`python <资源根>/knowledge_query.py DataCopyPad --root <资源根> --limit 5`。
也可在 `knowledge-catalog.json` 按 API、机制、现象或算子族查路径，再阅读 `knowledge/` 中的全文。
这不是编译、测试或仿真，允许执行。未提供的 SDK 文档和源码不能宣称已经查阅。

目录只包含上游 `stable` 且平台为 `950` 或 `agnostic` 的 Ascend C/公共/工具卡；draft、平台未定位、其他后端和旧代专属卡不进入交付面。950 系列资料不等于 950DT 实测，PR 核数、带宽和标定常量不能直接移用；以平台环境清单与 DT 运行时资源为准。
相对链接指向未收录文件时，明确该依赖未提供，不能绕到旧平台/其他后端资料替代。
知识卡中的算子源码只用于理解机制与接口，不复制其他题目的答案或调用现成内置算子代算。

## 交付说明

在 DELIVERY.md 记录：读过的 skill/卡片路径；候选方向和选择理由；旧/新完整数据流；覆盖的 shape/dtype/layout；资源、同步、数值与构建风险；未核验的 API/环境；历史轮次标识；以及“尚未验证，等待平台自动评测”。不得把文献或历史单次收益写成本轮实测。
