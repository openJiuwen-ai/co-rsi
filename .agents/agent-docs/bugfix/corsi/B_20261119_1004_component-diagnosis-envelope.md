---
id: B_20261119_1004_component-diagnosis-envelope
title: 原生组件诊断混用路径引用及JSON代码块导致尝试失败
type: B
author: longyongliu
author_email: longyongliu@huawei.com
created: '2026-11-19'
updated: '2026-11-20'
designs: []
design_note: 已批准诊断失败排查的局部C侧修复，复用原诊断schema和严格校验，不扩大权限或新增执行及演进内核。
modules:
- library/operators
files: []
---

# 原生组件诊断输出适配

SearchQA三组32/16/32真实批次中，prompt-only的attempt-0/1把prompts/system.md填入findings.components，合法组件键实际为instruction；joint的attempt-0输出完整Markdown JSON代码块，内容本身能通过原schema。三次原生请求finish_reason均stop、用量完整，没有截断证据。输入JSON约130607至130879字符，存在Train证据截断，不能据此推断模型必然可正确诊断或减少输入就能解决。

仅在C的ComponentDiagnose原生文本桥追加合法组件键及路径/组件字段区别，保留原始输入与原始Worker响应。仅对完整json或无语言标记代码块复用既有strict document helper，拒绝重复键、额外前后文字或不合法JSON；继续由A原解析器验证完整schema、Train ID、可见路径和组件键。不得自动把路径猜成组件，不增加修复模型调用，不改变Optimize及其他方法默认桥行为。没有修改A/B公共代码。

离线回放三次历史响应：joint代码块解包后原校验通过，两份错误组件引用仍拒绝。新提示预防效果需要另行授权的真实调用，不能以回放证明已降低失败率。可复现脚本local_runs/20261119-jiuwen-diagnosis/replay.py及evidence/replay.json只读取旧归档，零模型调用，不覆盖历史结果。

当前源码回归335 passed、19 subtests passed、8 optional FLASHRSI_SOURCE skipped（28.13秒）；新wheel安装镜像回归同335/19/8（30.98秒），包括8个新增完整信封及错误引用负例。镜像为corsi-{corsi,jiuwenswarm-validation}:diagnosis-20261119-01，380个src/library安装文件校验通过，后端独立环境及依赖锁不变。初轮遗漏scenarios资产挂载的验证失败保留，补齐Linux临时测试资产后通过；另同步原component配置测试的既有batch20断言，未改变本组演进batch8。

用户批准后续六阶段累计350万Token软额度、现有模型引用及Target16384/Worker32768：诊断冒烟4/2/4一尝试；NQ初始/迁移各Test32零Worker；SearchQA三组32/16/32重复、数据seed42和run_seed43、两组各4尝试。阶段间检查用量和清理；冒烟诊断失败必须停止后续付费阶段。执行进展和最终结果继续记录于local_runs/C_开发与验证记录.md，不把授权当作执行通过。未自动提交或推送本修复。

## 2026-11-20 Optimize完整JSON信封补充

后续联合组attempt-3 optimize的mutation-response为472字符、完整json代码块，内部是一个合法operations对象，唯一操作指向prompts/system.md。A的parse_operations直接读取原文失败；复用strict document解包后，原parse_operations通过。不是截断、错误路径或无效JSON对象。

本次明确局部C修复：_NativeText增加私有patch_envelope标志，仅ComponentOptimize启用；与诊断共用完整json/无语言代码块解包和重复键拒绝，原始Worker响应先归档，A的操作schema及_Patch的Scope、预算、配置验证和原子提交保持不变。不抽取散落JSON、不修复内容、不自动重试，不向Optimize添加诊断专属提示。此项是对本记录先前“Optimize默认行为不变”的局部后续扩展；其他方法不变。

67项离线回归通过、8项依赖FLASHRSI_SOURCE的独立参考验证跳过（20.78秒）。三种信封均覆盖真实ComponentOptimize写入，以及Readonly、预算和agent配置拒绝；额外覆盖前后文字、重复键、断裂JSON、错误schema，负例均无部分修改、一次调用。原472字符响应离线回放通过；此次未重跑原失败attempt。证据local_runs/20261120-jiuwen-failure-audit/failure-regression.xml、classify_patch.py。新镜像corsi-{corsi,jiuwenswarm-validation}:acceptance-20261120-01已离线构建并核对安装字节。真实Worker补丁调用尚未复测；NQ后续只验证冻结资源消费，零Worker，不把迁移通过当作新Worker修复真实复测通过。

实际C桥回放另证：classify_patch.py将原resource-call归档直接作为模型替身返回给_NativeText(patch_envelope=True)，checked_response及原parse_operations均通过，原始响应保留、patch-envelope有记录、零模型请求。收据patch-replay.json记录摘要及唯一operations数量，不用手工解包结果替代实际C调用路径验证。
