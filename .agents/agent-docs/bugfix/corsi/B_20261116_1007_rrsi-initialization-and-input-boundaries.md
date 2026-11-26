---
id: B_20261116_1007_rrsi-initialization-and-input-boundaries
title: RRSI 初始化身份与可见输入边界修复
type: B
author: yumotu
author_email: 924602224@qq.com
created: '2026-11-16'
updated: '2026-11-16'
modules:
- src/corsi/kernel
- library/operators/optimize
- library/operators/filter
- tests
files:
- src/corsi/kernel/runtime.py
- src/corsi/kernel/assembly.py
- library/operators/optimize/rrsi_patch.py
- library/operators/filter/rrsi_critic.py
- tests/library/orchestrators/test_rrsi_policy.py
- tests/integration/pipelines/test_rrsi_initialization.py
- tests/integration/pipelines/test_rrsi_runtime.py
designs: []
design_note: 对既有 RRSI 身份、筛查和输入约定的定向修复，不实施策略预设草案。
---

# RRSI 初始化身份与可见输入边界修复

## 现象与当前契约

基线为 34f160333387ab7c78ca20e1d1d6d7d636367b9e，加本地已存在的未提交 RRSI 实现。2026-11-16 只读复核发现三项 P2，用户随后明确要求修复。三项问题与此前的拒绝反馈、正成本和结构化诊断故障不同，因此新建本记录，原 feature 和旧故障记录保留各自历史证据。

1. 公共 init 只在内存 Kernel.config 中计算策略指纹，没有写入初始化身份。init 完成而首次 run 尚未开始时，替换策略、控制器或文本交换模块的源码指纹，resume 仍成功，首次 run 以新实现建立记录。
2. Critic 将所有以 +++ 开头的 diff 行当作文件头删除。真实新增正文 ++forbidden 的 diff 同样以 +++ 开头，绕过 deny_patterns；固定接受的本地模型可以放行该候选。
3. RRSIPatch 对全部可见文件直接 UTF-8 解码。一个包含 0xff 的合法只读资源即触发 UnicodeDecodeError，模型尚未调用，整轮保持原版本。

依据为 [S_11 初始化身份](../../specs/corsi/S_11_recipe-assembly.md)、[S_07 恢复与停止](../../specs/corsi/S_07_kernel-runtime.md) 及 [S_08 算子输入与筛查](../../specs/corsi/S_08_basic-operators.md)。本修复不改变算子方法签名、评分器、质量/成本权重或阶段预算。

## 根因与实现决策

### 初始化固定策略源码

从 Kernel.__init__ 提取 rrsi_implementation_identity，仍返回相同 policy/controller/exchange 三份 SHA-256。公共装配在正式准备前将它保存到 recipe:identity.search_implementation，恢复准备前核对；准备结束后的 Kernel 身份还须一致，覆盖准备期间代码变化的窗口。

不把首次 run 当作初始化代码的新选择点，不补写未知历史指纹。缺少此项初始化证据的旧 RRSI 目录报告 RunConflict 并要求显式新建运行，原目录及已有结果不被改写；report 可读取原有结果。非 RRSI 初始化不增加字段，既有运行身份及截止时间继续沿用。直接 Python Kernel 仍使用相同指纹形状和自身的运行身份校验。

### 真实新增正文与文件头分开

按文件生成 diff 并识别其头部，然后从正文收集新增行；不根据整行以 +++ 开头来推断它是头部。模型收到的完整 diff 保持原形式。命中领域规则时继续走原正常拒绝回执，不消耗语义审查模型调用。

### 非 UTF-8 可见资源

沿用基础修改器的约定，对不可解码文件投递 path、access、omitted="not UTF-8"，不提供伪造文本。提示词解释该标记，原文件字节保留；现有文本操作仍拒绝改写已有二进制文件，Surface 仍约束写权限。UTF-8 源码、诊断 findings 和实际改动不因此被静默截断。

## 验证证据

