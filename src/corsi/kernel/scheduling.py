# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Single-threaded coordinator for bounded calls and supervised executions."""

import time
from concurrent.futures import CancelledError
from contextlib import contextmanager
from dataclasses import dataclass, field
from weakref import WeakKeyDictionary, ref

from corsi.substrate.metering.llm_meter import BudgetExhausted
from corsi.substrate.storage.run_events import event_context, flush_observations
from corsi.substrate.telemetry.runtime_logging import emit


@dataclass
class ExecutionRequest:
    args: tuple
    kwargs: dict


@dataclass
class _Execution:
    request: ExecutionRequest
    owner: object = None
    iterator: object = None
    done: bool = False
    result: object = None
    error: BaseException | None = None
    busy: bool = False
    suspended: bool = False


@dataclass
class CallBatch:
    factories: list
    limit: int


@dataclass(eq=False)
class _CallCompletion:
    order: int | None = None
    value: object = None
    error: BaseException | None = None

    def done(self):
        return self.order is not None

    def result(self):
        if not self.done():
            raise RuntimeError("Managed call is still pending")
        if self.error is not None:
            raise self.error
        return self.value


@dataclass(eq=False)
class CallHandle:
    """An in-process handle for a single managed submission."""

    key: str
    _completion: _CallCompletion = field(repr=False)

    def done(self):
        return self._completion.done()

    def result(self):
        """Return the finished value or raise the recorded failure."""
        return self._completion.result()


@dataclass(eq=False)
class _Group:
    limit: int
    failure: BaseException | None = None


@dataclass(eq=False)
class _Call:
    key: str
    iterator: object
    context: dict
    group: _Group
    parent: "_Call | None"
    completion: _CallCompletion = field(default_factory=_CallCompletion)
    admitted: bool = False
    execution: _Execution | None = None
    children: "tuple[_Call, ...] | None" = None
    busy: bool = False
    lent: bool = False
    cancel_requested: bool = False
    settle_cancelled: bool = False

    def cancelled(self):
        return self.cancel_requested or (self.parent is not None and self.parent.cancelled())

    def uses_slot(self):
        return self.admitted and not self.lent and self.children is None


