---
id: B_20261118_1002_remote-experiment-integration
title: 远程术语与并发更新合并到统一实验接入
type: B
author: longyongliu
author_email: longyongliu@huawei.com
created: '2026-11-18'
updated: '2026-11-18'
designs: []
design_note: 用户明确授权提交现有版本、解决远程冲突并推送；本记录整合两侧既有契约，不新增执行或演进方案。
modules:
- src/corsi/run
- src/corsi/adapters
- src/corsi/kernel
- experiments
files:
- .gitattributes
- src/corsi/kernel/assembly.py
- src/corsi/run/experiment.py
- src/corsi/run/experiment_composition.py
- src/corsi/adapters/benchmarks/fixed_dataset/data.py
- src/corsi/adapters/benchmarks/fixed_dataset/benchmark.py
- src/corsi/adapters/benchmarks/reference_answer.py
- src/corsi/adapters/benchmarks/ace_reflection.py
- src/corsi/adapters/workers/workspace/staging.py
- tests/kernel/test_execution.py
- tests/adapters/benchmarks/cannbench/test_cannbench_experiments.py
- tests/adapters/broker/test_experiment_broker.py
- tests/reports/test_experiment_reading.py
- tests/adapters/benchmarks/searchqa/test_searchqa_scenario.py
- src/corsi/agents/miniagent/qa.yaml
---

# 远程术语与并发更新合并到统一实验接入

## 现象与范围

提交时，目标 co-rsi-architecture 远程比本地共同父本新增29个提交。两侧同时修改实验装配、Worker权限、方法、配置与文档，出现42处文本/文件位置冲突；本地新增文件没有文本冲突仍保留旧接口，不能只删除冲突标记。

先按既有模块规则保存代码、测试、文档三个紧邻提交，再在隔离工作树合并。原工作区与另一窗口运行中的MiniAgent固定集容器不参与验证，不停止或重建；根.env、local_runs、数据缓存及第三方代码不提交。隔离树稀疏检出项目和文档，避开历史结果中的Windows不支持文件名，不改历史文件。

## 根因与修复决策

- 采用远端规范阶段optimize/filter，保留gate采用阶段；数据角色采用train/val/test。evolution配置、optimization_object、外部标识及算法原名不作全局文本替换。
- 权限统一scope及editable/readonly/no_access，保持NoAccess > Readonly > Editable。保留本地授权新增/删除；修复字符串observable与ctx.config.surface等不会被类兼容别名自动迁移的消费点。旧参数仅在明确入口解释，双键拒绝。
- 保留V2 Harness/数据/方法组合、Jiuwen提示身份冻结与可编辑指令范围，接入loop.concurrency校验。远端全池四方法和RRSI移到有效的MiniAgent入口，使用独立V1父本；V2数值预算不误算all字符串。清理Git错误目录重命名推断及无效父本。
- 固定包的原始字节、schema、来源manifest、SHA及成员不变。新派生数据使用规范角色，恢复验证解释旧角色和声明文件名，拒绝双键。固定迁移目标零Train/Validation时只解析实际存在的Test文件，不伪造空数据。
- 保留此前已授权的公共准备最小例外：零搜索允许真实Test-only，非零搜索仍必须有Train+Validation；Test-only只走evaluate_frozen，错误run或缺失Validation入口拒绝。未重建执行、演进或计量机制。
- 保留远端持久并发、事件、取消与恢复；保留本地Jiuwen可信提示守卫、独立评分、计量、冻结迁移和GEPA最终评测预算语义。文档合并后使用远端稳定索引工具重建，不手工拼接索引。
- 配对与索引从冻结manifest解析实际文件声明，兼容普通sha256与固定包files_sha256。旧gate/sealed文件不因规范角色变成val/test就被误报缺失；新旧双声明仍拒绝。旧V2哈希先按原始wire配置校验，规范解释视图必须严格等价，不改写已保存的SHA或放宽后续实现身份检查。
- 私有答案仍先校验原始文件SHA及Task内容身份，仅在比较split时解释旧gate/sealed标量。Validation/Test不发布答案，未知角色及被篡改文件继续拒绝。该纯兼容修复显式更新HarnessSmoke的一条受信目标源码摘要并保留两个已知前驱；其他行为变更不借术语迁移自动放宽旧运行源码身份。
- 生命周期回归发现ACE的真实契约差异：远端反思任务保留原content_id，本地守卫原先只接受反思输入哈希。C评分包装先核私有原任务SHA，只有Train、精确反思前缀、原题后缀及其余字段完全一致时，才接受原content_id或已知前驱的派生哈希；仍核验实际输出身份，仅评分视图还原原题，不修改执行/归档事实。非Train反思、任意输入改写、错误身份继续拒绝，A侧反思执行实现保持原样。

其它合并后已有源码变更的C模块不批量重写术语迁移target。兼容层仅当已知前驱与磁盘目标精确匹配才升级身份；不匹配时保留原摘要，由既有实现核验拒绝执行，改用新运行或原镜像。该行为与只读解释旧报告、配对旧输入分开，不以名称解释冒充源码行为等价。

