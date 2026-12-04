"""Best-effort scalar observations from the existing export processes."""

from __future__ import annotations

import time
from contextlib import contextmanager, nullcontext
from contextvars import ContextVar
from dataclasses import dataclass


@dataclass(frozen=True)
class ExportEvent:
    key: tuple[str | None, str]
    state: str
    observed: float
    batch: int = 0
    completed: int | None = None
    total: int | None = None


_SENDER = ContextVar("frameit_export_sender", default=None)
_OBSERVER = ContextVar("frameit_export_observer", default=None)


@contextmanager
def export_sender(sender):
    token = _SENDER.set(sender)
    try:
        yield
    finally:
        _SENDER.reset(token)


def install_worker_sender(queue):
    """The spawn initializer receives a small bounded, lossy observation queue."""
    if queue is not None:
        try:
            queue.cancel_join_thread()
            _SENDER.set(queue.put_nowait)
        except Exception:
            pass


def _counts(state):
    # Dask's local scheduler already owns these sets; never inspect the task graph.
    if state is None:
        return 0, 0
    completed = len(state.get("finished", ()))
    total = completed + sum(len(state.get(name, ())) for name in ("ready", "waiting", "running"))
    return completed, total


class _ProductObserver:
    def __init__(self, key, sender):
        self.key, self.sender = key, sender
        self.batch = 0
        self.last_sent = 0.
        self.last_count = None

    def emit(self, state, completed=None, total=None):
        if self.sender is not None:
            try:
                self.sender(ExportEvent(self.key, state, time.monotonic(),
                                        self.batch, completed, total))
            except Exception:
                # Queue pressure or a failed presentation cannot interrupt a writer.
                pass

    def start(self, _graph, state):
        self.batch += 1
        completed, total = _counts(state)
        self.last_count = completed
        self.last_sent = time.monotonic()
        self.emit("computing", completed, total)

    def task(self, _key, _result, _graph, state, _worker):
        completed, total = _counts(state)
        now = time.monotonic()
        if completed != self.last_count and (completed == total or now - self.last_sent >= .5):
            self.emit("computing", completed, total)
            self.last_count, self.last_sent = completed, now

    def finish(self, _graph, state, failed):
        completed, total = _counts(state)
        if not failed and completed != self.last_count:
            self.emit("computing", completed, total)
        # A returned scheduler batch may be followed by another batch or native I/O.
        self.emit("batch failed" if failed else "writing")


@contextmanager
def observe_product(key):
    observer = _ProductObserver(key, _SENDER.get())
    token = _OBSERVER.set(observer)
    try:
        scope = nullcontext()
        if observer.sender is not None:
            from dask.callbacks import Callback

            scope = Callback(start_state=observer.start, posttask=observer.task,
                             finish=observer.finish)
        observer.emit("started")
        with scope:
            try:
                yield
            except BaseException as exc:
                observer.emit("interrupted" if isinstance(exc, (KeyboardInterrupt, SystemExit))
                              else "failed")
                try:
                    exc.add_note(f"Export product: {key[0] or 'trajectory'} / {key[1]}")
                except Exception:
                    pass
                raise
        observer.emit("awaiting retention")
    finally:
        _OBSERVER.reset(token)


def publication_stage(state):
    if (observer := _OBSERVER.get()) is not None:
        observer.emit(state)
