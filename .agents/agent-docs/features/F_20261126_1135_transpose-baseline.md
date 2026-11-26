---
id: F_20261126_1135_transpose-baseline
title: Micro集合Transpose全新baseline与服务器官方验证
type: F
author: guoyork
author_email: yongkang_guo@pku.edu.cn
created: '2026-11-26'
updated: '2026-11-26'
designs: []
design_note: 按用户要求开发独立实验baseline，复用已有CANNBench评分适配器和官方工程骨架，无平台接口变更。
modules:
- examples/cannbench_operator
- local_runs/cann-transpose-baseline-20261126
files:
- local_runs/cann-transpose-baseline-20261126/project/csrc/ops/transpose/op_kernel/transpose_kernel.cpp
- local_runs/cann-transpose-baseline-20261126/project/csrc/ops/transpose/op_plugin/transpose_plugin.cpp
- local_runs/cann-transpose-baseline-20261126/project/cann_bench/__init__.py
- local_runs/cann-transpose-baseline-20261126/baseline-summary.json
---

## 选择与范围

用户要求从头准备新实验，选择mini集合中的新算子，先自行写baseline并在服务器取得分数。官方https://cannbench.com/benchmarks列出的Micro-official-Tasks包括L3 Transpose。本条并行优化流程此前未用Transpose；早期CANNBench批量工程确实存在历史实现，已在进度中说明。本次没有复制历史Transpose源码，算子kernel和Torch绑定从零编写，构建脚手架复用官方direct_launch_example并保留许可。

## 实现

通用SIMT output gather，支持0–8维排列：按输出线性索引解码坐标，再用置换后的输入stride求源地址；按1/2/4/8字节原始字搬运，保持各浮点和整数位模式。仅使用元数据分派，不按用例ID识别形状。运行时AIV核数分段，256线程。空张量直接返回；不连续输入先连续化，perm合法性检查含负轴。基线目的为正确可测，未做UB tiling或专业转置优化。

## 验证与真实结果

- 20个公开case形状的140个索引映射检查通过。
- 服务器192.168.45.33，经现有SSH Benchmark上传到本实验独立corsi-grading目录，least_busy选择NPU3（测前利用率0%，共享环境）；无占用锁，独立venv/OPP不覆盖其他实验。
- 初次编译失败分别定位GM_ADDR类型、VF_CALL Dim3参数、vector入口属性和官方脚手架CRLF，逐次修复。最终源码没有再改动，源码树与实际计分包逐文件相等。
- 最终运行transpose-baseline-20261126-033206，官方run_evaluation.sh，correctness 20/20，final performance score=30.901276881189382/100，等权公开case耗时均值2138.8655us（不同shape混合均值）。最终评分执行约113秒，不含准备连接开销。
- 源码包sha256=03d3a85d3c9774eae718995b421b93a46a35e04188ecbcb125171b097c524aa4。
- 证据：local_runs/cann-transpose-baseline-20261126/baseline-summary.json、project.tar.gz及最终运行grading/7f83fed14a16490fb431abeeb84b7ecc.json。失败尝试单独保留。

## 交付边界

源码工程与已评分tar包可作为新优化实验初始父本。此次只做baseline，未启动模型演化轮次，未修改已有IRN实验或前端默认模板。未提交Git变更；运行产物留在被忽略的local_runs。
