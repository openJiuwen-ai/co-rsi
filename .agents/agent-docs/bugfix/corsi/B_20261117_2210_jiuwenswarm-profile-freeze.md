---
id: B_20261117_2210_jiuwenswarm-profile-freeze
title: Jiuwen文本策略实现摘要未在Experiment准备前冻结
type: B
author: longyongliu
author_email: longyongliu@huawei.com
created: '2026-11-17'
updated: '2026-11-17'
designs: [D-20261117-2059-corsi-jiuwenswarm-text-profile]
modules:
- src/corsi/run
files:
- src/corsi/run/experiment.py
- tests/run/test_jiuwenswarm_profile_wiring.py
---

# Jiuwen文本策略实现摘要未在Experiment准备前冻结

## 现象与发现

首次候选的六项doctor/offline prepare均结束且零模型调用，但独立读取prepared Recipe/resolved config发现只有prompt_profile，没有prompt_profile_identity。验收器正确拒绝该候选，未启动付费。旧批次local_runs/20261117-qa-text-aligned保留失败attempt、镜像及Broker零调用收据，状态rejected_missing_frozen_profile_identity。

## 根因

Target normalizer能生成且核验摘要，native_options、Broker、Task入口也能拒绝漂移；但scenarios/experiment.py `_validate_config`调用normalize_native后丢弃返回，冻结的仍是原agent.target。plan/profile、harness._recipe及prepare_profile沿用该原值；identity直到SnapshotHarness执行时才生成。只有normalizer往返与Target边界测试，不能证明公开Experiment已持久化字段。首次只读检视也据此过早推断冻结完整，后由prepared独立证据证伪，复查报告已更正。

## 修复决策

在C `_validate_config`中，仅Jiuwen qa Target将normalized identity复制回agent.target，发生在V1配置和V2 composition SHA之前。保留原normalizer对既有身份漂移的拒绝，不普遍写入其它默认值，不改变Mini/Worker配置形态。无A/B修改，无执行/评分绕过。

不通过放宽prepared验收、执行时临时补身份或覆盖旧输出解决。修复重新冻结r2目录、新wheel、三个不可变镜像ID与八份新输入。运行恢复和直接Recipe仍按原normalization核验。只读复查未发现恢复绕过。

## 回归与证据

新增六Benchmark公开V2 load/plan/Recipe的identity相等，以及保存V1 config后helper代码漂移拒绝；源相关109项通过。r2安装后313 tests及19subtests通过，三镜像src203/library107逐文件一致且导入源为site-packages。独立prepared重验六正式180题与两冒烟2题通过，flat config/Recipe/recomposition identity均等于安装产物；Broker与模型执行仍0。详细XML/命令见local_runs/20261117-qa-text-aligned-r2及C开发记录§92。

本B只证明公共准备的身份冻结缺口修复，不将其解释成旧准确率差距原因。Native最终消息、真实模型及分数证据另见[F_20261117_2150_jiuwenswarm-text-profile](../../features/F_20261117_2150_jiuwenswarm-text-profile.md)。

## 可复用约束

见[S_15 §12](../../specs/corsi/S_15_agent-components.md#12-jiuwenswarm-可信文本提示策略)：可信实现身份须在公开配置哈希前持久化，并从独立prepared文件验证。仅验证normalizer返回或执行前补值不足以证明准备阶段已冻结；后续改变装配路径须重验public load/plan/materialize和恢复链路。
