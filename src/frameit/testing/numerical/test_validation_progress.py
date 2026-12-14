"""Observed work, not animation, determines validation estimates."""

import json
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
