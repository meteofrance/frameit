"""Owned run journal and terminal presentation."""

from __future__ import annotations

import logging
import multiprocessing
import os
import re
import shutil
import sys
import tempfile
import time
import warnings
from collections import Counter
from contextlib import ExitStack, contextmanager, suppress
from copy import copy
from datetime import datetime, timedelta
from logging.handlers import QueueHandler, QueueListener
from pathlib import Path

from frameit.utils.diagnostics import CODE_TOPICS, exception_code, format_help
from frameit.utils.logging import (
    FrameitFormatter,
    JournalStreamHandler,
    _exclusive_run_log,
    configure_third_party_loggers,
    configure_warnings,
    frameit_logging_scope,
    report_journal_error,
    route_warning,
)
from frameit.utils.run_progress import (
    duration,
    format_size,
    product_key,
    product_label,
    product_state_text,
    resource_lines,
)

TEAL = "#00978F"
AMBER = "#FFBF00"
_PRODUCT_STYLES = {
    "published": "green", "failed": "red", "batch failed": "red",
    "publishing": AMBER, "verifying": AMBER, "awaiting retention": AMBER,
    "interrupted": AMBER,
}


def use_rich_terminal(*, plain=False):
    """Batch files and pipes must never receive cursor-control sequences."""
    encoding = (getattr(sys.stderr, "encoding", None) or "").lower().replace("-", "")
    return (not plain and os.environ.get("TERM") not in (None, "", "dumb")
            and encoding == "utf8"
             and all(stream.isatty() for stream in (sys.stdin, sys.stdout, sys.stderr)))


