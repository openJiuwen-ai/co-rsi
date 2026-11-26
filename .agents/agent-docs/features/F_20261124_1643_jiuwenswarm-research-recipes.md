---
id: F_20261124_1643_jiuwenswarm-research-recipes
title: Jiuwen公开方法研究配置与已验证条件同步
type: F
author: longyongliu
author_email: longyongliu@huawei.com
created: '2026-11-24'
updated: '2026-11-24'
designs: []
design_note: 用户明确同意将既有Jiuwen接入与方法验证条件同步到公共研究配置；沿用已实现的Harness、算法和配置协议，不新增公开能力、schema或执行内核，无独立设计。
modules:
- experiments/harness-method-comparison
- experiments/transfer
- tests/experiments/harness_method_comparison
- tests/run
files:
- experiments/harness-method-comparison/README.md
- experiments/harness-method-comparison/jiuwenswarm-searchqa-baseline.yaml
- experiments/harness-method-comparison/jiuwenswarm-searchqa-component.yaml
- experiments/harness-method-comparison/jiuwenswarm-searchqa-component-prompt.yaml
- experiments/harness-method-comparison/jiuwenswarm-searchqa-gepa.yaml
- experiments/harness-method-comparison/jiuwenswarm-searchqa-ace.yaml
- experiments/harness-method-comparison/jiuwenswarm-searchqa-opro.yaml
- experiments/harness-method-comparison/jiuwenswarm-searchqa-ahe.yaml
- experiments/harness-method-comparison/jiuwenswarm-hotpotqa-baseline.yaml
- experiments/harness-method-comparison/jiuwenswarm-hotpotqa-component.yaml
- experiments/harness-method-comparison/jiuwenswarm-hotpotqa-gepa.yaml
- experiments/harness-method-comparison/jiuwenswarm-hotpotqa-ace.yaml
- experiments/harness-method-comparison/jiuwenswarm-hotpotqa-opro.yaml
- experiments/harness-method-comparison/jiuwenswarm-hotpotqa-ahe.yaml
- experiments/transfer/README.md
- experiments/transfer/jiuwenswarm-nq-baseline.yaml
- experiments/transfer/jiuwenswarm-triviaqa-baseline.yaml
- experiments/transfer/jiuwenswarm-musique-baseline.yaml
- experiments/transfer/jiuwenswarm-searchqa-to-nq-transfer.yaml
- experiments/transfer/jiuwenswarm-searchqa-to-triviaqa-transfer.yaml
- experiments/transfer/jiuwenswarm-hotpotqa-to-musique-transfer.yaml
- tests/experiments/harness_method_comparison/test_jiuwenswarm_research_conditions.py
- tests/run/test_harness_selection.py
---

## 背景与范围

实际实验已覆盖Jiuwen的五种方法，但公开研究目录仅有component。原SearchQA component为batch20/2次，HotpotQA为32k/600秒，Prompt-only配置使用另一套小预算和重试条件，不能直接复现当前MiniAgent参数对齐批次。用户要求将已验证条件沉淀进experiments。

## 实施与决策

新增SearchQA/HotpotQA的GEPA、ACE、OPRO、AHE八份独立YAML，以及两项来源基线。更新现有component和三条迁移/目标基线，共19份Jiuwen研究条件，保持扁平、可独立加载的当前目录结构，不恢复旧_base组合目录。
以冻结运行配置为语义来源，只替换公开名称与通用Compose镜像名。component为batch8/4次，GEPA为epoch1/reflection3/11次，ACE保留原生流式推导，OPRO为4轮×4候选/完整Train32，AHE为4步/debugger8/既有MiniAgent编辑器30轮。算法参数、loop和evaluation按对应MiniAgent方法核对；AHE的独立Worker角色保留，不要求它与普通基线Worker通信选项完全相同。
Target统一为16384/300秒/10轮/11次HTTP，Worker普通调用32768/600秒，AHE编辑器另有1200秒时限。模型继续引用MODEL_NAME/WORKER_MODEL_NAME，无累计Token/费用限额，有限阶段/总时限仍按每个方法配置保留。
prompt/skill/config为现有加载范围；Prompt-only组件对照仅编辑prompts/system.md，skill/config只读。GEPA/ACE/OPRO不额外开放只读资源。三条公开迁移仍复用同类模板，README说明其他方法需同步来源、方法名、资源类别及源Task身份，不新增15份重复方法迁移YAML。
公共镜像为corsi-jiuwenswarm:latest，未写入本地缓存实验镜像、D盘路径、输出目录或结果。镜像缓存修复本身见B_20261124_1533_jiuwen-image-import-cache，诊断契约与OPRO证据修复见已有对应B记录。本轮没有更改公共内核或Harness实现。

