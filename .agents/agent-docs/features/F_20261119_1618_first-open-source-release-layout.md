---
id: F_20261119_1618_first-open-source-release-layout
title: CO-RSI 首版开源目录与发行入口
type: F
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
created: '2026-11-19'
designs: []
design_note: 用户在会话中明确了首版目录、退役范围、实施批次和验收条件。
modules:
- src/corsi
- library
- examples
- experiments
- plugins/rsi-lab
files:
- README.md
- config/official_cases.json
- pyproject.toml
- examples/searchqa_harness/baseline.yaml
- src/corsi/run/experiment.py
- src/corsi/substrate/metering/pricing.py
- src/corsi/compatibility.py
---

# CO-RSI 首版开源目录与发行入口

本轮在此前的[运行入口整理](F_20261119_1028_release-run-layout.md)上拆开评测能力、官方案例和研究组合。运行契约见 [S_11](../specs/corsi/S_11_recipe-assembly.md)，报价契约见 [S_06](../specs/corsi/S_06_call-metering.md)。

## 实施结果

- SearchQA 基线独立声明 Task 和评分条件，演进继承条件并添加 Worker 和训练计划。CLI 与 WorkSwarm 从一份案例清单读取入口。新增 Benchmark 通过注册项提供来源、任务准备和评分，案例发布独立维护。
- GEPA、ACE、OPRO 和 AHE 走常规方法。旧 FlashRSI Worker 和专用编排已退役。固定数据、资源出处和评分协议保留原有标识。
- 论文与 CANNBench 策略进入各阶段目录。论文裁判与成对评测在 Benchmark 侧。CANNBench 独立送评和框架候选共用正式评分方法。框架目录沿契约、执行、状态、计量、诊断和报告分组。
- wheel 携带运行资源与官方 SearchQA 配置。sdist 还携带研究、文档、容器文件与 WorkSwarm 插件。首次使用报价时创建用户级空表，恢复复用此次归档的价格快照。

## 验证

从源码构建 sdist、wheel 和 Linux amd64 框架镜像。仓外 wheel 读取官方案例，准备固定来源的 SearchQA 题集，以本地 HTTP 模型替身执行和恢复一个外部 Recipe。恢复未发起新模型请求。源码和容器均解析迁移后的研究入口，插件测试验证生成的 YAML 可提交给框架装配。

同一份迁移前 CANNBench stub 归档由新版读取时全部 14 个报告字段一致，且可恢复。独立送评入口使用本地验证器替身得到正式评分结果。24 个进程并发确认用户报价表的首次创建行为和已有字节的保留。历史专用运行须使用原版本继续执行，CANNBench NPU 和真实 WorkSwarm 页面需各自环境验证。

定向复验中，配置与案例补充组 60 项通过，方法运行与冻结恢复 9 项通过，兼容与 RRSI 初始化 28 项通过，插件前端 7 项通过。全量用例中途停止，历史六阶段 AHE 归档迁移用例在基线和候选均复现失败。
