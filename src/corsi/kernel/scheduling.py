# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Single-threaded coordinator for bounded calls and supervised executions."""

import time
from collections import deque
from dataclasses import dataclass

from corsi.substrate.metering.llm_meter import BudgetExhausted
from corsi.substrate.storage.run_events import flush_observations
from corsi.substrate.telemetry.runtime_logging import emit


@dataclass
class ExecutionRequest:
    args: tuple
    kwargs: dict


@dataclass
class _Execution:
    request: ExecutionRequest
    iterator: object = None
    done: bool = False
    result: object = None
    error: BaseException | None = None
    busy: bool = False
    suspended: bool = False


@dataclass
class _Call:
    iterator: object
    context: dict
    execution: _Execution | None = None
    done: bool = False
    result: object = None
    error: BaseException | None = None
    busy: bool = False


class Coordinator:
    def __init__(self, kernel, *, max_operator_calls=1, max_active_workers=1):
        self.kernel = kernel
        self.call_limit, self.execution_limit = max_operator_calls, max_active_workers
        self.executions = []
        self.calls = []
        self.current = None
        self.failure = None

    def _submit(self, request):
        work = _Execution(request)
        self.executions.append(work)
        emit(
            "execution_queued",
            execution_id=request.args[0],
            waiting=sum(w.iterator is None for w in self.executions),
            active=self._active(),
        )
        return work

    def execute(self, *args, **kwargs):
        # A callback serving a worker mailbox may synchronously request child
        # evaluation. The waiting outer worker lends its slot for this period.
        if not self.calls and not self.executions:
            self.failure = None
        parent = self.current
        was_suspended = parent.suspended if parent is not None else False
        if parent is not None:
            parent.suspended = True
            emit(
                "execution_waiting_child",
                execution_id=parent.request.args[0],
                active=self._active(),
            )
        work = self._submit(ExecutionRequest(args, kwargs))
        try:
            while not work.done:
                self.tick()
                if not work.done:
                    time.sleep(0.01)
            if work.error is not None:
                raise work.error
            return work.result
        finally:
            if parent is not None:
                while self._active() >= self.execution_limit:
                    self.tick()
                    time.sleep(0.01)
                parent.suspended = was_suspended
                emit(
                    "execution_resumed", execution_id=parent.request.args[0], active=self._active()
                )

    def _active(self):
        return sum(
            not w.done and w.iterator is not None and not w.suspended for w in self.executions
        )

    def tick(self):
        flush_observations()
        for work in list(self.executions):
            if work.done or work.busy or work.suspended:
                continue
            if work.iterator is None:
                if self.failure is not None:
                    work.error, work.done = self.failure, True
                    continue
                stop = self.kernel._stop()
                if stop:
                    work.error, work.done = BudgetExhausted(stop), True
                    continue
                if self._active() >= self.execution_limit:
                    continue
                work.iterator = self.kernel.executor.iterate(
                    *work.request.args, **work.request.kwargs
                )
            previous, self.current = self.current, work
            work.busy = True
            try:
                next(work.iterator)
            except StopIteration as end:
                work.result, work.done = end.value, True
                emit("execution_finished", execution_id=work.request.args[0], active=self._active())
            except BaseException as exc:
                work.error, work.done = exc, True
            finally:
                work.busy = False
                self.current = previous
            if work.done:
                self._advance_calls()
        self.executions[:] = [work for work in self.executions if not work.done]
        self._advance_calls()

    def _advance_calls(self):
        for call in list(self.calls):
            if call.done or call.busy or (call.execution is not None and not call.execution.done):
                continue
            call.busy = True
            previous, self.current = self.current, None
            from corsi.substrate.storage.run_events import event_context

            token = event_context.set(call.context)
            try:
                if call.execution is None:
                    request = next(call.iterator)
                elif call.execution.error is not None:
                    request = call.iterator.throw(call.execution.error)
                else:
                    request = call.iterator.send(call.execution.result)
                if not isinstance(request, ExecutionRequest):
                    raise TypeError("Managed call yielded an invalid execution request")
                call.execution = self._submit(request)
            except StopIteration as end:
                call.result, call.done = end.value, True
            except BaseException as exc:
                call.error, call.done = exc, True
                self.failure = self.failure or exc
            finally:
                call.busy = False
                self.current = previous
                event_context.reset(token)

    def run_calls(self, factories, *, limit=None, contexts=None):
        if not self.calls:
            self.failure = None
        limit = self.call_limit if limit is None else min(self.call_limit, limit)
        pending = deque(enumerate(factories))
        admitted = []
        results = [None] * len(pending)
        failure = None
        try:
            while pending or admitted:
                while pending and len(admitted) < limit and failure is None:
                    index, factory = pending.popleft()
                    context = dict(contexts[index] or {}) if contexts is not None else {}
                    call = _Call(factory(), context=context)
                    admitted.append((index, call))
                    self.calls.append(call)
                self.tick()
                for index, call in list(admitted):
                    if not call.done:
                        continue
                    results[index] = call.result
                    failure = failure or call.error
                    admitted.remove((index, call))
                    self.calls.remove(call)
                if failure is not None:
                    pending.clear()
                if admitted:
                    time.sleep(0.01)
            if failure is not None:
                raise failure
            return tuple(results)
        finally:
            for _, call in admitted:
                call.iterator.close()
                if call in self.calls:
                    self.calls.remove(call)
            # Closing a suspended execution closes its parent-death pipe and
            # waits for the supervisor's owned process cleanup.
            for work in list(self.executions):
                if work.iterator is not None and not work.busy:
                    work.iterator.close()
            self.executions[:] = [work for work in self.executions if work.busy]