## 真实验证状态与边界

README区分真实smoke通过、正式来源验收、HotpotQA AHE含两题工具参数错误完成、OPRO正式进行中及正式迁移待完成，不将可加载配置标成正式全绿。现有真实证据对应冻结配置和记录镜像；通用镜像标签需要重建并固定后才能用于新的可复现实验。本轮未启动额外付费实验。

## 离线验收

新增测试直接读取公开研究YAML，核对MiniAgent算法/数据/评估条件、来源基线Target一致、实际编译的原生Worker角色、OPRO完整Train评分、组件batch8及Prompt/Readonly权限。继承单类别配置的旧测试显式清空其自身只读类别，避免依赖公开模板先前的默认值。
首轮104通过、5失败：一项因测试容器缺默认价格文件，两项新断言错误要求AHE Worker与基线完全相同，一项Prompt范围断言误认为整个目录，一项旧夹具继承只读类别与自身类别声明冲突。修正测试假设/夹具，挂载仓库虚构价格样例供离线Doctor使用，保留运行保护和首轮失败收据。
复测109通过，测试用时68.63秒，外层进程70.797秒。范围为tests/experiments/harness_method_comparison全目录及tests/run/test_harness_selection.py；无网络、无Docker socket、不挂载.env，模型调用0。证据为local_runs/20261124-jiuwen-public-recipes/attempt-2/{command.json,public-recipes.xml,tests.out,verification.json}。
原两份OPRO配置SHA前后相同，公共文件更新未改变运行中的不可变镜像和已准备输入；实际两组容器持续评分，无新增失败。源映射收据local_runs/20261124-jiuwen-import-cache/public-recipe-sync.json。

## 检视与交付

按jw-review核对目录归属、研究配置和运行能力边界、字段配对、原生资源上限、独立评分/恢复语义及文档验证范围，未发现需要更改公共契约的问题。没有将临时批次脚本或历史结果复制进源码。
不修改根README/.env，不运行格式化或静态检查，不自动提交或推送。详细复现继续写入local_runs/C_开发与验证记录.md；正式OPRO及适用迁移仍由原监督目标继续完成。

## 2026-11-25 develop合并后更新

合并远程40be173f后，19项配方使用官方迁移器转为schema3，显式绑定当前算子与编排。保留原方法和数据条件，去除新编排不再调用的旧通用角色绑定，恢复Linux容器环境/来源的绝对路径。远程MethodDiagnose删除保持生效；诊断修复迁入现有OPROHistoryDiagnoser.prepare_input、structured_prompt.invoke和call_worker，不恢复旧调用链。详见B_20261125_0942_develop-integration。

本批旧冻结实验已收尾，结果留在local_runs，不作为新合并镜像真实验证。合并后最终300项定向离线回归通过：298项诊断/配置/Harness测试与2项OPRO/原生诊断端到端测试；均使用本地模拟模型，无付费调用。新完整Jiuwen Task镜像尚未重建，容器级五方法与付费验证未执行。根README保持远程内容，日常说明仅更新两个研究目录README。原先“OPRO进行中”等段落为当时验证状态，当前交付以本节及合并B记录为准。
