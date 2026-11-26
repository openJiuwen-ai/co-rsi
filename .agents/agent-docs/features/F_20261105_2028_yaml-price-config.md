---
id: F_20261105_2028_yaml-price-config
title: 顶层 YAML 价格配置迁移
type: F
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
modules:
- config
- src/corsi/substrate
- src/corsi/kernel
files:
- src/corsi/substrate/metering/pricing.py
- src/corsi/kernel/assembly.py
designs: []
design_note: 用户明确要求配置移到与 src 同级、使用 YAML 并清理非官方渠道；沿用现有计量与配置优先级契约。
---

# 顶层 YAML 价格配置迁移

本次将价格配置从 src/corsi/config 移至项目顶层 config，与 src 同级，并转换为 YAML。对应当前行为见 [S_06](../specs/corsi/S_06_call-metering.md)。修改基于 feat/advanced-operators 的 33201af；用户要求提交并合入主检出，实际提交身份以 Git 记录为准。

## 实现与兼容

PriceCatalog 和 Recipe 价格快照共用 default_price_file：源码运行读取顶层配置，不依赖 cwd；wheel 将配置打包到 corsi/config，安装运行读取包资源。显式路径、环境变量与默认配置的优先级不变。

YAML 使用 SafeLoader 并拒绝重复字段；价格继续使用十进制字符串，未知价格使用 null。保留 JSON 自定义文件及旧价格快照的读取兼容；新运行保存 preparation/prices.yaml，已发布但未完成登记的旧 prices.json 仍可恢复。源配置被删除后，恢复继续使用运行已保存的快照。上述 JSON 读取及 `prices.json` 回退是首次交付的兼容承诺；随后 [嵌套模型价格交付](F_20261105_2100_nested-model-pricing.md#实际实现与决定)移除了平铺解析和旧快照回退。当前价格与恢复规则见 [S_06](../specs/corsi/S_06_call-metering.md)。

删除百炼渠道的 glm-5.3、MiniMax/MiniMax-M3.1-Flash 两条转售记录，保留八条官方渠道记录及原单价、来源日期和适用条件；没有联网更新或核验当前报价。自定义文件仍可定义其他渠道，缺失默认价格不自动替换为厂商直连价。

## 验证与检视

Python 3.13.14，使用既有虚拟环境及 worktree 的 src/library。价格与计量测试 41 passed；Recipe 装配、配置删除后恢复及高阶链路测试 25 passed，两组均正常结束。计量测试仍有五项既有第三方弃用警告；未调用真实模型服务。

code-quality 检查覆盖四个变更 Python 文件，required、review、missing、skipped、failed 均为零。离线 wheel 构建成功，并在源码目录之外验证默认 YAML 查价、两条渠道记录缺失及包内没有旧 model_prices.json。源码配置路径、配置优先级、重复字段及不安全 YAML 标签、JSON/YAML 等价读取均有行为测试。

本地检视核对读取入口、打包映射、价格记录变化和恢复兼容，无已确认未解决问题。本次不改变模型调用及单价计算公式；全量 631 项结果属于前一提交，本次验证范围为上述 66 项相关测试。

合并验证：44774c2 与高阶算子一同合入主检出，合并后 676 项全量离线测试通过；详情见 [高阶算子实施记录](F_20261105_1957_operator-strategies.md#合入主检出)。
