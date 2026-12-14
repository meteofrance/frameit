"""Observed work, not animation, determines validation estimates."""

import json
import os
import subprocess
import sys
from asyncio import CancelledError

import pytest


def _tracker(clock):
    from frameit.utils.validation_progress import ValidationTracker

    return ValidationTracker(clock=lambda: clock[0])


def _learn(path):
    clock = [0.]
    tracker = _tracker(clock)
    tracker.configure(path, "matching-inputs")
    tracker.observe("metadata", "atm", 0, 6, unit="files")
    clock[0] = 12.
    tracker.observe("transform", "atm", 0, 4, unit="times", task="UT")
    clock[0] = 20.
    tracker.observe("cache")
    clock[0] = 24.
    tracker.observe("report")
    clock[0] = 25.
    tracker.finish(success=True)


def test_step_eta_uses_completed_work_and_resets_at_boundaries():
    clock = [0.]
    tracker = _tracker(clock)
    tracker.observe("metadata", "atm", 0, 6, unit="files")
    assert tracker.snapshot()["step_eta"] is None
    clock[0] = 4.
    tracker.observe("metadata", "atm", 2, 6, unit="files")
    snapshot = tracker.snapshot()
    assert snapshot["step_eta"] == 8
    assert snapshot["overall_eta"] is None
    clock[0] = 5.
    tracker.observe("transform", "atm", 0, 96, unit="times", task="UT")
    assert tracker.snapshot()["step_eta"] is None
    assert tracker.snapshot()["completed"] == 0


def test_overall_eta_accounts_for_every_remaining_matched_step(tmp_path):
    path = tmp_path / "timing.json"
    _learn(path)
    clock = [100.]
    tracker = _tracker(clock)
    tracker.configure(path, "matching-inputs")
    tracker.observe("metadata", "atm", 0, 6, unit="files")
    clock[0] = 104.
    tracker.observe("metadata", "atm", 2, 6, unit="files")
    snapshot = tracker.snapshot()
    assert snapshot["step_eta"] == 8
    assert snapshot["overall_eta"] == 21  # metadata 8 + UT 8 + cache 4 + report 1
    clock[0] = 112.
    tracker.observe("transform", "atm", 0, 4, unit="times", task="UT")
    assert tracker.snapshot()["overall_eta"] == 13
    clock[0] = 120.
    tracker.observe("cache")
    assert tracker.snapshot()["step_eta"] == 4
    assert tracker.snapshot()["overall_eta"] == 5


@pytest.mark.parametrize("change", ["fingerprint", "unexpected-step"])
def test_changed_work_cannot_borrow_a_previous_overall_estimate(tmp_path, change):
    path = tmp_path / "timing.json"
    _learn(path)
    clock = [100.]
    tracker = _tracker(clock)
    tracker.configure(path, "different-inputs" if change == "fingerprint" else "matching-inputs")
    tracker.observe("metadata", "atm", 0, 6, unit="files")
    clock[0] = 104.
    tracker.observe("metadata", "atm", 2, 6, unit="files")
    if change == "unexpected-step":
        tracker.observe("tracker", "atm")
    assert tracker.snapshot()["overall_eta"] is None


def test_detail_updates_do_not_fabricate_completed_work_or_refresh_stale_estimates():
    from frameit.utils.validation_progress import validation_detail, validation_observer

    clock = [0.]
    tracker = _tracker(clock)
    tracker.observe("metadata", "atm", 0, 100, unit="files")
    clock[0] = 2.
    tracker.observe("metadata", "atm", 2, 100, unit="files")
    with validation_observer(tracker.observe):
        clock[0] = 40.
        validation_detail("Waiting for the current file")
    snapshot = tracker.snapshot()
    assert snapshot["detail"] == "Waiting for the current file"
    assert snapshot["last_progress"] == 2.
    assert snapshot["step_eta"] is None and snapshot["overall_eta"] is None
    assert snapshot["stale"]
    assert snapshot["completed"] == 2
    clock[0] = 41.
    tracker.observe("metadata", "atm", 3, 100, unit="files")
    assert not tracker.snapshot()["stale"]
    assert tracker.snapshot()["step_eta"] is not None


def test_expired_prediction_does_not_count_down_to_zero_while_work_is_unfinished():
    clock = [0.]
    tracker = _tracker(clock)
    tracker.observe("metadata", "atm", 0, 3, unit="files")
    clock[0] = 2.
    tracker.observe("metadata", "atm", 2, 3, unit="files")
    clock[0] = 4.
    snapshot = tracker.snapshot()
    assert snapshot["step_eta"] is None and snapshot["stale"]
    assert snapshot["completed"] == 2


