---
id: F_20261105_1611_recipe-assembly
title: Recipe 解析与公共装配实施
type: F
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
modules:
- src/corsi/kernel
- src/corsi/substrate
- src/corsi/adapters
files: []
designs: [D-20261105-1541-recipe-assembly]
---

# Recipe 解析与公共装配实施

本记录承接已确认的 Recipe 设计，记录公共配置入口、初始化恢复与 AlgoTune 接入的实现和验证。本轮实现与自动化验证已完成，公开接口和持久化交接保留人工代码审查。

## 关联依据

依据 [S_11](../specs/corsi/S_11_recipe-assembly.md) 的 R-01～R-08 和 [Recipe 设计](../designs/active/D-20261105-1541-recipe-assembly/design.md) 实施。沿用原 Kernel、快照、评估和计量语义；旧场景运行的兼容路径保留。

## 开发顺序与进展

依次完成三个可验证增量，进度在本节维护，实际证据在下节记录。

1. 配置解析、规范化与组件校验：完成，覆盖 R-01～R-03、R-08。
2. 准备交接、单一运行所有权与恢复：完成，覆盖 R-05～R-07。
3. AlgoTune 配方接入与回归：完成，覆盖 R-04 及公共链路。

## 实际实现与开发决策

2026-11-05：按用户要求将所有现有 Spec 的编号从三位补零改为最少两位，包含独立场景材料 S_09。同步正式文档和源码引用，历史本地运行证据保持原样。设计转入 active，尚未提交 Git。

配置入口位于 [recipe.py](../../../src/corsi/kernel/recipe.py)，公共装配位于 [assembly.py](../../../src/corsi/kernel/assembly.py)。配置检查使用既有受管执行器，在临时目录检查所选组件；准备使用同一执行机制，并以 Journal 的稳定键保存结果。初始化、执行与审计在同一运行锁内完成。Kernel 的直接构造与旧场景入口继续可用。

适配器通过 `normalize_config`、`prepare`、`from_runtime` 分别处理用户参数、固定任务资源和运行绑定。计量器独立于 Worker 是否存在而创建，可接收外部 Target／判分用量；价格表捕获为运行产物。AlgoTune 的 YAML 配方和 Python `build_recipe()` 都接入公共装配，数值环境身份由适配层维护。

初始身份保存预期根内容 ID，随后受管捕获核对该 ID，防止初始化尚未完成时将变化后的种子当成原输入。已保存生效配置和准备结果在装配时规范化映射顺序，避免 JSON 读取顺序影响既有执行编码中的身份比较。新建在开始准备前再次核对组件身份，拒绝加载配置后发生的实现变化。

## 与设计的偏差

行为边界沿用已确认设计。准备上下文额外提供仅写公开数组的 `write_artifact` 兼容方法，使原数值数据生成器复用同一保存路径；公开插件契约仍以 `write_bytes`、`write_json` 为主。运行初始化增加 `recipe:pricing` 完成点，保证价格源删除后仍能恢复同一计量依据。

## 实际执行与证据

本轮基于 `773bc4b23baf375c2020b565effaf2feab8c9ba0` 的工作区修改，在本机 macOS、Python 3.13 和既有虚拟环境执行。命令工作目录为 `CO-RSI/v1_mvp`，本次没有真实 API 调用。最终源码摘要和测试计数见本地证据 `../../local/recipe-development-20261105/verification.json`（未纳入 Git）。

- `.venv/bin/python -m pytest -q --junitxml=.../full-suite.xml`：527 项通过、5 项第三方 SDK 弃用警告，退出码 0。真实命令及结束状态保存在本地证据 `../../local/artifacts/logs/recipe-development-regression-wsy5k6zs/run.json`，输出见 `../../local/artifacts/logs/recipe-development-regression-wsy5k6zs/output.log`（未纳入 Git）。
- 检视修复后，`.venv/bin/python -m pytest tests/test_recipe.py -q --junitxml=.../recipe-final.xml`：36 项通过，退出码 0。结果见本地证据 `../../local/recipe-development-20261105/recipe-final.xml`（未纳入 Git）。专项覆盖新建／恢复、源码变化、截止时间、真实进程中断、准备重试、价格捕获、输入隔离和凭据不落盘。
- `.venv/bin/python -m pytest tests/test_recipe.py -k algotune -q --junitxml=.../algotune-final.xml`：2 项通过，33 项因选择条件未执行。使用实际 NumPy／SciPy 任务和受管子进程，验证 YAML 与 Python 场景接入；随后最终 36 项专项回归再次包含这两项。
- 文档检查确认 11 个 Spec 文件采用两位数编号，正式文档及源码引用没有旧补零编号；本轮文档链接、锚点、实现位置和 Design 关联校验通过。依赖通过 `uv lock --offline` 更新；按 jw-dev 约定未运行格式化或静态代码检查。

全量 527 项结果先于最后的配置检查清理、目录保护和组件变化检测修复；这些改动由 36 项 Recipe 回归覆盖；随后追加的内置参数边界修复另以 1 项定向测试验证。CLI、其他阶段能力或真实服务可用性不由本轮证据推断。

参数边界定向命令为 `.venv/bin/python -m pytest tests/test_recipe.py::test_builtin_parameter_boundaries_match_constructors -q`，结果为 1 项通过，退出码 0。该用例确认 `evidence_chars=0` 沿用现有算子语义，并在配置检查时拒绝不匹配的 `python_version`；结果见本地证据 `../../local/recipe-development-20261105/boundary-final.xml`（未纳入 Git）。

## 检视与修复

以 HEAD 为基线检视 Recipe 新入口、适配器交接、Kernel 锁提取、执行器实例化及对应 Spec。首次冒烟发现映射顺序造成恢复身份误判，修复后加入新建后立即恢复的回归。末次检视处理了以下 P2 问题：无关目录留下锁文件、退出未确认时清理检查证据、基线模式放行尚未支持的能力，以及配置加载后组件变化未及时核对。内置参数核对还修正了 `evidence_chars=0` 被过度限制的问题，并将语法检查版本不匹配前移到配置校验。

修复后增加真实输入和故障用例并完成上述专项回归。原始准备调用和失败执行产物保留，重试沿用原额度；未知退出状态保留临时证据位置。此次为自动检视，根目录 AGENTS 对公开接口与持久化变更要求的人工代码审查仍需在交付审查中完成。

## 验证结论

R-01～R-08 的本机离线与真实进程验证已完成。默认六步算子通过可控模型串联运行，模型调用、候选保存、Gate 接纳与恢复结果均有断言；AlgoTune 验证使用真实 CPU 数值评估。原场景兼容测试通过。设计保持 active，尚未提交 Git 或将设计归档为 shipped。

## 已知遗留

公共 CLI、统一发现机制及可选阶段能力不属于本项实现范围。本次未执行真实 API 演进，未验证其他操作系统。跨机器搬迁与完整依赖封装属于设计中的限制。
