---
name: ascendc-tiling-design
description: Ascend950DT 的 Ascend C 算子分解、Tiling 和 buffer 规划，按语义选择目标平台适用的模型。
---
# 950DT Tiling 路由

先分析算法和完整数据流，再决定多核/核内切分；不把父本切分方式当作固定约束。

| 真实计算 | 首选入口（相对本 skill） |
|---|---|
| Reduction / ArgMax / Softmax / Norm | `references/reduction/patterns.md` |
| Elementwise | `references/elewise/patterns.md` |
| Broadcast | `references/broadcast/patterns.md` |
| 转置/切片/Pad | `references/conversion/patterns.md` |
| Gather/IndexSelect/不规则读 | `../ascendc-perf-optimize/references/tiling/gather/index.md` |
| Scatter/带冲突写 | `../ascendc-perf-optimize/references/tiling/scatter/index.md` |
| MatMul/融合内矩阵乘 | `../ascendc-perf-optimize/references/tiling/matmul/index.md` |
| Sort/TopK | `references/sort/patterns.md` |
| Attention | `references/flashattention/patterns.md` |

原 `references/index/` 为 A2/A3 专属，已从本阅读面排除。其他卡片有跨代对比时，仅采用明确适用 950 的实现，精确资源与 SDK 支持仍须核对。

输出：多核负载、单核分块、UB/L1/L0/寄存器预算、buffer 用途和生命周期、尾块和数值约束。资源目标是端到端收益，不以用满 UB 为目标。归约拆阶段、融合/拆分 kernel、workspace 与同步协议都可随所选方向重构。
