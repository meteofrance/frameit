"""A representative file is evidence, never batch execution clearance."""

import asyncio
import json

import pytest
import yaml

from frameit.core.preflight import collect_preflight
from frameit.core.reports import load_saved_report, project_report, render_report, serialize_report
from frameit.testing.numerical.test_inspect_metadata import (
    guard_netcdf_payloads,
    v3_config,
    v3_scene,
)


def request(tmp_path, *, broken=False):
    paths = [tmp_path / f"part{hour}.nc" for hour in range(2)]
    for hour, path in enumerate(paths):
        if broken and hour:
            path.write_bytes(b"not NetCDF")
        else:
            v3_scene(hours=(hour,), model="AROME").to_netcdf(path, engine="h5netcdf")
    conf = v3_config(tmp_path, paths, model="arome")
    return conf, paths


@pytest.mark.parametrize("broken", [False, True])
def test_sample_validation_opens_one_file_without_batch_clearance(tmp_path, monkeypatch, broken):
    import xarray as xr

    conf, paths = request(tmp_path, broken=broken)
    opened = []
    original = xr.open_dataset

    def observe(path, *args, **kwargs):
        opened.append(str(path))
        return original(path, *args, **kwargs)

    monkeypatch.setattr(xr, "open_dataset", observe)
    payloads = guard_netcdf_payloads(monkeypatch, {"temperature"})
    result = collect_preflight(conf, sample_only=True)
    assert not result.errors
    assert result.facts["validation_scope"] == {
        "mode": "sample", "inspected_files": 1, "discovered_files": 2}
    source = result.facts["sources"]["weather"]
    assert source["sample"]["path"] == str(paths[0])
    assert [entry["status"] for entry in source["file_inventory"]] == ["inspected", "not_inspected"]
    assert set(opened) == {str(paths[0])}
    assert any(item["status"] == "sample-only" for item in result.deferred_checks)
    assert source.get("field_binding") is None
    assert not list(conf.output_dir.glob("preflight/*.npz"))
    assert not any(name == "temperature" for name, _ in payloads)


def test_sample_report_stays_partial_in_text_saved_report_and_overview(tmp_path):
    from frameit.validate_tui import _overview

    conf, _ = request(tmp_path)
    result = collect_preflight(conf, sample_only=True)
    text = render_report(result)
    assert "SAMPLED" in text
    assert "execution-dependent" not in text
    path = tmp_path / "sample.json"
    path.write_text(serialize_report(result))
    report = load_saved_report(path, "validate")
    assert report == project_report(result)
    overview = _overview(report, tmp_path / "request.yaml", False, {}, has_warnings=False)
    assert "Sampled" in overview and "1 of 2" in overview
    assert "not checked" in overview.lower()
    assert "Metadata preflight: metadata and required static support." not in overview


def test_sample_cannot_hide_a_later_invalid_file_from_run(tmp_path):
    from frameit.core.execution import execute_simulation

    conf, _ = request(tmp_path, broken=True)
    result = collect_preflight(conf, sample_only=True)
    assert not result.errors
    with pytest.raises(ValueError):
        execute_simulation(conf)
    assert not list(conf.output_dir.glob("products/*"))


def test_sample_grib_does_not_open_a_later_corrupt_file(tmp_path, monkeypatch):
    from frameit.testing.numerical.test_v3_grib_reads import write_messages

    ec = pytest.importorskip("eccodes")
    first = write_messages(tmp_path / "first.grib", [{"hour": 1}])
    later = tmp_path / "later.grib"
    later.write_bytes(b"GRIB truncated")
    conf = v3_config(tmp_path, [first, later], model="arome", variables={"3d": ["u"]})
    scanned = []
    original = ec.codes_grib_new_from_file

    def observe(stream):
        scanned.append(stream.name)
        return original(stream)

    monkeypatch.setattr(ec, "codes_grib_new_from_file", observe)
    result = collect_preflight(conf, sample_only=True)
    assert not result.errors
    assert set(scanned) == {str(first)}
    assert result.facts["validation_scope"]["discovered_files"] == 2
    assert result.facts["sources"]["weather"]["sample"]["inspected"] == 1


