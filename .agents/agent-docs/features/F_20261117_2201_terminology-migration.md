---
id: F_20261117_2201_terminology-migration
title: Scope、Optimize、Filter 与评估命名迁移
type: F
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
modules:
- src/corsi
- library
- examples
- src/corsi/run
- plugins/rsi-lab
- tests
files:
- src/corsi/compatibility.py
- src/corsi/contracts/models.py
- src/corsi/contracts/interfaces.py
- src/corsi/substrate/storage/scope_guard.py
- src/corsi/substrate/storage/archive.py
- src/corsi/substrate/evaluation/evaluator.py
- src/corsi/kernel/recipe.py
- src/corsi/kernel/assembly.py
- src/corsi/kernel/runtime.py
- src/corsi/kernel/state/journal.py
- src/corsi/adapters/workers/workspace/staging.py
- tests/compatibility/test_terminology_compatibility.py
- tests/adapters/workers/workspace/test_worker_scope_permissions.py
designs: []
design_note: 按用户本次明确给出的术语、权限规则、兼容策略与六阶段执行计划实施；没有另建独立 D。
---

# Scope、Optimize、Filter 与评估命名迁移

本次将运行时和内置入口统一为 Scope、Optimize、Filter、Validation/val、Test/test，并以读取兼容保持旧任务的身份和已完成进度。Gate 继续表示准入决策，Recipe 保留原名。独立 worktree `terminology-migration` 基于主检出最新已提交代码 `ea3abfb73910fd168e600b69534637116294f85b`，不包含主检出的未提交改动。最初误用远端旧提交的迁移已重新应用到该基线；本节以下验证均使用修正后的代码。

## 依据与范围

用户确认了 `no_access > readonly > editable`、未匹配资源拒绝访问，以及新旧入口集中归一化、同义键冲突拒绝的规则。本记录是该独立命名迁移的实施归档；现行契约分别维护在 S_01、S_03、S_05、S_11、S_22 等既有 Spec，章节结构与技术叙事沿用原文。

历史 D/F/B、MVP 开发计划、历史开发日志、RSI 研究笔记、外部项目原名及引用不批量改写。S_03 的稳定文档标识及文件名继续保留 surface，正文与实现改用 Scope；当前文档引用的 v4 架构图只修改文字标签，保留几何布局；未引用的 v3/v5 与系统图旧稿保留原样。根 README、现行方案与 DEMO 的本项目名称同步，外部研究综述及其引用保留原名。相关旧实施记录的历史验证结论不被本次结果替代。

## 实现与兼容清单

兼容入口集中在 `corsi.compatibility`，仅处理实际存在的字段、导入、方法与持久化格式。内部数据类字段、阶段、注册阶段、库模块、内置配置、数据文件及新运行使用新名称；外部任务 ID、内容 ID、文件字节、用户正文与外部插件类名不作字符串替换。

| 实际入口 | 新名称 | 保留的旧入口与处理 |
| --- | --- | --- |
| Scope 类型与底座模块 | ScopeSpec、ScopeView、ScopeGuard、scope_guard | Surface 导入、异常与构造关键词别名；序列化使用新类型和字段 |
| 权限配置 | scope、readonly、no_access；对应 *_globs 字段 | surface、observable、protected 归一化；新旧键并存拒绝 |
| 阶段与调用接口 | OptimizeOperator/Context、optimize、FilterOperator/Context、filter | Mutate/Guardrail 导入、枚举与注册阶段；旧 mutate() duck-typed 插件在受管调用边界兼容 |
| 算子模块与配置 | library.operators.optimize、library.operators.filter | mutate/guardrail 模块作兼容转导；既有策略标识如 agentic_mutator 保留，不新增 Optimizer/Verifier 职责模块 |
| 评估与输出 | val、test、val_score、validation_feedback、test-audit | gate/sealed 数据字段、gate_score、gate_feedback、旧 CLI 值与已有函数关键词；准入 Gate 不改名 |
| 旧数据集清单 | 新准备结果使用 val/test | 校验旧成员、摘要和 gate.jsonl/sealed.jsonl；读取原文件，不改写清单、数据或来源信息 |
| RRSI 选择集配置 | val_aggregates | gate_aggregates 在现有 RRSI 配置入口归一化；Gate 裁决名称保留 |
| RSI Lab | optimize/filter 阶段、val/test 指标、曲线与页面 | 独立读取器在副本解释旧记录，原标识、摘要及任务内容保持；同义配置冲突拒绝 |
| 旧任务记录 | 读取时解释旧阶段、类型及数据划分 | 保留旧逻辑键、执行/评估 ID、关联与产物摘要；不重放已保存步骤，不重置预算或截止时间 |
| 源码身份 | 固定旧摘要到固定目标摘要 | 只接受已核对前版本；目标源码再次变化时映射失效，未知实现改动仍拒绝 |

连续会话恢复仅在固定源码映射能重建原 bundle 时接受旧 bundle 身份；保留旧 Agentic 配置摘要与原生会话绑定，不改变会话 ID、dispatch 路径约束或历史。标准恢复仍拒绝未知源码、配置和身份变化。

旧入口没有设置自动失效日期；后续破坏性版本再决定移除。扫描未发现 Lite/Medium/Heavy 的运行时交付功能，因此没有新增输出规格，只同步本项目现行说明中的 Lite/Balanced/Pro；外部 HarnessPro 的原标签保留。

## 独立权限修复

