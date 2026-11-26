---
id: F_20261118_1059_rsi-lab-artifact-recipes
title: RSI Lab 通用 Artifact Recipe 工作流
type: F
author: guoyork
author_email: yongkang_guo@pku.edu.cn
modules:
- plugins/rsi-lab
- library/operators
- src/corsi/adapters/benchmarks/paper
files:
- plugins/rsi-lab/frontend/dist/app.js
- plugins/rsi-lab/frontend/dist/host-bridge.js
- plugins/rsi-lab/tools/rsi_lab_core.py
- plugins/rsi-lab/tools/rsi_lab_api.py
- plugins/rsi-lab/tools/rsi_lab_snapshot_export.py
- plugins/rsi-lab/docker/artifact-runtime.Dockerfile
- examples/paper_refinement/rsi-lab-artifact.yaml
- library/operators/filter/_paper_latex.py
- tests/integration/rsi_lab/test_rsi_lab_artifact.py
designs: [D-20261118-1003-rsi-lab-paper-artifact]
---

# RSI Lab 通用 Artifact Recipe 工作流

## 实施

插件目录通过场景声明发现受信任的 Recipe。浏览器调用同一组目录、配置、作业和详情接口。Artifact 可预览 Recipe、配置轮数与 Token 预算、运行和恢复，并导出选中快照。论文是首个安装模板，模板决定可编辑范围、冻结证据、盲评和编译。接口见 [S_01](../specs/rsi-lab/S_01_artifact-recipes.md)。

更新安装在指定的 WorkSwarm 插件目录，原包由部署脚本备份。原来的 `platform_root` 服务 Harness。本机新增 `artifact_runtime_root` 指向 `codex/searchqa-method-runtime` 的工作树，该版本含论文适配器。主工作区与本地 Harness 配置继续使用原先的工作目录。产物运行使用本地 Docker Linux 镜像，框架的文件锁与进程观察依赖 Linux/macOS。TeX 子容器单独挂载编译目录，断网并关闭 shell escape。

卷积求解器配方用离线组件覆盖通用链路。现有真实卷积 Target 会直接加载候选 Python，将其开放为生产模板需要独立的候选代码隔离。模板声明支持用场景指定运行镜像与依赖。

## 验证

- 使用已安装插件的 API 测试模板目录和论文 Recipe 预览，发现 26 个 Harness 模板。用无界面 Edge 连接本地测试桥接，覆盖产物选择、只读 YAML、编辑范围与 Harness 切换。
- Docker 中的论文及非论文离线集成测试验证配置预演、真实 CLI `init/run`、归档、详情与导出。核对晋升后的求解器字节与冻结的论文 BibTeX。两项通路测试通过。第一轮回归在编译镜像就绪前跳过了直接编译用例，镜像安装后重新运行 LaTeX 回归，7 项全部通过。
- 安装后的真实论文 Recipe 在断网容器中完成初始化。使用实际的 Windows Docker Desktop 双容器编译路径，内置论文生成 4 页 PDF，保留原样例预埋的未定义引用。完整 TeX 扩展包下载失败，本机使用验证过的 case-0 精简镜像并设置 `paper-tex:min` 标签。
- 模型和论文裁判的真实调用由页面的确认操作触发，本轮验证使用离线替身。

## 真实运行与第二个产物场景

补齐 WorkSwarm 侧边栏实际的 `application_plugins/rsi-lab` 安装，并同步插件包副本。场景目录按优化对象分组。概览从历史运行标识和固化 Recipe 读取场景名与主指标，复用相同指标生成趋势。详情按配置展示最大尝试次数。见 [场景选择与概览修复](../bugfix/corsi/B_20261118_1241_rsi-lab-gateway-artifact-catalog.md)。

新登记的卷积求解器 Recipe 使用现有 AlgoTune 评分。候选 Python 由独立断网 Docker 容器运行，仅挂载公开输入与有大小限制的结果文件，模型凭据留在外层执行器。断网基线完成且正确率为 1。该基线用于接入验证，真实模型调用范围为论文样例。

真实论文任务首次在诊断时遇到已关闭的 asyncio 事件循环，论文工作树补齐既有 SDK 客户端修复并通过断网连续调用回归。重试 `paper-real-one-round-20261118-retry1` 完成 1 次尝试，所有计划评估完成。候选编译与证据检查通过，L1 综合分由 3.475 到 4.255，L2 双向盲评判定候选胜。晋升快照为 `057d6f9d54e9a216ffb08e085d6a5b366ac86ac13a9bfca5d28fdf0dbe017aa6`。ZIP 包含 10 个文件，修改了 5 个章节，冻结证据与 BibTeX 字节相同。记录的已知用量为 208,787 Token，用量和费用记录存在缺项。


## 产物场景中的算子和文件范围选择

Artifact 表单使用场景所属 CO-RSI 运行时的阶段注册表，继承时保留原绑定及参数。可编辑文件由受管理目录、目标捕获规则和模板 Surface 共同确定，按具体文件收窄后把其余可选文件转为只读参考。场景原有的 Observable 和 Protected 优先级沿用核心约束。作业固化的 Recipe 保存这些覆盖。

两项论文针对性回归通过，覆盖错误阶段算子、只读证据、路径越界以及预览到离线执行和导出。已部署的侧边栏页面和新版插件 API 在无界面浏览器中通过论文阶段替换与章节勾选、卷积模板控件和 Harness 切换检查。当前桌面 Gateway 仍缓存更新前的后端，重新打开 WorkSwarm 后载入新版。

