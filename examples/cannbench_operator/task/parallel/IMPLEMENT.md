# Implement one exploration branch

Start from the assigned parent and implement the proposed direction. Use context/KNOWLEDGE.md, knowledge/ROUTING.md and relevant Ascend C materials. Preserve operator semantics, public interfaces and build infrastructure. Source edits must stay within platform Scope.

The diagnosis is a concrete starting hypothesis. Adjust or reject implementation details when compiler or public correctness evidence contradicts them; explain the change in project/DELIVERY.md. Work independently of the other branches.

Use the platform probe mailbox for tests. Before delivering, run `python <profile-api>/probe.py --public-suite` on the final source. It compiles and checks ALL public cases using the official CANNBench entry with --no-perf. Inspect compilation, runtime and accuracy feedback; fix failures and repeat. A single-case receipt or a written claim is insufficient. Any subsequent source edit requires another complete validation. A/B comparison is optional. Do not run formal performance evaluation yourself: the system evaluates all delivered candidates after the round barrier.

Deliver the implementation, a concise change/validation note and delivery.json as required by the task. Exit only after the final-source complete-public-suite receipt passes.
