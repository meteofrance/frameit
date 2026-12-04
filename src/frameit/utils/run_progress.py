"""Passive, scalar observations of actual execution boundaries."""

from __future__ import annotations

import logging
import math
import os
import sys
import time
from contextlib import contextmanager, suppress
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from queue import Empty
from threading import Event, Lock, Thread

from frameit.utils.diagnostics import format_message


def duration(seconds, *, precise=False):
    if precise and seconds < 60:
        return f"{max(0., seconds):.3f}s" if seconds < 1 else f"{seconds:.1f}s"
    hours, rest = divmod(max(0, int(seconds)), 3600)
    minutes, seconds = divmod(rest, 60)
    return f"{hours:02}:{minutes:02}:{seconds:02}"


def format_size(value):
    if value is None:
        return "-"
    amount = float(value)
    for unit in ("B", "KiB", "MiB", "GiB", "TiB"):
        if amount < 1024 or unit == "TiB":
            return f"{amount:.0f} {unit}" if unit == "B" else f"{amount:.1f} {unit}"
        amount /= 1024


@dataclass(frozen=True)
class Measurement:
    completed: int
    total: int | None
    unit: str
    initial: int
    started: float
    observed: float

    def eta(self, now):
        observed_count = self.completed - self.initial
        elapsed = self.observed - self.started
        if (self.total is None or self.completed >= self.total
                or observed_count < 2 or elapsed <= 0):
            return None
        per_unit = elapsed / observed_count
        remaining = (self.total - self.completed) * per_unit - (now - self.observed)
        if remaining <= 0 or now - self.observed > max(30., 2 * per_unit):
            return None
        return math.ceil(remaining)

    def describe(self):
        if self.total is None:
            return f"{self.completed:,} {self.unit}"
        percent = f" ({100 * self.completed // self.total}%)" if self.total else ""
        return f"{self.completed:,}/{self.total:,} {self.unit}{percent}"


def _memory_cgroup():
    try:
        for line in Path("/proc/self/cgroup").read_text().splitlines():
            if line.startswith("0::/"):
                relative = Path(line[4:])
                if not relative.is_absolute() and ".." not in relative.parts:
                    return Path("/sys/fs/cgroup") / relative
    except (OSError, UnicodeError):
        pass
    return None


def _read_counter(path):
    try:
        value = int(path.read_text().strip())
        return value if value >= 0 else None
    except (OSError, ValueError):
        return None


_AUTO = object()


class ResourceMonitor:
    """Read inexpensive local facts; never infer a job limit from parent RSS."""

    def __init__(self, resources, *, cgroup=_AUTO, environ=None, wall_clock=time.time):
        self.resources = dict(resources)
        self.cgroup = _memory_cgroup() if cgroup is _AUTO else cgroup
        self.environ = os.environ if environ is None else environ
        self.wall_clock = wall_clock

    def sample(self):
        facts = {key: self.resources[key] for key in (
            "cpu_budget", "export_workers", "dask_workers", "native_threads",
            "dask_scheduler", "synchronous_export") if key in self.resources}
        if job := self.environ.get("SLURM_JOB_ID"):
            facts["slurm_job"] = job
            try:
                end = int(self.environ.get("SLURM_JOB_END_TIME", ""))
                if end > 0:
                    facts["walltime_s"] = max(0, int(end - self.wall_clock()))
            except ValueError:
                pass
        if self.cgroup is not None:
            root = Path(self.cgroup)
            current = _read_counter(root / "memory.current")
            limit = _read_counter(root / "memory.max")
            if current is not None and (root != Path("/sys/fs/cgroup") or limit is not None):
                facts.update(memory_scope="cgroup", memory_current_bytes=current)
                if limit:
                    facts["memory_limit_bytes"] = limit
                if (peak := _read_counter(root / "memory.peak")) is not None:
                    facts["memory_peak_bytes"] = peak
                return facts
        if sys.platform.startswith("linux"):
            import resource

            facts.update(memory_scope="parent", memory_peak_bytes=(
                resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024))
        return facts


def resource_lines(facts):
    lines = []
    if "cpu_budget" in facts:
        lines.append(f"CPUs {facts['cpu_budget']} | export workers {facts['export_workers']} | "
                     f"compute workers {facts['dask_workers']} | "
                     f"native threads {facts['native_threads']}")
    if facts.get("memory_scope") == "cgroup":
        current = facts["memory_current_bytes"] / 1024 ** 3
        limit = facts.get("memory_limit_bytes")
        line = f"Cgroup RAM {current:.2f} GiB"
        if limit:
            line = f"Cgroup RAM {current:.2f}/{limit / 1024 ** 3:.2f} GiB"
        if "memory_peak_bytes" in facts:
            line += f" | peak {facts['memory_peak_bytes'] / 1024 ** 3:.2f} GiB"
        lines.append(line)
    elif "memory_peak_bytes" in facts:
        lines.append(f"Parent peak RSS {facts['memory_peak_bytes'] / 1024 ** 3:.2f} GiB")
    if "slurm_job" in facts:
        line = f"Slurm job {facts['slurm_job']}"
        if "walltime_s" in facts:
            line += f" | Walltime left {duration(facts['walltime_s'])}"
        lines.append(line)
    return lines


