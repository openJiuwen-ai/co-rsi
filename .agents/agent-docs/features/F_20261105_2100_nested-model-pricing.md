---
id: F_20261105_2100_nested-model-pricing
title: 嵌套模型价格配置与区间计费
type: F
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
modules:
- src/corsi/substrate
- src/corsi/kernel
files:
- src/corsi/substrate/metering/pricing.py
- src/corsi/substrate/metering/llm_meter.py
- config/model_prices.example.yaml
designs: []
design_note: 用户在本次对话确认嵌套 YAML、固定价及整次请求选档，随后明确移除方案档位、实际模型记录和兼容逻辑。
---

# 嵌套模型价格配置与区间计费

本次沿用前次交付的顶层 YAML 配置位置。安装后仍从包资源读取默认价格，每次运行仍保存价格配置快照。本次将价格改为按渠道和模型组织，并按整次请求的输入长度选择计费区间。实现基于 `07a9c33`。 [前次顶层 YAML 迁移](F_20261105_2028_yaml-price-config.md#实现与兼容) · [计量与预算 S_06](../specs/corsi/S_06_call-metering.md) · [装配 S_11](../specs/corsi/S_11_recipe-assembly.md)

## 实际实现与决定

配置按渠道、模型组织，每个模型直接保存币种与 pricing；支持固定单价和按完整输入长度为整次请求选档。缓存分类分别计费，未知价格保留已知小计，不能以零代替未知。显式单价和区间随费用事实保存，运行保存配置字节，取消人工维护的版本、来源和日期字段。

默认 YAML 的 providers 为空，example 使用虚构模型展示两种计算方式。用户明确要求不保留兼容，因而删除平铺解析、pricing_profile 参数、档位回退及旧 prices.json 回退；旧平铺价格文件需转成嵌套结构后用于新运行；依赖 `prices.json` 回退的旧运行须使用匹配的旧实现或重新配置后新建运行，本次没有自动迁移。只读报告路径同步为 prices.yaml，仍从已保存事实恢复费用，不重新计价。

## 验证与交接

验证覆盖解析错误、区间端点、完整输入含缓存的选档、四类费用、未知价格、价格快照、计量恢复、Recipe 与 CLI。在项目 Python 环境执行 `pytest -q tests/substrate/test_pricing.py tests/substrate/test_llm_meter.py tests/substrate/test_model_client.py tests/kernel/test_recipe.py tests/integration/test_recipe_assembly.py tests/integration/test_cli.py`，103 项通过，5 条 SDK 依赖弃用警告，退出码 0。最终字段校验调整及两项旧字段拒绝测试追加后，复验 `test_pricing.py` 与 `test_recipe.py` 共 51 项通过，退出码 0；两组用例存在重叠，不相加为独立用例数。

Recipe 测试需要系统进程查询。一次沙箱内复验因无法确认子进程退出而有 5 项未通过，在允许查询的环境重验后全部通过。日志暂存 `/tmp/corsi-pricing-current.log` 与 `/tmp/corsi-pricing-boundaries.log`。文档检查覆盖 522 处链接，未发现错误。本次不调用真实模型或核实服务商单价；未运行格式化或静态检查。

## 范围与限制

当前仅估算四类 Token 费用，不支持按时段自动切价、分段累进、缓存存储时长费或工具按次收费。配置维护由使用方负责；默认无价格时 Token 仍正常统计，费用未知。未修改已有 AGENTS.md 个人接入内容，未提交 Git。
