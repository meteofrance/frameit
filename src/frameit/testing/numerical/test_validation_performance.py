"""Operation-count regressions; no wall-clock thresholds or scientific shortcuts."""

import hashlib
import json
from pathlib import Path

import pytest


@pytest.mark.parametrize("stage", ["reader_resources", "implementation"])
def test_bulk_details_do_not_bypass_progress_throttling(monkeypatch, stage):
    from frameit import report_check
    from frameit.core.reports import PreflightResult
    from frameit.utils.validation_progress import validation_items

    monkeypatch.setattr(report_check, "monotonic", lambda: 10.)
    events = []

    def collect(*, progress):
        for _ in validation_items(stage, range(1000), unit="entries"):
            pass
        progress("metadata", "atm", 0, 1)
        return PreflightResult("validate")

    report = report_check.collect_projection(
        collect, lambda *event: events.append(event), lambda: False, detailed=True)
    assert report["status"] == "ok"
    bulk = [event for event in events if event[0] == stage]
    assert bulk[-1][2:4] == (1000, 1000)
    assert bulk[-1][5]["detail"] == "999"
    assert len(bulk) <= 4
    assert any(event[0] == "metadata" for event in events)


def test_resource_inventory_resolves_shared_parents_once(tmp_path, monkeypatch):
    from frameit.core import preflight_cache as store

    for index in range(20):
        (tmp_path / f"field{index}.def").write_text(str(index))
    (tmp_path / "linked.def").symlink_to(tmp_path / "field0.def")
    digest = hashlib.sha256()
    for path in sorted(tmp_path.rglob("*")):
        digest.update(json.dumps(store._file_identity(path), sort_keys=True).encode())
    expected = {"root": str(tmp_path.resolve()), "files": 21,
                "metadata_sha256": digest.hexdigest()}
    original = Path.resolve
    resolved = []

    def observe(path, *args, **kwargs):
        resolved.append(path)
        return original(path, *args, **kwargs)

    monkeypatch.setattr(Path, "resolve", observe)
    assert store._resource_identity(tmp_path) == expected
    assert len(resolved) <= 5
    (tmp_path / "field1.def").write_text("changed")
    assert store._resource_identity(tmp_path) != expected


def test_changed_resource_directory_does_not_grant_cache_identity(tmp_path, monkeypatch):
    from frameit.core import preflight_cache as store

    roots = [tmp_path / name for name in ("first", "second")]
    for root in roots:
        root.mkdir()
        (root / "one.def").write_text("definition")
    selected = tmp_path / "selected"
    selected.symlink_to(roots[0], target_is_directory=True)
    original = store._file_identity

    def retarget(path, **kwargs):
        result = original(path, **kwargs)
        selected.unlink()
        selected.symlink_to(roots[1], target_is_directory=True)
        return result

    monkeypatch.setattr(store, "_file_identity", retarget)
    with pytest.raises(ValueError, match="changed"):
        store._resource_identity(selected)


def test_duplicate_reader_resources_are_reused_only_inside_one_fingerprint(tmp_path, monkeypatch):
    ec = pytest.importorskip("eccodes")
    from frameit.core import preflight_cache as store
    from frameit.testing.numerical.test_inspect_metadata import v3_config
    from frameit.testing.numerical.test_v3_grib_reads import write_messages

    definitions = tmp_path / "definitions"
    definitions.mkdir()
    definition = definitions / "one.def"
    definition.write_text("first")
    monkeypatch.setenv("ECCODES_DEFINITION_PATH", str(definitions))
    monkeypatch.setattr(ec, "codes_definition_path", lambda: str(definitions))
    path = write_messages(tmp_path / "input.grib", [{"hour": 1}])
    conf = v3_config(tmp_path, [path], model="arome", variables={"3d": ["u"]})
    original = store._resource_identity
    calls = []

    def observe(path):
        if Path(path) == definitions:
            calls.append(path)
        return original(path)

    monkeypatch.setattr(store, "_resource_identity", observe)
    before = store._runtime_identity(conf)
    assert len(calls) == 1
    definition.write_text("changed")
    after = store._runtime_identity(conf)
    assert len(calls) == 2
    assert before != after


def test_implementation_identity_does_not_walk_excluded_test_data(tmp_path, monkeypatch):
    from frameit.core import preflight_cache as store
    from frameit.utils.validation_progress import validation_observer

    root = tmp_path / "frameit"
    files = {"core/preflight_cache.py": b"pass\n",
             "presets/model.yaml": b"model: arome\n", "catalogue.json": b"{}"}
    for name, value in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(value)
    for excluded in ("testing", "__pycache__"):
        directory = root / excluded
        directory.mkdir()
        (directory / "unused.py").write_text("not implementation")
    digest = hashlib.sha256()
    for name, value in sorted(files.items()):
        digest.update(name.encode())
        digest.update(value)
    monkeypatch.setattr(store, "__file__", str(root / "core/preflight_cache.py"))
    details = []
    with validation_observer(lambda stage, *args, **kwargs: details.append(kwargs.get("detail"))):
        assert store._implementation_digest() == digest.hexdigest()
    assert "unused.py" not in details