_TRACKING_OBSERVER = ContextVar("frameit_tracking_observer", default=None)


@contextmanager
def tracking_observer(callback):
    token = _TRACKING_OBSERVER.set(callback)
    try:
        yield
    finally:
        _TRACKING_OBSERVER.reset(token)


def tracking_progress(operation, completed=None, total=None, unit="samples"):
    if (callback := _TRACKING_OBSERVER.get()) is not None:
        try:
            callback(operation, completed, total, unit)
        except Exception:
            pass


def product_key(item):
    return item.get("source"), item.get("product", item.get("role"))


def product_label(key):
    source, role = key
    if role == "track":
        return "Trajectory"
    return f"{source} / {role.replace('_', ' ')}" if source else role.replace("_", " ")


def product_state_text(state):
    return {
        "started": "Preparing write", "writing": "Computing/writing",
        "verifying": "Verifying output", "awaiting retention": "Awaiting confirmation",
        "batch failed": "Batch returned an error",
    }.get(state, state.capitalize())


class QuietProgress:
    """One owned reporter; only actual boundaries or observed counters advance it."""

    def __init__(self, logger, *, interval=30., clock=time.monotonic, display=None, started=None):
        if interval <= 0:
            raise ValueError("Progress interval must be positive")
        self.logger, self.interval, self.clock = logger, interval, clock
        self.display = display
        self._lock, self._stop = Lock(), Event()
        self._thread = None
        self._activity = clock()
        self._started = self._activity if started is None else started
        self._reported = None
        self._operation = "preparing metadata/selected source plans"
        self._source = None
        self._prepared = self._tracking = self._published = 0
        self._measurement = None
        self._phases = []
        self._phase = None
        self._source_total = None
        self._monitor = None
        self._failure = None
        self._products = {}
        self._queue = None

    def _log(self, level, message, **extra):
        try:
            self.logger.log(level, message, extra=extra)
        except Exception:
            # A broken progress handler must not replace a processing/cleanup error.
            pass

    def configure(self, phases, *, resources=None, source_total=None):
        with self._lock:
            self._phases = [
                dict(key=key, label=label, state="pending", start=None, end=None)
                for key, label in phases]
            self._source_total = source_total
            self._monitor = ResourceMonitor(resources) if resources is not None else None
            if self._phases:
                first = self._phases[0]
                first.update(state="active", start=self._started)
                self._phase = first
        if self._phases:
            self._milestone("START", first, 1)

    def _milestone(self, event, phase, index):
        detail = (f" ({duration(phase['end'] - phase['start'], precise=True)})"
                  if phase["end"] is not None else "")
        self._log(logging.INFO, f"{event} | Step {index}/{len(self._phases)}: "
                  f"{phase['label']}{detail}", frameit_event=event)

    def phase(self, key, operation, *, source=None):
        previous = current = None
        with self._lock:
            now = self.clock()
            target = next((phase for phase in self._phases if phase["key"] == key), None)
            if target is not None and target is not self._phase:
                if self._phase is not None and self._phase["state"] == "active":
                    self._phase.update(state="done", end=now)
                    previous = self._phase.copy(), self._phases.index(self._phase) + 1
                target.update(state="active", start=now)
                self._phase = target
                current = target.copy(), self._phases.index(target) + 1
            self._operation, self._source = operation, source
            self._measurement, self._activity = None, now
        if previous:
            self._milestone("DONE", *previous)
        if current:
            self._milestone("START", *current)

    def update(self, operation, *, source=None, prepared_sources=0,
               tracking_operations=0, published_products=0):
        with self._lock:
            self._operation, self._source = operation, source
            self._prepared += prepared_sources
            self._tracking += tracking_operations
            self._published += published_products
            self._measurement = None
            self._activity = self.clock()

    def measure(self, operation, completed, total, unit, *, source=None):
        """A same-count heartbeat cannot rejuvenate work or an estimate."""
        if completed is None:
            self.update(operation, source=source)
            return
        with self._lock:
            now = self.clock()
            old = self._measurement
            if (old is None or self._operation != operation or self._source != source
                    or old.total != total or old.unit != unit or completed < old.completed):
                self._measurement = Measurement(completed, total, unit, completed, now, now)
                self._activity = now
            elif completed > old.completed:
                self._measurement = Measurement(
                    completed, total, unit, old.initial, old.started, now)
                self._activity = now
            self._operation, self._source = operation, source

    def metadata_progress(self, stage, source, checked, total):
        if stage == "metadata":
            self.measure("inspecting source metadata", checked, total, "files checked",
                         source=source)
        else:
            self.update({
                "discovery": "discovering source files",
                "binding": "binding selected fields and methods",
                "plan": "checking planned outputs and resources",
            }.get(stage, "preparing metadata/selected source plans"), source=source)

    def reconcile_published(self, count):
        """Use retained parent facts without replaying publication activity."""
        with self._lock:
            self._published = count

    def set_products(self, items):
        with self._lock:
            self._products = {
                product_key(item): {
                    "key": product_key(item), "label": product_label(product_key(item)),
                    "path": item["path"], "state": "queued", "batch": 0,
                    "measurement": None, "observed": None, "size_bytes": None,
                } for item in items}

    def _apply_product_event(self, event):
        row = self._products.get(event.key)
        if (row is None or row["state"] in {"published", "failed", "interrupted"}
                or event.batch < row["batch"]
                or (row["observed"] is not None and event.observed < row["observed"])):
            return
        observed = min(self.clock(), event.observed)
        measurement = None
        if event.state == "computing" and event.completed is not None and event.total is not None:
            old = row["measurement"]
            if old is not None and row["batch"] == event.batch and old.total == event.total:
                if event.completed <= old.completed:
                    return
                measurement = Measurement(event.completed, event.total, "Dask tasks",
                                          old.initial, old.started, observed)
            else:
                measurement = Measurement(event.completed, event.total, "Dask tasks",
                                          event.completed, observed, observed)
        elif row["state"] == event.state and row["batch"] == event.batch:
            return
        row.update(state=event.state, batch=event.batch, measurement=measurement, observed=observed)
        self._activity = max(self._activity, observed)

    def product_event(self, event):
        with self._lock:
            self._apply_product_event(event)

    def product_failed(self, item, *, interrupted=False):
        with self._lock:
            row = self._products.get(product_key(item))
            if row is not None and row["state"] != "published":
                row.update(state="interrupted" if interrupted else "failed", measurement=None)
                self._activity = self.clock()

    def _retain_product(self, product):
        row = self._products.get(product_key(product))
        if row is None:
            return None
        changed = row["state"] != "published"
        row.update(state="published", measurement=None)
        if "size_bytes" in product:
            row["size_bytes"] = product["size_bytes"]
        return row["label"] if changed else None

    def product_published(self, product):
        with self._lock:
            known = product_key(product) in self._products
            label = self._retain_product(product)
            if label is not None or not known:
                self._published += 1
                self._operation, self._source = "computing/writing exports", None
                self._measurement = None
                self._activity = self.clock()
        if label is not None:
            self._log(logging.INFO, f"DONE | Published {label}", frameit_event="DONE",
                      frameit_phase="EXPORT")

    def reconcile_products(self, products):
        with self._lock:
            for product in products:
                self._retain_product(product)

    def _drain_queue_locked(self):
        if self._queue is None:
            return
        for _ in range(256):
            try:
                event = self._queue.get_nowait()
                self._apply_product_event(event)
            except Empty:
                break
            except Exception:
                # A broken telemetry message or transport is never a writer failure.
                self._queue = None
                break

    @contextmanager
    def worker_queue(self):
        if not self.logger.isEnabledFor(logging.INFO):
            yield None
            return
        import multiprocessing

        try:
            queue = multiprocessing.get_context("spawn").Queue(maxsize=256)
        except (OSError, RuntimeError):
            yield None
            return
        with self._lock:
            self._queue = queue
        try:
            yield queue
        finally:
            try:
                with self._lock:
                    try:
                        self._drain_queue_locked()
                    finally:
                        self._queue = None
            finally:
                with suppress(Exception):
                    queue.close()
                with suppress(Exception):
                    queue.join_thread()

    def mark_failure(self):
        with self._lock:
            if self._failure is None:
                self._failure = {"operation": self._operation, "source": self._source,
                                 "phase": self._phase["key"] if self._phase else None}
                failed = [row["label"] for row in self._products.values()
                          if row["state"] in {"failed", "interrupted"}]
                if failed:
                    self._failure["products"] = failed
            if self._phase is not None and self._phase["state"] == "active":
                self._phase.update(state="failed", end=self.clock())

    def mark_incomplete(self):
        with self._lock:
            if self._phase is not None and self._phase["state"] == "active":
                self._phase.update(state="incomplete", end=self.clock())

    def snapshot(self):
        with self._lock:
            now = self.clock()
            phases = tuple({
                "key": phase["key"], "label": phase["label"], "state": phase["state"],
                "duration": (None if phase["start"] is None else
                             (now if phase["end"] is None else phase["end"]) - phase["start"]),
            } for phase in self._phases)
            result = {
                "now": now, "operation": self._operation, "source": self._source,
                "elapsed": now - self._started, "activity_age": now - self._activity,
                "prepared": self._prepared, "tracking": self._tracking,
                "published": self._published,
                "source_total": self._source_total, "measurement": self._measurement,
                "phases": phases, "phase": self._phase["key"] if self._phase else None,
                "failure": self._failure.copy() if self._failure else None,
                "products": tuple(row.copy() for row in self._products.values()),
            }
            monitor = self._monitor
        try:
            result["resources"] = monitor.sample() if monitor is not None else {}
        except Exception:
            result["resources"] = {}
        return result

    def _report(self, *, force=False, level=logging.INFO):
        with self._lock:
            now = self.clock()
            if not force and self._reported is not None and now - self._reported < self.interval:
                return
            self._reported = now
        state = self.snapshot()
        message = (f"Progress | {state['operation']} | source={state['source'] or 'not known'} | "
                   f"prepared sources={state['prepared']} | completed tracking operations="
                   f"{state['tracking']} | published products={state['published']} | "
                   f"elapsed={state['elapsed']:.1f}s | "
                   f"last activity={state['activity_age']:.1f}s ago")
        if measurement := state["measurement"]:
            message += f" | {measurement.describe()}"
            if (eta := measurement.eta(state["now"])) is not None:
                end = datetime.now().astimezone() + timedelta(seconds=eta)
                message += f" | ETA ~{duration(eta)} (current work; estimated end ~{end:%H:%M:%S})"
            elif measurement.total is not None:
                message += " | ETA unavailable"
        if state["phases"]:
            for index, phase in enumerate(state["phases"], 1):
                if phase["key"] == state["phase"]:
                    message += f" | Step {index}/{len(state['phases'])} ({phase['label']})"
                    break
            message += f" | Run {duration(state['elapsed'])} | Last observed progress "
            message += f"{duration(state['activity_age'])} ago"
            if state["activity_age"] >= self.interval:
                message += " | Waiting for the next observed boundary"
            if resource := resource_lines(state["resources"]):
                message += " | " + " | ".join(resource)
            if not force and state["measurement"] is None and state["phase"] != "export":
                message += " | ETA unavailable"
        if state["products"] and (state["phase"] == "export" or force):
            message += f" | {state['published']}/{len(state['products'])} products published"
            for row in state["products"]:
                if row["state"] == "published":
                    continue
                message += f" | {row['label']}: {product_state_text(row['state'])}"
                if measurement := row["measurement"]:
                    message += f" batch {row['batch']}, {measurement.describe()}"
                    eta = measurement.eta(state["now"])
                    if eta is not None:
                        end = datetime.now().astimezone() + timedelta(seconds=eta)
                        message += f", ETA ~{duration(eta)} (batch; end ~{end:%H:%M:%S})"
                    else:
                        message += ", ETA unavailable"
                elif row["state"] not in {"queued", "failed", "interrupted"}:
                    message += ", ETA unavailable"
        self._log(level, message, frameit_progress=True, frameit_terminal=force)

    def _draw(self):
        if self.display is not None:
            try:
                self.display(self.snapshot())
            except Exception:
                pass

    def _watch(self):
        while True:
            with self._lock:
                delay = max(0., self.interval - (self.clock() - self._reported))
            if self.display is not None:
                delay = min(delay, .25)
            elif self._phases:
                delay = min(delay, .5)
            if self._stop.wait(delay):
                return
            with self._lock:
                self._drain_queue_locked()
            self._report()
            self._draw()

    def start(self):
        if self._thread is not None or not self.logger.isEnabledFor(logging.INFO):
            return
        if self._reported is None:
            self._report()
        self._draw()
        self._stop.clear()
        self._thread = Thread(target=self._watch, name="frameit-progress", daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        if self._thread is not None:
            if self._thread.ident is not None:
                self._thread.join()
            self._thread = None

    def finish(self, state, *, code=None):
        self.stop()
        if state in {"failed", "interrupted"} and self._failure is None:
            self.mark_failure()
        with self._lock:
            if self._phase is not None and self._phase["state"] == "active":
                self._phase.update(state="done" if state in {"complete", "incomplete"} else
                                   "stopped", end=self.clock())
        message = f"Run {state}"
        self.update(format_message(code, message) if code is not None else message)
        level = (logging.INFO if state == "complete" else
                 logging.WARNING if state == "incomplete" else logging.ERROR)
        self._report(force=True, level=level)
        self._draw()