def test_sample_fa_only_inspects_the_first_file(tmp_path, monkeypatch):
    from frameit.io import fa_backend
    from frameit.testing.numerical.test_fa_io import NATIVE, fa_files

    if not NATIVE:
        pytest.skip("optional EPyGrAM FA stack not installed")
    paths = fa_files(tmp_path, hours=(0, 1))
    paths[1].write_bytes(b"not FA")
    conf = v3_config(
        tmp_path, paths, names=("CLSTEMPERATURE",), profile="arome_history",
        field_metadata={"CLSTEMPERATURE": {
            "units": "K", "kind": "continuous", "temporal_kind": "instantaneous"}})
    original = fa_backend.request_fa
    inspected = []

    def observe(request):
        assert request["operation"] == "inspect"
        inspected.append(request["path"])
        return original(request)

    monkeypatch.setattr(fa_backend, "request_fa", observe)
    result = collect_preflight(conf, sample_only=True)
    assert not result.errors
    assert set(inspected) == {str(paths[0])}
    assert result.facts["validation_scope"]["inspected_files"] == 1
    assert result.facts["validation_scope"]["discovered_files"] == 2


def test_sample_does_not_replace_an_existing_complete_plan(tmp_path):
    conf, _ = request(tmp_path)
    complete = collect_preflight(conf)
    assert not complete.errors
    path = next(conf.output_dir.glob("preflight/*.npz"))
    before = path.read_bytes()
    sampled = collect_preflight(conf, sample_only=True)
    assert sampled.facts["validation_scope"]["mode"] == "sample"
    assert path.read_bytes() == before


@pytest.mark.parametrize("failed", [False, True])
@pytest.mark.parametrize("scope", [
    "not a scope", {"mode": "sample"},
    {"mode": "sample", "inspected_files": -1, "discovered_files": 2},
    {"mode": "sample", "inspected_files": 3, "discovered_files": 2},
    {"mode": "sample", "inspected_files": True, "discovered_files": 2},
])
def test_saved_sample_rejects_malformed_scope(tmp_path, failed, scope):
    conf, paths = request(tmp_path)
    if failed:
        paths[0].write_bytes(b"not NetCDF")
    result = project_report(collect_preflight(conf, sample_only=True))
    result["data"]["plan"]["validation_scope"] = scope
    path = tmp_path / "sample.json"
    path.write_text(json.dumps(result))
    with pytest.raises(ValueError):
        load_saved_report(path, "validate")


@pytest.mark.parametrize("saved", [False, True])
def test_terminal_sample_is_not_a_confirmed_plan(tmp_path, saved):
    from frameit.validate_tui import ValidationApp

    conf, _ = request(tmp_path)
    report = project_report(collect_preflight(conf, sample_only=True))
    app = ValidationApp(tmp_path / "request.yaml", None, saved_report=report)
    if not saved:
        from functools import partial

        app = ValidationApp(
            tmp_path / "request.yaml", partial(collect_preflight, conf, sample_only=True))

    async def check():
        async with app.run_test(size=(110, 35)) as pilot:
            await pilot.pause()
            if not saved:
                await app.workers.wait_for_complete()
                await pilot.pause()
            assert not app._plan_confirmed
            assert "Sample metadata checked" in str(app.query_one("#status").render())
            assert "Sampled metadata only" in str(app.query_one("#summary").render())

    asyncio.run(check())


def test_sample_cli_is_explicit_and_exclusive(tmp_path, capsys):
    from frameit.cli import main

    conf, _ = request(tmp_path)
    path = tmp_path / "request.yaml"
    path.write_text(yaml.safe_dump(conf.yaml_config))
    with pytest.raises(SystemExit) as exc:
        main(["validate", str(path), "--sample", "--json"])
    assert exc.value.code == 0
    report = json.loads(capsys.readouterr().out)
    assert report["data"]["plan"]["validation_scope"]["mode"] == "sample"
    with pytest.raises(SystemExit) as exc:
        main(["validate", str(path), "--sample", "--schema-only", "--cli"])
    assert exc.value.code == 2
