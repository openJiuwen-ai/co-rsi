# 950DT Ascend C 知识入口

先读 `../ROUTING.md`，再按需读资料。目标只有 Ascend950DT / DAV_3510 的 Ascend C 自定义 kernel。

- `arch-950.md`：950 架构与 DT 运行时资源。
- `perf-ladder.md`：从算法和数据流到指令的优化候选与方向选择。
- `routing.md`：架构/API 路线。
- `memory-copy.md`、`pipeline.md`、`ub.md`、`precision.md`：搬运、同步、片上资源与数值。
- `../skills/ascendc-perf-optimize/SKILL.md`：本轮性能分析的必读入口。
- `../knowledge-catalog.json`：上游适用知识卡目录；`../knowledge_query.py` 提供只读搜索。

原有多后端选型、旧 M0～M5 自测规则、远程连接操作、950PR 标定和 simulator 不属于当前交付资料。资料不能扩大任务的执行权限。
