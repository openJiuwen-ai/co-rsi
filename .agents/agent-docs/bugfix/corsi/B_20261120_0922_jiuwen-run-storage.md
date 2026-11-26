---
id: B_20261120_0922_jiuwen-run-storage
title: Jiuwen联合组执行设施失败与Linux卷独立迁移验收
type: B
author: longyongliu
author_email: longyongliu@huawei.com
created: '2026-11-20'
updated: '2026-11-20'
designs: []
design_note: 已授权适配验收的局部部署配置调整，复用现有Runner和Broker；不新增公开能力或修改A/B内核。
modules:
- library/operators
files: []
---

# 实际故障

20261119-jiuwen-joint-completion联合组有3条Test execute失败计分。原执行result.json分别记录：PermissionError（child-scopes/.archive临时文件原子替换为PID路径被拒绝）、Broker delete HTTP408、Broker create HTTP408。三份finished.json均存在，不等于成功返回Target输出或完整计量。三条均未生成agent-output错误产物，不能误说成3次模型答错或3次首Token超时。

只读Broker卷复查175次执行均cleanup_confirmed，173条有正常结果，2条无result/audit；另1条在Broker前的child-scope写入失败。旧报告的不完整计量原样保留，不从无审计推断零调用，不补写账本。Docker恢复后无运行中业务容器，仅两个已退出旧Broker；未自动恢复旧批次。

# 处理与边界

Broker恢复相关已存在修复由B_20261119_1951维护，本任务不再修改公共kernel/substrate。Windows挂载路径的原子替换拒绝未声称已在内核修复。后续独立验收将运行目录写入Docker Linux命名卷，宿主仅接收关闭后的报告副本，避免本次失败所在的Windows共享目录写入路径；不重试旧题、不改变旧运行身份。此部署规避不承诺所有IO或HTTP故障均不会发生。

Optimize完整JSON信封问题及C修复续写B_20261119_1004。新控制端镜像acceptance-20261120-01包含已存在执行恢复修复和C补丁修复；安装字节验证通过。冻结迁移保留源的Task镜像timeout-20261119-01及模型/输出/时限，避免改变迁移目标契约；源只读挂载。

# 独立验收范围

用户明确要求依次完成联合组验收、小规模冻结迁移和交付，重点是适配。源联合组本身未通过总体验收，但既有selected_resources接口确认可读取非初始选中版本2af27792feae8ad1738ca62caa9d75631398ed04778015da9de6ad5cc4abd2da。实际修改prompt及Skill，agent.yaml未改。迁移不使源旧验收或缺失计量变成通过。

新批local_runs/20261120-jiuwen-nq-acceptance：NQ基线和冻结迁移各只评Test4，零Worker、零模型重试；引用MODEL_NAME，Target16384，既有10轮/11物理请求和300秒Target预算。数据固定seed42、16/10/4，Train/Validation不执行。新增已知Token软限额100000，每阶段50000，处于原350万批准范围内；旧已知2947227及4条不完整记录另保留，不把软限额冒称完整账单上限，价格未知。

两份doctor及offline prepare通过且model_calls=0。配对确认相同dataset与Target、loop.max_attempts=0，迁入prompt/skill/config字节逐项等于源选中版本，并证明非初始；运行目录位于Linux卷。基线已启动；后续须评分4/4有效、用量完整、Broker持久审计和资源缺席、resume零新增调用后，才进入/接受下一阶段。结果续写本记录及本地C开发验证记录。

证据：local_runs/20261120-jiuwen-failure-audit/broker-audit.json、worker-records.json、target-failures.json及新批evidence/input-verification.json。一次挂Docker socket的审计命令被自动审批拒绝，未执行；改为无socket、只读状态卷审计及宿主CLI资源核对后完成，没有请求扩大权限或绕过拒绝。

## 真实验收结果

2026-11-20 09:28两个阶段通过：基线4/4有效、F1 0.5708333333、16166 Token/8请求；冻结迁移4/4有效、F1 0.5375、16811 Token/8请求。合计32977 Token/16请求，均零Worker、failure_scored=0、usage_context.incomplete_usage和unknown_call_counts均0，恢复零新增调用。Broker持久审计完整，所有本批Task/Gateway/网络均缺席，Compose正常down，Linux运行卷保留。

真实消费复核：两组各4条Task产物均绑定单一冻结快照，4次Skill读取、8次可信profile模型调用；迁移输入字节匹配源选中资源。actual-consumption.json记录基线快照57c087f5…及迁入后新根89e2a177…；不要求迁入根ID等于源有父版本的ID。源prompt/Skill修改已被迁入，agent.yaml也按声明复制，未声称三类均发生修改。

本次验证目标是适配、资源消费、独立判分、计量、清理和恢复，小样本F1差异不作算法收益结论。旧联合组3条设施失败和旧计量缺口不改写；新Linux卷8条执行未复现Windows重命名错误或Broker408，但不据此承诺故障永不发生。Optimize新信封修复通过真实旧响应的实际C桥离线回放，未为该修复另发Worker真实调用。结果入口local_runs/20261120-jiuwen-nq-acceptance/RESULTS.md，收据为evidence/{baseline,transfer}-accepted.json及actual-consumption.json。未提交或推送。
