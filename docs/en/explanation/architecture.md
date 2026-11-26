# Architecture

The run layer resolves inputs. An orchestrator schedules stages and operators supply their strategies. Benchmark prepares tasks and scores results, Target executes candidates and Worker handles backend calls. The kernel commits steps while the substrate enforces scope, stores snapshots and records usage.

![CO-RSI architecture](../images/architecture/architecture-overview.svg)

## Follow a candidate

For SearchQA the target answers a fixed task with the resources of a particular snapshot. The benchmark grades the answer. During evolution a worker receives an editing task, and the resulting workspace becomes a candidate. The gate uses evaluation results to decide admission. The final report identifies the selected version, making it possible to connect a Test result to the resources that produced it.

## Locate the implementation

| Responsibility | Source |
| --- | --- |
| Stage strategy and flow | [Operators](../../../library/operators/) and [orchestrators](../../../library/orchestrators/) |
| Component interfaces | [Contracts](../../../src/corsi/contracts/) |
| Role-specific execution | [Adapters](../../../src/corsi/adapters/) |
| Bind and dispatch stages | [Orchestration](../../../src/corsi/orchestration/) |
| Schedule and commit work | [Kernel](../../../src/corsi/kernel/) |
| Enforce scope and store snapshots | [Substrate](../../../src/corsi/substrate/) |
| Read an archive | [Reports](../../../src/corsi/reports/) |
