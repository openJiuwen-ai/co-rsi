# Six-player Werewolf harness optimization

The editable products are agent harnesses, not the game or scoring code. A
harness contains system instructions, JavaScript `prepare`/`finish`, and a memory
window. Read `context/API.md` and your `objective_file` before editing. The
six seats use two Jiuwen, two Mini and two Codex players, each with its own private
per-game memory. Do not replace native players with deterministic policies.

## Delivery and local feedback

Write a complete executable improvement early to your own
`agents/<agent-id>/harness.json`. You may submit intermediate versions repeatedly
and continue improving; later complete writes replace earlier ones. The platform
collects the current complete product at the deadline, even when the last model
call failed or the conversation did not finish. Keep the JSON complete after
every write. A malformed final product is invalid, not a previous checkpoint.

To request local training feedback return `{"probe":true}` after writing your
product. Both Workers execute the task command in `context/worker.json` and
return its report. Return `{"done":true}` to finish early. Probing is optional;
the final product need not match a probed hash. The platform replays final
candidates against the same frozen opponents and role/seat assignments. Only
strict improvement of balanced faction win rate promotes a role. Draws count
as non-wins. A tied or worse candidate retains that role's parent.

Mini file tools take relative `path`/`content`. Jiuwen uses absolute
`file_path`/`content` under WORKSPACE. Only native file tools are available;
do not call `tool_search`, shell or formal graders. Never modify opponents,
readonly task files, model connections, scoring, seeds, or hidden evaluation.
Local training output is held outside the product tree and is feedback only.

The official task evaluates one role assignment and six seat rotations
(6 games per lineup). One local probe cannot estimate balanced win rate reliably.
Avoid a large speculative rewrite: start with one evidence-backed hypothesis,
submit a small complete change, probe if useful, then continue. This is harness
optimization; preserve observation information and improve reusable reasoning.

## Role/session separation
Gameplay uses one private continuous session per match/seat. Jiuwen, Mini and Codex retain only that player’s own history. Optimization sessions are independent and receive no gameplay session IDs, directories, caches or credentials. Public training records may be provided explicitly. Never resume a gameplay conversation from an optimizer. Codex uses its native Responses runtime; a Chat Completions endpoint alone does not establish compatibility.

Worker设置由context/worker.json提供：probe_command声明可选本地试跑入口，max_tokens:null取消本任务优化器的客户端输出硬上限。通用Worker未声明该设置时仍使用32000，不改变其他任务默认值。

本地试跑与子方法开发评测是轻量自测：最多1个昼夜、16次玩家决策，
同时提交的秘密选票不拆成不完整批次。通常只抽2个座位条件，父子使用相同条件。
反馈development_score是[0,1]的早期阵营存活代理分数：未决胜时为
0.5+0.5×(敌方出局比例−己方出局比例)，若已自然决胜则胜1负0。
它用于调试和初筛，不是完整对局胜率。正式Valid/Test使用完整规则和六座位轮换，
正式Benchmark拒绝短局结果，只有正式固定Valid改善才可晋升。
试跑记录不提供其他玩家的隐藏身份或原生会话状态。
