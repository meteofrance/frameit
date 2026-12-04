"""Deterministic observed work, resource facts and bounded terminal presentation."""

from __future__ import annotations

import io
import logging

import pytest


def test_measured_eta_is_scoped_and_expires_on_quiet_work():
    from frameit.utils.logging import _QuietProgress

    clock = [0.]
    progress = _QuietProgress(logging.Logger("observations"), clock=lambda: clock[0])
    progress.configure([("prepare", "Prepare input metadata")])
    progress.measure("Checking metadata", 0, 10, "files checked", source="weather")
    clock[0] = 4.
    progress.measure("Checking metadata", 2, 10, "files checked", source="weather")
    snapshot = progress.snapshot()
    assert snapshot["measurement"].eta(snapshot["now"]) == 16
    clock[0] = 8.
    progress.measure("Checking metadata", 2, 10, "files checked", source="weather")
    snapshot = progress.snapshot()
    assert snapshot["activity_age"] == 4
    assert snapshot["measurement"].eta(snapshot["now"]) == 12
    clock[0] = 21.
    snapshot = progress.snapshot()
    assert snapshot["measurement"].eta(snapshot["now"]) is None
    assert snapshot["activity_age"] == 17
    progress.measure("Checking metadata", 2, 10, "files checked", source="ocean")
    snapshot = progress.snapshot()
    assert snapshot["measurement"].eta(snapshot["now"]) is None
    progress.update("Binding requests")
    assert progress.snapshot()["measurement"] is None


def test_timeline_only_contains_selected_phases_and_failed_work_is_not_done():
    from frameit.utils.logging import _QuietProgress

    clock = [0.]
    progress = _QuietProgress(logging.Logger("timeline"), clock=lambda: clock[0])
    progress.configure([("prepare", "Prepare"), ("views", "Lazy views"), ("finalize", "Finalize")])
    clock[0] = 3.
    progress.phase("views", "Open selected lazy views")
    clock[0] = 8.
    progress.mark_failure()
    progress.phase("finalize", "Close inputs")
    phases = progress.snapshot()["phases"]
    assert [(phase["key"], phase["state"]) for phase in phases] == [
        ("prepare", "done"), ("views", "failed"), ("finalize", "active")]
    assert phases[0]["duration"] == 3 and phases[1]["duration"] == 5
    assert progress.snapshot()["failure"]["operation"] == "Open selected lazy views"


def test_resource_monitor_uses_explicitly_scoped_memory_and_known_end_time(tmp_path):
    from frameit.utils.run_progress import ResourceMonitor

    (tmp_path / "memory.current").write_text(str(2 * 1024 ** 3))
    (tmp_path / "memory.max").write_text(str(8 * 1024 ** 3))
    (tmp_path / "memory.peak").write_text(str(3 * 1024 ** 3))
    resources = {"cpu_budget": 4, "export_workers": 2, "dask_workers": 2, "native_threads": 1}
    monitor = ResourceMonitor(resources, cgroup=tmp_path, environ={
        "SLURM_JOB_ID": "42", "SLURM_JOB_END_TIME": "4000",
    }, wall_clock=lambda: 1000.)
    facts = monitor.sample()
    assert facts["slurm_job"] == "42" and facts["walltime_s"] == 3000
    assert facts["memory_scope"] == "cgroup"
    assert facts["memory_current_bytes"] == 2 * 1024 ** 3
    assert facts["memory_limit_bytes"] == 8 * 1024 ** 3
    assert facts["memory_peak_bytes"] == 3 * 1024 ** 3
    monitor = ResourceMonitor(resources, cgroup=None, environ={
        "SLURM_JOB_ID": "42", "SLURM_JOB_END_TIME": "unknown",
    })
    facts = monitor.sample()
    assert "walltime_s" not in facts and "memory_limit_bytes" not in facts


def test_compact_render_keeps_current_work_and_unknown_eta():
    from rich.console import Console

    from frameit.utils.logging import _QuietProgress
    from frameit.utils.run_logging import render_progress

    clock = [0.]
    progress = _QuietProgress(logging.Logger("render"), clock=lambda: clock[0])
    progress.configure([
        ("prepare", "Resolve request and inspect inputs"), ("views", "Prepare lazy views"),
        ("export", "Compute and publish products"), ("finalize", "Finalize records"),
    ])
    progress.phase("export", "computing/writing exports")
    clock[0] = 61.
    stream = io.StringIO()
    console = Console(file=stream, width=52, height=24, color_system=None)
    console.print(render_progress(progress.snapshot(), width=52, height=24, warnings=1))
    text = stream.getvalue()
    assert "ETA unavailable" in text and "Last observed progress" in text
    assert "00:01:01" in text and "Warnings 1" in text
    assert "computing/writing exports" in text
    assert len(text.splitlines()) <= 24


