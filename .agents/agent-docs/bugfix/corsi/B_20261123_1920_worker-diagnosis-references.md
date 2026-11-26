---
id: B_20261123_1920_worker-diagnosis-references
title: Worker诊断字段遗漏与日志路径误引用的请求约束修复
type: B
author: longyongliu
author_email: longyongliu@huawei.com
created: '2026-11-23'
updated: '2026-11-24'
designs: []
design_note: 现有结构化诊断契约的C侧明确缺陷修复，不改变接口、算法、持久化或评分，无独立设计。
modules:
- corsi/orchestration
files:
- library/operators/diagnose/native_methods.py
- tests/library/operators/diagnose/test_opro_train_projection.py
- src/corsi/orchestration/worker_capability.py
- tests/library/operators/diagnose/test_worker_diagnosis_contract.py
---

# 根因与证据

基于6a7e907d的本地批次20261123-jiuwen-current-6a7e907d中，SearchQA component第1号尝试的部分finding缺少components；GEPA第4、5号尝试把agent-outputs/*.json加入paths。三条诊断均被现有严格解析器正确拒绝，未产生这些尝试的候选；不能解释为Task答题、评分或计量失败。原提示词列出了六字段，但“输入中出现的路径”没有明确区分父本资源和轨迹产物；模型未遵循字段要求。提示补强可以降低此类错误，不能保证真实模型绝不再违规。

原始执行身份依次为21406c2165fffc5152edd3214ad69c72d9090cbd3ff218bd7869f05a2333dec7、3cf9a4bf963e9ae5b0ae5e6f6fbc2f76ed7fc83cf7c94a5d904e2073c3aa8cc4、8c1b759e83e813dd00d929088768bf5782f4cdbe9fce90ba2d59acbb85fc6645。摘要见该批次evidence/failed-diagnosis-contracts.json；原Archive未改写。

# 修复与边界

WorkerText仅对现有结构化诊断协议补充完整JSON示例、逐项六字段要求及当前files/components/Train task_id精确允许列表，明确日志和历史路径只能用文字描述。原请求不原地修改，实际投递请求另存diagnosis-effective-input-*阶段产物。GEPA已验证Train后投影会省略split，仍按其当前task_id集合约束；显式非Train输入不补强。现有调用入口继续负责Train隔离，此处不是新的权限检查。

不修改A/B算法或校验器，不自动补字段、删除错误引用、扩大资源范围或增加重试。修改请求和其他协议保持原行为；历史查询保持既有额度与能力。适用于MiniAgent和Jiuwen的相同C侧绑定，不改对应方法参数。既有镜像和运行冻结身份不变，后续真实复验须使用新镜像及运行目录。

# 验证与交接

在现有Linux镜像中拷贝候选源码和测试至Linux临时目录，导入路径断言确保执行候选。离线回归80项通过，覆盖请求、component包络、component/GEPA等诊断、历史查询及方法修改；临时目录未复制pytest配置，另有3条已存在的unit标记未注册警告。另对三条真实失败输入离线回放：三条均得到精确允许列表，原失败输出仍全部拒绝，模型调用0。证据为该批次evidence/diagnosis-fix-replay.json和diagnosis-fix-regression.xml。

真实模型修复效果待新身份复验；本次未启动付费重跑，也未把历史失败改为成功。原五组基线和ACE结果保留；component/GEPA原组仍按含失败尝试记录，严格验收不因此放宽。后续优先复验受影响方法，无需仅因Worker提示变化重跑Target基线。

# 2026-11-24 原生诊断完整JSON代码块封装修复

SearchQA OPRO formal第四轮attempt-3-candidate-0诊断返回无效JSON，阶段按原契约失败后进入最终评分，不能宣称完成4轮16候选。前两份响应为正常历史查询，第三份为完整Markdown json代码块。原始响应SHA=6960ac72498b0f9ebba3dc87217a57a027b03a52d28a64c030d0c38f56247303。离线使用既有skill_patch.document去除完整外壳后，4项findings全部通过现有严格字段、当前Train task_id、路径和组件引用校验，模型调用0；证据r2/evidence/opro-formal-json-envelope-replay.json。component已有_ComponentText封装处理，原生MethodDiagnose却绑定普通WorkerText，属于C侧格式封装差异。

MethodDiagnose复用_ComponentText(ctx, operator.components)，保留既有TrainHistory和OPRO有界证据投影；原始Worker响应/用量先验证并记录，完整封装另记录diagnosis-envelope，仍由原生schema及引用校验最终判定。不修改A/B解析器、权限、评分、算法参数、历史查询额度，不补字段或修复不合法内容。适用于MiniAgent/Jiuwen相同C绑定。原运行及当前三项实验使用77d96ec1冻结镜像不变；修复必须新镜像和新身份验证，当前尚未构建/启动修复版真实重跑，不把离线回放写成旧组通过。

新增测试确认带json或无语言标签的完整代码块通过、原响应保留、仅一次模型请求，重复键/未知字段/Sealed引用仍拒绝。13项针对测试通过；扩大范围首轮82通过5论文夹具缺失失败，补挂只读examples/paper_refinement后87项及2子测试通过，保留两份JUnit，未改示例文件。证据native-diagnosis-envelope-regression.xml与native-diagnosis-envelope-regression-fixtures.xml。仍有现有unit标记未注册警告。未运行格式化/静态检查、未提交/推送，根README未改。下一步构建新身份镜像、验证安装来源并复查，再为受影响OPRO安排真实复验；其他运行不因代码工作区变化被中断。

## 2026-11-24 07:46 修复镜像验收与OPRO复验排队

修复版corsi-current:20261124-diagnosis-2b9b100a，image ID sha256:3a64f4f5fd912803646966fe85bf9d788b5bf911d26b0f77b56a77265d467f23。固定6a7e907d原始源码归档SHA278ccc429bdec778df083c31bb6e0c439a7da95b5444cb444e8bd01d830b4742，只覆盖WorkerText、native_methods及两份相关测试，完整清单在local_runs/20261124-native-diagnosis-envelope-image/image.json，uv.lock SHA与既有环境一致。安装来源核验390个Python文件一致，corsi/library均来自site-packages，MiniAgent及Jiuwen独立环境ready。镜像内150项和15子测试通过、模型调用0，证据installed-origin.json、verification.json、current-regression.xml。首次镜像测试未挂/test-resources而缺tests，补挂固定构建快照后完整通过，未改产品或示例。

本地retry_opro_envelope.py仅复用既有CLI及verify/audit/zero-call-resume函数，独立opro-envelope-retry-plan.json，不写主dispatcher计划；新服务Compose override仅替换jiuwen控制器镜像，现有Broker不重启，Task adapter仍固定原77d96ec1，与原配对基线保持一致。prepare生成的smoke-envelope-r2及formal-envelope-r2冻结Recipe逐字段仅name差异、Train/Val/Test SHA相等，doctor/prepare/alignment均零模型调用，收据在r2/evidence/*envelope-r2-alignment.out。按顺序等空闲实验名额后smoke->严格验收/零调用恢复->原32/16/32四轮四候选正式重跑；未通过不得进下一阶段。当前waiting_for_slot，未发真实修复版模型调用；AHE transport-r2和原两项OPRO保留运行。等待依据每15秒实际Docker容器ID，不以状态文件冒充进程存活。观察器和派生SUPERVISION已识别两个独立重跑计划；保持3实验上限，无累计Token/费用额度。后续仍须在主dispatcher排空后以验收通过的新source衔接适用冻结迁移，旧失败证据/账本保留，整批尚未完成。
