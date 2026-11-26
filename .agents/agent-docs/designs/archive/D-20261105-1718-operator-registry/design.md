---
id: D-20261105-1718-operator-registry
title: 算子注册与名称发现方案
type: D
slug: operator-registry
status: superseded
stage: archive
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
reviewers:
- 用户（会话确认）
approved-date: '2026-11-05'
created: '2026-11-05'
updated: '2026-11-23'
domain: core
modules:
- src/corsi/kernel
- library/operators
files:
- src/corsi/kernel/recipe.py
scope: 六步算子的显式注册、查询、短名称解析及 Recipe 接入
related:
- D-20261105-1420-basic-operators
- D-20261105-1541-recipe-assembly
- D-20261116-1028-evolution-orchestrator
archived-date: '2026-11-23'
superseded-by: D-20261116-1028-evolution-orchestrator
---

# 算子注册与名称发现方案

> 2026-11-23 维护位置调整。整理前阶段为 active，状态为 in-development。归档保留原方案和当时的评审依据。

- 分阶段短名、显式绑定及实现身份。[六阶段、注册与证据交接](../../active/D-20261116-1028-evolution-orchestrator/design.md#六阶段注册与证据交接)

本方案让 Python 调用方和 Recipe 使用统一名称选择六步算子，并能查询已注册实现。注册表保存可导入实现的引用，现有 Recipe 层负责实际组件校验和运行装配；能力独立于 CLI。

## 1. 背景与范围

当前 `kernel/recipe.py` 仅接收 `module/name/config`，通过受管子进程导入选定实现，核对阶段方法、参数及能力。`assembly.py` 保存展开后的配置和实现摘要，恢复时核对身份。上述行为已由当前工作区代码确认。

本次是独立的新能力设计，扩展 D-20261105-1541-recipe-assembly 的组件引用入口。该设计的初始化、持久化、能力校验和恢复规则继续有效。用户已确认独立于 CLI 的开发方向；用户已在会话确认本方案范围，按本文接口及边界交给 jw-dev。

首版提供内置显式注册、Python 自定义注册、按阶段列举以及 Recipe 短名称解析。发现指查询注册目录，不包含扫描文件目录或自动加载第三方包 entry points。CLI、Target/Benchmark 注册、流程拓扑变更与热更新不在本次范围。

## 2. 约束与关键取舍

使用实例注册表，不使用可变全局单例。默认工厂每次返回独立的内置注册表，自定义注册通过参数传入配置入口，避免测试或调用方之间共享注册状态。代价是自定义调用方需要显式传递对象。

注册只保存阶段、短名称、Python module 和对象名，不接受活对象或构造回调，不导入模块。这样列举不会执行插件代码，选定实现仍走既有进程检查。注册成功仅表示名称映射合法，不表示组件已通过执行契约校验。

同阶段重名一律报错，包括重复注册同一实现；跨阶段允许同名，解析以 Recipe 所在阶段为准。不提供隐式覆盖或搜索多个阶段的回退，避免行为受注册顺序影响。

相比目录扫描和 entry points，显式表适用于当前六个内置实现，行为可预测且无新增依赖。未来若出现第三方分发需求，可增加发现入口，继续遵守相同冲突和校验规则。

## 3. 目标 API 与数据

新增模块 `corsi.kernel.registry`，以下为目标接口，尚未实现。

```python
@dataclass(frozen=True)
class OperatorEntry:
    stage: str
    name: str
    module: str
    implementation: str

class RegistryError(ValueError): ...

class OperatorRegistry:
    def register(self, stage: str, name: str, *, module: str,
                 implementation: str) -> None: ...
    def resolve(self, stage: str, name: str) -> OperatorEntry: ...
    def list(self, stage: str | None = None) -> tuple[OperatorEntry, ...]: ...

def builtin_registry() -> OperatorRegistry: ...
```

阶段限定为 select、rollout、diagnose、mutate、guardrail、gate。短名称采用 `[a-z][a-z0-9_]*`；module 和 implementation 使用与现有 Recipe 一致的点分 Python 标识符约束。列举按阶段和短名称排序，返回不可变记录，不暴露内部可变字典。未知阶段、未知名称及冲突均抛出 `RegistryError`，错误带阶段与名称。

内置映射使用当前六个实现：

| 阶段 | 注册名称 | 实现 |
| --- | --- | --- |
| select | greedy_best | library.select.greedy_best.GreedyBest |
| rollout | full_or_random_sampler | library.rollout.full_or_random_sampler.FullOrRandomSampler |
| diagnose | raw_passthrough | library.diagnose.raw_passthrough.RawPassthrough |
| mutate | direct_llm_patch | library.mutate.direct_llm_patch.DirectLLMPatch |
| guardrail | syntax_check | library.guardrail.syntax_check.SyntaxCheck |
| gate | simple_hillclimb_gate | library.gate.simple_hillclimb_gate.SimpleHillclimbGate |

## 4. Recipe 接入与失败语义

为 `load_recipe` 和 `normalize_recipe` 增加可选关键字参数 `registry: OperatorRegistry | None = None`。省略时创建内置注册表；传入时使用调用方提供的目录，不隐式合并。自定义目录可以由 `builtin_registry()` 创建后追加。

六步算子支持两种形式，`config` 均默认为空映射：

```yaml
operators:
  select:
    use: greedy_best
    config: {}
  rollout:
    module: library.rollout.full_or_random_sampler
    name: FullOrRandomSampler
    config: {}
```

`use` 表示阶段内注册名，与 `module/name` 互斥。显式 Python 引用必须同时包含 module 和 name。只有 operators 支持短名称，Target、Benchmark 和 Worker 的引用规则不变。空 module 或非法额外字段不得被解释成短名称回退。

调用链为：解析公共结构 → 根据阶段展开短名称 → 复用现有 `_reference` 与受管 `ComponentCheck` → 返回 `ResolvedRecipe`。注册表解析错误转换为带 `operators.<stage>.use` 路径的 `RecipeError`；选中实现不存在、方法或配置不合法时继续沿用已有组件检查错误。列举时不导入，实际归一化时才验证实现。

## 5. 持久化与兼容

`ResolvedRecipe.config` 仅保留展开后的 module/name/config，短名称不进入运行行为身份，也不持久化注册表。短名称和对应显式引用必须生成完全一致的生效配置与实现信息。

因此 `assembly.py` 在新建时复核和恢复时重建配置，无需取得原来的自定义注册表。已有运行恢复仍依赖保存的显式引用与源码摘要；后续短名称映射变化不改变已有运行。若恢复时额外提供重新解析的 Recipe 且实际映射变化，现有身份比较必须拒绝。

原显式引用、直接构造 Kernel、旧 AlgoTune 场景和已有运行记录保持可读。schema_version 保持 1，因为保存格式不变；增加的是配置输入简写。首版不承诺将含简写的新 Recipe 交给旧版本加载。

## 6. 实施与文档维护

实现顺序为注册表及单测、Recipe 接入及参数化测试、公共装配恢复验证，最后更新示例和契约。测试按当前目录结构放在 `tests/kernel/test_registry.py`、`tests/kernel/test_recipe.py` 和 `tests/integration/test_recipe_assembly.py`，共用替身放在 `tests/support`。

开发阶段更新 S_11 的算子引用和配置入口，增加独立注册规约（使用届时尚未占用的 Spec 编号），将 AlgoTune Recipe 的六步引用改为内置短名称，并在 README/library README 说明查询及自定义注册用法。Target、Benchmark 和 Worker 示例继续使用完整引用。

实施记录按 jw-dev 放在 features，引用本设计并记录实际验证；jw-review 检查基线至候选的差异和恢复边界。当前 worktree 基线继承了主工作区未提交的 Recipe 和测试整理，须以 `.agents/local/operator-registry/baseline.json` 区分本次修改，不能把继承内容算作本次实现。未经用户提交授权不产生提交。

## 7. 验收场景

| ID | 入口和场景 | 可观察通过条件 |
| --- | --- | --- |
| R-01 | 默认目录列举全部或指定阶段 | 精确列出六个内置项；顺序稳定；两份目录互不污染；不导入算子模块 |
| R-02 | Python 自定义注册及解析 | 可定位自定义实现；同阶段重复、非法名称和未知阶段明确报错；返回记录不可修改 |
| R-03 | 短名称和显式引用分别加载 | YAML 与 Python 的生效配置、实现信息一致；输入映射未被修改 |
| R-04 | 未知名称、错误阶段、额外字段 | 报告具体配置路径；不创建正式运行，不调用模型或准备 Benchmark |
| R-05 | 注册错误实现或非法组件参数 | 注册目录可列举，选中后由既有组件校验拒绝；不绕过能力限制 |
| R-06 | 通过自定义目录创建并运行、随后不提供目录恢复 | 使用确定性替身完成六步、保存结果和恢复；不重复模型调用或晋升 |
| R-07 | 运行后改变同名映射 | 不带新 Recipe 的恢复仍使用保存实现；携带指向不同实现的新 Recipe 则报告身份冲突 |
| R-08 | AlgoTune 配方与既有显式引用回归 | 短名称配方完成离线基线评估；原配置入口和相关 Recipe 回归通过 |

验证不需要真实模型凭据。行为测试使用既有 Python 环境，确保 worktree 的 src/library/tests 为实际导入路径；受管子进程测试确认正常结束。用户此前明确要求 code-quality 规范检查，开发阶段遵循该要求执行适用检查，不将 jw-dev 的默认跳过检查解释为取消用户要求。

## 8. 已知限制与交接

发现仅涵盖已经显式注册的条目，安装第三方包本身不会自动注册。注册表是配置准备阶段对象，调用方应在加载 Recipe 前完成注册，不提供并发修改保证。实现身份仍沿用现有模块文件摘要，未扩展为完整依赖闭包证明。

本方案范围已获用户确认，进入 jw-dev，开发完成再进入 jw-review；设计状态、测试完成和人工验收分别记录。实际实施及验证记录于 features。

## 9. 设计确认

2026-11-05，用户在对话中确认当前方案范围可接受。确认方案使用 `use` 表示注册名，与 `module/name` 互斥；注册名在配置阶段展开，完整引用持久化。用户同时明确后续设计须先在对话说明、确认后再写文件，本次按对话确认更新此前草稿。

## 高阶算子关联：高阶算子目录扩展关系

关联设计：[六步算子与策略组合](../D-20261105-1420-operators/design.md)（D-20261105-1420-basic-operators）。2026-11-05 用户确认详细规则并授权开发；既有其他设计决定继续有效。

六个高阶算子实现并通过各自契约验收后，追加内置注册条目，继续使用按阶段的 use 解析和完整引用持久化。既有六个默认名称保持不变，注册协议、冲突语义、列举排序及恢复机制无需因策略增加而改变。

本次仅扩展内置目录，不增加扫描目录、自动导入第三方包或进程内活对象注册。各策略的配置及能力检查仍归 Recipe 和实现自身。
