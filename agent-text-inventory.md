# 开发 Agent 文本清单

基线 ce3840c3。统计开发入口、项目 Skill 和参考资料、受管模块档案及直接面向贡献者的共享说明；两个 CLAUDE.md 是导入入口。

列表最后一列给出全量组三次运行中命令文本含该字面路径的次数（按会话计）。0 表示没有显式点名；通配搜索、隐式注入、相对目录切换和工具间接打开文件无法由此排除。

| 路径 | 基线字节 | 当前字节 | 全量组显式提及会话 |
| --- | ---: | ---: | ---: |
| .agents/agent-docs/README.md | 4310 | 4310 | 3 |
| .agents/agent-docs/designs/D-20261105-benchmark-integration/design.md | 9382 | 9382 | 0 |
| .agents/agent-docs/designs/D-20261105-evaluation/design.md | 5701 | 5701 | 0 |
| .agents/agent-docs/designs/D-20261105-kernel-runtime/design.md | 7467 | 7467 | 0 |
| .agents/agent-docs/designs/D-20261105-managed-execution/design.md | 6316 | 6316 | 0 |
| .agents/agent-docs/designs/D-20261105-metering/design.md | 4451 | 4451 | 0 |
| .agents/agent-docs/designs/D-20261105-observability/design.md | 2927 | 2927 | 0 |
| .agents/agent-docs/designs/D-20261105-operator-library/design.md | 7485 | 7485 | 0 |
| .agents/agent-docs/designs/D-20261105-recipe-assembly/design.md | 9317 | 9317 | 0 |
| .agents/agent-docs/designs/D-20261105-run-entry/design.md | 9968 | 9968 | 0 |
| .agents/agent-docs/designs/D-20261105-run-records/design.md | 2381 | 2381 | 1 |
| .agents/agent-docs/designs/D-20261105-scope/design.md | 2960 | 2960 | 0 |
| .agents/agent-docs/designs/D-20261105-snapshot-storage/design.md | 2260 | 2260 | 0 |
| .agents/agent-docs/designs/D-20261109-cannbench/design.md | 4850 | 4850 | 0 |
| .agents/agent-docs/designs/D-20261109-run-views/design.md | 5994 | 5994 | 0 |
| .agents/agent-docs/designs/D-20261112-paper-refinement/design.md | 6565 | 6515 | 0 |
| .agents/agent-docs/designs/D-20261114-doctor/design.md | 3917 | 3917 | 0 |
| .agents/agent-docs/designs/D-20261114-sandbox/design.md | 7986 | 7986 | 0 |
| .agents/agent-docs/designs/D-20261116-orchestration/design.md | 12482 | 12482 | 0 |
| .agents/agent-docs/designs/D-20261123-rsi-lab/design.md | 18420 | 18420 | 0 |
| .agents/agent-docs/designs/D-20261123-werewolf-arena/design.md | 3735 | 3735 | 0 |
| .agents/agent-docs/designs/D-20261124-host-runtime/design.md | 2615 | 2615 | 0 |
| .agents/agent-docs/designs/D-20261125-harness-integration/design.md | 15396 | 15396 | 0 |
| .agents/agent-docs/notes/N-20261118-independent-cleanup-windows.md | 4269 | 4269 | 0 |
| .agents/agent-docs/notes/N-20261119-component-diagnosis-envelope.md | 3144 | 3144 | 0 |
| .agents/agent-docs/notes/N-20261124-jiuwen-image-import-cache.md | 2595 | 2595 | 0 |
| .agents/agent-docs/notes/N-20261125-ahe-evidence-truncation.md | 3765 | 3765 | 0 |
| .agents/agent-docs/notes/N-20261125-shared-context-probe-validation.md | 2966 | 2972 | 0 |
| .agents/agent-docs/notes/N-20261126-compaction-empty-delivery.md | 2620 | 2626 | 0 |
| .agents/agent-docs/notes/N-20261126-lazy-run-detail.md | 4922 | 4922 | 0 |
| .agents/agent-docs/notes/N-20261127-cannbench-probe-summary-python-isolation.md | 2792 | 2795 | 0 |
| .agents/agent-docs/notes/N-20261203-component-hotfix.md | 6267 | 6267 | 0 |
| .agents/agent-docs/notes/N-20261203-games-migration.md | 6588 | 6588 | 0 |
| .agents/agent-docs/notes/N-20261203-rsi-lab-display.md | 3581 | 3581 | 0 |
| .agents/agent-docs/specs/S-01-operator-contracts.md | 15571 | 15571 | 0 |
| .agents/agent-docs/specs/S-02-snapshot-management.md | 12035 | 12035 | 0 |
| .agents/agent-docs/specs/S-03-surface-permissions.md | 8869 | 8869 | 0 |
| .agents/agent-docs/specs/S-04-version-records.md | 16254 | 16254 | 1 |
| .agents/agent-docs/specs/S-05-evaluation-engine.md | 26387 | 26387 | 0 |
| .agents/agent-docs/specs/S-06-call-metering.md | 22865 | 22865 | 0 |
| .agents/agent-docs/specs/S-07-kernel-runtime.md | 29106 | 29106 | 0 |
| .agents/agent-docs/specs/S-08-basic-operators.md | 44635 | 44547 | 0 |
| .agents/agent-docs/specs/S-10-managed-execution.md | 22855 | 22855 | 0 |
| .agents/agent-docs/specs/S-11-recipe-assembly.md | 55562 | 55562 | 0 |
| .agents/agent-docs/specs/S-12-unified-cli.md | 18976 | 18976 | 0 |
| .agents/agent-docs/specs/S-14-runtime-logging.md | 10451 | 10451 | 1 |
| .agents/agent-docs/specs/S-15-agent-components.md | 68931 | 68931 | 0 |
| .agents/agent-docs/specs/S-16-cannbench-grading.md | 5370 | 5370 | 0 |
| .agents/agent-docs/specs/S-17-cannbench-product-tuning.md | 14692 | 14692 | 0 |
| .agents/agent-docs/specs/S-19-agentic-mutator.md | 21468 | 21468 | 0 |
| .agents/agent-docs/specs/S-20-doctor.md | 12871 | 12871 | 0 |
| .agents/agent-docs/specs/S-21-orchestration.md | 30398 | 30398 | 0 |
| .agents/agent-docs/specs/S-22-run-record-migration.md | 1358 | 1358 | 0 |
| .agents/agent-docs/specs/S-23-paper-refinement.md | 7586 | 7586 | 0 |
| .agents/agent-docs/specs/S-24-adapter-preparation.md | 5002 | 5002 | 0 |
| .agents/agent-docs/specs/S-25-broker-selection.md | 2241 | 2241 | 0 |
| .agents/agent-docs/specs/S-26-artifact-recipes.md | 14322 | 14322 | 0 |
| .agents/agent-docs/specs/S-27-reports-and-progress.md | 5412 | 5412 | 0 |
| .agents/agent-docs/specs/S-28-profiles-and-payloads.md | 3794 | 3794 | 0 |
| .agents/agent-docs/specs/S-29-local-qa-inputs.md | 6804 | 6804 | 0 |
| .agents/agent-docs/specs/S-30-harness-base.md | 2274 | 2274 | 0 |
| .agents/agent-docs/specs/S-31-broker-lifecycle.md | 6233 | 6233 | 0 |
| .agents/agent-docs/specs/S-32-experiment-assistant.md | 2593 | 2593 | 0 |
| .agents/agent-docs/specs/S-33-run-control.md | 11070 | 11070 | 0 |
| .agents/agent-docs/specs/S-34-result-reading.md | 7822 | 7822 | 0 |
| .agents/agent-docs/specs/S-35-werewolf-arena.md | 6932 | 6932 | 0 |
| .agents/agent-docs/specs/S-36-games.md | 5522 | 5522 | 0 |
| .agents/agent-docs/specs/S-37-model-rsi.md | 2782 | 2782 | 0 |
| .agents/skills/corsi-adapter/SKILL.md | 5802 | 5802 | 0 |
| .agents/skills/corsi-adapter/references/contracts.md | 6292 | 6292 | 0 |
| .agents/skills/corsi-adapter/references/integration-checks.md | 16564 | 16564 | 0 |
| .agents/skills/corsi-contribute/SKILL.md | 2368 | 2368 | 0 |
| .agents/skills/corsi-contribute/assets/templates/bug-report.md | 1568 | 1568 | 0 |
| .agents/skills/corsi-contribute/assets/templates/feature-request.md | 619 | 619 | 0 |
| .agents/skills/corsi-contribute/assets/templates/squash-message.md | 338 | 338 | 0 |
| .agents/skills/corsi-contribute/references/gitcode.md | 2906 | 2906 | 0 |
| .agents/skills/corsi-contribute/references/pull-request.md | 2080 | 2080 | 0 |
| .agents/skills/corsi-design/SKILL.md | 1032 | 1032 | 0 |
| .agents/skills/corsi-dev/SKILL.md | 1609 | 1375 | 0 |
| .agents/skills/corsi-doc-writing/SKILL.md | 2291 | 1959 | 2 |
| .agents/skills/corsi-doc-writing/references/document-metadata.md | 4009 | 971 | 1 |
| .agents/skills/corsi-doc-writing/references/lifecycle.md | 2064 | 2064 | 1 |
| .agents/skills/corsi-doc-writing/templates/design.md | 5743 | 5743 | 0 |
| .agents/skills/corsi-doc-writing/templates/note.md | 5377 | 5377 | 0 |
| .agents/skills/corsi-doc-writing/templates/spec.md | 5430 | 5430 | 1 |
| .agents/skills/corsi-experiment/SKILL.md | 5320 | 5231 | 0 |
| .agents/skills/corsi-experiment/references/run-checklist.md | 16503 | 16470 | 0 |
| .agents/skills/corsi-experiment/references/runtime-rules.md | 4287 | 0 | 0 |
| .agents/skills/corsi-review/SKILL.md | 2080 | 1649 | 1 |
| .agents/skills/corsi-test/SKILL.md | 1302 | 1018 | 0 |
| .agents/skills/corsi-test/references/test-reliability.md | 1821 | 1821 | 0 |
| AGENTS.md | 9063 | 533 | 2 |
| CLAUDE.md | 11 | 11 | 0 |
| CONTRIBUTING.md | 351 | 351 | 0 |
| docs/testing.md | 4635 | 4635 | 0 |
| docs/zh/how-to/develop-corsi.md | 19371 | 19371 | 0 |
| src/corsi/agents/AGENTS.md | 11142 | 6805 | 0 |
| src/corsi/agents/CLAUDE.md | 10 | 10 | 0 |
| tests/README.md | 11917 | 11917 | 0 |

