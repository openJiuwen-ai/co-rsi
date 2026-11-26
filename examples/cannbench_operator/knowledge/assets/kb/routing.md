# 950DT 的 Ascend C 路线

按真实计算图选择 Vector/Regbase、Cube 或适用的 SIMT；它们都属于 Ascend C。
逐元素和归约优先分析向量表达；地址由输入索引决定时区分 gather/scatter，不能硬套连续逐元素 tile。
融合图内部存在 MatMul 时独立建模 Cube 数据流、L1/L0、epilogue 和 Cube/Vector 同步。
Regbase、Tensor API、Blaze 和 SIMT 的接口按当前 SDK 与 950DT 支持核对。旧 A2/A3 高阶 MatMul 模板不是 950 的默认实现。
允许替换旧算法、全量重写 kernel、合并/拆分 kernel、重构 host tiling 与 workspace 协议；保持公开 schema、全部数值/索引语义和可复现工程入口。
