# 六步并行优化与通用演化树

`tree_exploration` 是独立的编排入口。保留原有 `default` 单线流程。

1. **Select**：`batch_function_selector` 调用可信函数批量选择父本，示例按质量、子代收益、探索奖励和停滞惩罚排序。也可选用 `agent_tree_selector`，由 Agent 根据公开树解释选择。
2. **Rollout**：取得各父本的公开 Train 反馈。
3. **Diagnose**：一个 Agent 同时读取全部父本源码、公开反馈和演化树，综合比较后，分别给出互补方向、理由及验证计划。
4. **Optimize**：默认四个独立 Agent 并行实现。任务通过受信验证服务约束交付。
5. **Filter**：检查各个交付的文件、结构和任务约束。
6. **Gate**：所有分支交付及初筛结束后统一正式测评、逐个裁决，随后由底座一次提交本轮版本池和选中版本。

父本充足时必须选择不同版本；不足四个时先覆盖全部可选版本，再允许重复父本。重复父本通过不同分支编号探索不同方向。选择输出为 `ParentSelection(parent_ids, reasons)`，系统拒绝未知版本、缺失理由、错误数量及可避免的重复。

联合诊断使用 `artifact_joint_agent_diagnoser`，在一次受管调用中读取 `joint-context/manifest.json` 与 `joint-context/parents/<slot>/` 下经过 Scope 过滤的只读父本文件及公开 Train 反馈。在 `.diagnosis/REPORT.md` 交付严格 JSON，例如：

```json
{
  "format": "joint-diagnosis-v1",
  "comparison": "比较全部父本的现有机制、瓶颈、分数趋势与探索历史，说明互补分工",
  "directions": [
    {
      "branch_slot": 0,
      "parent_snapshot_id": "父本真实快照 ID",
      "direction": "具体优化机制与实施方向",
      "rationale": "为什么此父本适合此方向，以及与其他分支的互补关系",
      "verification_plan": "编译、完整公开正确性及针对性验证计划"
    }
  ]
}
```

`directions` 必须覆盖本轮全部槽位，示例仅展示一项。系统拒绝缺项、重复编号、父本错配、空内容及重复父本的完全相同方向。验证通过后，按槽位拆成分支诊断，并记录共同诊断调用的来源。任一父本 Rollout 无法提供反馈时，本轮不降级为几个父本的局部诊断。联合诊断第一次交付未通过校验，会反馈具体错误及原交付（最多32,000字符，截断显式标明），允许一轮完整返修；第二次仍失败才结束本轮，不启动实现。超时、执行异常或缺少真实交付不返修。原调用与返修使用独立稳定 key，分别保留用量和证据；成功后的分支诊断指向实际成功调用。旧单线 Diagnose 不受影响。

编排配置为：

```yaml
orchestrator:
  use: tree_exploration
  config:
    parents_per_round: 4
    optimization_workers: 4
    evaluation_workers: 1
  operators:
    select:
      use: batch_function_selector
      config:
        count: 4
        function:
          module: library.common.operators.select.quality_exploration
          name: select_parents
        parameters:
          quality_weight: 0.4
          gain_weight: 0.2
          exploration_weight: 0.25
          stagnation_weight: 0.15
          recent_window: 5
          min_relative_gain: 0.0
    # rollout、diagnose、optimize、filter、gate 绑定任务所需的通用算子。
loop:
  max_attempts: 2  # 并行模式表示轮数，每轮默认四条探索分支。
  scheduling:
    quotas:
      search:
        frontier: 4
      compute:
        slots: 4
```

树由 `CandidateTree` 从归档重建，没有第二份可修改的树数据库。`PreparedRun.evolution_tree()`、`OrchestrationRuntime.evolution_tree()`、历史查询 `{"kind":"tree"}` 和 `read_report(...)["evolution_tree"]` 返回同一投影。包含父子关系、深度、访问/子分支数、失败子分支数、正式分数、相对父本的分数差、公开诊断方向和选择理由。原有单线归档无需迁移。Test、私有评分项和原始日志不进入树摘要。

分支日志和阶段结果及时归档，未完成轮次默认不进入已提交树。`committed_only=False` 可查看进行中的节点。只有 `evolution-round:<round>:commit` 发布新的可选版本池和选中版本；底座先核对全部候选的来源、Filter、Gate 和正式评测证据。稳定调用 key 支持复用已完成阶段及恢复中断的提交。

## CANNBench 适配

