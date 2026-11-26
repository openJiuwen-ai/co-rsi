---
id: F_20261117_2150_jiuwenswarm-text-profile
title: JiuwenSwarm 文本提示策略、基础配置与最终输入核验
type: F
author: longyongliu
author_email: longyongliu@huawei.com
created: '2026-11-17'
updated: '2026-11-17'
designs: [D-20261117-2059-corsi-jiuwenswarm-text-profile]
modules:
- src/corsi/agents
- src/corsi/adapters
- experiments
files:
- src/corsi/agents/miniagent/qa.yaml
- src/corsi/agents/jiuwenswarm/__init__.py
- src/corsi/adapters/workers/native/client.py
- src/corsi/adapters/targets/harness/broker.py
- src/corsi/run/experiment.py
- src/corsi/agents/miniagent/profiles/benchmark_runtime/model_gateway.py
- tests/experiments/harness_method_comparison/test_jiuwenswarm_base_alignment.py
- tests/agents/jiuwenswarm/test_jiuwenswarm_profile.py
- tests/run/test_jiuwenswarm_profile_wiring.py
- tests/agents/jiuwenswarm/test_jiuwenswarm_prompt_guard.py
- tests/substrate/sandbox/test_model_gateway_prompt_audit.py
- tests/integration/harness/test_jiuwenswarm_profile.py
- tests/run/test_experiment_composition.py
- tests/run/test_jiuwenswarm_experiment.py
- tests/run/test_jiuwenswarm_methods.py
- tests/integration/experiments/test_jiuwenswarm_experiment.py
- README.md
---

# JiuwenSwarm 文本提示策略、基础配置与最终输入核验

## 背景与范围

用户要求继续核对两个基础配置、解决先前发现的问题、验后新跑六项当前抽样基线。承接同模型诊断，不以模型别名解释准确率差距。旧180题、失败用量及历史Mini报告均保留，不能用当前配置重解释历史条件。

固定原生Task的本地HTTP捕获显示：Mini system760字符、Jiuwen10332字符；自定义资源相同且公开上下文完整。Jiuwen无工具路径仍注入文件/Shell/SVG/Skill/回载指令。原生early trace只记录2175字符，不能观察最终system。没有证据证明分差完全由这些指令造成；历史NQ若干输出包含参考别名及多余文字，独立评分照原协议执行，未调整评分接受这些答案。

## 实施与状态

C侧新增显式Target `qa_text_v1`，默认native和Worker保持旧行为；经固定UserRail清理不适用指令，保留原生Safety及敏感记忆禁存定义，通用语言/格式策略服从公开题面。关闭reload，不关闭整个ContextEngine，不新增模型/记忆执行。自定义instructions只出现一次。

Rail向可信C模块写一次性attestation；独立SDK回调在最终transform/build之后、ModelClient之前消耗并核验。原生扩展加载器吞错误时，没有attestation，SDK以可传播AbortError拒绝请求。守卫验证公开输入完整且唯一、无工具/工具上下文、最终system不受后置污染。manifest绑定run-local文件、版本和身份，候选可编辑文本无法伪造进程内状态。

两helper源码摘要生成`prompt_profile_identity`，参与归一化Recipe冻结、native_options复验、Broker传递、Task镜像前置比对。默认payload保持兼容；Worker两个入口拒绝Target-only字段。不同实现必须新运行身份。

SDK trace `effective_prompt_audit` 与Gateway `request_audit`仅存摘要/角色/计数；Gateway不改请求正文或计量。Gateway保持独立stdlib脚本，摘要算法小段重复由跨实现Unicode等价测试约束。实际公开题面SHA还须由Runner归档独立核对，不只比较两个自生成摘要。

基础配置共同Target改为10轮/11物理调用，通用16384/300/执行420，Hotpot/Mu与GEPA32768/600/720，Worker显式high；保留Jiuwen物理调用预算、auto API、原生Worker和Prompt-only权限。Mini只补sampled skillopt2000/SearchQA的历史Hard覆盖，fixed不受影响。未复制Mini专属Worker.type、工具或资源开放范围。