本次行为变化仅为 Worker staging 在 editable/readonly 重叠时排除只读文件；ScopeGuard 已有的默认拒绝、禁止读取和 no_access 优先级保持不变。独立根因、原基线复现、修复范围与 2 项权限测试维护在 [B_20261117_2317_worker-readonly-precedence](../bugfix/corsi/B_20261117_2317_worker-readonly-precedence.md)。权限检查继续由底座负责，不迁入 Filter。

## 验证与证据

使用主检出的既有 Python 3.13 环境，通过 `PYTHONPATH=src:.` 加载 worktree 源码。下列测试均完整结束；定向分组与模块、集成分组有重叠，不相加为去重总数。集成第二组在固定源码后重跑，避免使用修复过程中已加载的旧模块结果。

| 范围与命令（均在 CO-RSI/v1_mvp） | 实际结果 |
| --- | --- |
| pytest tests --ignore=tests/integration -q | 1676 passed，48 skipped，135 subtests passed |
| 集成分组 1：按文件名排序后的前 23 个文件 | 121 passed，17 skipped |
| 集成分组 2：其余 24 个文件；单独 deselect 已复现的基线 ACE 节点 | 135 passed，25 skipped，1 deselected |
| pytest tests/test_native_methods.py tests/test_rrsi_policy.py tests/test_terminology_compatibility.py tests/test_experience_operator.py tests/integration/test_rrsi_experience.py tests/frozen tests/substrate/test_evaluator.py tests/library tests/integration/test_cannbench_scenario.py -q | 398 passed |
| uv build --wheel；uv pip install --target 临时目录 --no-deps；在检出之外导入包 | 构建成功；新模块、旧别名、配置归一化及身份清单均通过；复用现有依赖 |
| node tests/plugins/rsi_lab_frontend.cjs | 3 passed；执行前端行为测试，不是静态检查 |
| tools/verify_terminology_resume.py --baseline-root /tmp/corsi-terminology-latest-base/CO-RSI/v1_mvp | 完成态、候选保存中断态、连续原生会话中断态三种恢复均通过 |

两个集成分组按 `tests/integration/test_*.py` 排序分割，已核对 47 个文件全部覆盖且没有重叠；合计 256 passed、42 skipped，另有已复现的基线 ACE 节点单列。与模块回归合计 1932 passed、90 skipped；135 个 subtests 和重叠定向回归不另加为用例总数。最终日志分别为 `/tmp/corsi-latest-modules-final.log`、`/tmp/corsi-latest-integration1.log`、`/tmp/corsi-latest-integration2-final.log`，旧运行验收为 `/tmp/corsi-latest-resume-verified.log`。

真实前版本验收先用 `ea3abfb7` 源码和相同离线 provider 创建旧运行，再由新代码恢复。断言普通任务模型仅调用一次，原 JSON 字节不变，原归档只追加，候选与评估关联一致，Train/Validation/Test 输出隔离。连续会话用两个候选检查原生会话 ID 沿用、第一步不重放、第二步恰好执行一次。工具与最小 provider 位于 `tools/verify_terminology_resume.py`、`tests/support/terminology_components.py`，不依赖真实模型服务。

复现时将基线提取到临时目录，在 CO-RSI/v1_mvp 使用同一 Python 环境执行下列命令。工具自动创建并清理自己的运行目录；连续会话测试在临时副本原路径升级源码，保留既有 dispatch 路径约束。

```bash
mkdir -p /tmp/corsi-terminology-latest-base
git archive ea3abfb7 CO-RSI/v1_mvp/src CO-RSI/v1_mvp/library CO-RSI/v1_mvp/config CO-RSI/v1_mvp/scenarios/algotune_convolution/recipe.yaml | tar -x -C /tmp/corsi-terminology-latest-base
PYTHONPATH=src:. python tools/verify_terminology_resume.py --baseline-root /tmp/corsi-terminology-latest-base/CO-RSI/v1_mvp
```

## 限制与交付状态

完整集成中 ACE 多轮反思仍失败：派生输入变化后 `_retry_tasks` 沿用原 `content_id`，评分器报告 `AdapterError: ACE original task input changed`。已在未修改的 `ea3abfb7` 临时副本执行同一测试并复现（1 failed），确认是基线既存问题；本次未夹带修复。复现节点为 `tests/integration/test_native_methods.py::test_public_method_modification_final_audit_transfer_and_resume[ace-searchqa]`。

以上验收包含模拟 provider 和真实受管子进程，未调用真实模型。Docker/task image、独立锁环境安装包端到端、FlashRSI 源码、可选 qa 数据依赖、Windows 特定场景按既有环境条件跳过，没有扩大跳过范围。`process` 仍是可信进程生命周期模型，Scope 视图和 Diff 检查不构成宿主机 OS 文件隔离；容器隔离能力未在本次环境重验。

残留旧名按用途保留：兼容导入/参数/读取规则、固定前版本样本、历史记录、外部项目原名及引用，以及表示可观测能力的普通词（如 observable_model_messages、unobservable）。不存在另增 Optimizer 或 Verifier 运行时模块。

用户已授权提交。权限修复独立提交为 `47574bc7`，术语迁移与兼容层随后单独提交；未合并或推送。主检出改动保留；worktree 中只保留源码、配置、测试、复现工具和必要文档。未运行格式化或静态检查。当前架构 SVG 已渲染检查文字标签与布局；文档元数据和索引通过项目同步工具收尾。
