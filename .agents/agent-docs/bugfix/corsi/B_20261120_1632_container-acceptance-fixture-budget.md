---
id: B_20261120_1632_container-acceptance-fixture-budget
title: 容器验收的数据缓存与配对预算未对齐
type: B
author: longyongliu
author_email: longyongliu@huawei.com
created: '2026-11-20'
updated: '2026-11-20'
designs: []
design_note: 已授权容器验收中的测试环境及单项测试配置修正，不改生产契约、算子或Broker守卫，无独立设计。
modules:
- tests/integration/sandbox
- tests/integration/experiments
files:
- tests/integration/sandbox/test_experiment_broker.py
- tests/integration/experiments/test_jiuwenswarm_skill_experiment.py
---

# 故障与证据

develop d24772ec容器验收使用固定已安装镜像corsi-develop-validation:20261120-02。第一阶段10项通过。后3项AHE通过；component在完成源演进、资源提交、选中与恢复检查后，进入NQ迁移时因未设置CORSI_DATASET_CACHE而KeyError。该分支明确需要已准备缓存，首轮运行器没有挂载；不是源演进失败。

公共GEPA流程的Target继承当前默认max_calls=11，测试Broker的gateway()仍硬编码10。正式保存的执行事实均报Broker create HTTP400；生产Broker明确检查Task请求不得超过授权cap，项目正式config/broker.yaml为11。原测试只断言baseline分数0，可能让设施失败混同业务错误；后续候选正确率断言暴露问题。原失败计量和收据保留，不能记为通过。

# 修正

仅在该GEPA测试的Target选项显式设置max_calls=10，与已有测试Broker政策一致；不扩大Broker限额或放宽任何请求校验。component重验只向外层验证器挂载既有只读NQ缓存并设置CORSI_DATASET_CACHE，Task继续无宿主挂载、零Worker迁移。生产代码、数据、评分与Gate不变。

只复测已明确授权13项中的这两个失败用例，用新Linux路径保存运行；保留首轮lifecycle-regression.xml及失败诊断。尚未执行真实付费模型冒烟，模型HTTP均本地替身。通过结果与独立清理核对将在本记录续写。

补缓存及请求上限后，component源演进/NQ基线/冻结迁移/恢复整项通过。GEPA的基线、候选与用量检查通过，随后配对检查揭示另一个测试前提差异：component基线继承execution_timeout=420、total_timeout=13820，GEPA继承720/23420。不能将不同比较条件视作同条件；在该测试共享options显式设置execution_timeout=60、total_timeout=300，并补充基线模型用量完整性断言，防止设施失败混同预期错答。生产配对检查不变，原两轮失败收据保留，剩余只补测同一已授权GEPA用例。

# 最终验证

最终GEPA补测1 passed（91.77秒）。按相同JUnit节点逐项对账，13项均有最新通过证据：transport 10 passed；首轮lifecycle 1 passed/2 failed；r2 1 passed/1 failed；r3 1 passed。没有把重复执行累计为15项，也不宣称首轮全部通过，零跳过。AHE覆盖多资源源演进与恢复，component覆盖实际候选资源消费及NQ配对基线/冻结迁移，GEPA覆盖公共基线/演进/冻结迁移/恢复。

只读Linux证据卷提取46份Broker范围登记，均cleanup_confirmed；宿主Docker CLI逐个检查精确归属的138个容器/网络均不存在，四个本次外层测试容器也已退出。未停止或清理其他窗口的MiniAgent服务。证据为根local_runs/20261120-develop-container-acceptance/的receipt-audit.json、scope-evidence.json、cleanup-verification.json及各轮XML。

测试使用已安装wheel，不用源码PYTHONPATH替代生产包；修正后的单个测试文件只读覆盖并复制到Linux临时目录。只读NQ缓存未交给Worker；NQ阶段零Worker。13项挂载Docker socket已有用户本次明确授权。所有HTTP模型调用均为本地替身，真实提供商调用为0，无.env挂载或根.env读改。生产代码及已冻结镜像不变；本轮测试配置和开发记录修正未自动提交或推送。
