---
id: B_20261126_1033_lazy-run-detail
title: 实验详情全量同步与反复解析大输入造成阻塞
type: B
author: guoyork
author_email: yongkang_guo@pku.edu.cn
created: '2026-11-26'
updated: '2026-11-26'
designs: []
design_note: 用户明确授权按轻量摘要、按需读取及缓存方案优化既有实验详情。
modules:
- plugins/rsi-lab
files:
- plugins/rsi-lab/tools/rsi_lab_core.py
- plugins/rsi-lab/tools/rsi_lab_records.py
- plugins/rsi-lab/tools/rsi_lab_api.py
- plugins/rsi-lab/frontend/dist/app.js
- plugins/rsi-lab/frontend/dist/host-bridge.js
- tests/plugins/rsi_lab/test_rsi_lab.py
- tests/plugins/rsi_lab/rsi_lab_frontend.cjs
---

## 故障证据

旧正式运行cann-irn-formal10-20261125-184529的主归档348123字节，但runtime349文件合计705955376字节，最大139991545字节。完整summary393次关联文件读取约706MB，耗时10.224秒、峰值RSS1028.6MiB（1GB容器内只读测量）。最大的记录是filter:start:0及diagnose:start:0，包含完整请求源码；不能仅跳过call identity。原详情先同步所有runtime，校验同步时解析一次，describe再次完整解析，adopted已停止容器每5秒仍可能复制。

## 实施

- records.summary增加lightweight模式，摘要保留阶段/评测/树/用量，跳过call identity、大start请求及无关产物；调用结果正文不入首屏。完整summary保留为直接调用兼容入口。
- cached_summary按归档、runtime/usage/observation及native usage文件size/mtime_ns签名缓存，返回深拷贝；变动失效，避免describe修改缓存状态。未使用全局同步锁串行所有解析。
- 正在运行及带volume的已停止容器按归档引用只同步摘要依赖、公共事件和小型运行日志；不传大启动输入或agentic-session。每运行独立同步锁。运行中revision未变不重传；已停止容器按FinishedAt及成功摘要版本复用，容器重启/变化重新同步，refresh仍强制读取。
- /api/call-record按归档绑定的call_id和input/result/logs选择记录，不接受任意文件路径，校验范围和SHA256，最多64KiB分页。缺失引用产物从绑定容器按需复制到独立不可变缓存，逐块验证哈希，不加载大JSON成对象。原始记录保留完整，前端可逐段查看。
- 前端展开调用才读输入，按钮切换结果/Agent日志，保留分页选择并缓存已读页、合并并发请求；host bridge注册新只读路由。现有日志tab按需尾读继续有效。

## 验证

相关归档/用量/事件/状态/缓存/停止容器/按需读取/摘要打包/演化树行为19 passed；前端17 passed，含host RPC、按需获取及缓存复用。真实旧大实验首同步2406549字节、1.496秒；完整首次详情7.706秒（含替换旧大镜像），再次0.525秒，清空5秒TTL后仍只复制1次。输入及Agent日志各读取4096字节用时0.136/0.147秒，完整源文件75179/2504863字节，均支持继续分页；未输出正文或凭据。

检视覆盖API路由/host allowlist、懒读路径和哈希约束、旧镜像迁移、重复读取、图表数据与调用状态；没有浏览器视觉验收，没有运行模型或真机测评。当前实验冻结源码与运行容器未修改。无volume且不支持Python摘要辅助读取的旧容器保留原首次复制兼容路径；成功终态仍缓存复用。纯volume恢复入口保留既有首次拉取逻辑。


## 同日续修：概览缓存

用户要求概览按同样方式提速。overview在原8秒TTL之上增加按平台root/limit隔离的成功快照持久化，过期先返回旧概览、后台单次刷新；首次无缓存同步生成。保留generated_at和overview_cached/overview_refreshing标志。后台失败保留旧快照，源数据仍是discover_runs和records.overview轻量状态，不触发完整详情或容器同步。

_overview_config缓存未变化的配置摘要，按配置/Recipe identity文件签名与相关启动元数据失效，最长60秒；运行状态变化不强迫重新解析配置。接管/删除实验的既有概览失效点同时清理本地持久缓存，并用generation阻止进行中的旧后台刷新重新发布已删除数据。

验证：新增概览测试4 passed（持久复用和副本隔离、过期单次刷新与删除竞态、配置修改失效、轻量源不读完整详情/复制）；实际56项实验中显示5项，首生成1.1588秒、内存命中0.0004秒、磁盘命中0.0191秒。没有模型调用或实验执行。
