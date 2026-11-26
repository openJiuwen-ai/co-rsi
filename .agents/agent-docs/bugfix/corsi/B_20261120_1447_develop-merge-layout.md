---
id: B_20261120_1447_develop-merge-layout
title: develop根目录与模块拆分后的本地修复迁入
type: B
author: longyongliu
author_email: longyongliu@huawei.com
created: '2026-11-20'
updated: '2026-11-20'
designs: []
design_note: 用户明确要求将现有本地更新合入远程develop并解决冲突；适配已有职责布局，不新增设计或执行机制。
modules:
- src/corsi/agents
- src/corsi/reports
- src/corsi/kernel
- src/corsi/substrate
- library/operators
files:
- library/operators/diagnose/component_rca.py
- library/operators/optimize/component_rca.py
- src/corsi/agents/jiuwenswarm/runner.py
- src/corsi/agents/miniagent/profiles/benchmark_runtime
- src/corsi/kernel/execution/supervisor.py
- src/corsi/kernel/evaluation/managed.py
- src/corsi/substrate/evaluation/evaluator.py
- src/corsi/substrate/sandbox/client.py
- src/corsi/reports/reading_view.py
- src/corsi/reports/comparison.py
- src/corsi/run/resource_transfer.py
- tests/library/operators/diagnose/test_component_envelopes.py
- tests/kernel/test_evaluation_timeout_boundary.py
- tests/reports/test_reading_view.py
---

# 现象与根因

本地co-rsi-architecture为86df5d9，远程develop为ff0b5835，共同基点2ab8b2f。远端已把项目从CO-RSI/v1_mvp移到根目录、将算子移到library、拆分run/reports/kernel/substrate及测试目录，并退役专用FlashRSI Worker/编排与AlgoTune示例。直接三方合并产生目录拆分、修改/删除、双重重命名和重复Codex引入冲突；不能按旧路径复制整份模块。

# 解决决策

先保留原分支和backup/co-rsi-before-develop-20261120引用，备份274项合并候选、未解决索引和自动差异。以develop真实布局恢复冲突基底，再逐项迁入本地仍有效的行为，不改写双方历史。

- 保留develop的根目录、公开CLI、角色目录、算子归属和SDK Responses实现；同功能Codex来自另一提交但已在develop，不重复恢复旧布局。
- 截止时间、精确旧回调例外、进程退出竞态、幂等logs/delete重试迁到当前实际执行实现。受管有效结果不被外围归档时间覆盖。
- 组件诊断映射键提示及完整JSON信封处理落在library中的组件诊断/修改入口，复用WorkerText归档原响应；重复键、schema、权限、预算及原子提交检查保持不变，不影响其他策略的WorkerText。
- 操作范围内读取副本归reports，保留公共Archive核验；旧Target配对通过当前模块兼容映射归一化，不放宽Task镜像、模型、预算、资源或成员比较，不改写旧输入。
- MiniAgent profile目录改benchmark_runtime，新资源标识benchmark-initial/evolution，配置与直接资源准备保留两项明确别名。SDK网关继续使用develop实现；固定Codex seed恢复HEAD原字节并声明-text。
- 不恢复develop已退役的独立EvolutionTextClient/EvolutionAgentClient、flashrsi/benchmark专用编排或AlgoTune模块。旧独立Worker/编排配置依develop迁移规则明确拒绝，不将旧算法身份伪装成当前策略。相关历史修复及证据保留原分支和开发记录。
- 仅复制本地新增且develop不存在的10份D/F/B记录；现有同名Codex记录以develop为准，原作者和上游架构文档不覆盖。运行目录、独立环境、历史镜像和根.env不移动或改写。

# 验证

构建root布局wheel并装入独立Linux镜像，不挂源代码PYTHONPATH、Docker socket或.env。首轮测试收集发现新增reading_view测试仍引用旧Journal模块；改用实际kernel/state/journal路径后，243 passed、19 subtests passed、2 skipped。跳过为可选上游源码和Windows junction前提，不作为通过。

公共CLI、仓外安装/搬移/运行/恢复及最终候选复验收据续写本记录。仅本地HTTP模拟模型，未调用外部服务；不运行格式化或静态检查，不推送。详细过程与失败收据保留于CO-RSI/v1_mvp/local_runs/20261120-develop-merge/；新代码位置以本记录及当前spec为准，历史F/B中的旧路径保留其当时事实。

最终Git规范字节构建的wheel，396份Python安装文件与冻结源逐字节一致；MiniAgent、Codex、Jiuwen三个后端agent check均ready=true。最终基础回归259 passed、19 subtests passed、2 skipped，覆盖新增旧模块配对及SDK Responses网关；仓外安装/配置准备/搬移/运行/恢复1 passed。此前中间候选公共CLI与全阶段流程22 passed，作为补充证据，不重复累计为最终同轮数量。收据canonical-basic-regression.xml、canonical-package-regression.xml、installed-final-verification.json、public-flow-regression.xml。测试没有挂Docker socket或.env，没有重新启动历史实验或付费模型。
