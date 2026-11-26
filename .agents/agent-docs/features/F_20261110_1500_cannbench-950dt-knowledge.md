---
id: F_20261110_1500_cannbench-950dt-knowledge
title: CANNBench 950DT Ascend C 知识路由与性能优化反馈
type: F
author: guoyork
author_email: yongkang_guo@pku.edu.cn
modules:
- library/operators
- src/corsi/adapters/benchmarks/cannbench
- containers/cannbench
- src/corsi/adapters/benchmarks
- src/corsi/substrate
- src/corsi/kernel
files:
- examples/cannbench_operator/knowledge/build_bundle.py
- examples/cannbench_operator/knowledge/knowledge_query.py
- src/corsi/adapters/benchmarks/cannbench/feedback.py
- library/operators/optimize/cannbench.py
- library/operators/optimize/cannforge_guidance.mjs
- library/operators/optimize/cannforge_delivery.mjs
- examples/cannbench_operator/cannbench_product.py
- src/corsi/adapters/benchmarks/cannbench/benchmark.py
- src/corsi/adapters/benchmarks/cannbench/product.py
- src/corsi/substrate/evaluation/evaluator.py
- src/corsi/contracts/evaluation.py
- src/corsi/kernel/state/experience.py
- containers/cannbench/compose.yaml
designs: []
design_note: 用户在获知跨模块变更命中设计流程后，明确选择按已明确要求直接开发；本次不创建独立 D，也不虚构审批记录。
---

# 950DT 知识接入与优化范围扩展

## 决策关系

承接 F_20261109_1222_cannforge-product-loop 和 F_20261109_1456_cannbench-runtime-image。局部替代其多后端选型、直接挂载旧知识卡、公开反馈主要为总分及单轮局部机制限制；父本快照、只交付源码、平台独占验证、正确性优先接纳与默认 1.5% 增益阈值继续有效。当次交付将显式公开投影与经验传播分别同步到 S_05 和当时的 S_18。现行经验接入规则见 [S_17「通用经验接入」](../specs/corsi/S_17_cannbench-product-tuning.md#通用经验接入)。

## 实际实施

- 仅 Ascend950DT / Ascend C，保留 Vector/Regbase、Cube 和适用 SIMT；允许算法、整个 kernel、host tiling、workspace 与融合/拆分重构。先比较实际适用方向的预期全量综合分收益，优先选择收益空间最大且预算可交付的方向，一个方向可包含相互依赖的多项机制。
- 克隆 cannbot-knowledge 与 sparse cannbot-skills，上游原件保留在被忽略的 resources/。知识仓固定 commit `f08d1438e42c429325268404df96007ba6eb7470`，skills 固定 commit `004bfbb5837637a293e0eb2898f82c1d147de4da`。
- 构建器从本地技能、上游性能优化/同步/故障技能和原硬件卡组成阅读面。显式过滤旧代专属路径、原 tiling A2/A3 index 子树、其他后端路径、实验脚本与校准资源；仅收录 stable 且标明 950 或 agnostic 的 Ascend C/公共/工具知识卡，当前为 3,766 张。跨代共享文档仍须按其中适用条件读取，不能把 950 系列/PR 数据冒充 DT 实测。
- 17 项 skill 通过 ROUTING.md 按语义、机制、API 和错误现象检索；ascendc-perf-optimize 每轮必读，保留完整上游 references；本地适配性能、tiling 与 API 检索入口，清除旧环境默认和“用满 UB”目标。knowledge_query.py 为标准库只读检索，不写索引，不执行实验。
- 新增 resource_root，Compose 只读挂载筛选包，不再挂原始多后端知识及框架 examples；skills_root 仅保留参数兼容。bundle 全字节加入 backend_digest，资源变动拒绝静默恢复。manifest 保存来源版本和排除项；许可证随包保留。实际 SDK 文档未全量引入，环境/API 不足时要求说明缺口。
- product benchmark 白名单发布公开逐例规格、性能、精度统计与脱敏编译诊断。普通 benchmark 不额外公开。Evaluator 保留显式 public_feedback，Train/Gate 按投影消费，Sealed 不公开；experience 将父本与候选 Gate 的公开投影放入结构化历史，拒绝候选也不会丢失详细结果。原始日志、答案、张量值、checker 自由文本和完整 profiler 树不进入 Agent 输入。

## 验证与边界

验证使用现有 cannbench Python 环境与现有 Linux 镜像 `corsi-cannbench-runtime:local`，只覆盖改动入口，不运行格式化、静态检查、真实模型或 NPU 实验。

Windows 首次执行受到沙箱临时目录权限影响，改用工作区临时目录；其中快照硬链接、目录 fsync 和 fcntl 属 POSIX 能力，转到现有 Linux 镜像验证，不为测试修改持久化契约。资源路径过长触发 Windows MAX_PATH，最终生成目录缩短为 `resources/950dt`。

第一批 Linux 相关回归 105 passed、2 failed：旧 fixture 混入自测段落和运行中规范化代码变化导致身份不一致。已隔离自测段落并稳定资源配置，随后仅定向复查这两个入口及新增的公开反馈/历史用例，7 passed（240.81 秒）。覆盖实际 Node 交付桥组装后的模型提示词、跨 UID 历史读取及源码收集、完整循环接受/拒绝/恢复、资源筛选、官方适配器成功/编译失败公开投影和拒绝轮次详细反馈进入下一轮 HISTORY；均为可控 Agent/评分替身，无真实模型/NPU。

最终资源包 `CO-RSI/v1_mvp/resources/950dt` 已生成，manifest 的内容摘要（不含 manifest 自身）为 `208ee421ecb80babe2d5349fe3f6502b72e2e0608c08c167719bbec776491b28`。实际运行身份另对包含 manifest 在内的全部资源字节取摘要。现有 Compose .env.example 已指向该路径，资源构建与检索说明维护在 library/specialized/cannbench/README.md。

尚未进行真实 NPU 性能实验，不能据此宣称优化幅度已提升；完整 SDK 文档、流水 profiler 指标和跨 run 经验合并未接入。交付面扩展的是方案选择、资料与诊断能力，实际 kernel 收益仍由新实验的官方 Gate 决定。没有提交代码、推送或启动长时间优化实验。
