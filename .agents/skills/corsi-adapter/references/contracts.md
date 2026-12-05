# 常规接入与运行规则

本文件提供两个 Skill 共用的配置、权限和执行规则。CORSI_ROOT 指当前 CO-RSI 仓库根目录。常规任务使用本文件、对应检查清单及模板即可开始，不要求预先阅读设计文档或规约。实际组件的可选参数仍应从所选实现核实。当前受管运行使用 Linux/macOS 与 Python >=3.11,<3.14；使用仓库已初始化环境，按所选后端安装其依赖，不以未选后端的缺失阻断实验。

## 配置与装配

Recipe 绑定执行组件，Experiment 将 benchmark/harness 名称及选项转换为数据计划、资源和 Recipe。配置复用优先；新增底层适配器不要求注册算子名称，新增 Experiment 能力才需要补全注册和准备链路。

- Recipe 使用 `schema_version: 1`，填写 name、target、scope、operators、evaluation。target.source 指向种子资产，include 声明受管文件；include 不授予修改权限。相对资源路径以配置文件目录为基准，Benchmark 在 resolve_config 中解析自己的路径，Target 与 Worker 在 normalize_config 中解析。
- Target 和 Worker 客户端使用 `{module, name, config}` 引用。Benchmark 的正式实现使用 `{use, variant?, config?}`，自定义实现使用 `{module, name, config?}`。六个算子 select、rollout、diagnose、optimize、filter、gate 按编排接口绑定，算子可使用 `{use, config}` 简写。
- `worker: null` 适用于不需要模型能力的配置。唯一的未使用 optimize 模型能力例外是：max_attempts=0、worker=null，且 optimize 仅声明 model 能力。其他阶段和其他能力仍检查，不能删除六阶段绑定来绕过校验。
- Benchmark 的 resolve_config 与 Target、Worker 的 normalize_config 只校验并归一化配置；input_resources 只声明已有本地输入。两者不加载题库、不联网、不调用模型、不准备业务资源。Benchmark.prepare 才负责运行级资源准备。详细方法和返回结构见接入检查。
- 凭据通过所选实现支持的环境变量引用传入，不在 YAML、快照或报告中保存密钥。Target 和 Worker 分别核对实际模型配置；worker 的 provider/model_name 是计量标识，须与实际客户端一致。

## 文件权限与私有数据

Scope 决定候选文件的可见性和可提交修改范围。NoAccess 不向算子提供内容，Readonly 可读不可改，Editable 可读可改；同一路径按 NoAccess > Readonly > Editable 取最高权限，未匹配路径不可见且不可修改。

规则相对快照根目录，使用 `/`；支持精确路径、单层 `*` 和跨层 `**`，不接受绝对路径或 `..`。新增、删除、修改都须授权；重命名按删除旧路径和新增新路径检查。任意违规会拒绝整个候选，算子不得修改权限规则。Scope 是接口和提交约束，不能当作 OS 安全隔离。

Benchmark 将答案、隐藏测试及私有判分文件留在评分侧。Target 只接收公开任务输入和必要执行资源；向优化算子返回的 public_feedback 必须主动筛选，不能复制判分日志。components_min.yaml 中的组件权限也需按实际使用核对，模板不授予额外工具或文件权限。

## 执行、取消与恢复

适配器应复用框架受管执行机制，给每次调用独立工作区，并遵守传入的剩余 timeout。被正式结果引用的文件必须在清理临时目录前持久化；成功、错误和超时均要确认本次进程及后代停止，再交还结果。不要仅用进程退出码或 result.json 推断整个执行范围结束。

- 需要新建独立进程组时，使用现有范围接纳与身份登记接口；不能只写 PID 空文件或绕过关闭状态。常规复用受管执行器即可，不自行实现结束证明。
- 收到取消后停止新派发，等待框架终止和清理。出现 ExecutionUncertain、未知容器残留或归属不明时保留目录和证据，停止替代执行；不要删除锁、finished 文件或根据历史 PID 强杀未知进程。
- 恢复沿用原目录、配置、实现身份、准备资源、累计预算和原截止时间。旧结束记录缺证明时由框架先复查当前状态；不能由 Skill 补写“已结束”。复查失败或身份冲突时报告问题，改变实现或行为配置则新建 run。
- 容器模式使用已配置 Broker、镜像和网关许可。LiteAgent Broker 模式在调度端需要模型引用，真实上游密钥由网关持有；process 模式仍需要实际客户端凭据。普通 doctor 不证明 Broker 连通或镜像可用，不能将 warn 视为容器已验证的证据。

## 何时查阅仓库规约

下表仅在扩展框架、处理契约冲突或需要追溯精确规则时使用，不是常规任务的必读列表。路径相对 CORSI_ROOT；缺少内部文档时先用本 Skill 与当前源码核对，只有必要契约仍不明确才停止相关实现。规约与 Skill 不一致时报告具体差异，不推测哪个版本有效。设计文档只在讨论方案取舍或框架扩展时按仓库开发流程读取。

| 触发情况 | 定位入口与主题 |
| --- | --- |
| 新增配置类型、准备机制或身份迁移 | `.agents/agent-docs/specs/S-11-recipe-assembly.md`：配置输入、准备、新建与恢复 |
| 修改命令、退出码或 doctor 检查协议 | 同目录 `S_12_unified-cli.md` 的接口与退出码；`S_20_doctor.md` 的检查结果与主动检查 |
| 新增执行后端、自管进程组或排查结束证明 | 同目录 `S_10_managed-execution.md` 的执行档位、范围关闭和旧记录复查 |
| 新增 Agent/Worker 协议或组件权限类型 | 同目录 `S_15_agent-components.md` 的快照 Target、Worker 生命周期；`S_03_scope-permissions.md` 的权限规则 |
| 改变计量来源、缓存归一化或费用策略 | 同目录 `S_06_call-metering.md` 的计量接入、Token 口径与预算 |
| 改变评估身份、失败计分或反馈可见性 | 同目录 `S_05_evaluation-engine.md` 的评估身份、划分与完整性 |
| 当前实现与模板的方法签名不一致 | Benchmark 查 `src/corsi/contracts/benchmark.py`，Target 查 `src/corsi/substrate/evaluation/evaluator.py` 中的 TargetAdapter，Worker 查所选客户端与调用算子 |