def test_failed_validation_does_not_replace_successful_timings(tmp_path):
    path = tmp_path / "timing.json"
    _learn(path)
    before = path.read_bytes()
    tracker = _tracker([0.])
    tracker.configure(path, "matching-inputs")
    tracker.observe("metadata", "atm", 0, 6, unit="files")
    tracker.finish(success=False)
    assert path.read_bytes() == before


def test_finishing_a_step_cannot_make_unfinished_global_work_count_down_to_zero(tmp_path):
    from frameit.utils.validation_progress import remaining_estimates

    path = tmp_path / "timing.json"
    _learn(path)
    clock = [100.]
    tracker = _tracker(clock)
    tracker.configure(path, "matching-inputs")
    tracker.observe("metadata", "atm", 0, 6, unit="files")
    clock[0] = 112.
    tracker.observe("metadata", "atm", 6, 6, unit="files")
    snapshot = tracker.snapshot()
    assert snapshot["overall_eta"] == 13
    step, overall, stale = remaining_estimates(snapshot, 126.)
    assert overall is None and stale


@pytest.mark.parametrize("broken", ["json", "oversized", "nonfinite", "negative", "directory"])
def test_untrusted_or_unavailable_history_is_only_a_missing_estimate(tmp_path, broken):
    path = tmp_path / "timing.json"
    _learn(path)
    if broken == "json":
        path.write_text("{")
    elif broken == "oversized":
        path.write_bytes(b" " * (1024 * 1024 + 1))
    elif broken in {"negative", "nonfinite"}:
        value = json.loads(path.read_text())
        value["steps"][0]["seconds"] = -1 if broken == "negative" else float("nan")
        path.write_text(json.dumps(value))
    else:
        path.unlink()
        path.mkdir()
    tracker = _tracker([0.])
    tracker.configure(path, "matching-inputs")
    tracker.observe("metadata", "atm", 0, 6, unit="files")
    assert tracker.snapshot()["overall_eta"] is None
    tracker.finish(success=True)  # A failed timing write must not become a validation error.


def test_timing_history_does_not_follow_file_or_directory_symlinks(tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    external = outside / "timing.json"
    _learn(external)
    before = external.read_bytes()
    for path in (tmp_path / "linked.json", tmp_path / "linked-directory" / "timing.json"):
        if path.name == "linked.json":
            path.symlink_to(external)
        else:
            path.parent.symlink_to(outside, target_is_directory=True)
        tracker = _tracker([0.])
        tracker.configure(path, "matching-inputs")
        tracker.observe("metadata", "atm", 0, 6, unit="files")
        assert tracker.snapshot()["overall_eta"] is None
        tracker.finish(success=True)
        assert external.read_bytes() == before
        assert path.is_symlink() if path.name == "linked.json" else path.parent.is_symlink()


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="requires POSIX named pipes")
def test_nonregular_timing_history_cannot_block_validation(tmp_path):
    path = tmp_path / "timing.json"
    os.mkfifo(path)
    result = subprocess.run([sys.executable, "-c", """
import sys
from pathlib import Path
from frameit.utils.validation_progress import ValidationTracker
tracker = ValidationTracker()
tracker.configure(Path(sys.argv[1]), "identity")
print("history unavailable")
""", str(path)], capture_output=True, text=True, timeout=3, check=True)
    assert result.stdout.strip() == "history unavailable"


def test_items_report_only_consumed_work_and_propagate_cancellation():
    from frameit.utils.validation_progress import validation_items, validation_observer

    events = []
    with validation_observer(lambda *args, **kwargs: events.append((args, kwargs))):
        iterator = validation_items("transform", ["UT", "VT"], source="atm", unit="fields")
        assert next(iterator) == "UT"
        assert events[-1][0][2:4] == (0, 2)
        assert next(iterator) == "VT"
        assert any(args[2:4] == (1, 2) for args, _ in events)
        with pytest.raises(StopIteration):
            next(iterator)
        assert events[-1][0][2:4] == (2, 2)

    def cancelled(*args, **kwargs):
        raise CancelledError

    with validation_observer(cancelled), pytest.raises(CancelledError):
        next(validation_items("transform", ["UT"], unit="fields"))


