---
id: F_20261126_1623_checkpoint-branch
title: 历史候选与轮末分支
type: F
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
modules: [src/corsi/checkpoint, library/orchestrators, plugins/rsi-lab]
files:
- src/corsi/checkpoint/catalog.py
- src/corsi/checkpoint/state.py
- src/corsi/checkpoint/branch.py
- src/corsi/orchestration/runtime.py
- src/corsi/cli.py
- library/orchestrators/tree_exploration.py
- plugins/rsi-lab/tools/rsi_lab_api.py
- plugins/rsi-lab/tools/rsi_lab_records.py
designs: []
design_note: 方案在 2026-11-26 checkpoint 设计会话确认，未登记独立 D 文档。
---

# 历史候选与轮末分支

基线为 `484d24d7`。同一次运行的原目录恢复使用原运行身份。选择候选或已提交轮末时，Checkpoint 模块发布独立 Recipe 运行。CLI 和 RSI Lab 调用同一目录、预览和导入逻辑。 [记录契约](../specs/corsi/S_04_version-records.md) · [编排契约](../specs/corsi/S_21_orchestration.md)

## 实施决策

归档事件决定轮末是否可选。轮末清单存放版本化方法状态和依赖摘要，历史选择绑定原运行与节点或轮末 ID。初始化只导入选定快照、固定任务、必要评分和方法状态。导入后的评分记录保留来源，分支计量从本次执行开始。目标在同一文件系统的暂存目录初始化，校验结束后整体发布。

## 验证记录

验证使用 macOS 上 Python 3.13 的受管进程和本地模型、Benchmark、Target 替身。真实模型服务、Docker 和已部署 WorkSwarm 浏览器需独立验收。

| 方法 | 状态 | 证据 |
| --- | --- | --- |
| Batch | 候选池、尝试历史、完成轮号 | CLI 正常继续与分支比较 Select 输入、随机种子及 Rollout 任务 |
| Default | 候选池、尝试历史、完成轮号 | 正式运行的提交中断、恢复补交、目标并发冲突 |
| Population / GEPA | 候选池、尝试历史、评测预算 | 自然继续与分支得到相同种群和评测预算终态 |
| ACE | 学习版本、最好版本、已验证版本和流式分数 | 在线分支与自然继续的选中版本、在线分和计数相同，离线原目录恢复回归 |
| AHE | 当前和最好版本、评分、归因及回滚证据 | 分支的下一次诊断消费上轮有害变更归因，选中版本与自然继续一致 |
| Artifact group | 当前阵容、角色历史、轮次结果和规划种子来源 | 分支只执行下一轮的 12 次任务调用，座位计划和选中阵容与自然继续一致 |
| RRSI | incumbent、测量、校准、搜索反馈、尝试序号 | 分支从下一轮第一个候选开始，分数轨迹和最终 incumbent 与自然继续一致 |
| OPRO | 可比 Train 评分与未晋升候选历史 | 分支下一次 Optimize 收到与自然继续相同的历史提案 |
| Evaluation | 根快照 | 无演进轮末 |

Lab 真实请求入口验证了列表、预览与 CLI 一致，成功创建新目录，并通过宿主 CLI 运行至终态。 [测试](../../../tests/plugins/rsi_lab/test_rsi_lab.py)

测试入口为 [CLI 分支与配置覆盖](../../../tests/integration/cli/test_checkpoint.py)、
[OPRO 提案历史](../../../tests/integration/pipelines/test_opro_search.py)、
[AHE 状态复用](../../../tests/integration/pipelines/test_ahe_search.py)、
[群体续接](../../../tests/integration/pipelines/test_artifact_group.py) 和
[采样覆盖](../../../tests/integration/recovery/test_epoch_training.py)。
Batch 验证了候选数 4 改 8 和轮限变化，替换 Benchmark 后只为继承候选池补齐 Val，旧评分携带原条件进入导入记录。
Default 验证了新采样参数接续绝对轮序。候选数和采样变化均通过正式 Recipe 装配验证。

## 存储测量

运行 `CORSI_TEST_LONG_CHECKPOINT=1 pytest -s tests/integration/cli/test_checkpoint.py::test_storage_is_bound_to_selected_round`。
用真实受管进程运行 80 轮，从同一第 3 轮末比较两个分支，按逻辑文件字节统计。
在分支首次新调用前测量。源运行第一次测量时已经提交 8 个轮末，下一轮的轮末清单已落盘并等待事件提交。

复测数据，源目录分类统计只作为预览信息。