新建 CANN 实验显式指定 `--optimization-flow tree_exploration`，默认 `--exploration-workers 4 --evaluation-workers 4`。Python 调用需同时将 `prepare_seed` 和 `build_recipe` 的 `optimization_flow` 设为 `tree_exploration`。默认CLI仍支持原单线配置；RSI Lab 可选择并行方法并设置探索/测评数量。已冻结运行保留原算法，新建并行配置默认使用批量函数选择，也可显式选择Agent策略。

新任务文件在 `examples/cannbench/task/parallel/`。知识库、规格和任务说明仍是只读文件。一个诊断 Agent 联合比较全部父本，不运行测评；实现 Agent 使用平台提供的 `probe.py --public-suite` 运行官方 `scripts/run_evaluation.sh --no-perf`，完整公开用例通过后才能交付。回执绑定最终源码摘要，之后修改源码必须重验；单 case 或 A/B 回执不能代替完整验证。编译、运行异常和精度失败返回公开诊断日志。

实现 Agent 的模型调用并行。Rollout 先收齐采样计划，再统一批量评测；最终正式测评在交付屏障后也走 batch 调度。CANN 新建并行配置默认启用负载感知分卡，按利用率升序、空闲 HBM 降序选择健康卡。本批次不同分支使用不同卡；正式父本与候选按配对分组固定同卡、先后测量，卡不足分波执行。每个候选仍有独立官方报告和分数。分配计划归档冻结，恢复不重新分卡。独立公开验证按调用时负载选卡，可能与其他调用选中同卡。选卡不使用占用锁；动态模式为每次评测创建私有 Python venv 和 OPP vendors 安装目录，移除已识别的全局 evaluation.lock 包裹；旧固定卡配置保留原命令。CANN 的探索 Gate 保留所有完整、正确且分数有效的候选，包括比父本慢的版本；选中交付版本仍由正式分数决定。

模块测试和配方装配结果见实施记录。用户随后授权从历史最优 IRN 启动一轮真实端到端验证；其结果以该次运行记录为准，不能以模块测试代替真机验收。

可在 grading YAML 的 eval 中指定允许卡池；省略 devices 或设 auto 使用查询中全部健康卡：

```yaml
device_selection:
  policy: least_busy
  devices: [0, 1, 2, 3, 4, 5, 6, 7]
  query_timeout: 10
```

查询失败或没有可用的允许卡会明确失败，不伪造空闲度。回执记录实际 measurement_device/device_assignment 及分配时负载。该配置属于冻结评分身份，新建运行使用；当前批次分配适配每次评估一个固定算子。无锁不能排除其他实验/进程的干扰。


## 自定义批量父本函数

实现 `function(versions, history, *, count, ctx, **parameters) -> ParentSelection`，然后在 Select 配置中指定 `function.module/name`。函数可以读取 `ctx.inputs["evolution_tree"]` 和 `ctx.config` 的指标/方向，只消费公开受管证据；除 `ctx.record` 外应无副作用、无外部调用且结果可复现。通用包装器只负责调用和输出校验，不包含领域策略；函数异常直接成为受管失败，不退回贪心选择。函数源码参与组件冻结身份。单线Select继续返回Selection，不受影响。

内置示例 `library.common.operators.select.quality_exploration.select_parents` 的优先级为 `(wq*Q + wg*G + we*E - ws*S) / (wq+wg+we+ws)`。四个权重须有限、非负且总和大于0，默认0.4/0.2/0.25/0.15。具体定义：

- Q：候选池正式成绩min-max归一化，支持最大化/最小化；同分为0.5。
- G：最近recent_window次有效探索（默认5次）的正相对收益均值，再除以池内最大均值；无收益/无历史为0。
- E：`1/sqrt(1+n+k)`，n为已完成有效子探索数，k为本批已分配的名额数。
- S：`s/(1+s)`，s为连续未取得超过min_relative_gain的相对改进的探索次数。默认阈值0不主动过滤测量噪声，可按任务测量条件配置；它不是官方正确性阈值。

树投影顺序确定探索先后；完整Validation子代成绩、no_change和Filter拒绝计为有效探索。无完整评分的failed无法区分算法与基础设施失败，保守排除；尚无子代的新父本不计停滞。收益相对该父本当前正式成绩计算，跨轮父本重测噪声可能影响判断，必要时配置最小收益阈值。质量缺失、非有限评分或已知不同条件的候选不静默混排。

父本充足时取初始排名前count个；不足时先覆盖全部，后续重复名额逐次加入临时访问并重算E。同分按snapshot_id稳定排序。临时计数只用于本批次，不伪装成已完成探索。`parent-priorities`归档完整初始排名、四项分数、收益/停滞统计、权重和逐槽位分配；`parent-selection`归档父本与理由。