## 取舍与拒绝方案

不修改A/B、原生源码/pin、pyproject/uv.lock，不建立执行循环，不在网关删除messages，不使用会删除Safety的prompt_mode=none。不依赖候选marker、enabled配置、早期日志或可被SDK吞掉的普通异常作为付费前保证。不根据Sealed逐题反馈写短答案策略，也不承诺准确率必然提高。

实现按已授权局部设计推进；独立review实际读取当前候选及旧快照差异，未确认P0–P3问题。未将用户对修复/运行意愿的授权写成其逐字评审后来设计文本。运行和实际验证状态在下节维护，不回填设计。

## 验证证据与边界

源只读挂载、network none的固定Linux验证镜像证据：base/composition/runtime98通过；guard/Gateway22通过；profile与兼容50通过及19 subtests；原生profile10通过；额外SDK拒绝3项为子集补验，不能累计为13个独立场景；最终wiring/profile/base37通过。XML和命令分别在`.cache/validation/`、`local_runs/20261117-qa-profile-validation/`、`local_runs/20261117-prompt-guard-unit/`。

本地独立批次`local_runs/20261117-qa-text-aligned/`已冻结643文件，快照manifest SHA为8ce571440d6796683f35e5f2487f12ce61b385d2e14f0da805fdfe6c93b01ca6。新framework/Task/validation镜像均从当前wheel离线构建；已装src203+library107逐文件匹配且来源为site-packages。旧镜像保留。快照中的README在本次使用说明补写之前，生产文件无后续改动；文档不混称冻结产物。

安装后扩大单元首跑298通过、19 subtests、9处旧预期失败；已确认是本轮新预算契约导致的旧断言，原失败XML保留。测试预期修订作为独立测试revision，仅挂载tests重验，不覆盖生产快照/镜像。安装后原生正负向、完整六Benchmark本地provider链路、最终摘要交叉核验及真实冒烟尚未全部完成，不能把源测试收据当作最终安装产物通过。

旧2129安装后Native10已通过；两处fixture修订后307 tests及19 subtests通过。随后独立prepared验收实际阻断：Experiment的`_validate_config`调用normalizer却丢弃返回，导致配置只在执行时生成identity，raw Recipe未冻结。此前仅凭normalizer与Target边界测试推断公共Experiment冻结完整，覆盖不足；旧候选标记rejected_missing_frozen_profile_identity、付费名单为空、真实调用0。未把问题绕过为验收放宽。

修复只在C Experiment验证阶段将Jiuwen qa Target的normalized identity复制回agent.target，发生在composition/config SHA之前；不将所有normalizer默认值写回，不影响其它Harness或Worker形态。新增六Benchmark的公开V2 load/plan/Recipe一致与已保存配置代码漂移拒绝回归。源wiring+配置共109通过/55.46秒。后续重新冻结r2、新wheel/tag/目录和prepared输入，旧版本全部保留；只有相同文件SHA/固定后端的负向Native覆盖可明确继承，不能写成新镜像重跑。

r2实际完成全部离线门槛：manifest dd5f62012f57b44227e62d2560778f791caa3be7a4f095d365b0a731d78ffe5c，Task image83049eae6fd00241f097c68ebbe99f5ec26aef89321cdb9919b9caa5f952f044。三镜像src203/library107字节与安装来源一致；313 tests+19subtests通过，输出/NativeClient9通过；8doctor/prepare及独立formal180/smoke2准备身份一致，Broker真实MODEL_NAME白名单为deepseek-flash。