def test_pressure_wind_observes_only_completed_centres():
    import numpy as np
    import xarray as xr

    from frameit.tracking.PressureWind_Tracker import pressure_wind_tracker
    from frameit.utils.run_progress import tracking_observer

    values = np.array([[[9., 8., 9.], [8., 1., 8.], [9., 8., 9.]]] * 2)
    pressure = xr.DataArray(values, dims=("time", "y", "x"), coords={"time": [0, 1]})
    wind = pressure.copy()
    expected = pressure_wind_tracker(pressure, wind, wind, half_search=1, half_refine=1)
    observed = []
    with tracking_observer(lambda *event: observed.append(event)):
        actual = pressure_wind_tracker(pressure, wind, wind, half_search=1, half_refine=1)
    assert [(event[1], event[2]) for event in observed] == [(0, 2), (1, 2), (2, 2)]
    for result, reference in zip(actual, expected, strict=True):
        xr.testing.assert_equal(result, reference)


def test_narrow_export_view_keeps_batch_scope_and_publication_states():
    from rich.console import Console

    from frameit.utils.export_progress import ExportEvent
    from frameit.utils.logging import _QuietProgress
    from frameit.utils.run_logging import render_progress

    clock = [0.]
    progress = _QuietProgress(logging.Logger("export-view"), clock=lambda: clock[0])
    progress.configure([("prepare", "Prepare"), ("views", "Lazy views"),
                        ("tracking", "Track"), ("products", "Graphs"),
                        ("export", "Compute and publish"), ("finalize", "Finalize")])
    progress.phase("export", "computing/writing exports")
    planned = [
        {"source": source, "product": role, "path": f"products/{source}.{role}.nc"}
        for source in ("atmosphere", "ocean") for role in ("model_grid", "polar")]
    planned.append({"source": None, "product": "track", "path": "products/track.nc"})
    progress.set_products(planned)
    key = ("atmosphere", "model_grid")
    progress.product_event(ExportEvent(key, "computing", 0., 1, 0, 10))
    clock[0] = 4.
    progress.product_event(ExportEvent(key, "computing", 4., 1, 2, 10))
    progress.product_event(ExportEvent(("atmosphere", "polar"), "publishing", 4.))
    progress.product_published({"source": None, "role": "track", "size_bytes": 123})
    state = progress.snapshot()
    state["resources"] = {"cpu_budget": 4, "export_workers": 2, "dask_workers": 2,
                          "native_threads": 1, "memory_scope": "cgroup",
                          "memory_current_bytes": 1024 ** 3, "memory_limit_bytes": 8 * 1024 ** 3,
                          "slurm_job": "42", "walltime_s": 1800}
    stream = io.StringIO()
    console = Console(file=stream, width=52, height=24, color_system=None)
    console.print(render_progress(state, width=52, height=24, warnings=1))
    text = stream.getvalue()
    assert "ETA scope: current Dask batches" in text
    assert "Publishing" in text and "Queued" in text and "Published" in text
    assert "~00:00:16" in text and "Trajectory" in text
    assert len(text.splitlines()) <= 24, text


@pytest.mark.parametrize("width,height", [(40, 8), (80, 10)])
def test_short_live_display_prioritizes_current_work_and_counts(width, height):
    from rich.console import Console
    from rich.live_render import LiveRender

    from frameit.utils.export_progress import ExportEvent
    from frameit.utils.run_logging import render_progress
    from frameit.utils.run_progress import QuietProgress

    clock = [0.]
    progress = QuietProgress(logging.Logger("short"), clock=lambda: clock[0])
    progress.configure([("prepare", "Preparing metadata"), ("export", "Export products")])
    progress.phase("export", "computing/writing exports")
    planned = [{"source": source, "product": "model_grid", "path": f"{source}.nc"}
               for source in ("air", "water", "ice", "surface", "upper", "soil")]
    progress.set_products(planned)
    progress.product_event(ExportEvent(("air", "model_grid"), "computing", 0., 1, 0, 10))
    clock[0] = 4.
    progress.product_event(ExportEvent(("air", "model_grid"), "computing", 4., 1, 2, 10))
    progress.product_published({"source": "water", "role": "model_grid"})
    state = progress.snapshot()
    stream = io.StringIO()
    console = Console(file=stream, width=width, height=height, color_system=None)
    console.print(LiveRender(render_progress(state, width=width, height=height, warnings=2),
                             vertical_overflow="crop"))
    text = stream.getvalue()
    assert "air" in text and "2/10" in text and "Dask" in text
    assert "1/6" in text and "Warnings 2" in text
    assert len(text.splitlines()) <= height, text
