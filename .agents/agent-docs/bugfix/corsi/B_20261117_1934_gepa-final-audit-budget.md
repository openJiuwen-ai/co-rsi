---
id: B_20261117_1934_gepa-final-audit-budget
title: GEPA 搜索题次预算误阻断最终 Sealed 审计
type: B
author: longyongliu
author_email: longyongliu@huawei.com
created: '2026-11-17'
updated: '2026-11-17'
designs: [D-20261117-1140-corsi-flashrsi-miniagent-alignment]
modules:
- library/orchestrators
- src/corsi/run
files:
- src/corsi/run/native_methods.py
- src/corsi/run/resource_transfer.py
- tests/kernel/test_gepa_audit_budget.py
- tests/run/test_native_methods.py
---

# GEPA 搜索题次预算误阻断最终 Sealed 审计

用户授权按固定集重新运行MiniAgent主表矩阵。启动前代码核对发现：100 Train／50 Gate、batch3、1 epoch的GEPA搜索预算为1954题次、34步；该预算只统计Train/Gate。公共审计路径检查当前累计题次加Sealed题数时仍使用同一上限，因此搜索接近上限后，最终300题留出评测可能被拒绝。此时尚未发起本批真实模型请求，不是已观察到的模型效果失败。

C增加独立flashrsi_gepa入口，完整委托A的PopulationOrchestrator。prepare沿用A的原参数校验、搜索额度推导与逐题分数需求，但最终审计初始限制不继承搜索额度；A搜索仍通过公开set_metric_limit设置原1954题次限制，正常返回后C通过同一接口清除该搜索限制。已结束运行恢复时可能跳过run，故prepare也必须采用无搜索限制的初始状态。该边界仅分开搜索预算与最终评测，不增加搜索步数或候选，不修改A/B，不改变Token、费用、期限、权限、计量或最终选中版本校验。

入口及依赖源码继续参与现有运行身份，来源方法识别接受新的GEPA编排别名。普通population入口及Jiuwen既有流程不变。旧运行使用原镜像，新代码必须用于新目录；不能把旧Recipe身份改写为新入口。

Linux network:none回归102 passed、8 skipped、0 failed（806.69秒），gepa-final-audit-budget.xml。完整100/50/300运行34步，实际搜索消耗超过1654但不超过1954后，首次300题审计通过；另一例先重建Kernel并恢复已结束结果，再首次执行审计，通过且搜索/审计重入不产生重复事实。普通population仍保持1954初始化限制，非法搜索预算仍拒绝，新旧GEPA完成与迁移方法识别通过。4项快测另有gepa-final-audit-unit.xml，不重复计入独立场景数量。

8项跳过均因隔离容器未挂官方参考；挂载本地FlashRSI后逐份比对八份MiniAgent实验YAML，8 passed（4.24秒），gepa-final-reference-eight-rerun.xml。第一次补验因挂载/candidate层级过浅，测试默认路径表达式提前求值触发IndexError，8 failed的gepa-final-reference-eight.xml保留；仅改变挂载目录层级，没有改配置、参数或生产代码。上述收据位于本地忽略的v1_mvp/.cache/validation，两个关键收据也复制到本次固定批次evidence。

修复后的独立Linux镜像经18次正式doctor/离线prepare和10组输入配对通过，真实合成Task/文本Worker/Agent Worker编辑共8次HTTP、10068 Token，外部计量完整；与正式Benchmark测量分开记录。该冒烟验证传输和资源写回，不证明GEPA收益。新固定集批次现已启动3并发，尚无完整成绩，详见local_runs/20261117-miniagent-fixed-aligned/README.md及C记录第90节。A/B及原算法文件没有本次新增改动。
