---
id: F_20261118_1336_jiuwenswarm-prompt-skill
title: Jiuwen原生资源YAML范围适配及离线验收
type: F
author: longyongliu
author_email: longyongliu@huawei.com
modules:
- src/corsi/agents
- src/corsi/adapters
- src/corsi/run
- src/corsi/agents/jiuwenswarm
files:
- src/corsi/agents/jiuwenswarm/__init__.py
- src/corsi/agents/registry.py
- src/corsi/run/experiment.py
- src/corsi/run/evolution.py
- src/corsi/adapters/targets/harness/broker.py
- src/corsi/adapters/workers/native/client.py
- tests/agents/jiuwenswarm/test_jiuwenswarm_skill.py
- tests/integration/harness/test_jiuwenswarm_skill_profile.py
- tests/integration/harness/test_jiuwenswarm_skill_task.py
- tests/integration/experiments/test_jiuwenswarm_skill_experiment.py
designs:
  - D-20261118-1156-jiuwenswarm-prompt-skill
---

# Jiuwen双资源实施记录

当前实现按用户后续确认改为统一YAML范围，见末节“统一YAML修订”。下列首轮双文件实现和skill-03验证属于历史候选；固定strict_output与独立*-skill配置已被替代，其通过结果不直接代替新候选验证。

## 关联依据与效力

2026-11-18用户确认[D1156](../designs/archive/D-20261118-1156-jiuwenswarm-prompt-skill/design.md)，授权C侧实现及离线验证，不含新的付费多资源实验。当前契约归[S_15 §13](../specs/corsi/S_15_agent-components.md)及[S_11 §3.7](../specs/corsi/S_11_recipe-assembly.md)。本记录新增显式资源profile，不替代[F_20261117_1111](F_20261117_1111_jiuwenswarm-benchmarks.md)默认text的真实实验事实，也不扩大旧qa_text_v1权限。

## 实际实现与决策

1. `text-skill`只物化已有system指令和strict_output原生Skill，固定agent选择read_file/strict_output。联合组两文件Editable，消融组Skill Readonly。可信映射在配置、Scope编译、Broker、Task与Adapter贯穿检查，旧text入口不变。新增公开小批量配置只接component/AHE，GEPA/ACE/OPRO仍沿用单指令对象契约。
2. `qa_skill_v1`保留原生Safety、敏感记忆禁存及skills段，身份绑定第三个工具守卫文件。ToolSchema仍由原生Runtime生成，原生read_file执行；C没有自建工具执行器或演进循环。输出策略公布实际绝对Skill路径，保证模型能使用受控原生工具。
3. 原生Rail在权限检查前核对工具名、绝对路径、冻结内容哈希及符号链接，违规逐调用skip/force-finish；最终SDK工具输入回调再次核对并AbortError。Adapter把失败审计视为失败答题，即使原生force-finish返回completed。真实Task负例证明没有新增模型请求或/etc/passwd内容外泄，不能仅凭回调单测推断。
4. C侧JiuwenSkillGuard保留SyntaxCheck，限定两个已有文件modified Diff，保留Skill名称/description/正文；兼容LF/CRLF解析但不改资源原字节。AHE继续使用原AHEManifestGuard核对实际Diff，未绕过manifest。
5. component/AHE复用原Runner、Broker、快照、权限、计量、选择及评分；冻结迁移沿用selected_resources和现有来源核验，显式复制prompt/skill原字节。目标只评Test，零Worker。

## 实施中发现及修正

- 原Broker入口无条件按空工具策略检查，造成新profile在创建Task前失败；仅qa_skill_v1准入固定read_file/strict_output，旧入口继续拒绝。最小Broker回归及正式Task验收覆盖。
- 原生Skill列表不公布文件完整绝对路径；若只要求绝对路径而不公布，模型无法构造合法参数。可信output段补入本次Skill地址，原生实际请求断言验证模型已收到并使用它。
- 早期工具拒绝路径猜错ToolMessage导入，实测SDK重试与未知用量暴露问题；改用锁定SDK真实schema.message导出及原生skip机制，负例重新验证。未修改后端SDK、网关重试语义或公共内核。
- 首轮测试目录/启动参数有局部设置错误，原失败收据保留；测试使用正式Task一致的工作/运行根目录，正式网络选项经Broker传入。通过证据不引用这些失败版本。

以上修正均在已批准的受控原生read_file范围内，无目标方案偏差。

## 验证版本与证据

相对Git基线4e2ab72082ffe235514a451629c35b469c259e63的未提交C侧候选。离线快照、wheel及三角色镜像在`local_runs/20261118-jiuwen-skill-03/`冻结；安装源码逐文件哈希与快照一致，沿用原独立环境六项来源锁定及268个包，pyproject/uv.lock未改。正式验收没有挂载src/library，不加载根.env，不访问外部模型。03镜像之后仅新增测试/文档，最终内容比对收据限制证据适用范围。