| 指标（字节） | 源已提交 8 轮 | 源已提交 80 轮 |
| --- | ---: | ---: |
| 源目录总量 | 1,886,057 | 54,023,537 |
| 源执行目录 | 599,189 | 21,517,440 |
| 源运行记录 | 567,086 | 25,593,181 |
| 计划复制量 | 8,677 | 8,677 |
| 分支初始量 | 25,805 | 25,808 |
| 分支运行记录及顶层元数据 | 17,149 | 17,152 |

## 当前限制

评分相关的 ACE、AHE、RRSI 状态需要相同评测条件。需变化时可以按候选创建新运行。若容器只留下摘要镜像，需要取得完整正式归档。跨外部后端的服务和资源可用性由运行环境决定。

## 独立检视返修

评分条件改由当前 Evaluator 生成。返修用同一 Recipe 绑定和受管 Batch 运行模拟三种升级。兼容实现继续复用旧评分。Target 改变失败计分要求时复用已有任务并补评。Benchmark 改变 grader 身份且拒绝旧准备结果时，分支重新准备并补评所需 Validation。变更后旧评分保留原条件和来源。若创建后环境再次改变评分条件，装配在派发前报告冲突。ACE 在线续接以该轮正式训练报告核对评分条件，续接对照通过。

Lab 按轮显示候选和轮末，候选摘要包含槽位、状态及已完成评分。实现通过真实 Batch 归档检查同轮共享快照的两个候选，并通过前端行为测试验证各自的预览请求。测试同时覆盖无变化轮次与其他轮末保持独立选择。实施记录中的存储表保留初次实现的实测口径。

## 验收变更 1

开发与独立主审按差异选择验证范围。保留 CLI 和 WorkSwarm RSI Lab 的端到端证据，覆盖从正式归档精确选择历史点、创建独立分支，以及运行分支并完成下一次受管调用。返修优先执行能暴露问题的最小行为用例。只有差异触及相关路径、出现失败或已有证据不足时，才扩大验证范围。复用未受影响的通过证据，包括本记录的 8/80 轮存储测量。

CLI 用例核对历史候选和轮末分支的实际起始轮与下一轮计划。Lab 用例经 API 选择首轮 checkpoint，与 CLI 预览比对，再创建分支并移走源目录。通过 Lab 启动分支后，从正式归档核对第二轮的受管调用及运行终态。验证使用本地替身和真实受管进程。

## 与 upstream/develop 的联调

在 `9bf46e3c` 上重放本提交。评估器用同一逻辑生成正式评测和导入检查的条件。上游的受管评测分波继续工作，条件相同且已导入的正式报告直接复用。群体编排从本轮阵容基线生成算子上下文，并从继承的轮次结果提供上一轮反馈。

Lab 的列表和详情继续使用轻量镜像。用户显式申请历史分支时，插件另取快照、轮末清单和准备产物。回归覆盖运行中的容器、只读卷与停止容器的复制入口。

真实 Docker Broker 使用 `corsi-corsi:latest` 和本地模型替身，验证 GEPA 基线、演进、恢复和冻结资源迁移。正式用量完整，恢复没有新增模型调用，Broker 已回收测试资源。

## 树探索轮末续接

本次适配基于重放后的 `6898b9c9`。轮末清单保留有序 frontier、选择与尝试历史，并按正式轮裁决的归档序号截取公开谱系和评分。选择器消费原谱系上的已评候选、无变化或失败观察，Rollout 消费可复用的 Train 报告。导入时保留原节点顺序和评估归属。改变评测条件通过历史候选开启新搜索。

`test_tree_checkpoint_preserves_frontier_lineage_and_next_round` 用真实受管进程和本地 Target、Benchmark 替身，在首轮正式裁决后中断并从原目录补交。通过 CLI 从首轮建分支，移走源运行及初始文件后续接。对照核对次轮完整计划、最佳候选与较低分根候选的选父结果、其中一个父本对先前 Train 报告的复用，以及无旧轮执行。选择同一最佳候选创建单候选分支时验证首轮重新启动。Lab 的行为测试核对新节点连接到导入的实际父本和轻量摘要包含谱系引用。

本次树探索对照使用本地替身，真实 CANN 设备和已部署 WorkSwarm 页面需独立验收。

## 跨平台入口返修

Checkpoint 发布使用与 Recipe 运行相同的描述符锁接口。目标父目录保留 `.checkpoint.lock`，并发导入竞争同一锁文件。RSI Lab 通过子进程环境设置 `PYTHONPATH`，直接启动平台 Python，配置凭证文件时由 `uv` 启动。验证范围为 CLI 历史点查询、创建和恢复、并发发布与 Lab 启动。
