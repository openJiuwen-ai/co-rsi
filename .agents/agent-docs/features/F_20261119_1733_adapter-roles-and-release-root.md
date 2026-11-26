---
id: F_20261119_1733_adapter-roles-and-release-root
title: 适配器按角色组织与发布根迁移
type: F
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
created: '2026-11-19'
designs: []
design_note: 用户在会话中确认适配器归属、公共参考答案评测、文档收敛与发布根迁移的验收顺序。
modules:
- src/corsi/adapters
- src/corsi/substrate
- plugins/rsi-lab
- docs
files:
- src/corsi/adapters/benchmarks/registry.py
- src/corsi/adapters/benchmarks/reference_answer.py
- src/corsi/compatibility.py
- plugins/rsi-lab/tools/rsi_lab_core.py
- docs/ARCHITECTURE.md
- docs/concepts/design.md
- pyproject.toml
- compose.yaml
- AGENTS.md
---

# 适配器按角色组织与发布根迁移

Benchmark 按协议，Target 按执行对象，Worker 按后端或执行方式组织。评分、数据来源和许可随 Benchmark。通用参考答案评分继续由 `ReferenceAnswerBenchmark` 提供。合成题和配方组装保存在测试树。旧 Recipe 的模块引用可转换为当前引用，历史实现 SHA-256 保持原值。

架构、候选生命周期协议、安装与开发说明分别保存于各自的维护位置。发布入口迁到 Git 根，原研究索引和本机运行归档保留在原研究树和旧工作目录。CLI 和 WorkSwarm 继续使用同一份官方案例清单。

## 验证

在根目录按锁文件安装，加载 MiniAgent，展开 SearchQA 基线、演进和 49 个有效研究配置。注册表中的六项 Benchmark 来源和评分类均可加载。WorkSwarm 生成的配置通过同一 CLI 解析。CANNBench 独立评分使用本地验证器替身，通过正式评分实现生成分数、工程包引用、报告与执行记录。

从根目录构建 sdist、wheel 和 Linux amd64 框架镜像。仓外 wheel 通过真实本地子进程和模型替身执行一次演进，恢复未重复发起请求。容器 Broker 通过新模块入口启动，监听 8081。Linux 容器内通过隔离 MiniAgent Target 的真实调用和资源清理测试，受管 JiuwenSwarm 的 Worker 调用和取消测试也通过。根目录交叉回归 109 项、前端 7 项通过。

全量 Python 套件在 151 项通过、1 项跳过后停止。CANNBench NPU 和在线模型服务需要各自运行环境。
