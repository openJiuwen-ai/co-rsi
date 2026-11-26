---
id: F_20261117_1647_corsi-experiment-composition
title: 实验方法与数据配置分离实施
type: F
author: longyongliu
author_email: longyongliu@huawei.com
created: '2026-11-17'
updated: '2026-11-17'
designs: [D-20261117-1528-corsi-experiment-composition]
modules:
- experiments
- src/corsi/run
- src/corsi/adapters/benchmarks
files:
- src/corsi/run/experiment.py
- src/corsi/run/experiment_composition.py
- src/corsi/run/jiuwenswarm_methods.py
- src/corsi/run/experiment_run.py
- src/corsi/run/resource_transfer.py
- src/corsi/reports/reading.py
- src/corsi/reports/publication.py
- src/corsi/adapters/benchmarks/registry.py
- compose.yaml
- README.md
---

# 实验方法与数据配置分离实施

## 范围与交接

用户确认[设计](../designs/archive/D-20261117-1528-corsi-experiment-composition/design.md)，要求methods保持此前已核对的FlashRSI主表MiniAgent条件。本次是配置来源与公开入口的整理，沿用既有四方法适配及组件算法，不重新研究或替换算法。开始时工作区已有MiniAgent对齐及并行Jiuwen改动，均保留；本次没有新增A/B改动，没有触碰根.env、依赖锁和figures，也未提交或推送。

## 已实施

- experiments从86份收拢为38份：4份Harness/组件声明、5份方法、11份数据、18份实验入口。固定与抽样共用方法；各方法的Jiuwen算法差异在同文件harnesses变体中，Worker和权限适配留在Harness。
- V2入口选择harness/dataset/method/mode，完整组合后编译为既有V1配置和Recipe。数据整块替换，防止固定options残留。方法参数、角色、预算、源声明均由各自受限字段读取，不接受凭据字面量或跨层覆盖。
- baseline使用所选方法的Task、初始资源和评分条件及合法零搜索骨架；没有baseline-32k文件，但真实条件不同的基线仍分别测量。模式约束只作用V2，旧V1合法边界保持。
- V2冻结mode/method身份、来源SHA及完整V1，摘要绑定config和选择。恢复不打开原入口；冻结YAML被替换成V2/extends入口会拒绝，mode不匹配在产物刷新前拒绝。
- 每Harness三条迁移入口；准备时交叉核验来源冻结策略与归档Recipe，记录source_method。同预算ACE误指OPRO也拒绝。缺input的恢复重新规划后再次核验方法，拒绝缺失证明。
- Registry、Compose、README及测试引用同步。Compose默认命令为doctor，避免把原默认评测意外扩大成完整演进。必要旧协议及V1父本移入fixtures，无公开旧路径转发。local_runs保持原样。

## 参数与兼容证据

整理前86份YAML及79条有效完整配置先保存到本地.cache/validation/pre-composition-*。新的V1校验对79份捕获的config及SHA逐项复核全部相同。两个Harness×两个源×五方法共20组，完整evolution/training/agent/system_prompt及attempt/repetition/单题评测条件逐字段相同；有意变化仅V2按实际规模推导阶段/评估期限及已批准整轮null时限。

FlashRSI参考仍为cbba2e081108ae98dad0477d147a36c1499086df的examples/experiments中八份MiniAgent SearchQA/HotpotQA方法YAML。Task和Worker类型、轮数、输出、超时、reasoning及算法参数按正式展开配置核验，模型名与数据来源按用户要求不在此比较。GEPA/ACE有效证据上限为算法及适配上限的较小者24000，不把外层通用默认30000误写成实际放宽。收据composition-parameter-parity.json；新增主参考文件直接比对测试，参考缺失会显式skip，不据此声称核对通过。

用户说明只保留README；详细命令续local_runs/C_开发与验证记录.md。旧运行要求原镜像，本次不承诺跨实现版本直接续跑。官方未公开的历史Worker完整字节、GEPA尾批ID折叠及既有资源白名单等边界继续有效，不声称完整复现主表。

## 验证与检视

首轮Linux冻结源回归417 passed、2 skipped、2 failed（351.37秒）；两项失败为旧Jiuwen测试错误文案预期，与原有前置角色守卫不一致，已修正为精确实际错误，没有修改生产守卫。相关独立runtime组及迁移恢复回归通过；最终合并回归和安装包验收以收尾补充为准。