class Coordinator:
    def __init__(self, kernel, *, max_operator_calls=1, max_active_workers=1):
        self.kernel = kernel
        self.call_limit, self.execution_limit = max_operator_calls, max_active_workers
        self.executions = []
        self.calls: dict[_CallCompletion, _Call] = {}
        # A returned value or exception traceback can itself refer to the handle.
        self._handle_completions: WeakKeyDictionary[CallHandle, ref[_CallCompletion]] = WeakKeyDictionary()
        self._admitted = set()
        self.current = None
        self.failure = None
        self._current_call = None
        self._completion = 0
        self._active_keys = set()

    @contextmanager
    def logical_call(self, kind, key):
        identity = (kind, key)
        if identity in self._active_keys:
            raise ValueError(f"Managed {kind} is already running: {key}")
        self._active_keys.add(identity)
        try:
            yield
        finally:
            self._active_keys.remove(identity)

    def _submit(self, request):
        owner = self._current_call
        if owner is not None:
            cancelled = request.kwargs.get("cancelled", lambda: False)
            request = ExecutionRequest(
                request.args,
                dict(request.kwargs, cancelled=lambda: owner.cancelled() or cancelled()),
            )
        work = _Execution(request, owner=owner)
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
        with self._lend_slots():
            work = self._submit(ExecutionRequest(args, kwargs))
            self._drive_until(lambda: work.done)
            if work.error is not None:
                raise work.error
            return work.result

    @contextmanager
    def _lend_slots(self):
        parent, call = self.current, self._current_call
        if call is not None:
            was_lent, call.lent = call.lent, True
        if parent is not None:
            was_suspended, parent.suspended = parent.suspended, True
            emit("execution_waiting_child", execution_id=parent.request.args[0], active=self._active())
        try:
            yield
        finally:
            self._drive_until(
                lambda: (
                    (parent is None or was_suspended or self._active() < self.execution_limit)
                    and (call is None or was_lent or self._slot_available(call.group))
                )
            )
            if parent is not None:
                parent.suspended = was_suspended
                emit("execution_resumed", execution_id=parent.request.args[0], active=self._active())
            if call is not None:
                call.lent = was_lent

    def _drive_until(self, ready):
        while not ready():
            self.tick(ready)
            if not ready():
                time.sleep(0.01)

    def _active(self):
        return sum(not w.done and w.iterator is not None and not w.suspended for w in self.executions)

    def tick(self, ready=lambda: False):
        flush_observations()
        for work in list(self.executions):
            if ready():
                break
            if work.done or work.busy or work.suspended:
                continue
            if work.iterator is None:
                if work.owner is not None and work.owner.cancelled():
                    work.result = dict(
                        execution_id=work.request.args[0],
                        status="failed",
                        reason="cancelled before dispatch",
                        cancelled=True,
                        retryable=False,
                    )
                    work.done = True
                    continue
                if self.failure is not None:
                    work.error, work.done = self.failure, True
                    continue
                stop = self.kernel.stop_reason()
                if stop:
                    work.error, work.done = BudgetExhausted(stop), True
                    continue
                if self._active() >= self.execution_limit:
                    continue
                work.iterator = self.kernel.executor.iterate(*work.request.args, **work.request.kwargs)
            previous, self.current = self.current, work
            parent, self._current_call = self._current_call, work.owner
            context = event_context.get() if work.owner is None else work.owner.context
            token = event_context.set(dict(context))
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
                self._current_call = parent
                event_context.reset(token)
            if work.done:
                self._advance_calls(ready)
        self.executions[:] = [work for work in self.executions if not work.done]
        self._advance_calls(ready)

    def _finish(self, call, *, value=None, error=None):
        if call.cancel_requested and (error is None or isinstance(error, BudgetExhausted)):
            error = CancelledError(call.key)
        if error is not None and not isinstance(error, CancelledError):
            call.group.failure = call.group.failure or error
            self.failure = self.failure or error
        self._completion += 1
        call.completion.order, call.completion.value, call.completion.error = self._completion, value, error
        self._admitted.discard(call)
        del self.calls[call.completion]

    def _slot_available(self, group):
        slots = [item for item in self._admitted if item.uses_slot()]
        return len(slots) < self.call_limit and sum(item.group is group for item in slots) < group.limit

    def _advance_calls(self, ready):
        for call in list(self.calls.values()):
            if ready():
                break
            if call.completion.done() or call.busy:
                continue
            if not call.admitted:
                if call.cancel_requested and not call.settle_cancelled or call.group.failure is not None:
                    self._finish(call, error=call.group.failure)
                    continue
                if not self._slot_available(call.group):
                    continue
                call.admitted = True
                self._admitted.add(call)
            if call.execution is not None and not call.execution.done:
                continue
            if call.children is not None:
                if not all(child.completion.done() for child in call.children):
                    continue
                if not self._slot_available(call.group):
                    continue
            call.busy = True
            previous, self.current = self.current, None
            parent, self._current_call = self._current_call, call
            token = event_context.set(call.context)
            try:
                if call.children is not None:
                    children, call.children = call.children, None
                    error = next((child.completion.error for child in children if child.completion.error), None)
                    request = (
                        call.iterator.throw(error)
                        if error is not None
                        else call.iterator.send(tuple(child.completion.value for child in children))
                    )
                elif call.execution is None:
                    request = next(call.iterator)
                elif call.execution.error is not None:
                    request = call.iterator.throw(call.execution.error)
                else:
                    request = call.iterator.send(call.execution.result)
                if isinstance(request, ExecutionRequest):
                    call.execution = self._submit(request)
                elif isinstance(request, CallBatch):
                    call.execution = None
                    call.children = self._submit_batch(request.factories, request.limit)
                else:
                    raise TypeError("Managed call yielded an invalid scheduling request")
            except StopIteration as end:
                self._finish(call, value=end.value)
            except BaseException as exc:
                self._finish(call, error=exc)
            finally:
                call.busy = False
                self.current = previous
                self._current_call = parent
                event_context.reset(token)

    def submit(self, key, factory, *, context=None, group=None, settle_cancelled=False):
        call = self._queue_call(key, factory, context=context, group=group, settle_cancelled=settle_cancelled)
        handle = CallHandle(key, call.completion)
        self._handle_completions[handle] = ref(call.completion)
        return handle

    def _queue_call(self, key, factory, *, context=None, group=None, settle_cancelled=False):
        if not self.calls and not self.executions:
            self.failure = None
        call = _Call(
            key,
            factory(),
            dict(event_context.get() if context is None else context),
            group or _Group(self.call_limit),
            self._current_call,
            cancel_requested=settle_cancelled,
            settle_cancelled=settle_cancelled,
        )
        self.calls[call.completion] = call
        return call

    def _submit_batch(self, factories, limit, contexts=None):
        group = _Group(self.call_limit if limit is None else limit)
        return tuple(
            self._queue_call(str(index), factory, context=contexts[index] if contexts else None, group=group)
            for index, factory in enumerate(factories)
        )

    def _handle_completion(self, handle):
        if isinstance(handle, CallHandle):
            reference = self._handle_completions.get(handle)
            if reference is not None:
                completion = reference()
                if completion is not None:
                    return completion
        raise ValueError("Expected a handle from this run")

    def wait_any(self, handles):
        return self.wait_completed(handles)[0]

    def wait_completed(self, handles):
        handles = tuple(handles)
        if not handles:
            raise ValueError("Expected at least one managed handle")
        tracked = tuple((handle, self._handle_completion(handle)) for handle in handles)
        with self._lend_slots():
            self._drive_until(lambda: any(completion.done() for _, completion in tracked))
        finished = (item for item in tracked if item[1].done())
        return tuple(handle for handle, _ in sorted(finished, key=lambda item: item[1].order))

    def cancel(self, handle):
        completion = self._handle_completion(handle)
        if completion.done():
            return False
        call = self.calls[completion]
        if call.cancel_requested:
            return False
        call.cancel_requested = True
        if not call.admitted:
            self._finish(call)
        return True

    def run_calls(self, factories, *, limit=None, contexts=None):
        calls = self._submit_batch(factories, limit, contexts)
        try:
            with self._lend_slots():
                self._drive_until(lambda: all(call.completion.done() for call in calls))
        except BaseException:
            self._close_calls(calls)
            raise
        if calls and calls[0].group.failure is not None:
            raise calls[0].group.failure
        return tuple(call.completion.result() for call in calls)

    def cancellation_requested(self):
        call = self._current_call
        return call is not None and call.cancelled()

    def require_idle(self):
        if self.calls or self.executions:
            raise ValueError("Wait for outstanding managed handles before finishing the run")

    def _close_execution(self, work):
        if work not in self.executions:
            return None
        try:
            if work.iterator is not None:
                work.iterator.close()
        except Exception as error:
            return error
        finally:
            self.executions.remove(work)
        return None

    def _close_call(self, call):
        error = self._close_calls(call.children or ())
        execution_error = self._close_execution(call.execution)
        error = error or execution_error
        try:
            call.iterator.close()
        except Exception as closing_error:
            error = error or closing_error
        self._finish(call, error=error or CancelledError(call.key))
        return error

    def _close_calls(self, calls):
        failure = None
        for call in calls:
            if not call.completion.done():
                error = self._close_call(call)
                failure = failure or error
        return failure

    def close(self):
        """Close outstanding work through the executor's owned process cleanup."""
        failure = self._close_calls(tuple(self.calls.values()))
        for work in tuple(self.executions):
            error = self._close_execution(work)
            failure = failure or error
        if failure is not None:
            raise failure
