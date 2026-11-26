---
id: F_20261119_1639_neutral-runtime-names
title: 演进Worker与基线支持代码职责化命名
type: F
author: longyongliu
author_email: longyongliu@huawei.com
created: '2026-11-19'
updated: '2026-11-20'
designs:
  - D-20261119-1507-neutral-runtime-names
modules:
- src/corsi/adapters
- src/corsi/agents
- src/corsi/run
files:
- src/corsi/agents/miniagent/profiles/benchmark_runtime
- src/corsi/agents/registry.py
- src/corsi/compatibility.py
- src/corsi/run/harness.py
- src/corsi/run/native_methods.py
- src/corsi/run/resource_transfer.py
- src/corsi/adapters/targets/harness/agent.py
- tests/experiments/harness_method_comparison/test_benchmark_pairs.py
- tests/run/test_jiuwenswarm_methods.py
- tests/agents/jiuwenswarm/test_jiuwenswarm_skill.py
- tests/support/resource_evolution.py
- tests/support/experiment_profiles.py
- tests/integration/pipelines/test_optional_search_modes.py
---

# 演进Worker与基线支持代码职责化命名

用户确认D-20261119-1507后实施。基线先为3f92457及已有未提交诊断/产物归档修复，随后快进合入远端2ab8b2f，最终候选为此HEAD加当前工作区。没有新增分支代码提交或推送；原始未提交差异另存本地，autostash e9affcd作为恢复备份保留。

## 实际调整与取舍

- Worker客户端改为evolution_worker_client.py，类名EvolutionTextClient/EvolutionAgentClient；容器入口miniagent_worker_entry.py、角色指令evolution_instructions.py、指令提案模板_instruction_prompts.py。Worker平台自称改为CO-RSI，算法提示、证据边界和编辑权限保留。
- MiniAgent的profiles/flashrsi_searchqa改为profiles/benchmark_runtime，五份实际工具/网关/编辑支持文件原字节保持。测试、NOTICE当前路径、Bootstrap、打包引用、工具及配套YAML一并迁移。原13处路径映射包含一个五文件目录，共17份文件迁移；旧文件名不保留空壳。
- 新资源标识为benchmark-initial/benchmark-evolution、miniagent-worker，C编排标识benchmark_gepa/benchmark_opro/benchmark_ahe，注册函数register_benchmark_entries。配置边界显式接收旧资源、Worker module/class及编排标识；历史Python注册函数保留别名，不用sys.modules动态伪装旧模块。
- 旧直接import、工具路径及legacy YAML文件路径需更新；README给出映射。工具verify_reference_baseline.py仍接收--flashrsi，因为这是实际上游仓库。保留数据来源、grader_id、协议、版权和上游源码路径；历史D/F/B标识及local_runs不做全局替换。
- runtime_identity继续摘要真实新文件和Bootstrap。旧固定身份不能借别名升级到新实现；负例证明不匹配仍拒绝。历史记录键（包括AHE已持久化的promotion逻辑键）保留，新的C编排准备标识使用规范名称。未修改历史归档或扩大身份摘要白名单。

仅改文件会遗留注册、目录和工具不一致，故采用完整职责化映射。拒绝全局删除FlashRSI字符串，也不新增执行、演进或评分机制。

## 远端合并与其他改动保护

前面fetch后本地尚未合入远端，检视时发现并纠正：快进到2ab8b2f并恢复本地改动。Windows历史冒号路径导致cache-tree/autostash失败；确认原先无暂存修改，备份index后仅重建索引，用单次命令core.protectNTFS=false处理索引中的历史路径，再恢复12条既有sparse skip-worktree标记。RSI目录树无差异，未写出非法Windows文件或删除历史blob，未改全局Git配置。

恢复时四处冲突逐块合并：保留远端AgentTarget、资源枚举循环及Jiuwen后端包布局；本地_TaskArtifacts迁到实际AgentTarget执行入口，测试从该模块导入。SnapshotHarness兼容shim保持远端原字节，从而保持原有限历史摘要映射，不更新compatibility manifest来掩盖变化。诊断修复、报告reading_view及原开发记录继续保留。批量checkout冲突一侧的命令曾被自动审批拒绝且未执行，随后采用显示双方差异及定点组合补丁完成，无剩余审批阻断。

没有自行回退远端后端重构，新增agents/AGENTS.md已读取；相对最终HEAD，kernel/substrate/library无本次额外改动。新旧CLI和调用消费者经重命名后复核。

## 验证