Python 3.12、POSIX，明确设置 PYTHONPATH=src:. 使用当前源码；解释器沿用本地现有虚拟环境。所有 Worker 和 Target 都是固定本地组件；原生客户端集成测试使用本地 HTTP 响应，不调用在线模型或真实 benchmark。

| 阶段 | 实际结果 |
| --- | --- |
| 修复前新增边界与控制用例 | 13 failed、3 passed，85.40 秒；失败分别指向漏检后的模型调用、UTF-8 解码、初始化缺少持久字段及策略变化未被拒绝。 |
| 四个生产文件修复后的相同定向集 | 16 passed，78.60 秒。 |
| 11 个文件的受影响兼容回归初跑 | 168 passed、1 failed，1526.12 秒，0 skipped；唯一失败是 test_yaml_python_defaults_paths_and_ownership 首次 resolve 的 target.adapter 配置组件检查失败或超时。RRSI、高阶组合、公共装配恢复及基础修改器用例通过。 |
| 失败用例单独复验 | 1 passed，19.58 秒，未修改代码或配置检查时限。 |
| 按原批次前置顺序复验 | 原生客户端 → 通用文本调用 → 整个配置加载测试文件，32 passed，61.08 秒，0 skipped；未再次出现失败。 |

原批次错误为 `target.adapter: Component check failed or timed out`，发生在未修改的 normalize_recipe/Target 组件检查路径，尚未进入本次新增的初始化逻辑。底层触发原因未能稳定复现，不能仅凭复验通过认定为负载问题；原始失败保持上述状态，不写成整批 169 项首次全部通过。各验证范围有交叠，不相加。主回归开始后核对的 253 个源码、测试及配置文件指纹未变化。

新增的公共初始化用例覆盖三模块分别变化、准备过程中变化、相同实现恢复、无指纹旧目录明确拒绝与普通初始化身份保持原样。算子用例覆盖多种加号前缀、第二个文件头不触发正文规则、二进制资源标记和二进制文本改写拒绝。完整受管流程核对模型实际收到的省略标记、正常候选晋升及所有已晋升快照中的只读资源字节。

兼容回归入口（从 CO-RSI/v1_mvp 执行，python 指向既有 Python 3.12 环境）：

```bash
PYTHONDONTWRITEBYTECODE=1 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONPATH=src:. \
python -m pytest -q -p no:cacheprovider --tb=short \
  tests/test_rrsi_policy.py tests/integration/test_rrsi_initialization.py \
  tests/integration/test_rrsi_runtime.py tests/integration/test_rrsi_advanced_composition.py \
  tests/integration/test_rrsi_native_diagnosis.py tests/library/test_model.py \
  tests/kernel/test_recipe.py tests/kernel/test_registry.py \
  tests/integration/test_recipe_assembly.py tests/integration/test_advanced_operators.py \
  tests/library/mutate/test_direct_llm_patch.py
```

指纹变化在临时文件中模拟，不修改被测仓库源码。对照用例明确核对 Worker 未调用、冻结初始化字节不被改写；不是用模型自报成功或虚构分数证明修复。

本轮自检沿初始化身份写入、恢复读回、Kernel 对照、领域拒绝回执及可见文件到模型请求的消费链核对四个生产文件的变更；三项原始缺陷均有修复前失败与修复后通过证据。未执行独立维护者评审，配置组件检查的单次失败仍作为验证限制保留。

## 同步与交付边界

同步 S_07、S_08、S_11、RRSI 使用说明、算子方法清单及原 feature 的修订链接。设计草案 D-20261113-1000-rrsi-strategy-preset 保持原状态；本次没有新增预设展开器、通用标签 Mutate、GuardrailChain 或委托质量 Gate。

检视和测试均在本地工作区进行，没有提交、推送、DPH 派发或真实模型实验。此次未更新历史 wheel；需要发布时应从当前候选重新构建并验证，不能使用旧发布工件替代本次源码验证。候选源码、依赖、配置或上述边界实现变化后，应重跑受影响用例。
