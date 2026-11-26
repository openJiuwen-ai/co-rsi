---
id: F_20261105_1718_operator-registry
title: 算子注册与名称发现实施
type: F
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
modules:
- src/corsi/kernel
- library
files:
- src/corsi/kernel/registry.py
- src/corsi/kernel/recipe.py
designs:
- D-20261105-1718-operator-registry
---

# 算子注册与名称发现实施

本特性提供独立于 CLI 的算子注册、查询及 Recipe 简写。当时的注册规约编号为 S_13；现行契约由 [S_01 注册与查询](../specs/corsi/S_01_operator-contracts.md#8-算子注册与查询) 和 [S_11 算子引用](../specs/corsi/S_11_recipe-assembly.md#322-算子引用与冻结身份) 维护，设计见 [D-20261105-1718-operator-registry](../designs/archive/D-20261105-1718-operator-registry/design.md)。

## 实现范围与决策

内置六个算子通过独立注册表映射到可导入引用，公开 register/resolve/list。注册及查询只处理元数据，实际组件检查仍在原受管进程进行。Recipe 使用 `use` 表示注册名，与 `module/name` 互斥；AlgoTune 配方已采用 use，Python 场景的显式引用继续保留。

生效配置只保留完整引用，因此无需将注册表序列化、传入 Kernel 或添加恢复分支。相同短名称与完整引用进入同一配置和身份校验链路。注册表不维护参数默认值，不进行目录扫描或第三方包自动导入。

设计的验证场景分别落在独立的 `test_recipe_registry.py` 和 `test_operator_registry.py`，保留已有 Recipe 测试文件。这是按测试职责细分文件的实现安排，未改变契约。为通过既有 Ruff 格式规范，本次触及的 recipe.py 同步格式化；其他继承代码未批量整理。

## 基线与隔离

工作位置为 `.worktrees/operator-registry`，分支 `feat/operator-registry`，Git 基点 `773bc4b23baf375c2020b565effaf2feab8c9ba0`。该基点不包含依赖的 Recipe 开发及测试目录整理，因此建 worktree 时复制了原工作区的开发文件，完整基线哈希保存于 `.agents/local/operator-registry/baseline.json`。检视以这份复制基线为准，不能将所有 `git diff HEAD` 归为本次改动。

本次新增 registry.py 及四个测试/替身文件，修改 recipe.py、AlgoTune YAML 和两个 README。原工作区不由本任务修改，凭据未复制。正式设计与 Spec 随开发提交；个人规范与过程证据保留在 worktree 本地管理区域。

## 验证证据

运行环境复用原项目锁定依赖的 Python 3.13.14，设置 `PYTHONPATH=src:.` 并从 worktree 的 `CO-RSI/v1_mvp` 执行；已核实 recipe 和 library 的导入位置均在 worktree。测试使用确定性模型替身，不读取真实 API 凭据或调用真实服务。

- 注册表单测 29 项通过；针对 registry.py 的覆盖率为 100%（45 条语句），不代表整个框架或子进程覆盖率。
- 配置与集成定向测试 22 项通过，包含新注册用例及原 AlgoTune 配方/Python 入口。覆盖 YAML/Python 等价、结构错误、参数与能力检查、自定义目录的六步执行、恢复复用和实现变更拒绝。结果见 `.agents/local/operator-registry/targeted.xml`。
- code-quality 检查针对本次六个 Python 文件：0 required、0 review、0 missing required rules、0 skipped、0 failed；Ruff 格式检查通过。
- 离线构建 sdist 与 wheel 成功；在隔离目录解压 wheel，六个注册引用均从构建产物导入成功。

完整离线回归命令为 `PYTHONPATH=src:. /Users/z2tng/dev/co-rsi/CO-RSI/v1_mvp/.venv/bin/python -m pytest tests -q --junitxml=../../.agents/local/operator-registry/regression.xml`，结果为 **583 passed、5 warnings、228.87 秒，退出码 0**。警告为已有 SDK 的 Pydantic/SQLAlchemy 弃用提示。候选文件哈希及相对复制基线的变更补丁保存在 `.agents/local/operator-registry/candidate.json` 和 `implementation.patch`；测试 SDK 日志移至同目录 `sdk-logs/`。

## 检视结果与交接

按 jw-review 检视本次九个项目文件及对应 S_11/S_13 文档，追通注册 → Recipe 展开 → 受管组件校验 → 公共装配 → 保存身份 → 恢复对比链路。在此范围内未发现可确认的 P0–P3 问题。注册目录不引入新的执行器或持久化状态，原 Kernel 和公开阶段契约保持不变。

额外使用 AST 对照确认 recipe.py 原有定义中仅 `load_recipe`、`normalize_recipe` 发生语义变化，新增 `_operator_reference`；其余差异来自格式化。模块方法、配置、能力检查仍在原检查链路，未知名称和互斥字段在进入检查进程之前失败。

本检视是自动代码检视，不等同于人工代码审查或用户验收。设计保持 active/in-development，等待交付确认。注册表开发已提交为 `39e3796`。

验证结束时发现原工作区已有基线之后的其他修改，涉及 pyproject.toml、assembly、runtime、archive、evaluation_records 和 snapshot_store。本任务未写入这些原工作区文件，也未将新变化覆盖到当前 worktree。以上证据只适用于复制基线加本特性；后续合并这些变化需要重新检查受影响的装配及恢复测试。

## 已知边界

发现仅覆盖显式注册目录；第三方自动发现留待后续设计。统一 CLI 由 [CLI 特性](F_20261105_1744_unified-cli.md) 提供。此次验证不证明真实模型质量、第三方未知实现或其他操作系统。公开接口变更仍需人工代码审查。本次未推送远端。

## 合并验收

2026-11-05，将注册表提交 `39e3796` 合入 `co-rsi-architecture`，当前分支的 Recipe、统一 CLI 与测试重组提交为 `a4f1fba`。保留 CLI 的 S_12 编号，将注册表规约调整为 S_13 并同步引用。合并后的源码相对当前分支只修改 Recipe 解析器并新增注册表模块，CLI、取消、恢复和只读报告实现均保留。

在主工作区 `CO-RSI/v1_mvp` 使用 Python 3.13.14 执行 `.venv/bin/python -m pytest -q`，结果为 **594 passed、5 warnings、277.77 秒，退出码 0**；JUnit 独立计数确认 594 项、无失败、无错误、无跳过。警告来自依赖库弃用提示。证据保存在 `.agents/local/operator-registry-merge-20261105/regression.xml`，运行终态保存在 `.agents/local/artifacts/logs/registry-merge-regression-tfzpmvez/run.json`。本次验收覆盖合并后的自动化行为，未调用真实模型服务。
