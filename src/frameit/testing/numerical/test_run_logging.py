"""Execution presentation observes existing work and never owns scientific data."""

from __future__ import annotations

import errno
import logging
import re
import sys
import tempfile
from pathlib import Path

import pytest
import yaml

from frameit.testing.documentation_example import create_first_run_input
from frameit.testing.numerical.test_v3_cli import case, invoke


def test_complete_journal_transfers_early_records(tmp_path, monkeypatch, capsys):
    from frameit.io import loader

    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    create_first_run_input(tmp_path / "input.nc")
    config, _ = case(tmp_path)
    original = loader._apply_model_presets
    root = tmp_path / "out"
    logger = logging.getLogger("frameit")
    previous = logger.handlers[:], logger.level, logger.propagate

    def presets(*args, **kwargs):
        logger.info("early configuration sentinel")
        assert not root.exists()
        return original(*args, **kwargs)

    monkeypatch.setattr(loader, "_apply_model_presets", presets)
    code, out, err = invoke(capsys, "run", config, "--plain")
    assert code == 0 and out.startswith("Run state: completed")
    logs = list((root / "logs").glob("*.log"))
    assert len(logs) == 1 and str(logs[0]) in out + err
    text = logs[0].read_text()
    assert "early configuration sentinel" in text and "Run complete" in text
    assert text.index("early configuration sentinel") < text.index("Run complete")
    assert re.search(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d[+-]\d\d:\d\d", text)
    assert not list(tmp_path.glob("frameit-run-*.log"))
    assert "Product | Size | Status" in out and "weather / model grid" in out
    assert "Final run report:" in text
    assert (logger.handlers, logger.level, logger.propagate) == previous


def test_early_failure_reports_existing_temporary_log(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    code, out, err = invoke(capsys, "run", tmp_path / "absent.yaml", "--plain")
    assert code == 1 and not out
    match = re.search(r"Full error log: (.+\.log)", err)
    assert match and "Traceback (most recent call last)" not in err
    path = Path(match[1])
    assert path.is_file() and path.parent == tmp_path
    text = path.read_text()
    assert "absent.yaml" in text and "Traceback (most recent call last)" in text
    assert "Troubleshooting:" in err
    assert not (tmp_path / "out").exists()


def test_journal_refuses_log_directory_symlink(tmp_path, monkeypatch):
    from frameit.utils.run_logging import RunJournal

    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    root = tmp_path / "run"
    outside = tmp_path / "outside"
    root.mkdir()
    outside.mkdir()
    (root / "logs").symlink_to(outside, target_is_directory=True)
    with pytest.raises(ValueError, match="symlink"):
        with RunJournal("INFO", plain=True) as journal:
            early = journal.path
            journal.attach_output(root, "test")
    assert early.is_file() and journal.path == early
    assert not list(outside.iterdir())


def test_console_deduplicates_warnings_but_journal_keeps_all(tmp_path, monkeypatch, capsys):
    from frameit.utils.run_logging import RunJournal

    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    logger = logging.getLogger("frameit")
    with RunJournal("INFO", plain=True) as journal:
        logger.warning("[W1306] repeated sentinel")
        logger.warning("[W1306] repeated sentinel")
        logger.warning("another warning")
    captured = capsys.readouterr()
    assert captured.err.count("[W1306] repeated sentinel") == 1
    assert journal.path.read_text().count("[W1306] repeated sentinel") == 2
    assert "another warning" in captured.err


@pytest.mark.parametrize("plain", [True, False])
def test_final_warning_summary_does_not_repeat_console_warning_text(
        tmp_path, monkeypatch, capsys, plain):
    from frameit.utils import run_logging

    monkeypatch.setattr(run_logging, "use_rich_terminal", lambda *, plain: not plain)
    plan_warning = "[W1201] plan sentinel"
    runtime_warning = "[W1306] runtime sentinel"
    with run_logging.RunJournal("INFO", plain=plain, interactive=True) as journal:
        journal.note_warnings([plan_warning])
        journal.logger.warning(runtime_warning)
        journal.logger.warning(runtime_warning)
        journal.present_summary({"state": "completed", "products": [],
                                 "warnings": [plan_warning]}, root=tmp_path)
    captured = capsys.readouterr()
    console = captured.out + captured.err
    assert console.count(plan_warning) == 1
    assert console.count(runtime_warning) == 1
    assert "W1306" in console and ("occurrences: 2" in console or "2 occurrences" in console)
    if plain:
        assert plan_warning in captured.out
    assert journal.warnings[runtime_warning] == 2


def test_run_plain_auto_and_override(monkeypatch):
    from frameit.cli import _build_parser
    from frameit.utils.run_logging import use_rich_terminal

    monkeypatch.setenv("TERM", "xterm-256color")
    monkeypatch.setenv("SLURM_JOB_ID", "1234")
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        monkeypatch.setattr(stream, "isatty", lambda: True)
    assert use_rich_terminal()
    assert not use_rich_terminal(plain=True)
    monkeypatch.setattr(sys.stderr, "isatty", lambda: False)
    assert not use_rich_terminal()
    assert _build_parser().parse_args(["run", "--plain"]).plain


def test_owned_writer_failure_points_to_full_trace_and_unpublished_product(
        tmp_path, monkeypatch, capsys):
    from frameit.io import netcdf_export

    create_first_run_input(tmp_path / "input.nc")
    config, _ = case(tmp_path)

    def fail(*args):
        raise OSError(errno.ENOSPC, "writer sentinel")

    monkeypatch.setattr(netcdf_export, "_write_product", fail)
    code, out, err = invoke(capsys, "run", config, "--plain")
    assert code == 1 and out.startswith("Run state: failed")
    assert "weather / model grid" in err and "E1810" in err
    assert "Traceback (most recent call last)" not in err
    path = Path(re.search(r"Full error log: (.+\.log)", err)[1])
    assert path.parent == tmp_path / "out" / "logs"
    assert "Traceback (most recent call last)" in path.read_text()
    assert "writer sentinel" in path.read_text()
    assert "weather / model grid | - | failed" in out


@pytest.mark.parametrize("destination", ["file", "symlink", "open-failure"])
def test_invalid_log_directory_preserves_previous_attempt(
        tmp_path, capsys, monkeypatch, destination):
    create_first_run_input(tmp_path / "input.nc")
    config, _ = case(tmp_path)
    root = tmp_path / "out"
    root.mkdir()
    status = root / "run-status.yaml"
    previous = b"schema_version: 1\nstate: completed\nstarted_at: '2000-01-01'\nproducts: []\n"
    status.write_bytes(previous)
    if destination == "file":
        (root / "logs").write_bytes(b"unrelated")
    elif destination == "symlink":
        outside = tmp_path / "outside"
        outside.mkdir()
        (root / "logs").symlink_to(outside, target_is_directory=True)
    else:
        def fail(*args, **kwargs):
            raise OSError(errno.ENOSPC, "log creation sentinel")

        monkeypatch.setattr("frameit.utils.run_logging._exclusive_run_log", fail)

    code, out, err = invoke(capsys, "run", config, "--overwrite", "--plain")
    assert code == 1 and "inventory unavailable" in out.lower()
    assert status.read_bytes() == previous
    assert not (root / "run-request.yaml").exists()
    assert not (root / "run-provenance.yaml").exists()
    assert not (root / ".frameit-run.lock").exists()
    path = Path(re.search(r"Full error log: (.+\.log)", err)[1])
    assert not path.is_relative_to(root) and "Traceback" in path.read_text()


@pytest.mark.parametrize("installed", [False, True])
def test_interrupted_journal_transfer_retains_early_trace(tmp_path, monkeypatch, installed):
    from frameit.utils.run_logging import RunJournal

    root = tmp_path / "run"
    with pytest.raises(KeyboardInterrupt, match="transfer sentinel"):
        with RunJournal("INFO", plain=True) as journal:
            early = journal.path
            journal.logger.info("early sentinel")
            original = journal.logger.addHandler

            def interrupted(handler):
                if isinstance(handler, logging.FileHandler):
                    if installed:
                        original(handler)
                    raise KeyboardInterrupt("transfer sentinel")
                original(handler)

            monkeypatch.setattr(journal.logger, "addHandler", interrupted)
            journal.attach_output(root, "test")
    assert journal.path == early and early.is_file()
    text = early.read_text()
    assert "early sentinel" in text and "transfer sentinel" in text and "Traceback" in text
    assert not list((root / "logs").glob("*.log"))


@pytest.mark.parametrize("broken", ["close", "display"])
def test_journal_cleanup_preserves_primary_error_and_caller_state(tmp_path, monkeypatch, broken):
    import warnings

    from frameit.utils.run_logging import RunJournal

    logger = logging.getLogger("frameit")
    previous = logger.handlers[:], logger.level, logger.propagate, warnings.showwarning

    def fail():
        raise OSError("presentation cleanup sentinel")

    try:
        with pytest.raises(ValueError, match="primary sentinel"):
            with RunJournal("INFO", plain=True) as journal:
                journal.attach_output(tmp_path, "test")
                if broken == "close":
                    monkeypatch.setattr(journal._file_handler, "close", fail)
                else:
                    monkeypatch.setattr(journal, "stop_live", fail)
                raise ValueError("primary sentinel")
        assert (logger.handlers, logger.level, logger.propagate, warnings.showwarning) == previous
        assert "Traceback" in journal.path.read_text()
    finally:
        monkeypatch.undo()
        for handler in logger.handlers:
            if handler not in previous[0]:
                handler.close()
        logger.handlers[:], logger.level, logger.propagate, warnings.showwarning = previous


def test_journal_keeps_escaped_filesystem_names_before_and_after_transfer(tmp_path, capsys):
    from frameit.utils.run_logging import RunJournal

    name = "source-\udcff.nc"
    with pytest.raises(ValueError):
        with RunJournal("INFO", plain=True) as journal:
            journal.logger.warning("Early source: %s", name)
            journal.attach_output(tmp_path, "test")
            raise ValueError(f"Cannot read {name}")
    text = journal.path.read_text()
    assert "Early source: source-\\udcff.nc" in text
    assert "Cannot read source-\\udcff.nc" in text and "Traceback" in text
    assert "--- Logging error ---" not in capsys.readouterr().err


def test_journal_write_failure_has_concise_notice(monkeypatch, capsys):
    from frameit.utils.run_logging import RunJournal

    with RunJournal("INFO", plain=True) as journal:
        def full(_message):
            raise OSError(errno.ENOSPC, "journal full")

        monkeypatch.setattr(journal._temporary, "write", full)
        journal.logger.info("record sentinel")
    err = capsys.readouterr().err
    assert "journal may be incomplete" in err.lower()
    assert "--- Logging error ---" not in err


def test_rich_final_report_failure_falls_back_after_success(tmp_path, monkeypatch, capsys):
    from frameit.utils import run_logging

    create_first_run_input(tmp_path / "input.nc")
    config, _ = case(tmp_path)
    monkeypatch.setattr(run_logging, "use_rich_terminal", lambda **kwargs: True)

    def fail(*args, **kwargs):
        raise OSError("summary rendering sentinel")

    monkeypatch.setattr(run_logging, "render_summary", fail)
    code, out, err = invoke(capsys, "run", config, "--no-export")
    assert code == 0 and out.startswith("Run state: completed")
    assert "RUN ERROR" not in err
    status = yaml.safe_load((tmp_path / "out" / "run-status.yaml").read_text())
    assert status["state"] == "completed"


def test_graph_preparation_failure_reports_selected_unpublished_products(
        tmp_path, monkeypatch, capsys):
    from frameit.core.runner import FrameitRunner

    create_first_run_input(tmp_path / "input.nc")
    config, _ = case(tmp_path)

    def fail(*args, **kwargs):
        raise ValueError("graph preparation sentinel")

    monkeypatch.setattr(FrameitRunner, "run", fail)
    code, out, _ = invoke(capsys, "run", config, "--plain")
    assert code == 1 and "weather / model grid | - | not published" in out


def test_cleanup_failure_keeps_last_observed_cleanup_context(tmp_path, monkeypatch, capsys):
    from frameit.core.runner import FrameitRunner

    create_first_run_input(tmp_path / "input.nc")
    config, _ = case(tmp_path)
    original = FrameitRunner.close

    def fail(self):
        original(self)
        raise OSError("cleanup sentinel")

    monkeypatch.setattr(FrameitRunner, "close", fail)
    code, _, err = invoke(capsys, "run", config, "--plain")
    assert code == 1
    assert "Last observed operation: cleanup" in err