def _short_progress(state, *, title, width, height, warning_text):
    from rich.console import Group
    from rich.text import Text

    operation = state["operation"]
    if state["source"] is not None:
        operation += f" | {state['source']}"
    products = state["products"] if state["phase"] == "export" else ()
    if state["products"]:
        count = f"Published {state['published']}/{len(state['products'])}"
    elif state["source_total"] is not None:
        count = f"Prepared {state['prepared']}/{state['source_total']}"
    else:
        count = f"Published {state['published']}"
    lines = [
        Text(f"{operation} | {title}", style=f"bold {TEAL}"),
        Text(f"{count} | {warning_text}", style=AMBER),
        Text(f"Run {duration(state['elapsed'])} | Last activity "
             f"{duration(state['activity_age'])} ago", style="dim"),
    ]
    if measurement := state["measurement"]:
        lines.append(Text(measurement.describe()))
        eta = measurement.eta(state["now"])
        if eta is not None:
            end = datetime.now().astimezone() + timedelta(seconds=eta)
            lines.append(Text(f"ETA ~{duration(eta)} | end ~{end:%H:%M:%S}", style=TEAL))
        else:
            lines.append(Text("ETA unavailable", style="dim"))
    elif not products:
        lines.append(Text("ETA unavailable", style="dim"))
    if products:
        ordered = sorted(products, key=lambda row: (
            row["measurement"] is None, row["state"] in {"queued", "published"}))
        slots = max(0, height - len(lines))
        visible = ordered[:max(0, slots - 1) if len(ordered) > slots else slots]
        for product in visible:
            status = product["state"]
            label = Text(product["label"])
            label.truncate(max(1, width // 2), overflow="ellipsis")
            work = product["measurement"]
            detail = product_state_text(status) if work is None else work.describe()
            if work is not None:
                if (eta := work.eta(state["now"])) is not None:
                    end = datetime.now().astimezone() + timedelta(seconds=eta)
                    detail += f" | batch ETA ~{duration(eta)} end ~{end:%H:%M:%S}"
            label.append(" | " + detail, style=_PRODUCT_STYLES.get(status, TEAL))
            lines.append(label)
        if len(visible) < len(ordered):
            lines.append(Text(f"+{len(ordered) - len(visible)} more products (see log)",
                              style="dim"))
    for line in lines:
        line.no_wrap = True
        line.overflow = "ellipsis"
    return Group(*lines[:height])


def render_progress(state, *, width, height, warnings=0, warning_occurrences=None):
    """Keep the current operation readable even in a small terminal."""
    from rich.console import Console, Group
    from rich.panel import Panel
    from rich.progress_bar import ProgressBar
    from rich.table import Table
    from rich.text import Text

    phases = state["phases"]
    current = next((phase for phase in phases if phase["key"] == state["phase"]), None)
    compact = width < 70 or height < 30
    title = (f"{phases.index(current) + 1}/{len(phases)} {current['label']}"
             if current is not None else "FrameIt run")
    products = state["products"] if state["phase"] == "export" else ()
    warning_text = f"Warnings {warnings}"
    if warning_occurrences is not None and warning_occurrences > warnings:
        warning_text += f" ({warning_occurrences} occurrences)"
    if height < 16 or len(products) > height - 8:
        return _short_progress(state, title=title, width=width, height=height,
                               warning_text=warning_text)
    elapsed = f"Run {duration(state['elapsed'])}"
    if current is not None:
        elapsed += f" | Step {duration(current['duration'])}"
    sections = [Text(elapsed, style="bold")]
    measurement = state["measurement"]
    eta = measurement.eta(state["now"]) if measurement is not None else None
    if products:
        eta_text = ("ETA scope: current Dask batches" if any(
            row["measurement"] is not None for row in products) else "ETA unavailable")
    elif eta is not None:
        end = datetime.now().astimezone() + timedelta(seconds=eta)
        eta_text = f"Current work ETA ~{duration(eta)} | estimated end ~{end:%H:%M:%S}"
    else:
        eta_text = "ETA unavailable"
    sections.append(Text(eta_text, style=TEAL))
    sections.append(Text(f"Last observed progress {duration(state['activity_age'])} ago",
                         style=AMBER if state["activity_age"] >= 30 else "dim"))
    if height >= 16:
        lines = resource_lines(state["resources"])
        if compact and products:
            lines = [line for line in lines if not line.startswith("CPUs ")]
        sections.extend(Text(line, style="dim") for line in lines)
    if phases and height >= 16:
        timeline = Table.grid(expand=True, padding=(0, 1))
        timeline.add_column(no_wrap=True)
        timeline.add_column(ratio=1, overflow="fold")
        timeline.add_column(justify="right", no_wrap=True, style="dim")
        compact_line = Text()
        markers = {
            "pending": ("○", "dim"), "active": ("●", TEAL), "done": ("✓", "green"),
            "failed": ("×", "red"), "incomplete": ("!", AMBER), "stopped": ("!", AMBER),
        }
        for index, phase in enumerate(phases):
            marker, style = markers[phase["state"]]
            elapsed = duration(phase["duration"]) if phase["duration"] is not None else "-"
            if compact:
                if index:
                    compact_line.append("\n" if index % 3 == 0 else "  ")
                label = f"{marker} {phase['key'].title()}"
                if width >= 70 and phase["duration"] is not None:
                    label += f" {elapsed}"
                compact_line.append(label, style)
            else:
                timeline.add_row(
                    Text(marker, style=style), Text(phase["label"], style=style), elapsed)
        sections.append(compact_line if compact else timeline)
    operation = state["operation"]
    if state["source"] is not None:
        operation += f" | {state['source']}"
    sections.append(Text(operation, style=f"bold {TEAL}"))
    if products:
        table = Table(box=None, expand=True, padding=(0, 1), pad_edge=False, header_style="dim")
        table.add_column("Product", ratio=3, overflow="fold")
        wide = width >= 70 and height >= 20
        if wide:
            table.add_column("Progress", ratio=2)
        table.add_column("State / work", ratio=2, overflow="fold")
        table.add_column("ETA / end", justify="right", no_wrap=True)
        for product in products:
            status = product["state"]
            work = product["measurement"]
            style = _PRODUCT_STYLES.get(status, TEAL)
            description = product_state_text(status)
            eta = work.eta(state["now"]) if work is not None else None
            if work is not None:
                description = f"Computing batch {product['batch']}\n{work.describe()}"
            row = [Text(product["label"])]
            if wide:
                if work is not None and work.total:
                    row.append(ProgressBar(total=work.total, completed=work.completed,
                                           style="grey23", complete_style=TEAL,
                                           finished_style=TEAL))
                elif status == "published":
                    row.append(ProgressBar(total=1, completed=1, finished_style="green"))
                else:
                    row.append(Text("-", style="dim"))
            eta_text = "-"
            if eta is not None:
                end = datetime.now().astimezone() + timedelta(seconds=eta)
                eta_text = f"~{duration(eta)}\n~{end:%H:%M:%S}"
            row.extend([Text(description, style=style), Text(eta_text, style="dim")])
            table.add_row(*row)
        sections.append(table)
    elif measurement is not None:
        if width >= 70 and measurement.total:
            sections.append(ProgressBar(
                total=measurement.total, completed=measurement.completed,
                style="grey23", complete_style=TEAL, finished_style="green"))
        sections.append(Text(measurement.describe()))
    counts = []
    if state["source_total"] is not None:
        counts.append(f"Prepared sources {state['prepared']}/{state['source_total']}")
    if state["products"]:
        counts.append(f"Published products {state['published']}/{len(state['products'])}")
    elif state["published"]:
        counts.append(f"Published products {state['published']}")
    counts.append(warning_text)
    sections.append(Text(" | ".join(counts), style=AMBER if warnings else "dim"))
    panel = Panel(Group(*sections), title=Text(title, style=f"bold {TEAL}"),
                  title_align="left", border_style=TEAL, padding=(0 if compact else 1, 1))
    if len(Console(width=width, height=height).render_lines(panel, pad=False)) > height:
        return _short_progress(state, title=title, width=width, height=height,
                               warning_text=warning_text)
    return panel


def render_summary(facts, *, root):
    from rich.console import Group
    from rich.panel import Panel
    from rich.table import Table
    from rich.text import Text

    state = facts["state"]
    style = "green" if state == "completed" else "red" if state == "failed" else AMBER
    details = [("State", state)]
    if "elapsed_s" in facts:
        details.append(("Total duration", duration(facts["elapsed_s"], precise=True)))
    if "products" in facts:
        details.append(("Published products", str(len(facts["products"]))))
    details.append(("Warnings", str(len(facts["warning_summary"]))))
    if facts.get("pending"):
        details.append(("Pending", ", ".join(facts["pending"])))
    if facts.get("tracking_termination_reason"):
        details.append(("Tracking termination", facts["tracking_termination_reason"]))
    if isinstance(facts.get("error"), dict):
        details.append(("Error code", str(facts["error"].get("code", ""))))
    table = Table.grid(expand=True, padding=(0, 1))
    table.add_column(ratio=3, overflow="fold")
    table.add_column(ratio=2, justify="right", overflow="fold")
    for label, value in details:
        table.add_row(label, Text(value, style="bold"))
    sections = [table]
    sections.extend(Text(line, style="dim") for line in resource_lines(
        facts.get("resource_observations", {})))
    if facts.get("current_attempt"):
        sections.append(Text(facts["current_attempt"], style=AMBER))
    if state == "incomplete":
        sections.append(Text(
            "Accepted incomplete tracking; trajectory is incomplete.", style=AMBER))
    if "product_report" in facts:
        products = Table(box=None, expand=True, padding=(0, 1), header_style="dim")
        products.add_column("Product", ratio=1, overflow="fold")
        products.add_column("Size", justify="right", no_wrap=True)
        products.add_column("Status", overflow="fold")
        for item in facts["product_report"]:
            label = Text(item["product"])
            if item["path"] is not None:
                label.append("\n" + Path(item["path"]).name, style="dim")
            status = item["state"]
            products.add_row(label, format_size(item["size_bytes"]), Text(
                status.capitalize(), style="green" if status == "published" else
                "red" if status == "failed" else "dim"))
        sections.extend([Text(""), Text("Products", style=f"bold {TEAL}"), products])
        if not facts["product_report"]:
            sections.append(Text("No products were published.", style="dim"))
    if facts.get("phase_timings"):
        timings = Table.grid(expand=True, padding=(0, 1))
        timings.add_column(ratio=1, overflow="fold")
        timings.add_column(justify="right", no_wrap=True)
        for phase in facts["phase_timings"]:
            label = phase["step"]
            if phase["state"] != "done":
                label += f" ({phase['state']})"
            timings.add_row(label, duration(phase["duration_s"], precise=True)
                            if phase["duration_s"] is not None else "-")
        sections.extend([Text(""), Text("Time by step", style=f"bold {TEAL}"), timings])
    if facts["warning_summary"]:
        sections.extend([Text(""), Text("Warnings", style=f"bold {AMBER}")])
        for index, warning in enumerate(facts["warning_summary"], 1):
            message = (f"{warning['code'] or f'Warning {index}'}: see log"
                       if warning["displayed"] else warning["message"])
            if warning["occurrences"] is not None:
                count = warning["occurrences"]
                message += f" ({count} occurrence{'s' if count != 1 else ''})"
            sections.append(Text(message, style=AMBER, overflow="fold"))
    excluded = {source: len(paths)
                for source, paths in facts.get("exclusions", {}).items() if paths}
    if excluded:
        sections.append(Text("Excluded input files: " + ", ".join(
            f"{source}: {count}" for source, count in excluded.items())))
    sections.extend([Text(""), Text(f"Run directory: {root}", overflow="fold")])
    if state in {"completed", "incomplete"}:
        sections.append(Text(f"Status: {Path(root) / 'run-status.yaml'}", overflow="fold"))
        sections.append(Text(f"Provenance: {Path(root) / 'run-provenance.yaml'}", overflow="fold"))
    sections.extend([Text("Full run log", style=f"bold {TEAL}"),
                     Text(facts["log_path"], style=TEAL, overflow="fold")])
    return Panel(Group(*sections), title=Text(f"RUN {state.upper()}", style=f"bold {style}"),
                 title_align="left", border_style=style)


class RunFormatter(FrameitFormatter):
    def formatTime(self, record, datefmt=None):
        return datetime.fromtimestamp(record.created).astimezone().isoformat(timespec="seconds")


class RunConsoleHandler(logging.StreamHandler):
    """A concise console; the separate file handler retains complete records."""

    def __init__(self, *, interactive=False, summarize_plan_warnings=False):
        super().__init__(sys.stderr)
        self.warnings = Counter()
        self.displayed_warnings = set()
        self.deferred_warnings = []
        self.summarize_plan_warnings = summarize_plan_warnings
        self.console = None
        self.live_active = False
        if interactive:
            try:
                from rich.console import Console
            except ImportError:
                pass
            else:
                self.console = Console(file=self.stream, highlight=False, markup=False)

    def emit(self, record):
        if getattr(record, "frameit_file_only", False):
            return
        message = record.getMessage()
        if record.levelno == logging.WARNING:
            self.warnings[message] += 1
            if self.warnings[message] > 1:
                return
            if (self.console is None and self.summarize_plan_warnings
                    and getattr(record, "frameit_plan_warning", False)):
                # Preserve the existing plain summary's plan warnings without repeating them.
                self.deferred_warnings.append(message)
                return
            self.displayed_warnings.add(message)
        message = message.encode("utf-8", errors="backslashreplace").decode("utf-8")
        if self.console is None:
            concise = copy(record)
            concise.msg, concise.args = message, None
            concise.exc_info = concise.exc_text = concise.stack_info = None
            super().emit(concise)
            return
        if (self.live_active and getattr(record, "frameit_progress", False)
                and not getattr(record, "frameit_terminal", False)):
            return
        try:
            from rich.console import Group
            from rich.panel import Panel
            from rich.text import Text

            event = getattr(record, "frameit_event", record.levelname)
            style = ("bold red" if record.levelno >= logging.ERROR else
                     f"bold {AMBER}" if record.levelno == logging.WARNING or event == "START" else
                     "green" if event == "DONE" else "dim")
            stamp = datetime.fromtimestamp(record.created).strftime("%H:%M:%S")
            if getattr(record, "frameit_run_error", False):
                explanation, _, path = message.rpartition("\nFull error log: ")
                self.console.print(Panel(
                    Group(Text(explanation), Text(""), Text("Full error log", style=f"bold {TEAL}"),
                          Text(path, style=TEAL, overflow="fold")),
                    title=f"RUN ERROR | {stamp}", title_align="left", border_style="red"))
            else:
                self.console.print(Text.assemble(
                    (stamp, "dim"), "  ", (f"{event:<7}", style), "  ",
                    (getattr(record, "frameit_phase", ""), TEAL), " ", message,
                ))
        except Exception:
            self.handleError(record)

    def handleError(self, record):
        with suppress(Exception):
            self.stream.write("FrameIt: console record could not be displayed; see full log.\n")


class WorkerLogHandler(QueueHandler):
    """Preserve exception text separately so only the file displays tracebacks."""

    def prepare(self, record):
        record = copy(record)
        record.msg, record.args = record.getMessage(), None
        if record.exc_info is not None:
            record.exc_text = logging.Formatter().formatException(record.exc_info)
        record.exc_info = None
        return record

    def enqueue(self, record):
        self.queue.put(record)

    def handleError(self, record):
        with suppress(Exception):
            print("FrameIt: worker log delivery failed; journal may be incomplete.",
                  file=sys.stderr)


@contextmanager
def worker_logging_scope(logger):
    """Drain admitted worker records separately from lossy progress messages."""
    level = logger.getEffectiveLevel()
    queue = None
    try:
        queue = multiprocessing.get_context("spawn").Queue()
        listener = QueueListener(queue, *logger.handlers, respect_handler_level=True)
        listener.start()
    except Exception as exc:
        if queue is not None:
            with suppress(Exception):
                queue.close()
        logger.error("Worker log capture unavailable: %s; journal may be incomplete.", exc)
        yield level, None
        return
    try:
        yield level, queue
    finally:
        try:
            listener.stop()
        except Exception as exc:
            with suppress(Exception):
                queue.cancel_join_thread()
            logger.error("Worker log delivery failed: %s; journal may be incomplete.", exc)
        finally:
            with suppress(Exception):
                queue.close()
                queue.join_thread()


def install_worker_logging(settings):
    if settings is None:
        return
    level, queue = settings
    logger = logging.getLogger("frameit")
    handler = WorkerLogHandler(queue) if queue is not None else RunConsoleHandler()
    handler.setFormatter(RunFormatter(debug=level == logging.DEBUG, timestamp=True))
    logger.handlers[:] = [handler]
    logger.setLevel(level)
    logger.propagate = False
    configure_third_party_loggers()
    configure_warnings(logging.getLevelName(level))
    warnings.showwarning = route_warning


class RunJournal:
    """Start outside the run root, then transfer to an exclusive owned log."""

    def __init__(self, level="INFO", *, plain=False, interactive=False):
        self.level = level
        self._cli_report = interactive
        self.interactive = interactive and use_rich_terminal(plain=plain)
        self.logger = logging.getLogger("frameit")
        self.started = time.monotonic()
        self.started_wall = datetime.now().astimezone()
        self._reported_failure = None
        self._live = None
        self.progress_snapshot = None

    def __enter__(self):
        self._stack = ExitStack()
        try:
            self._temporary = tempfile.NamedTemporaryFile(
                mode="w+", encoding="utf-8", errors="backslashreplace",
                prefix="frameit-run-", suffix=".log", delete=False)
            self.path = Path(self._temporary.name).absolute()
            self._stack.callback(self._temporary.close)
            self._stack.enter_context(frameit_logging_scope(None, level=self.level))
            for handler in list(self.logger.handlers):
                self.logger.removeHandler(handler)
                handler.close()
            self.console_handler = RunConsoleHandler(
                interactive=self.interactive, summarize_plan_warnings=self._cli_report)
            self.interactive = self.console_handler.console is not None
            self._file_handler = JournalStreamHandler(self._temporary)
            for handler in (self._file_handler, self.console_handler):
                self._format_handler(handler)
                self.logger.addHandler(handler)
            return self
        except BaseException:
            with suppress(BaseException):
                self._stack.close()
            raise

    def _format_handler(self, handler):
        handler.setLevel(self.level)
        handler.setFormatter(RunFormatter(debug=self.level == "DEBUG", timestamp=True))

    def set_level(self, level):
        self.level = level
        self.logger.setLevel(level)
        for handler in (self.console_handler, self._file_handler):
            self._format_handler(handler)
        configure_third_party_loggers()
        configure_warnings(level)

    @property
    def warnings(self):
        return self.console_handler.warnings.copy()

    def display(self, state):
        if not self.interactive:
            return
        try:
            from rich.live import Live

            console = self.console_handler.console
            if self._live is None:
                self._live = Live(console=console, auto_refresh=False, transient=True,
                                  redirect_stdout=False, redirect_stderr=False)
                self._live.start()
                self.console_handler.live_active = True
            warnings = self.warnings
            self._live.update(render_progress(
                state, width=console.width, height=console.height, warnings=len(warnings),
                warning_occurrences=sum(warnings.values())),
                refresh=True)
        except Exception:
            self.stop_live()
            self.interactive = False
            self.console_handler.console = None

    def stop_live(self):
        if self._live is not None:
            try:
                self._live.stop()
            except Exception:
                pass
            self._live = None
        self.console_handler.live_active = False

    def describe_run(self, config, resources):
        facts = [
            ("Simulation", str(config.simulation_name)),
            ("Output directory", str(config.output_dir)),
            ("Started", self.started_wall.isoformat(timespec="seconds")),
            ("CPU budget", str(resources["cpu_budget"])),
            ("Export / compute / native", f"{resources['export_workers']} / "
             f"{resources['dask_workers']} / {resources['native_threads']}"),
        ]
        if config.schema_version == 3:
            facts.append(("Sources", ", ".join(config.sources)))
            facts.append(("Requested products", ", ".join(config.yaml_config["products"])))
            region = config.yaml_config["region"]
            if tracker := region.get("tracker"):
                facts.append(("Tracker", str(tracker["method"])))
            elif "center" in region:
                facts.append(("Region", "Fixed centre"))
            elif "track" in region:
                facts.append(("Region", "Prescribed track"))
        if job := os.environ.get("SLURM_JOB_ID"):
            facts.append(("Slurm job", job))
        for label, value in facts:
            self.logger.info("%s: %s", label, value,
                             extra={"frameit_file_only": self.interactive})
        if self.interactive and self.logger.isEnabledFor(logging.INFO):
            try:
                from rich.panel import Panel
                from rich.table import Table
                from rich.text import Text

                table = Table.grid(padding=(0, 1))
                table.add_column(style="dim")
                table.add_column(overflow="fold")
                for label, value in facts:
                    table.add_row(label, Text(value))
                self.console_handler.console.print(Panel(
                    table, title=Text("FRAMEIT RUN", style=f"bold {TEAL}"),
                    title_align="left", border_style=TEAL))
            except Exception:
                self.stop_live()
                self.interactive = False
                self.console_handler.console = None

    def note_warnings(self, messages):
        for message in dict.fromkeys(messages):
            if message not in self.warnings:
                self.logger.warning("%s", message, extra={"frameit_plan_warning": True})

    def summary_facts(self, facts):
        result = {**facts, "log_path": str(self.path)}
        snapshot = self.progress_snapshot or {}
        if snapshot:
            result["elapsed_s"] = snapshot["elapsed"]
            result["phase_timings"] = [
                {"step": phase["label"], "state": phase["state"], "duration_s": phase["duration"]}
                for phase in snapshot["phases"]]
            result["resource_observations"] = snapshot["resources"]
        observed = {row["key"]: row for row in snapshot.get("products", ())}
        if "products" in facts:
            rows = []
            retained = set()
            for product in facts["products"]:
                key = product_key(product)
                retained.add(key)
                row = observed.get(key, {})
                rows.append({"product": product_label(key), "path": product["path"],
                             "size_bytes": product.get("size_bytes", row.get("size_bytes")),
                             "state": "published"})
            for key, row in observed.items():
                if key not in retained:
                    rows.append({"product": row["label"], "path": None,
                                 "size_bytes": None,
                                 "state": ("failed" if row["state"] == "failed"
                                           else "not published")})
            result["product_report"] = rows
        plan_warnings = list(dict.fromkeys([
            *(facts.get("warnings", ()) or ()), *self.console_handler.deferred_warnings]))
        if plan_warnings or "warnings" in facts:
            result["warnings"] = plan_warnings
        counts = self.warnings
        warning_summary = []
        for message in dict.fromkeys([*counts, *plan_warnings]):
            match = re.search(r"\[(W\d{4})\]", message)
            code = match[1] if match and match[1] in CODE_TOPICS else None
            warning_summary.append({
                "message": message, "code": code, "occurrences": counts.get(message),
                "displayed": message in self.console_handler.displayed_warnings})
        result["warning_summary"] = warning_summary
        return result

    def present_summary(self, facts, *, root):
        from frameit.core.reports import render_run_summary

        with suppress(Exception):
            self.stop_live()
        facts = self.summary_facts(facts)
        text = render_run_summary(facts, root=root)
        self.logger.info("Final run report:\n%s", text, extra={"frameit_file_only": True})
        if self.interactive:
            try:
                self.console_handler.console.print(render_summary(facts, root=root))
                return
            except Exception:
                pass
        plain_facts = {**facts}
        if "warnings" in facts:
            plain_facts["warnings"] = [
                message for message in facts["warnings"]
                if message not in self.console_handler.displayed_warnings]
        plain_facts["warning_summary"] = [
            {"warning": item["code"] or f"Warning {index}", "occurrences": item["occurrences"]}
            for index, item in enumerate(facts["warning_summary"], 1)]
        try:
            print(render_run_summary(plain_facts, root=root))
        except Exception:
            with suppress(Exception):
                self.logger.error("Run report (%s) could not be displayed. Records: %s; log: %s",
                                  facts["state"], root, self.path)

    def attach_output(self, output_dir, simu_name):
        """Called only after output safety checks and exclusive run ownership."""
        path, handler = _exclusive_run_log(output_dir, simu_name)
        old_handler, old_path = self._file_handler, self.path
        previous_handlers = self.logger.handlers[:]
        try:
            self._format_handler(handler)
            with old_handler.lock:
                self._temporary.flush()
                self._temporary.seek(0)
                shutil.copyfileobj(self._temporary, handler.stream)
                handler.flush()
                self.logger.addHandler(handler)
                self.logger.removeHandler(old_handler)
                self._file_handler, self.path = handler, path
        except BaseException:
            self.logger.handlers[:] = previous_handlers
            self._file_handler, self.path = old_handler, old_path
            with suppress(BaseException):
                handler.close()
            with suppress(BaseException):
                path.unlink(missing_ok=True)
            with suppress(BaseException):
                self._temporary.seek(0, os.SEEK_END)
            raise
        with suppress(Exception):
            old_handler.close()
        try:
            self._temporary.close()
        except Exception:
            report_journal_error(old_handler)
        try:
            old_path.unlink()
        except OSError:
            # The permanent journal is already complete; retaining an early copy is harmless.
            pass
        return self.path

    def report_failure(self, exc, message=None):
        if self._reported_failure is exc:
            return
        try:
            if message is None:
                from frameit.core.reports import primary_error_code

                text = ("FrameIt was interrupted"
                        if isinstance(exc, (KeyboardInterrupt, SystemExit)) else str(exc))
                message = format_help(primary_error_code(exc) or exception_code(exc), text)
            with suppress(Exception):
                self.stop_live()
            if self.progress_snapshot and (failure := self.progress_snapshot["failure"]):
                message += f"\nLast observed operation: {failure['operation']}"
                if failure["source"] is not None:
                    message += f"\nLast observed source: {failure['source']}"
                if failure.get("products"):
                    message += "\nProduct: " + ", ".join(failure["products"])
                    for row in self.progress_snapshot["products"]:
                        if row["label"] in failure["products"]:
                            self.logger.error("Unpublished target: %s", row["path"],
                                              extra={"frameit_file_only": True})
            self.logger.error(
                "%s\nFull error log: %s", message, self.path,
                exc_info=(type(exc), exc, exc.__traceback__), extra={"frameit_run_error": True})
            self._reported_failure = exc
            exc._frameit_run_reported = True
        except BaseException:
            # Presentation must never replace the processing or cancellation error.
            pass

    def __exit__(self, exc_type, exc, tb):
        try:
            if exc is not None:
                self.report_failure(exc)
            with suppress(Exception):
                self.stop_live()
        except BaseException:
            if exc is None:
                raise
        finally:
            try:
                self._stack.__exit__(exc_type, exc, tb)
            except Exception:
                report_journal_error(self._file_handler)
            except BaseException:
                if exc is None:
                    raise
        return False
