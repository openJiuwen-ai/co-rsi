# CANNBench 昇腾算子环境说明

这是 cannforge 在每次唤醒算子 agent 时附加的环境与依赖说明。它只描述事实和命令，
不描述任何一轮的具体实现方案；轮次目标由 cannforge 的里程碑提示给出。

## 工作区

- 当前算子的工作目录是 `/workspace/<实验ID>/<算子slug>`，所有编译产物和评测报告都留在该目录里。
- 数据集只读副本在容器内 `/workspace/cann-bench`；当前算子的规格在 `cann-bench/tasks/<算子目录>`，
  其中 `proto.yaml` 给出算子正式名与类别，`desc.md` 给出数学定义，`cases.yaml`/`cases.csv` 给出用例，
  `golden.py` 是参考实现。不要修改 `cann-bench` 下的任何文件。
- 知识库挂载为只读 `/.rsi-kb`。里面的历史经验可以读，不要写。

## 评测

评测在宿主机上的 `cann-bench` 仓库里跑，不在容器里跑：

```
bash scripts/run_evaluation.sh \
  --source-dir <算子工作目录> \
  --task-dir tasks/<算子目录> \
  --operator <proto.yaml 里的 operator.name> \
  --device-id <空闲 NPU 号> \
  --reports-dir <报告输出目录>
```

- 报告文件是 `<reports-dir>/cann_final_eval_*.json`，主要看 `passed_cases`/`total_cases` 与
  `overall_score`（0–100 的 HAP 综合分）。分数可以超过 100，但只有全部用例通过才算正确。
- 远程评测机走 `/.rsi/cann-remote.sh`（等价于 `ssh` 到评测机后执行上面的命令）。凭据已在环境里配好，
  不要把任何口令、token 写进工作目录或报告。
- 每次评测前先用 `npu-smi info` 选一台空闲设备；同一设备不要并行跑两个评测。

## 约束

- 只改当前算子工作目录里的文件；不要写 `/workspace` 之外的路径。
- 编译用 `cmake`/`make` 或仓库给的构建脚本，输出放在工作目录的 `build/`。
- 不要更换算子名、不要改 `cases.*`、不要读 `golden.py` 之外的私有数据。
- 无法证明效果时如实写明失败原因，不要用未验证的数字当结论。