def test_disabled_or_broken_progress_does_not_touch_the_input_values():
    from frameit.utils.validation_progress import validation_items, validation_observer

    class LazyValue:
        def __str__(self):
            raise AssertionError("disabled observation inspected a value")

    value = LazyValue()
    assert list(validation_items("metadata", [value], unit="fields")) == [value]

    def broken(*args, **kwargs):
        raise OSError("closed progress channel")

    with validation_observer(broken):
        assert list(validation_items("metadata", ["UT"], unit="fields")) == ["UT"]


def _native_request(tmp_path):
    from frameit.testing.numerical.test_grid_representations import native_scene

    for hour in range(4):
        native_scene(hour).to_netcdf(tmp_path / f"native-{hour}.nc", engine="h5netcdf")
    return {
        "schema_version": 3,
        "sources": {"atm": {
            "model": "mesonh", "files": str(tmp_path / "native-*.nc"),
            "variables": {"2d": ["MSLP"], "3d": ["UT", "VT", "THT"],
                          "levels": {"domain": "physical"}},
            "wind_pairs": [{"u": "UT", "v": "VT", "basis": "grid",
                            "rotation": {"method": "geolocation"}}],
            "transforms": [{"fields": ["UT", "VT"], "sampling": "mass", "basis": "earth"}],
        }},
        "region": {"tracker": {"method": "mvc", "radius_km": 90.},
                   "width_km": {"x": 400., "y": 400.}},
        "products": {"model_grid": True, "track": True},
        "output": {"directory": str(tmp_path / "output")},
        "resources": {"cpus": 1, "scheduler": "synchronous", "native_threads": 1},
    }


def test_full_validation_observes_post_scan_work_and_learns_without_payload_reads(
        tmp_path, monkeypatch):
    from xarray.backends.h5netcdf_ import H5NetCDFArrayWrapper

    from frameit.core.preflight import collect_preflight
    from frameit.report_check import collect_projection

    request = _native_request(tmp_path)
    original = H5NetCDFArrayWrapper.__getitem__
    reads = []

    def checked(array, key):
        if array.variable_name in {"MSLP", "UT", "VT", "THT", "WT", "ZS"}:
            reads.append(array.variable_name)
        return original(array, key)

    monkeypatch.setattr(H5NetCDFArrayWrapper, "__getitem__", checked)
    for attempt in range(2):
        events = []
        report = collect_projection(
            lambda **kwargs: collect_preflight(request, **kwargs),
            lambda *event, events=events: events.append(event), lambda: False, detailed=True)
        assert report["status"] == "ok", report["errors"]
        phases = {event[0] for event in events}
        assert {
            "freshness", "dependencies", "discovery", "metadata", "selection",
            "catalogue", "field_metadata", "tracker", "fields", "transform",
            "time", "geometry", "outputs", "resources", "memory",
            "cache_write", "cache_verify", "cache_publish", "report",
        } <= phases
        transforms = [event for event in events if event[0] == "transform"]
        assert {event[5]["task"] for event in transforms} == {"model_grid:UT", "model_grid:VT"}
        assert sum(event[2:4] == (4, 4) for event in transforms) == 2
        assert all(event[5]["unit"] == "times" for event in transforms)
        assert any(event[0] == "tracker" and event[2:4] == (4, 4) for event in events)
        estimates = [event[5]["overall_eta"] for event in events]
        assert any(value is not None for value in estimates) if attempt else all(
            value is None for value in estimates)
    assert not reads
    assert len(list((tmp_path / "output/preflight").glob("*.timing.json"))) == 1
    assert not (tmp_path / "output/run-status.yaml").exists()


def test_cancellation_inside_wind_checks_revokes_plan_but_preserves_timing(tmp_path):
    from frameit.core.preflight import collect_preflight
    from frameit.report_check import collect_projection
    from frameit.utils.validation_progress import validation_observer

    request = _native_request(tmp_path)
    collect_projection(lambda **kwargs: collect_preflight(request, **kwargs),
                       lambda *event: None, lambda: False, detailed=True)
    timing, = (tmp_path / "output/preflight").glob("*.timing.json")
    before = timing.read_bytes()

    def cancelled(stage, source, completed, total, **kwargs):
        if stage == "transform" and completed == 1:
            raise CancelledError

    with validation_observer(cancelled), pytest.raises(CancelledError):
        collect_preflight(request)
    assert timing.read_bytes() == before
    assert not list((tmp_path / "output/preflight").glob("*.npz"))
