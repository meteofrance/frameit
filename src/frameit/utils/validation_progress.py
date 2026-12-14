"""Passive validation boundaries and bounded, non-executable timing history."""

import json
import math
import os
import stat
import tempfile
from contextlib import contextmanager, suppress
from contextvars import ContextVar
from pathlib import Path
from time import monotonic

_OBSERVER = ContextVar("frameit_validation_observer", default=None)
_MAX_HISTORY = 1024 * 1024
_MAX_STEPS = 512
_HISTORY_ERRORS = (OSError, ValueError, TypeError, KeyError, OverflowError, RecursionError)


@contextmanager
def validation_observer(callback):
    token = _OBSERVER.set(callback)
    try:
        yield
    finally:
        _OBSERVER.reset(token)


def validation_progress(stage, source=None, completed=None, total=None, *,
                        unit="", detail=None, task=""):
    if (callback := _OBSERVER.get()) is not None:
        try:
            callback(stage, source, completed, total, unit=unit, detail=detail, task=task)
        except Exception:
            pass  # Feedback must not replace a validation/reader error; cancellation still escapes.


def validation_detail(detail):
    validation_progress(None, detail=detail)


def validation_items(stage, items, *, source=None, unit, task="", label=str):
    """Observe consumed items without pre-reading or copying their values."""
    if _OBSERVER.get() is None:
        yield from items
        return
    try:
        total = len(items)
    except TypeError:
        total = None
    completed = 0
    validation_progress(stage, source, completed, total, unit=unit, task=task)
    for item in items:
        validation_progress(stage, source, completed, total, unit=unit,
                            detail=label(item), task=task)
        yield item
        completed += 1
        validation_progress(stage, source, completed, total, unit=unit, task=task)


def remaining_estimates(snapshot, now):
    """Age estimates in the UI as well as in the isolated metadata reader."""
    stale = now - snapshot["last_progress"] > snapshot["stale_after"]
    step_at, overall_at = snapshot["step_eta_at"], snapshot["overall_eta_at"]
    complete = snapshot["total"] is not None and snapshot["completed"] == snapshot["total"]
    if step_at is not None and step_at <= now and not complete:
        stale = True
    if overall_at is not None and overall_at <= now:
        stale = True
    step = (max(0, math.ceil(step_at - now)) if step_at is not None and not stale else None)
    overall = (max(0, math.ceil(overall_at - now))
               if overall_at is not None and not stale else None)
    return step, overall, stale


