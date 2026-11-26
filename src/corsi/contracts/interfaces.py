# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Six operator ABCs and stage-scoped capability interfaces.

Capabilities express an ownership boundary, not an OS sandbox. Implementations
must enforce Scope rules, validate probe requests and account for worker usage.
"""

from abc import ABC, abstractmethod
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass
from typing import Protocol

from corsi.contracts.models import (
    AttemptSummary,
    CachedRollout,
    ChangeSummary,
    Decision,
    DiagnosisReport,
    EvalReport,
    ExperienceInput,
    ExperienceSummary,
    FileChange,
    OperatorContext,
    RolloutPlan,
    Selection,
    ParentSelection,
    ScopeView,
    TrainTask,
    VersionSummary,
)


class ModelCalls(Protocol):
    """Model access already bound to substrate-owned usage attribution."""

    async def invoke(self, **kwargs) -> object: ...
    def stream(self, **kwargs) -> AsyncIterator[object]: ...


class CandidateWorkspace(Protocol):
    """Scope-visible candidate files; the implementation enforces every write.

    Reads are limited to Editable/Readonly files. Writes and deletions are
    limited to Editable paths, including newly created files. The substrate
    additionally checks the actual diff after the call, even for read-only files.
    No parent directory or permission-rule mutation API is exposed.
    """

    @property
    def parent_id(self) -> str:
        """Return the snapshot ID used to materialize this candidate workspace."""
        ...

    def list_paths(self) -> tuple[str, ...]:
        """Return the paths currently visible under Scope."""
        ...

    def access(self, path: str) -> str:
        """Report editable, readonly or no_access for a project-relative path."""
        ...

    def read_bytes(self, path: str) -> bytes:
        """Read a visible file; inaccessible paths are rejected."""
        ...

    def write_bytes(self, path: str, content: bytes) -> None:
        """Stage bytes at an Editable path for the current attempt."""
        ...

    def delete(self, path: str) -> None:
        """Stage removal of an existing Editable path."""
        ...


class TrainProbe(Protocol):
    """Only the supplied parent/candidate and allowed Train tasks may be probed.

    The provider validates requests and records execution. Validation and Test
    evaluation, result persistence and version promotion are not capabilities.
    """

    def run(self, snapshot_id: str, task_ids: tuple[str, ...]) -> EvalReport: ...


@dataclass(frozen=True, kw_only=True)
class DiagnoseContext(OperatorContext):
    experiences: tuple[dict, ...] = ()
    record: Callable[[str, object], None] | None = None
    model: ModelCalls | None = None
    ask: Callable[[str], str] | None = None
    history: "HistoryQuery | None" = None


class HistoryQuery(Protocol):
    """Read existing run evidence through the current Scope and feedback rules.

    Queries never execute targets, grade artifacts or expose Test evidence.
    """

    def query(self, request: dict) -> dict: ...


@dataclass(frozen=True, kw_only=True)
class OptimizeContext(OperatorContext):
    experiences: tuple[dict, ...] = ()
    history: tuple[AttemptSummary, ...] = ()
    record: Callable[[str, object], None] | None = None
    model: ModelCalls | None = None
    ask: Callable[[str], str] | None = None


@dataclass(frozen=True, kw_only=True)
class ExperienceContext(OperatorContext):
    record: Callable[[str, object], None] | None = None
    model: ModelCalls | None = None


class ExperienceOperator(ABC):
    @abstractmethod
    def summarize(self, evidence: ExperienceInput, ctx: ExperienceContext) -> ExperienceSummary:
        """Summarize public evidence; the platform owns persistence and decisions."""


@dataclass(frozen=True, kw_only=True)
class FilterContext(OperatorContext):
    history: tuple[ChangeSummary, ...] = ()
    probe: TrainProbe | None = None
    record: Callable[[str, object], None] | None = None
    model: ModelCalls | None = None


@dataclass(frozen=True, kw_only=True)
class GateContext(OperatorContext):
    record: Callable[[str, object], None] | None = None


class SelectOperator(ABC):
    @abstractmethod
    def select(
        self,
        versions: tuple[VersionSummary, ...],
        history: tuple[AttemptSummary, ...],
        ctx: OperatorContext,
    ) -> Selection | ParentSelection:
        """Choose an eligible parent; history may also describe failed attempts."""


class RolloutOperator(ABC):
    """Plan Train execution or request compatible recorded evidence."""

    @abstractmethod
    def plan_rollout(
        self,
        parent: VersionSummary,
        train_tasks: tuple[TrainTask, ...],
        cached_results: tuple[CachedRollout, ...],
        ctx: OperatorContext,
    ) -> RolloutPlan:
        """Request Train tasks or reuse; the substrate executes the valid plan."""


class DiagnoseOperator(ABC):
    """Interpret public Train evidence for the selected parent."""

    # Formats this operator guarantees for DiagnosisReport.plan on success.
    provided_plan_formats: tuple[str, ...] = ()

    @abstractmethod
    def diagnose(
        self,
        parent: ScopeView,
        rollout: EvalReport,
        ctx: DiagnoseContext,
    ) -> DiagnosisReport:
        """Explain Train feedback using only the visible parent files."""


class OptimizeOperator(ABC):
    """Modify the candidate through Scope-checked file capabilities."""

    # A versioned format required from the paired Diagnose operator.
    required_plan_format: str | None = None

    @abstractmethod
    def optimize(
        self,
        candidate: CandidateWorkspace,
        diagnosis: DiagnosisReport,
        ctx: OptimizeContext,
    ) -> None:
        """Edit candidate files; the substrate determines all actual changes."""


class BatchScoreOperator(ABC):
    """Choose one shared Train task set for the submitted batch."""

    @abstractmethod
    def plan_scores(
        self, candidates: tuple[str, ...], train_tasks: tuple[TrainTask, ...], ctx: OperatorContext
    ) -> dict:
        """Return shared task_ids; the kernel executes and records public Train evaluations."""


class FilterOperator(ABC):
    """Check whether a candidate may proceed to formal evaluation."""

    @abstractmethod
    def check(
        self,
        parent: ScopeView,
        candidate: ScopeView,
        diff: tuple[FileChange, ...],
        rollout: EvalReport,
        ctx: FilterContext,
    ) -> Decision:
        """Decide whether the candidate may proceed to formal evaluation."""


class GateOperator(ABC):
    """Admit candidates using comparable formal evaluation results."""

    @abstractmethod
    def decide(
        self,
        candidate_val: EvalReport,
        parent_val: EvalReport,
        ctx: OperatorContext,
    ) -> Decision:
        """Decide using validated comparable reports; never write formal state."""


class PairwiseEvaluator(ABC):
    """Optional evaluation port (``evaluation.pairwise``): compare candidate with parent directly.

    Constructed like a Benchmark (``from_runtime(config, runtime)``). Returns a JSON object with a
    string ``outcome``; an optional ``token_usage`` object ``{usage, provider, model}`` is metered
    as ``grading_usage``. The kernel archives the report and passes it to the Gate."""

    @abstractmethod
    def compare(self, parent: str, candidate: str, *, context: dict) -> dict:
        """Compare two recorded snapshot IDs of this run; never write formal state."""


class PairedGateOperator(Protocol):
    """Optional Gate protocol used when a pairwise evaluator is configured; otherwise ``decide``."""

    def decide_paired(
        self,
        candidate_gate: EvalReport,
        parent_gate: EvalReport,
        pairwise: dict,
        ctx: OperatorContext,
    ) -> Decision: ...