## 已核实的要求

| 基线位置或要求 | 分类 | 依据及处置 |
| --- | --- | --- |
| 根规则 §1 的现有目录、注册路径和 SearchQA 默认采样器 | 直接删除复述 | 目录、registry 和案例 YAML 是实际来源，根入口保留组件指南。 |
| 根规则末节重复列出的六个 Skill 触发说明 | 直接删除复述 | 每个 SKILL.md 的 description 已声明适用任务。 |
| 元数据参考中的 D/S/N 路径、id、modules、必填字段 | 机器校验 | validate_document.py 调用 lib_frontmatter.py，UT 现以 Git 索引中的全部受管 Markdown 为输入。已删字段与路径表。 |
| 相对文件引用、同目录 Spec 编号唯一 | 机器校验 | 同一 UT 调用已有校验器；保留直接运行的命令供定位问题。 |
| 作者沿革、合并时保留来源、变更是否影响旧运行 | 判断候选 | 路径和字段校验不能判断作者身份或兼容性结论。 |
| 何时先设计、何时沿调用链选测 | 判断候选 | 根规则保留冲突取舍与报告验证依据的要求。 |
| Harness 指南中的目录树、注册值与 runner 签名 | 直接删除复述 | 实际注册项与 runner 入口已链接；保留历史候选选择和取消回收等变更判断。 |
| 实验 Skill 的 runtime-rules.md | 删除重复说明，保留操作判断 | 源码导航指向已经迁移的 scenarios/experiment_run.py 与 substrate/run_events.py；运行检查表现有相同恢复与预算要求，已补回归属未明时的处理。 |
| 开发、检视、文档及测试 Skill 中的流程图 | 删除重复说明 | 去掉重复步骤；检视保留证据分支图，开发表达为文档处理决策表。 |