Windows检出还暴露论文rubric固定SHA、多行seed片段及受锁后端输入定义的CRLF差异。为两个rubric Markdown、case-0 introduction.tex、jiuwenswarm_sources.json及requirements-jiuwenswarm-linux-py312.lock增加五条精确eol=lf属性，不泛化其他文档，不修改资产Git blob、固定SHA、依赖版本或已安装环境元数据。Git原始blob本来是LF；默认autocrlf还会作用于archive输出，Tree02/03归档差异单独保留。最终导出显式关闭autocrlf，以Git树原始字节验证；已知指纹资产与现有受锁Linux环境完全一致后，真实Jiuwen本地Runtime才能启动。既有CRLF工作树/归档失败收据保留，不能绕过环境指纹校验。

进程回收测试的0.7秒预算包含Python冷启动及整组fixture导入，受限容器中正常分支也被真实超时截断。独立探针显示0.7秒正常分支timeout，1.5/3秒正常分支约0.55秒completed；3秒对60秒睡眠仍严格timeout，全部PID被回收且recover一致。仅将测试预算设为3秒并增加termination_reason精确断言，保留60/0两分支、全部PID和恢复断言；生产超时/清理实现不变。

低权限Profile客户端失败的直接证据是pytest-of-root祖先0700导致Errno13；服务自己的目录、probe脚本和源码权限正确。仅在root测试、pytest私有命名且祖先属于当前UID时，为该临时祖先增加遍历位，保留原模式及真实setpriv、父源码未改、预算与归档断言，不修改生产目录权限或绕过低权限客户端。Tree04定向验证已通过此真实客户端和3秒正常/超时两分支。

## 验证状态

已完成冲突融合及独立只读检视。离线使用既有Linux验证镜像a67464e73658，网络为none，不读取根.env、不挂Docker socket、不安装依赖。旧180题和两项冒烟对应合并前固定镜像，只作为历史能力证据，不冒称新合并实现已重新进行真实模型验证。本次不追加付费调用，不运行格式或静态检查。

- 全测试收集：2688项，无导入错误；收集成功不代表全量执行通过。
- Tree02非integration主组：2322 passed、7 failed、18 skipped、2 deselected，另135 subtests passed。七项失败为前述0.7秒预算两支、pytest祖先权限一项、Broker旧上限一项、sampled SearchQA旧显示标签两支、V1夹具继承V2配置一项。相关夹具逐项修正，未改生产预算、评分、schema校验或权限。
- Tree04规范Git字节组：124 passed、32 subtests passed、1 failed。3秒超时两支、UID10001真实客户端、内置资源、native baseline、提示身份、兼容与配对均通过；唯一失败为legacy_completion启动后返回ExecutionUncertain。临时termination-error未及时保留，根因未确认，不归因为负载或宣称修复。其他本任务验证容器全部退出后，同候选完整进程组单独复验12 passed（6.30秒），包括该失败、正常/超时、PID回收和recover原断言；原失败收据保留，未修改生产进程实现。
- Tree04真实Jiuwen SDK与本地HTTP组：4 passed（94.43秒），覆盖短/长profile最终提示完整性、SSE计量、取消后的晚到账单及清理。使用现有受锁独立环境，外部请求为零。
- Tree06最终SearchQA文件：9 passed（7.45秒），Git树c544e3885a1d3162e7714201a763f7d2b67441e9，规范归档SHA256为115b6832a89d91b1f36abdc308dee24a2637497d52548ef482631f3a6e8c51d7。主组原七项失败已逐项定向复验通过；未把分组通过写成重新执行整个主组通过。
- 生命周期组：30 passed（553.74秒），含ACE私有评分及真实反思任务身份、GEPA/ACE/OPRO/AHE本地HTTP完整生命周期、独立配对评分、冻结迁移和恢复。该组与最终候选Python执行源码相同，后来变化的experiment_catalog入口另由主组/定向组覆盖；不把旧目录整体等同最终Git树。

首轮夹具还暴露旧mutate直接覆盖规范optimize造成应有双键拒绝、私有引用旧split、新manifest字段及报告元数据缺失等问题；均修正测试输入而保留负向断言。Broker实际已批准许可为65536/11/900，逐请求较低预算仍下沉；sampled SearchQA按skillopt_hard_f1显示Hard。Tree05相关三文件52 passed、1 failed：Broker与报告标签修正通过，但将原V1往返夹具直接换成V2后，其摘要相等断言不再成立；V2摘要还绑定模式/方法选择，独立平铺V1摘要本来不同。SearchQA准备测试最终从公开组合资产编译V1配置，保留原独立resolved配置SHA、scope和源目录隔离全部断言；专门V2冻结/选择篡改/旧wire/双别名测试仍保留，未修改生产哈希或接受混合schema。

扩展integration曾运行至121 passed、2 failed、6 skipped后中断，两个失败因可选Algotune SciPy未安装；该不完整组不计为全量通过。主组18 skipped包含SciPy、paper-tex、Lab Docker、CANNForge/UID wrapper、Node、Hotpot独立family key和Windows专属前提。未执行全部integration、两项fixed_100_50_300重型用例或新付费实验。失败/中断/跳过与各候选库存、实际命令均保留在local_runs/20261118-remote-integration，详细复现入口续写local_runs/C_开发与验证记录.md第93节。

重验条件：Python执行源码改变时重跑受影响行为组；提示、配置或锁资产字节改变时重核提示身份/环境指纹及对应本地入口；真实模型行为须另按既有实验预算放行，不以本轮离线通过替代。最终收尾仅同步文档与索引，以Git对象核对最终提交的代码、资产、配置和测试子树与Tree06完全一致；提交/推送终态在本地C记录补记。
