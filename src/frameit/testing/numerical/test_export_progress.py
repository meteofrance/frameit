"""Export observations are scoped scheduler batches, not product publications."""

from __future__ import annotations

import logging
import warnings
from pickle import UnpicklingError

import pytest


def test_observer_reports_actual_dask_batches_without_publishing():
    import dask
    from dask import delayed

    from frameit.utils.export_progress import export_sender, observe_product, publication_stage

    events = []
    key = ("weather", "model_grid")
    with export_sender(events.append), observe_product(key):
        for offset in (0, 10):
            values = [delayed(lambda value: value + 1)(offset + number) for number in range(4)]
            assert dask.compute(*values, scheduler="synchronous") == tuple(
                offset + number + 1 for number in range(4))
        publication_stage("publishing")
    assert {event.key for event in events} == {key}
    batches = [event for event in events if event.state == "computing"]
    assert {event.batch for event in batches} == {1, 2}
    assert all(0 <= event.completed <= event.total for event in batches)
    assert any(event.completed == event.total > 0 for event in batches)
    assert events[0].state == "started"
    assert any(event.state == "publishing" for event in events)
    assert not any(event.state == "published" for event in events)


def test_product_event_batches_never_regress_retained_publications():
    from frameit.utils.export_progress import ExportEvent
    from frameit.utils.logging import _QuietProgress

    clock = [0.]
    progress = _QuietProgress(logging.Logger("writer"), clock=lambda: clock[0])
    key = ("weather", "model_grid")
    product = {"source": key[0], "product": key[1], "path": "products/weather.nc"}
    progress.set_products([product])

    def row():
        return progress.snapshot()["products"][0]

    assert row()["state"] == "queued" and progress.snapshot()["published"] == 0
    progress.product_event(ExportEvent(key, "computing", 0., 1, 0, 10))
    clock[0] = 4.
    progress.product_event(ExportEvent(key, "computing", 4., 1, 2, 10))
    assert row()["measurement"].eta(clock[0]) == 16
    clock[0] = 5.
    progress.product_event(ExportEvent(key, "computing", 5., 2, 0, 6))
    assert row()["measurement"].eta(clock[0]) is None
    progress.product_event(ExportEvent(key, "computing", 4.5, 1, 8, 10))
    assert row()["batch"] == 2 and row()["measurement"].completed == 0
    progress.product_published({"source": key[0], "role": key[1], "size_bytes": 123})
    progress.product_event(ExportEvent(key, "failed", 6., 2))
    assert row()["state"] == "published" and row()["size_bytes"] == 123


def test_worker_observations_are_best_effort_when_sink_is_unavailable():
    from frameit.utils.export_progress import export_sender, observe_product, publication_stage

    def broken(_event):
        raise OSError("observation sink unavailable")

    with export_sender(broken), observe_product((None, "track")):
        publication_stage("publishing")


def test_broken_observation_queue_does_not_replace_writer_error(monkeypatch):
    import multiprocessing
    from types import SimpleNamespace

    from frameit.utils.run_progress import QuietProgress

    closed = []

    def corrupted():
        raise UnpicklingError("broken observation")

    queue = SimpleNamespace(get_nowait=corrupted, close=lambda: closed.append(True),
                            join_thread=lambda: None)
    monkeypatch.setattr(multiprocessing, "get_context",
                        lambda _: SimpleNamespace(Queue=lambda **kwargs: queue))
    progress = QuietProgress(logging.Logger("telemetry"))
    with pytest.raises(OSError, match="writer sentinel"):
        with progress.worker_queue():
            raise OSError("writer sentinel")
    assert progress._queue is None and closed


def _logged_values(values):
    logger = logging.getLogger("frameit.test_worker")
    logger.debug("worker debug sentinel")
    logger.warning("worker warning sentinel")
    warnings.warn("worker runtime warning", RuntimeWarning, stacklevel=1)
    warnings.warn("The default value of join will change from outer to exact",
                  FutureWarning, stacklevel=1)
    try:
        raise ValueError("worker traceback sentinel")
    except ValueError:
        logger.exception("worker recovered sentinel")
    return values


@pytest.mark.parametrize("level", ["DEBUG", "WARNING"])
def test_spawned_writers_keep_admitted_records_and_deduplicate_console(
        tmp_path, monkeypatch, capsys, level):
    import dask.array as da
    from dask import delayed

    from frameit.core.execution import ExecutionOptions, execute_simulation
    from frameit.core.runner import FrameitRunner
    from frameit.testing.numerical.test_v3_run_state import two_sources
    from frameit.utils.run_logging import RunJournal

    original = FrameitRunner.run

    def run(runner, **kwargs):
        result = original(runner, **kwargs)
        for dataset, name in ((runner.field_products[("weather", "model_grid")],
                               "instructional_scalar"),
                              (runner.field_products[("water", "model_grid")], "sea_scalar")):
            field = dataset[name]
            field.data = da.from_delayed(delayed(_logged_values)(field.data),
                                         shape=field.shape, dtype=field.dtype)
        return result

    monkeypatch.setattr(FrameitRunner, "run", run)
    conf = two_sources(tmp_path, "netcdf", False)
    options = ExecutionOptions.from_config(conf, log_level=level)
    with RunJournal(level, plain=True) as journal:
        result = execute_simulation(conf, options, journal=journal)
        assert result.ok
    text = journal.path.read_text()
    err = capsys.readouterr().err
    assert text.count("worker warning sentinel") == 2
    assert err.count("worker warning sentinel") == 1
    assert journal.warnings["worker warning sentinel"] == 2
    assert ("worker debug sentinel" in text) == (level == "DEBUG")
    assert ("The default value of join will change" in text) == (level == "DEBUG")
    assert "RuntimeWarning: worker runtime warning" in text
    assert "Traceback" in text and "worker traceback sentinel" in text
    assert "Traceback (most recent call last)" not in err


@pytest.mark.parametrize("synchronous", [True, False], ids=["sync", "spawn"])
@pytest.mark.parametrize("fmt", ["netcdf", "zarr"])
def test_real_writers_send_batches_and_keep_recorded_sizes(
        tmp_path, monkeypatch, synchronous, fmt):
    from frameit.core.execution import execute_simulation
    from frameit.testing.numerical.test_v3_run_state import record, two_sources
    from frameit.utils.run_logging import RunJournal
    from frameit.utils.run_progress import QuietProgress

    events = []
    original = QuietProgress._apply_product_event

    def observe(self, event):
        events.append(event)
        original(self, event)

    monkeypatch.setattr(QuietProgress, "_apply_product_event", observe)
    conf = two_sources(tmp_path, fmt, synchronous)
    with RunJournal("INFO", plain=True) as journal:
        result = execute_simulation(conf, journal=journal)
        snapshot = journal.progress_snapshot
    assert result.ok
    assert any(event.state == "computing" and event.total > 0 for event in events)
    assert {event.key for event in events} == {("weather", "model_grid"), ("water", "model_grid")}
    rows = snapshot["products"]
    assert len(rows) == 2 and all(row["state"] == "published" for row in rows)
    saved = record(conf.output_dir, "run-status.yaml")["products"]
    assert {row["size_bytes"] for row in rows} == {item["size_bytes"] for item in saved}