class ValidationTracker:
    """Measure ordered real steps; never assume that untimed future work is free."""

    def __init__(self, *, clock=monotonic, notify=None):
        self.clock = clock
        self.notify = notify
        self.steps = []
        self.history = []
        self.path = self.identity = self.guard = None
        self.current = None

    def observe(self, stage, source=None, completed=None, total=None, *,
                unit="", detail=None, task=""):
        now = self.clock()
        if stage is None:
            if self.current is not None and detail is not None:
                self.current["detail"] = str(detail)
                if self.notify is not None:
                    self.notify(self.snapshot())
            return
        key = [stage, source or "", task]
        if self.current is None or self.current["key"] != key:
            self._close_step(now)
            self.steps.append({"key": key, "seconds": 0.})
            self.current = {
                "key": key, "stage": stage, "source": source, "unit": unit,
                "detail": detail or "", "completed": completed, "total": total,
                "initial": completed or 0, "started": now, "observed": now,
                "last_progress": now,
            }
        else:
            current = self.current
            if completed is not None and (
                    current["completed"] is None or completed > current["completed"]):
                current["last_progress"] = current["observed"] = now
            if completed is not None:
                current["completed"], current["total"] = completed, total
            if unit:
                current["unit"] = unit
            if detail is not None:
                current["detail"] = str(detail)
        if self.history and (
                len(self.steps) > len(self.history)
                or any(step["key"] != previous["key"]
                       for step, previous in zip(self.steps, self.history, strict=False))):
            self.history = []
        if self.notify is not None:
            self.notify(self.snapshot())

    def _close_step(self, now):
        if self.current is not None:
            self.steps[-1]["seconds"] = max(0., now - self.current["started"])

    def snapshot(self):
        if self.current is None:
            return None
        current, now = self.current, self.clock()
        completed, total = current["completed"], current["total"]
        observed = (completed or 0) - current["initial"]
        measured = current["observed"] - current["started"]
        previous = self.history[len(self.steps) - 1] if self.history else None
        step_at, per_unit = None, None
        if completed is not None and total is not None and completed == total:
            step_at = current["observed"]
        elif total is not None and observed >= 2 and measured > 0:
            per_unit = measured / observed
            step_at = current["observed"] + (total - completed) * per_unit
        elif previous is not None:
            step_at = current["started"] + previous["seconds"]
            per_unit = previous["seconds"] / total if total else previous["seconds"]
        future = sum(step["seconds"] for step in self.history[len(self.steps):])
        overall_at = step_at + future if self.history and step_at is not None else None
        result = {
            **{key: current[key] for key in (
                "stage", "source", "unit", "detail", "completed", "total",
                "started", "last_progress")},
            "task": current["key"][2],
            "step_eta_at": step_at, "overall_eta_at": overall_at,
            "stale_after": max(30., 2 * per_unit) if per_unit is not None else 30.,
        }
        result["step_eta"], result["overall_eta"], result["stale"] = remaining_estimates(
            result, now)
        return result

    def _safe_path(self):
        path = Path(self.guard()) if self.guard is not None else self.path
        if path is None or path.is_symlink() or path.parent.is_symlink():
            raise ValueError("Unsafe timing history path")
        return path

    def configure(self, path, identity, *, guard=None):
        self.path, self.identity, self.guard = Path(path), identity, guard
        self.history = []
        try:
            selected = self._safe_path()
            fd = os.open(selected, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
                         | getattr(os, "O_NONBLOCK", 0))
            with os.fdopen(fd, "rb") as stream:
                info = os.fstat(stream.fileno())
                if not stat.S_ISREG(info.st_mode) or info.st_size > _MAX_HISTORY:
                    return
                raw = stream.read(_MAX_HISTORY + 1)
            if len(raw) > _MAX_HISTORY:
                return
            value = json.loads(raw)
            steps = value["steps"]
            if (value["version"] != 1 or value["fingerprint"] != identity
                    or not isinstance(steps, list) or not 1 <= len(steps) <= _MAX_STEPS):
                return
            for step in steps:
                key, seconds = step["key"], step["seconds"]
                if (not isinstance(key, list) or len(key) != 3
                        or any(not isinstance(part, str) or len(part) > 512 for part in key)
                        or type(seconds) not in (int, float)
                        or not math.isfinite(seconds) or not 0 <= seconds <= 7 * 86400):
                    return
            if (steps[-1]["key"][0] != "report" or len(self.steps) > len(steps)
                    or any(current["key"] != saved["key"]
                           for current, saved in zip(self.steps, steps, strict=False))):
                return
            self.history = steps
        except _HISTORY_ERRORS:
            pass

    def finish(self, *, success):
        self._close_step(self.clock())
        if (not success or self.path is None or not self.steps
                or self.steps[-1]["key"][0] != "report" or len(self.steps) > _MAX_STEPS):
            return
        temporary = None
        try:
            path = self._safe_path()
            value = json.dumps({
                "version": 1, "fingerprint": self.identity, "steps": self.steps,
            }, allow_nan=False).encode()
            if len(value) > _MAX_HISTORY:
                return
            path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
            self._safe_path()
            fd, temporary = tempfile.mkstemp(prefix=".timing-", dir=path.parent)
            with os.fdopen(fd, "wb") as stream:
                stream.write(value)
            self._safe_path()
            os.replace(temporary, path)
        except _HISTORY_ERRORS:
            pass
        finally:
            if temporary is not None:
                with suppress(OSError):
                    Path(temporary).unlink(missing_ok=True)


def validation_history(conf, ticket):
    """Borrow the existing freshness identity, never repeat its expensive checks."""
    callback = _OBSERVER.get()
    tracker = getattr(callback, "__self__", None)
    if ticket is None or not isinstance(tracker, ValidationTracker):
        return
    from frameit.core.preflight_cache import _cache_path, _digest

    try:
        def guard():
            return _cache_path(conf, ticket["key"]).with_suffix(".timing.json")

        tracker.configure(guard(), _digest(ticket["fingerprint"]), guard=guard)
    except _HISTORY_ERRORS:
        pass