1. 合并前安装镜像：670 passed、19 subtests passed、17 skipped；四项真实Worker容器/本地HTTP用例通过。仅作为中间版本证据。
2. 合并后首次源码检查：744 passed、1 failed，失败为SnapshotHarness shim加入私有helper导出后摘要变化。将helper留在真正执行模块，shim恢复原字节；没有更新历史SHA名单或放宽校验。
3. 最终wheel安装到独立Linux镜像neutral-20261119-03，控制与验证镜像各校验234份src、160份library实际安装文件，独立后端环境检查通过。原pyproject/uv.lock依赖机制复用，pyproject变化仅来自远端已有打包调整。
4. 最终安装后回归745 passed、19 subtests passed、17 skipped（155.87秒），无项目src/library源码挂载；测试夹具中src/corsi链接至已安装包，library只提供recipes YAML数据。覆盖资源别名、Worker引用、编排、网关、配置/配对/读取、诊断、原生方法、Jiuwen、统一Target、产物发布及RSI Lab。跳过项为可选上游源码等前置条件，不作为已验证。
5. 最终安装镜像的Worker Broker四项用例4 passed（24.23秒）：ask/edit/forced-final/content-filter，验证真实容器启动、原生工具、用量和资源404。仅本地HTTP替身，无外部模型调用。
6. 独立安装检查确认包内无带flashrsi的路径，新旧资源标识生成同字节资源，legacy继承模板能加载，Bootstrap指向新入口。原付费实验image IDs及全部冻结config哈希不变，五份native profile字节不变。

最终证据：local_runs/20261119-neutral-runtime-names/evidence/merged-installed-final.xml、merged-worker-broker.xml、preservation.json；完整路径映射和原修改快照见rename-manifest.json及preexisting.patch。镜像和安装证明在local_runs/20261119-neutral-runtime-images-03。中间版和负向收据保留，不把构建并行期间的预检/本地HTTP短超时归为命名逻辑错误；最终串行验证通过。另同步两处既有batch20测试断言和一处basename extends遗漏。

按jw-review复核新旧入口、兼容边界、真实文件加载、类/注册引用、冻结身份、打包和远端冲突；本范围未发现可确认的未解决阻断项。README和S11/S15维护当前命名，详细复现续C开发与验证记录。未运行格式化或静态检查，未读改根.env，未重启付费实验、提交或推送。设计保持active，交付验收与后续提交另行确认。

## 2026-11-20 当前工作区交付复查

用户授权将全部当前改动一并检视、按主题仅在本地提交。候选基于81a419b，除本命名单元外，还包含其他窗口的运行恢复、报告读取和旧版本配对修复；分别在既有B记录维护依据。本轮不重新合并远端，不改变历史冻结镜像。

最终生产代码、library及实验配置与delivery-20261120-03冻结清单逐字节一致；运行/验证镜像的wheel安装来源均已核验。安装包定向回归148 passed、19 subtests；最终候选补充回归71 passed，覆盖旧迁移、当前截止时间和插件，另有6项配对断言因安装路径差异失败，改为同时核对后端目录、文件名和实际配置字节后16 passed。默认MiniAgent batch20与Jiuwen实验显式batch8分别保留，覆盖率测试显式指定batch8。重排后遗漏的RRSI测试路径已更新，3 passed。

六项经用户单独授权挂载Docker socket的测试全部通过：4项Worker Broker、2项Jiuwen原生Skill读取/私有路径拒绝，共6 passed；仅本地模拟模型，任务资源由测试创建并清理。没有新增外部模型请求。数值线程池稳定排序及旧回调截止时间兼容修复分别见B_20261120_1101和B_20261119_1951。

资源演进测试夹具替换容器为本地进程时遗漏移除容器专用max_calls，造成Target提前失败和预算断言异常。仅修正LocalTarget夹具，恢复原预算断言；完整资源演进、选择、独立评分、冻结迁移和恢复7 passed。定位时曾临时调整断言，因没有证明预期调用而撤回；中间失败收据保留，未放宽生产守卫。

验证环境曾缺SciPy及冻结副本遗漏受管插件文件：按uv.lock版本和哈希补齐离线验证依赖，只复制Git已跟踪插件资源后复测。它们是验证前提缺口，不作为源码缺陷。广域回归及未完成项另存本地交付报告，不把中断、跳过或旧候选通过计为最终完整套件通过。详细清单和收据在local_runs/20261120-local-delivery/，复现续写C开发与验证记录；不运行格式化、静态检查，不读取根.env。设计仍保持active，未将本地提交视作用户最终验收。

广域回归收尾发现四项测试前提漂移：两项仍断言旧Worker错误文案；一项把已迁至候选校验器的profile策略误认为通用Broker职责；一项离线准备夹具缺WORKER_MODEL_NAME。仅同步测试文本、验证入口及虚拟模型环境，生产代码未变，三个完整测试文件87 passed。所有保留的失败节点均找到修复后的同节点通过收据，receipt-audit.json记录对账。额外广域运行已停止，未完成的大型GEPA恢复参数、剩余RRSI扩展及可选环境跳过继续列为未验证；本次测试容器无残留，未宣称完整套件全部通过。
