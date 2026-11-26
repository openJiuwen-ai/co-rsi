---
id: B_20261114_1736_declared-input-resources
title: doctor 输入文件误报与显式资源声明
type: B
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
modules:
- src/corsi
- src/corsi/kernel
- src/corsi/run
- src/corsi/adapters/benchmarks
files:
- src/corsi/doctor.py
- src/corsi/substrate/input_resources.py
- src/corsi/kernel/recipe.py
- src/corsi/kernel/assembly.py
- src/corsi/run/experiment.py
- src/corsi/run/experiment_run.py
- src/corsi/adapters/benchmarks/aime/benchmark.py
- src/corsi/adapters/benchmarks/searchqa/benchmark.py
- src/corsi/adapters/benchmarks/reference_answer.py
- tests/integration/assembly/test_input_resources.py
- tests/support/resource_components.py
- tests/support/experiment_profiles.py
- tests/adapters/benchmarks/aime/test_aime_scenario.py
- tests/adapters/benchmarks/searchqa/test_searchqa_scenario.py
- tests/integration/experiments/test_experiment_output.py
designs:
- D-20261114-1123-corsi-doctor
- D-20261105-1541-recipe-assembly
updated: '2026-11-16'
---

# doctor 输入文件误报与显式资源声明

本次修复 doctor 将任意嵌套 train、gate、sealed、manifest 字符串认作文件的问题。用户在对话中确认可选组件资源声明方案并授权实施；本记录补充既有 doctor 实施，不替代原 Runtime 和预检的验证记录。当前契约见 S_11 和 S_20。

## 根因与修复

通用环境检查通过字段名推断组件参数含义，导致数据集标签被当作缺失文件，也无法识别 dataset_path 等其他名称。修复后，组件在 normalize_config 后声明输入资源，受监督的 ComponentCheck 校验声明结构；doctor 按明确类型检查，文本和 JSON 均保留完整配置位置与原因。未实现声明的组件显示 skip，返回空列表表示明确无输入。

声明单独保存在 ResolvedRecipe，不并入组件实现指纹或持久化身份。AIME、SearchQA 及继承 SearchQA 的 QA 组件声明 manifest，HarnessSmoke 声明划分文件。没有批量给未知旧组件添加空声明，以免把未知输入误称为无输入。框架 target.source 按明确目录契约检查；数据缓存仍使用 Experiment 数据计划。

## 准备与恢复边界

Experiment 计划拥有待生成资源列表，按字段、绝对路径和类型精确匹配后延期检查；准备完成后检查临时目录中的实际资源，成功后才发布。原始路径在声明方法中已解析；临时准备目录与最终目录不同，因此只将计划根目录内的资源映射到本次准备目录，外部输入保持原路径。

已建立运行的恢复依赖冻结资源，保持不要求原始输入存在的行为。只有 prepare、尚未建立运行的 Experiment resume 继续检查输入。未支持资源声明的组件可正常使用，但不具备这一预检证明；文件内容、数据完整性仍由原准备器检查。2026-11-14 的修复未包含其他模型和后端字段识别规则、未注册 benchmark 的泛化错误或 Pi 超时实现；后端字段识别的后续修复见下节。

## 验证

使用项目 Python 3.13 环境，真实组件检查子进程和离线文件验证；不调用真实模型。分组验证结果如下；存在重叠及定向复测，不相加作为单次全量测试结果。

- doctor 与首批资源检查：20 passed。
- Recipe、装配、Experiment 配置和阅读视图：首轮 95 passed、5 failed；失败来自本次测试夹具缺少 Path 导入。修正后 Experiment 集成 4 passed、1 failed，剩余问题是把“输入尚未冻结”误用于整个输出目录恢复判断；分开目录恢复与输入检查后，该用例 1 passed。
- 新资源检查、AIME、SearchQA、QA 和 CLI：56 passed、2 failed、32 skipped。两项旧准备夹具只替换数据获取，未给已有 preflight 提供对应源清单和凭据；补充真实合成文件的清单与占位环境引用，保留完整校验，定向复测 2 passed。32 项 QA 测试因缺少可选 qa 依赖跳过。
- 新增“prepare 后删除输入再 resume”公共 CLI 回归：1 passed。失败发生在初始化前，已有文件树保持不变。

新增测试共 11 项：10 项 input_resources 测试及 1 项 Experiment 恢复测试。覆盖同名标签、其他名称路径、相对路径基准、非法声明、权限和文件类型、默认不导入组件、准备前后精确延期及临时目录验证、文本诊断、初始化失败无业务写入，以及真实内置 Experiment 数据计划。

复现时在 CO-RSI/v1_mvp 使用 `.venv/bin/python`，设置 `PYTHONPATH=src:.`；回环服务测试仅为测试进程移除 HTTP_PROXY/HTTPS_PROXY/ALL_PROXY 及小写同名变量。相关命令为：

```sh
python -m pytest tests/integration/test_input_resources.py tests/integration/test_doctor.py -q
python -m pytest tests/kernel/test_recipe.py tests/kernel/test_recipe_registry.py tests/integration/test_recipe_assembly.py tests/integration/test_experiment_output.py tests/test_experiment_config.py tests/test_experiment_output.py -q
python -m pytest tests/integration/test_input_resources.py tests/test_aime_scenario.py tests/test_searchqa_scenario.py tests/test_context_qa.py tests/integration/test_cli.py -q
```

本次没有运行格式化、静态检查或付费模型，也没有提交。未验证的可选 QA 数据准备不扩展为通过结论。修改基线包含先前未提交的 Runtime、doctor 和 Skill 工作；本记录只描述显式资源声明修复。

## 后端字段误报的后续修复

**原生后端字段只在已识别的组件配置中解释。** 2026-11-16 对 `993c8f61` 的复查发现：数据输入已改为声明检查，但 `agent.backend` 仍递归把 `environment`、`source_dir` 和 `python_executable` 字符串解释为路径。普通插件即使声明无输入，也会因为 `production`、`logical-dataset` 等标签不存在而被阻止启动。

`fix/corsi-review-followups` 工作区将检查限定到 `SnapshotHarness` 和 `NativeAgentClient` 的明确配置位置。普通插件通过组件校验和 `input_resources` 表达依赖，[S_20](../../specs/corsi/S_20_doctor.md) 已同步该边界。扩展 `NoInputs` 夹具后，真实 `doctor --components` 路径接受这些标签；原生后端仍检查缺失解释器，MiniAgent 容器及凭据检查也保持有效。相关用例见[输入资源测试](../../../../tests/integration/test_input_resources.py)和 [doctor 测试](../../../../tests/integration/test_doctor.py)。

包含 doctor、输入资源和 Broker 的首轮分组为 **52 passed、2 failed**。两项失败属于新增费用测试的价格夹具格式错误，修正及复测结果见[费用策略修复记录](B_20261116_1431_active-model-cost-policy.md)。本节保留 2026-11-14 的历史范围和结果，仅补充后端字段误报的后续修复。