| 范围 | 实际结果 | 证据 |
| --- | --- | --- |
| 三角色安装/环境身份 | 全部通过 | skill-03/evidence/installed-*.json |
| 原生SDK纯文本与Skill正负例 | 14 passed | skill-03/evidence/native-profiles.xml |
| 正式Broker/Task合法读取、拒绝私有文件 | 2 passed；2/1次本地请求、计量完整、零挂载及资源404 | skill-03/evidence/formal-task.xml |
| 扩展C侧单元回归 | 299项通过、8项跳过；首次298通过/1环境失败，补挂只读config后该项通过 | skill-03/evidence/installed-unit-corrected.xml、broker-config-corrected.xml |
| component双资源选优/恢复/冻结迁移及AHE编辑 | 2 passed；均实际修改并选中双文件候选，component另验NQ基线/双文件迁移，resume零新增 | skill-03/evidence/task-lifecycle.xml |

最终`evidence/final-review.json`确认当前生产文件与03冻结候选一致，正式链路10个Task的30项隔离资源均不存在。8个跳过项依赖外部FLASHRSI_SOURCE参考仓库，不是Jiuwen测试跳过。扩展回归有4个未知unit marker警告，来自测试镜像未挂pytest项目标记配置；未运行格式化或静态检查。首次补充回归误选不存在的test_experiment.py导致未收集测试，该收据也保留，不计为通过。

正式Task原生读取正/负例计量完整。完整演进场景使用既有SyntheticBenchmark，其自定义评分不在确定性评分器计量白名单内，报告保留unmetered/unknown警告；不能声称模拟演进汇总用量完全已知。实际Target execute调用单独核对完整，两文件迁移由verify_experiment_pair独立通过。该测试约束不修改生产评分白名单或计量内核。

失败候选01/02及诊断探针保留在各批evidence。测试诊断探针不是通过证据。完整复现命令与原始失败说明续写`local_runs/C_开发与验证记录.md`。

## 限制与交付边界

本地模型按公开标记产生可控改动和答案，只证明资源实际消费、Train边界、选优、恢复、迁移及清理，不证明真实模型效果。尚未执行双资源真实基线、指令消融、联合演进或AHE付费实验。六Benchmark的旧text结果不自动成为新Skill基线。未修改A/B、依赖锁、根.env或其他窗口容器；未提交、推送。本轮完成后仍需用户另行批准真实多资源预算。

## 本地检视与交接

按jw-review对4e2ab72到当前C侧候选差异及新增文件只读复查，覆盖资源注册/物化、V2装配/Scope、NativeAgentClient、Broker/Task、原生Rail与最终SDK回调、过滤与AHE manifest、公开配置及双文件迁移。依据D1156、S_11/S_15与当前安装镜像证据，未发现本范围阻断交付的问题。未运行格式化/静态检查、未启动子代理；此结论不代表全仓检视或新profile真实模型效果通过。

首轮实现、离线验收及本地检视已完成，随后用户要求下述范围修订。用户验收、真实多资源验证、提交与合并尚未发生，设计继续active。

## 统一YAML修订（2026-11-18）

用户要求参照miniagent的配置范围、清理冗余YAML，并明确本轮“先统一YAML，开放已有加载能力”。当前依据为同一设计D1156 §9；此修订替代首轮固定两个文件、固定Skill名称及独立专用配置的限制，保留历史证据和旧text冻结语义。