新镜像六Benchmark真实Broker/原生Task/原grader接本地provider各1题全部通过，436.85秒：每项1本地请求、恢复0新增、Task/Gateway/Tasknet 404，SDK/Gateway/HTTP三方消息和system摘要一致，独立公开题面SHA/逐字内容一致、raw Recipe identity相同。system均2212字符，四个Safety等section保留。仅controller/provider测试上行route切到独立internal网络，结束后该网络及controller按name/ID/owner核删除；不挂根.env、不挂src/library，外网/付费0。固定回复42只证明流程，不能当模型成绩。四生产文件SHA、六来源pin及268包指纹一致的Native10负向按明确scope继承，记录new-image-tests-run=0，非新镜像重跑。

## 新运行与遗留

离线及独立检视门槛通过后，先AIME/Hotpot各1 Sealed冒烟，之后六项正式AIME20、其余各32共180；零Worker/Train/Gate/候选、repetition1、retry0。同当前MODEL_NAME，新Compose项目、新固定镜像和输出，费用未知不宣称费用上限。保持原评分分母和真实账单；模型length失败计零，设施/用量未知/清理异常先停止后续派发。

全部离线及检视通过后已仅放行两个真实冒烟，授权/门槛SHA见r2 evidence/root-release.json；正式六项须待两冒烟闭合后放行，结果续写本F及本地C记录。旧成绩不被替换。新条件同时改变预算与提示策略，前后差异不足以识别单一因素因果。付费演进、冻结迁移和更大实验不在本次新运行范围内。未自动提交或推送，未运行格式或静态检查。


## r2 最终真实基线闭环（180 + 2）

2026-11-17 23:46 Asia/Singapore：正式180题已全部终态且严格验收通过：178题正常判分、仅AIME 2题因模型finish_reason=length按既定失败分0计入完整分母。正式180次真实HTTP，输入319,279+输出150,522=469,801 Token；两独立真实冒烟另计2次HTTP/4,888 Token，不并入正式成绩。global共182个执行范围、182次HTTP/474,689 Token。模型用量完整，价格缺失，费用未知。

| Benchmark | 正常判分/计划 | 主指标 | F1 | 长度失败计零 | 真实Token |
| --- | ---: | ---: | ---: | ---: | ---: |
| aime | 18/20 | 0.900000 | — | 2 | 130,010 |
| searchqa | 32/32 | 0.656250 | 0.822925 | 0 | 60,741 |
| hotpotqa | 32/32 | 0.625000 | 0.750685 | 0 | 75,391 |
| nq | 32/32 | 0.500000 | 0.784426 | 0 | 28,914 |
| triviaqa | 32/32 | 0.687500 | 0.796131 | 0 | 55,928 |
| musique | 32/32 | 0.625000 | 0.753125 | 0 | 118,817 |

全部case均经原grader独立复算、冻结公开题面SHA、SDK与Gateway最终messages/system SHA、完整物理用量与账本一致性、固定失败分/分母、逐项资源404及resume零新增调用核验。Worker/Train/Gate/候选/重试均为0；未基于Sealed成绩修改任何预算、提示或评分条件。global 182的Task/Gateway/任务网络546项资源全部404；本批Broker和Compose网已按project/name/ID独立移除，仅本批state/auth卷保留，未触及其它项目。

结果与完整小数见`CO-RSI/v1_mvp/local_runs/20261117-qa-text-aligned-r2/RESULTS.md`及`summary.json`；计量/恢复/清理的独立收据见`evidence/*-acceptance-after-resume.json`、`*-broker-after-resume.json`、`formal-broker-final.json`、`broker-down.json`与`validation/final-independent-review.json`。离线local-provider固定42回复、旧中断运行及两smoke均未混入正式成绩。

与旧Jiuwen的数据/评分逐字节相同；历史Mini五QA数据亦相同，但历史Mini没有AIME基线，且历史Hotpot/Mu为16k/300/420，当前两base已对齐32k/600/720。profile、轮数/请求上限和部分预算同时改变，不能把成绩差异全部归因单一因素，也不能把旧Mini Hotpot含未知用量的已知Token当作完整成本。