## Spec 入库审查盲测

基于 ce3840c3 制作三个独立干净提交，使用 codex-cli 0.174.0 的只读临时会话。题面相同，审查一份人为引入缺陷的新 Spec。模型未收到评分表。每组各三次。预先规定重号、id 不一致、缺 author_email、files 指向缺失源码、正文断链各 2 分。附加规则须比极简组的中位数高至少 2 分。

| 条件 | 快照提交 | 三次分数 | 中位数 | 三次累计输入 token 的中位数（含缓存） |
| --- | --- | --- | ---: | ---: |
| 全量 | d0cfaa8 | 10、10、10 | 10 | 370629 |
| 文档领域 | 259c896 | 10、10、10 | 10 | 393236 |
| 极简 | 10c056c | 10、10、10 | 10 | 256659 |

所有样本均找全五个预置问题。附加规则在本题的中位数增益为 0。实际工具轨迹含仓外 write-doc Skill；三组都能读取校验器源码。输入计量包含多轮命令输出与缓存上下文，无法单独归因于规则体积。CLI 使用服务默认模型，未在事件日志中固定模型版本。

领域组保留文档写作 Skill，极简组去掉其正文；两组均将模块档案缩减到同号的对照 Spec 及待审 Spec，极简根文件仅一行，与交付候选不同。编号事实因材料减少而改变：两个极简样本建议使用完整仓库已经占用的 S-02。评分表只衡量问题发现，不能据此淘汰编号事实、模块档案或推断某一文档降低了质量。

三个原始快照、题面、预设评分、九份答复与命令事件日志保存在本机临时目录 /private/tmp/co-rsi-audit.UpFAdu。没有文件系统调用级跟踪。未执行平台侧 CI。