只读检视发现缺input的V2迁移恢复存在来源方法绕过，修复后新增错方法、缺证明、匹配来源三例，Linux离线3 passed。此为配置恢复核验，不修改A/B终态或权限。另一组旧阅读层曾遇A进程自检/proc退出竞态，原case定点重跑通过，未修改A。

最终冻结源Linux回归432 passed、1 skipped（476.43秒），收据composition-regression-final.xml。其中八项直接读取既定FlashRSI参考实验YAML，对照有效Task/Worker及算法参数；参考指标协议补查也通过。唯一跳过项用新正式Task镜像与Docker socket补验，1 passed（72.58秒），composition-component-broker-rerun.xml。实际runtime代码修改、公共选择、最终Sealed、计量分组、冻结迁移、恢复零新增及资源404回收通过。首次因夹具只许可10次而继承11次Task上限在调用前拒绝，显式单轮max_calls=2后通过；失败收据保留，正式预算和Broker未改。补验仅使用本地HTTP替身，控制器桥接网络用于访问替身及socket。

正式docker compose build corsi成功，未更改pyproject.toml或uv.lock。新镜像corsi-corsi:latest的manifest为8108a1609979316ab19cb53f8e17f06b9213c3bced89d0cbeae605639cad3cb4。只用已安装wheel（无源码PYTHONPATH）的固定五QA、抽样六基准共11次正式Experiment prepare全部通过；四种方法doctor --components均exit0，模型调用0，网络none。收据composition-installed-wheel.json，包含实际site-packages来源。

已完成只读实现复查，修复来源方法恢复缺口后未发现其他P1/P2；历史79份V1配置及语义SHA保持，20组有效参数与8组官方条件核对通过。所有模型交互验收采用本地HTTP替身或纯prepare，不注入真实凭据。没有运行真实模型、付费演进、格式化或静态检查，没有提交或推送。

## 后续修订：两个 Harness 共用算法参数

用户明确要求删除Jiuwen专用参数，并检查两份_base中的methods。本节局部替代前述“保留harnesses变体”的实施决定；前述20组整理前后参数一致是修订前的历史证据，不代表当前Jiuwen参数仍与旧配置相同。MiniAgent官方参考条件及旧运行冻结输入不变。

五份公共方法不再包含harnesses；加载器删除该语法，包括空映射也拒绝。Jiuwen改为使用公共组件编辑预算6、ACE batch1/eval100/playbook8000、OPRO5轮/evidence24000、AHE5步/debug10/edit_budget:null；GEPA原本已经共用。Jiuwen AHE仅补null预算兼容，仍保留内置MiniAgent编辑Worker、既有ahe编排、Prompt-only权限、30轮/1200秒/30次调用上限。无A/B改动，不将统一参数表述为两个Harness完整执行语义相同。

_base.methods保留Worker角色、资源权限及执行预算映射，因为不同方法需要不同接入。零搜索骨架中不再重复edit_budget/max_evidence_chars；加载器同时拒绝骨架中的算法常量，规范化默认仅服务零搜索。重复Prompt范围、Worker与预算用同文件整块YAML alias合并，不使用严格加载器未支持的merge key。README和S_11/S_15同步职责边界。

修订后Linux离线回归253 passed、0 skipped（35.17秒），收据.cache/validation/unified-methods-regression.xml；包括两Harness×两数据模式×两源×五方法的公共算法一致性、空/非空harnesses拒绝、骨架跨层参数拒绝、AHE null权限保持、八份FlashRSI官方MiniAgent配置直接比对及运行/迁移回归。只读复核未发现本轮阻断问题。未运行真实模型或付费演进，未提交或推送。

独立安装包镜像corsi-unified-methods:20261117（ID sha256:68c430ece1920658cd65ce96b14e2f59ad7b72e46c437dd66085b002e29dd99f）离线构建成功，没有覆盖现有运行镜像。无源码挂载/PYTHONPATH，固定五QA与抽样六基准11次正式prepare均成功，两Harness的四方法doctor --components共8项exit0，model_calls=0。收据unified-methods-installed-wheel.json记录site-packages来源；使用已有锁与后端环境，网络none、占位凭据。详细复现见本地C记录第89节。