- 常规_base/jiuwenswarm.yaml使用resources/qa_skill_v1，components文件声明prompts/**、skills/**与agent.yaml。Editable/Readonly/modules复用原Scope，可配置联合、指令消融、Skill单独修改或只读组件。component示例列明确文件，AHE按目录授权，GEPA/ACE/OPRO保留单指令对象。
- 清理首轮新增六份专用YAML及空skill目录，原六Benchmark和三条迁移入口继续使用；迁移显式携带prompt/skill/config。未改共享算法参数或MiniAgent资源。
- agent.yaml只开放mode/tools/skills/prompts资源选择；prompts.system选择实际系统指令，skills可选择零个或多个原生Skill。Target复制并消费选中资源，原生read_file只准许本次Skill文件集合；不再固定Skill名称/文件数。候选配置不能加入模型、Key、预算或评分字段；tool/code尚未加载的路径准备前拒绝。
- JiuwenResourceGuard取代固定双文件过滤，保留语法、Skill目录名/metadata/正文及AHE manifest校验。Scope继续负责读写/增删权限，config/config.yaml、components与守卫仍受保护。
- 新公开profile冻结回归发现_validate_role只持久化qa_text身份，qa_skill漏存；补为两profile统一持久化，六入口及冻结恢复回归重验。没有以执行前补值替代冻结证明。
- 原生Runtime新增库根skills_state.json被全目录哈希误计入Skill，导致前三个SDK用例在模型前拒绝；改为只冻结Skill目录下实际文件，索引仍不可读。补充独立元数据负例。开发轮另一个SDK用例超时，未将其作为通过证据，最终使用安装候选重新验收。

最终候选位于local_runs/20261118-jiuwen-resource-02：三角色wheel安装字节/原受锁环境核对通过，未挂src/library。336项C侧回归通过、8项外部FlashRSI参考测试跳过；原生SDK15项通过（多Skill实际消费、禁用Skill和旧qa_text兼容）；正式Task两项通过，证明改名Skill、agent选择替代系统指令且删除原system.md后实际消费正确，越界拒绝/计量/零挂载/清理通过。多资源演进/迁移及六Benchmark本地基线仍以本批最终evidence为准，收尾后续写结果。

开发轮01/02/03及resource-01失败前提候选保留，源码挂载开发结果不当作安装身份验收。resource-02及后续证据仅能覆盖核实未漂移的生产代码。未新增付费调用、提交或推送；详细复现续写本地C记录第96节。

resource-02的六Benchmark本地基线6 passed（514.49秒），验证公开上下文、独立真实评分、SDK/Gateway/HTTP摘要、冻结与恢复，未使用外部模型。三类资源演进发现新的跨Harness契约问题：C侧component _Patch及AHE补丁提交仍调用MiniAgent agent.yaml校验器，拒绝Jiuwen合法mode字段，component无有效修改、AHE明确失败。没有放宽MiniAgent校验；由可信C装配仅给Jiuwen组件/AHE注入resource_backend，_Patch选用对应资源选择校验器，默认MiniAgent配置形态保持不变。88项针对性回归通过，resource-03重新冻结安装候选并重验完整链路，02失败不计为通过。

### 最终候选、证据效力与交付

本地检视发现通用资源filter还会覆盖GEPA/ACE/OPRO原有准入/playbook规则；已限定这些单指令方法保留原filter，component/AHE才使用JiuwenResourceGuard。六Benchmark×三方法的现有用例增加对应filter断言，未修改任何算法内核。最终resource-04三角色安装核对通过，当前生产字节与冻结候选一致。

| 范围 | 实际结果 | 适用候选/收据 |
| --- | --- | --- |
| 最终配置/权限/方法回归 | 337 passed、8个外部参考测试跳过 | resource-04/evidence/installed-unit.xml |
| 共享编辑器及MiniAgent默认回归 | 50 passed；相关生产文件与04相同 | resource-03/evidence/shared-editors.xml |
| 原生SDK与正式Task正负例 | 15+2 passed；Target、传输、资源代码及依赖与04相同 | resource-02/evidence/native-profiles.xml、formal-task.xml |
| 三资源component/AHE实际修改、选优、恢复；component三资源冻结迁移 | 2 passed，900.17秒；两方法选中相同非初始三文件快照 | resource-03/evidence/task-lifecycle.xml |
| 六Benchmark实际缓存、公开上下文、独立评分、Test-only、恢复 | 6 passed，559.61秒；本地模拟模型，不代表真实效果 | resource-03/evidence/six-baselines.xml |
| 最终编译适用性 | 10份真实已验收实验的Scope/算子配置逐项完全一致，0模型调用 | resource-04/evidence/compiler-equivalence.json |

resource-04相比03仅有单指令方法filter保留条件及对应测试断言；将03编译器与04安装编译器用于十份实际已完成的component/AHE/基线/迁移冻结输入，独立比较Scope和算子配置一致，因此沿用相应真实链路证据。02到04的Target/原生资源与传输模块未变，独立环境身份一致；差异清单与安装证明由resource-04/evidence/final-review.json固定，不能无条件沿用到后续候选。

最终适用证据合计412 passed、8 skipped。独立汇总确认16个Task关联48项隔离资源不存在，provider internal网络已移除，恢复零新增；component迁移实际复制prompt/skill/config三份选中字节且目标零Worker。自定义SyntheticBenchmark保留component5/AHE3条unmetered评分警告；正式Target执行用量完整，六真实数据评分测试用量完整，价格/真实模型收益不作推断。observation sink unavailable仍是既存过程观测限制，未改A/B内核掩盖。

已按jw-review复核本轮差异、配置入口、资源消费、补丁双schema、算法filter、权限、迁移及证据适用范围，未发现本范围未解决的阻断项。日常说明在README，详细命令/失败留存在C记录第96节。未运行格式化/静态检查，未改保护文件、依赖锁或根.env，未启动付费实验、提交或推送；设计继续active，真实模型效果与用户验收另行记录。

## 后续已授权真实配对实验（2026-11-18）

以上未启动付费实验为离线交付时状态。随后用户明确批准本组400000 Token软额度、现有模型引用、Target16384/Worker32768、SearchQA三组4/2/4及两组各1候选、NQ baseline/transfer各Test4零Worker。批次local_runs/20261118-jiuwen-paired-real-01使用resource-04镜像，生产代码及锁定环境未改。

五阶段完整。SearchQA baseline/prompt-only/joint最终Hard/F1均1/1；prompt-only修改system.md，joint修改system.md和Skill、未改agent.yaml。两候选均未严格改善Validation，原Gate拒绝并选中初始资源。NQ baseline EM0/F1=0.5375，冻结迁移EM0/F1=0.6075；迁移的是初始资源，不能声称收益。累计327148 Token、83模型请求（79 Target+4 Worker），费用未知。

三组配对、40条Target评分离线重算、各阶段resume零新增、Broker独立账本及Task资源404通过；项目Broker/网络退出，身份卷保留。40次Target执行有39次原生Skill读取。首轮离线配对的只读缓存挂载错误修正后重验通过；自动审批超时重试通过，无剩余阻断，没有新增模型调用。详细命令/失败/结果见C记录第97节及本批RESULTS.md/evidence。真实接入闭环已有证据，收益和统计效果尚未建立；未提交或推送。

## 扩展对照及提交前检视（2026-11-19）

用户随后批准SearchQA三组32/16/32、seed42、演进batch8、各4次尝试及累计300万Token软额度。本组baseline、prompt-only、joint的Test Hard分别25/32、24/32、27/32，F1分别0.8568452381、0.8675595238、0.8895833333。联合组attempt-1晋升，实际修改system.md及strict_output/SKILL.md，agent.yaml未变；prompt-only仍选中初始快照。8次尝试中3次diagnose结构化输出失败，5个候选进入Gate；不能称为8个有效候选或稳定收益。累计2210215 Token、645模型请求，恢复零新增、资源清理及两组独立配对核验通过，价格未知。未执行本组NQ迁移或逐题离线重评分。证据见local_runs/20261118-jiuwen-paired-32-01/RESULTS.md和evidence；详细记录续C开发与验证记录。

本组控制镜像复用了另一窗口已授权的执行清理修复（B_20261118_1646_execution-cleanup-windows），Target资源实现与resource-04一致；公共component batch20未被本组使用，冻结Recipe已核实覆盖为8。

用户授权检查当前改动、本地提交、整合远端并推送。提交前按jw-review核对装配、资源加载、Guard、Task/Worker隔离、快照与迁移以及既有清理修复。当前src/library、锁文件及实验配置与已安装paired32-cleanup-01候选逐文件哈希一致。首次回归302 passed、27 failed：旧text断言、缺少prompt的负例夹具、结构化校验前置与公共batch20未同步。转jw-dev仅修正测试，旧text扩权负例显式构造合法旧策略及匹配绑定，保持拒绝断言；没有放宽生产校验或改变运行实现。

最终冻结安装镜像禁网、复制当前测试与配置到Linux临时目录，329 passed、19 subtests passed（19.40秒），覆盖tests/test_jiuwenswarm*.py、test_experiment_composition.py及kernel清理/执行测试。证据：local_runs/20261119-prepush-review/evidence/prepush-tests-accepted.xml；前两轮失败收据保留。未运行格式化或静态检查，未读改根.env，未新增付费调用。检视范围内未发现可确认的阻断问题；诊断失败可靠性与未接入tool/code仍为已知限制，不以本次回归声称修复。

本地先提交9eecb92（已有清理修复）及e362e1c（多资源适配、测试及文档）。fetch发现远端前进到6b0fed8，新增RSI Lab两项提交；合并无文本冲突。核实_legacy目录仍受Git跟踪，原pilot引用有效，撤回基于“目录已删除”误判做的本地临时模板调整，不恢复或删除兼容目录。Windows检出冒号历史路径警告经git write-tree核对：相应79条记录全部保留，RSI树无改动。

合并后的Linux源码/库/插件及配置在同一锁定验证环境禁网回归：371 passed、19 subtests passed、4 skipped（27.12秒）。额外覆盖model_client、RSI Lab目录/导入/实验助手/模板及LaTeX接口。唯一必要调整是远端LaTeX纯参数测试显式传入user，避免不相关Docker探测；Docker模式选择仍有独立Runner用例，不改生产逻辑。跳过项为Windows打开文件替换、两项缺独立artifact-runtime镜像的真实执行及缺paper-tex:min镜像的真实编译；不能称为这些路径已验证。收据：local_runs/20261119-prepush-review/evidence/merged-tests-accepted.xml。Pydantic依赖弃用警告保留，未放宽检查。远端共享HTTP客户端关闭项与当前锁定依赖通过无网络模型适配测试；不声称新增付费链路复测。
