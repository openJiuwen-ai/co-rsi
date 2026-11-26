# Six-player Werewolf harness optimization

The editable products are agent harnesses, not the game or scoring code. A
harness contains system instructions, JavaScript `prepare`/`finish`, and a memory
window. Read `context/API.md` and your `objective_file` before editing. The
six seats use two Jiuwen, two Mini and two Codex players, each with its own private
per-game memory. Do not replace native players with deterministic policies.

## Rules and evidence

Two wolves, one seer, one guard, two villagers. Wolves know their teammate.
Night actions resolve together; a seer dying that night receives no check.
The guard protects one living player each night, may protect itself, and cannot protect the same target on consecutive nights. Guard protection cancels the wolf kill. Death does not reveal identity. Speeches are sequential;
votes are simultaneous and published together. A tie gets one runoff, another
tie means no exile. All wolves dead means village wins; wolves at parity win.
Ten days or the game deadline means draw. Players receive only legal views.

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
