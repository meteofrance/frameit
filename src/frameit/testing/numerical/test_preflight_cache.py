"""Prepared metadata reuse; synthetic cases are not scientific qualification."""

import importlib
import io
import json
import os
import subprocess
import sys
import zipfile
from copy import deepcopy
from datetime import date, datetime
from pathlib import Path

import cftime
import dask.array as da
import numpy as np
import pytest
import xarray as xr
from dask import delayed


def codec():
    name = "frameit.core.preflight_codec"
    assert importlib.util.find_spec(name) is not None, "lossless cache codec is missing"
    return importlib.import_module(name)


def round_trip(value):
    stream = io.BytesIO()
    codec().write_archive(stream, value)
    stream.seek(0)
    return codec().read_archive(stream)


def test_archive_round_trip():
    array = np.array([[1., np.nan], [np.inf, -0.]], dtype=">f4")
    calendar = cftime.Datetime360Day(2000, 2, 30, 12, 3, 4, 567890, has_year_zero=True)
    centres = xr.Dataset(
        {"lat": ("time", [-20.]), "lon": ("time", [60.])},
        coords={"time": [calendar]}, attrs={"role": "declared centre"})
    centres.time.encoding["calendar"] = "360_day"
    masked = np.ma.array([1., 2.], mask=[False, True], fill_value=-999.)
    value = {
        ("key", np.datetime64("2026-01-01", "ns")): (array, array),
        "set": {"x", "y"}, "path": Path("relative.nc"), "bytes": b"\x00\xff",
        "date": date(2026, 1, 1), "datetime": datetime(2026, 1, 1, 1, 2, 3, 4),
        "scalar": np.int16(42), "delta": np.timedelta64(3, "ms"),
        "calendar": calendar, "centres": centres, "masked": masked,
        "objects": np.array([calendar, "label", None], dtype=object),
    }
    restored = round_trip(value)
    key = next(iter(restored))
    assert type(key) is tuple and key[1].dtype == np.dtype("datetime64[ns]")
    a, b = restored[key]
    np.testing.assert_array_equal(a, array)
    assert a.dtype == array.dtype and a is b
    assert restored["set"] == {"x", "y"}
    for name in ("path", "bytes", "date", "datetime", "calendar"):
        assert restored[name] == value[name]
        assert type(restored[name]) is type(value[name])
    assert restored["scalar"].dtype == np.dtype("int16")
    assert restored["delta"].dtype == np.dtype("timedelta64[ms]")
    assert restored["calendar"].has_year_zero
    assert restored["centres"].identical(centres)
    assert restored["centres"].time.encoding["calendar"] == "360_day"
    np.testing.assert_array_equal(restored["masked"].mask, [False, True])
    assert restored["masked"].fill_value == -999.
    np.testing.assert_array_equal(restored["objects"], value["objects"])


@pytest.mark.parametrize("kind", ["object", "lazy", "dataset"])
def test_archive_rejects_unsafe_or_lazy_values(kind):
    @delayed
    def forbidden():
        pytest.fail("cache encoding evaluated a lazy payload")

    lazy = da.from_delayed(forbidden(), shape=(1,), dtype="f8")
    value = {"object": object(), "lazy": lazy,
             "dataset": xr.Dataset({"field": ("x", lazy)})}[kind]
    with pytest.raises(ValueError):
        round_trip(value)


def test_archive_rejects_invalid_and_unknown_data():
    with pytest.raises(ValueError):
        codec().read_archive(io.BytesIO(b"not an archive"))
    stream = io.BytesIO()
    codec().write_archive(stream, [1, 2])
    stream.seek(0)
    with zipfile.ZipFile(stream) as archive:
        manifest = json.loads(archive.read("manifest.json"))
    manifest["tree"] = {"tag": "__import__"}
    broken = io.BytesIO()
    with zipfile.ZipFile(broken, "w") as archive:
        archive.writestr("manifest.json", json.dumps(manifest))
    broken.seek(0)
    with pytest.raises(ValueError):
        codec().read_archive(broken)


def test_archive_rejects_oversized_arrays_on_write_and_read(monkeypatch):
    stream = io.BytesIO()
    codec().write_archive(stream, np.arange(10))
    monkeypatch.setattr(codec(), "MAX_BYTES", 16)
    with pytest.raises(ValueError):
        round_trip(np.arange(10))
    stream.seek(0)
    with pytest.raises(ValueError):
        codec().read_archive(stream)


def test_archive_rejects_damaged_array_member():
    stream = io.BytesIO()
    codec().write_archive(stream, np.arange(4))
    stream.seek(0)
    with zipfile.ZipFile(stream) as archive:
        members = {name: archive.read(name) for name in archive.namelist()}
    name = next(name for name in members if name.endswith(".npy"))
    members[name] = members[name][:-1] + bytes([members[name][-1] ^ 1])
    broken = io.BytesIO()
    with zipfile.ZipFile(broken, "w") as archive:
        for name, value in members.items():
            archive.writestr(name, value)
    broken.seek(0)
    with pytest.raises(ValueError):
        codec().read_archive(broken)


def test_archive_rejects_unloaded_backend_without_reading_it(tmp_path, monkeypatch):
    from frameit.testing.numerical.test_inspect_metadata import guard_netcdf_payloads

    path = tmp_path / "lazy.nc"
    xr.Dataset({"field": ("x", [1., 2.])}).to_netcdf(path, engine="h5netcdf")
    guard_netcdf_payloads(monkeypatch, {"field"})
    with xr.open_dataset(path, engine="h5netcdf") as dataset:
        with pytest.raises(ValueError):
            round_trip(dataset)


def test_archive_rejects_nesting_and_manifest_limits(monkeypatch):
    value = []
    value.append(value)
    with pytest.raises(ValueError):
        round_trip(value)
    monkeypatch.setattr(codec(), "MAX_JSON", 128)
    with pytest.raises(ValueError):
        round_trip("x" * 256)


@pytest.fixture
def cache_case(tmp_path, monkeypatch):
    from frameit.testing.numerical.test_inspect_metadata import v3_scene

    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    v3_scene(model="AROME").to_netcdf(tmp_path / "input.nc", engine="h5netcdf")
    return {
        "schema_version": 3,
        "sources": {"weather": {"files": str(tmp_path / "input*.nc"),
                                "variables": {"2d": ["temperature"]}}},
        "output": {"directory": str(tmp_path / "out")},
        "resources": {"cpus": 1, "synchronous_export": True, "scheduler": "synchronous"},
    }


def configuration(raw):
    from frameit.core.settings_class import SimulationConfig

    return SimulationConfig.from_mapping_with_model_preset(deepcopy(raw))


def cache_store():
    name = "frameit.core.preflight_cache"
    assert importlib.util.find_spec(name) is not None, "prepared cache store is missing"
    return importlib.import_module(name)


def validate(raw, **kwargs):
    from frameit.core.preflight import collect_preflight

    result = collect_preflight(configuration(raw), **kwargs)
    assert not result.errors, result.errors
    return result


def test_validate_then_run_skips_binding(cache_case, monkeypatch):
    from frameit.core import coupled
    from frameit.core.execution import execute_simulation

    validated = validate(cache_case)
    info = validated.facts["validation_cache"]
    assert info["status"] == "saved", info
    root = Path(cache_case["output"]["directory"])
    assert Path(info["path"]) == root / "preflight" / f"{info['key']}.npz"
    assert {path.name for path in root.iterdir()} == {"preflight"}
    assert not (Path(os.environ["XDG_CACHE_HOME"]) / "frameit" / "preflight").exists()

    def forbidden(*args, **kwargs):
        pytest.fail("execution repeated source inventory/binding after full validation")

    monkeypatch.setattr(coupled, "bind_sources", forbidden)
    conf = configuration(cache_case)
    result = execute_simulation(conf)
    assert result.ok
    assert conf.simulation_parameter["validation_cache"]["status"] == "reused"
    with xr.open_dataset(result.products[0]["path"], engine="h5netcdf") as output:
        np.testing.assert_array_equal(output.temperature, np.ones((4, 2, 3)))
    import yaml

    provenance = yaml.safe_load((conf.output_dir / "run-provenance.yaml").read_text())
    assert provenance["validation_cache"]["status"] == "reused"
    assert "path" not in provenance["validation_cache"]


def test_validation_reuse_does_not_depend_on_home_cache(cache_case, tmp_path, monkeypatch):
    occupied = tmp_path / "not-a-cache-directory"
    occupied.write_text("unavailable home cache")
    monkeypatch.setenv("XDG_CACHE_HOME", str(occupied))
    result = validate(cache_case)
    assert result.facts["validation_cache"]["status"] == "saved"
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "another-home-cache"))
    prepared, info = cache_store().restore_validation(configuration(cache_case))
    assert prepared is not None and info["status"] == "reused", info
    assert occupied.read_text() == "unavailable home cache"


def test_legacy_home_plan_is_neither_reused_nor_removed(cache_case):
    result = validate(cache_case)
    info = result.facts["validation_cache"]
    path = Path(info["path"])
    legacy = Path(os.environ["XDG_CACHE_HOME"]) / "frameit" / "preflight" / path.name
    legacy.parent.mkdir(parents=True, exist_ok=True)
    path.rename(legacy)
    before = legacy.read_bytes()
    prepared, restored = cache_store().restore_validation(configuration(cache_case))
    assert prepared is None and restored["status"] == "miss"
    refreshed = validate(cache_case).facts["validation_cache"]
    assert refreshed["status"] == "saved" and Path(refreshed["path"]).is_file()
    assert legacy.read_bytes() == before


def test_relative_yaml_destination_keeps_plan_beside_outputs(cache_case, tmp_path, monkeypatch):
    import yaml

    from frameit.core.preflight import collect_preflight

    request = tmp_path / "project" / "request.yaml"
    request.parent.mkdir()
    cache_case["output"]["directory"] = "results"
    request.write_text(yaml.safe_dump(cache_case))
    monkeypatch.chdir(tmp_path)
    result = collect_preflight(request)
    assert not result.errors, result.errors
    info = result.facts["validation_cache"]
    assert info["status"] == "saved", info
    assert Path(info["path"]) == request.parent / "results" / "preflight" / f"{info['key']}.npz"
    assert not (tmp_path / "results").exists()


@pytest.mark.parametrize("redirect", ["output", "preflight"])
def test_redirected_plan_directory_does_not_modify_external_files(cache_case, tmp_path, redirect):
    from frameit.core.preflight import collect_preflight

    conf = configuration(cache_case)
    outside = tmp_path / "external"
    outside.mkdir()
    if redirect == "output":
        directory = outside / "preflight"
        directory.mkdir()
        conf.output_dir.symlink_to(outside, target_is_directory=True)
    else:
        directory = outside
        conf.output_dir.mkdir()
        (conf.output_dir / "preflight").symlink_to(outside, target_is_directory=True)
    target = directory / f"{cache_store()._digest(conf.yaml_config)}.npz"
    target.write_bytes(b"external data, not a validation plan")
    result = collect_preflight(conf)
    assert not result.errors, result.errors
    assert result.facts["validation_cache"]["status"] == "unavailable"
    prepared, info = cache_store().restore_validation(conf)
    assert prepared is None and info["status"] == "miss"
    assert target.read_bytes() == b"external data, not a validation plan"
    assert list(directory.iterdir()) == [target]


@pytest.mark.parametrize("origin", ["yaml", "override", "default"])
@pytest.mark.parametrize("operation", ["validate", "restore"])
def test_preexisting_destination_link_preserves_external_plan(
        cache_case, tmp_path, monkeypatch, origin, operation):
    import yaml

    from frameit.core.configuration import load_runtime
    from frameit.core.preflight import collect_preflight
    from frameit.core.settings_class import SimulationConfig

    project, launch, outside = (tmp_path / name for name in ("project", "launch", "external"))
    project.mkdir()
    launch.mkdir()
    monkeypatch.chdir(launch)
    direct = deepcopy(cache_case)
    direct["output"]["directory"] = str(outside)
    saved = validate(direct).facts["validation_cache"]
    target = Path(saved["path"])
    before = target.read_bytes()

    raw = deepcopy(cache_case)
    raw["output"]["directory"] = "unused" if origin == "override" else "linked"
    if origin == "default":
        del raw["output"]
    directory = (launch if origin == "override" else project) / (
        "output" if origin == "default" else "linked")
    directory.symlink_to(outside, target_is_directory=True)
    request = project / "request.yaml"
    request.write_text(yaml.safe_dump(raw))
    conf = SimulationConfig(**load_runtime(
        request, launch_dir=launch,
        overrides={"output_directory": "./linked"} if origin == "override" else None))
    assert conf.output_dir == outside

    if operation == "validate":
        result = collect_preflight(conf)
        assert not result.errors, result.errors
        info = result.facts["validation_cache"]
    else:
        prepared, info = cache_store().restore_validation(conf)
        assert prepared is None
    assert target.read_bytes() == before
    assert info["status"] == ("unavailable" if operation == "validate" else "miss"), info


def test_validation_is_always_fresh(cache_case, monkeypatch):
    from frameit.core import coupled

    validate(cache_case)
    original = coupled.bind_sources
    calls = []

    def observed(*args, **kwargs):
        calls.append(True)
        return original(*args, **kwargs)

    monkeypatch.setattr(coupled, "bind_sources", observed)
    result = validate(cache_case)
    assert calls == [True]
    assert result.facts["validation_cache"]["status"] == "saved"


@pytest.mark.parametrize("command,kwargs", [
    ("validate", {"schema_only": True}), ("inspect", {}), ("config show --effective", {}),
])
def test_nonfull_validation_never_publishes(cache_case, command, kwargs):
    validate(cache_case, command=command, **kwargs)
    assert not Path(cache_case["output"]["directory"]).exists()
    assert not list(Path(os.environ["XDG_CACHE_HOME"]).glob("frameit/preflight/*"))


@pytest.mark.parametrize("change", ["file", "addition", "removal", "config", "code", "runtime",
                                   "symlink"])
def test_cache_invalidation(cache_case, tmp_path, monkeypatch, change):
    from frameit.testing.numerical.test_inspect_metadata import v3_scene

    store = cache_store()
    validate(cache_case)
    if change == "file":
        with (tmp_path / "input.nc").open("ab") as stream:
            stream.write(b"\x00")
    elif change == "addition":
        v3_scene(model="AROME").to_netcdf(tmp_path / "input-other.nc", engine="h5netcdf")
    elif change == "removal":
        (tmp_path / "input.nc").unlink()
    elif change == "config":
        cache_case["run"] = {"name": "other"}
    elif change == "code":
        monkeypatch.setattr(store, "_implementation_digest", lambda: "different implementation")
    elif change == "runtime":
        monkeypatch.setattr(store, "_runtime_identity", lambda conf, **kwargs: {"changed": True})
    else:
        (tmp_path / "input.nc").rename(tmp_path / "other.nc")
        (tmp_path / "input.nc").symlink_to(tmp_path / "other.nc")
    conf = configuration(cache_case)
    before = deepcopy(conf.simulation_parameter)
    prepared, info = store.restore_validation(conf)
    assert prepared is None and info["status"] == "miss"
    assert conf.simulation_parameter == before
    assert conf.source_requests["weather"]["binding"] is None


@pytest.mark.parametrize("broken", ["corrupt", "unwritable", "incomplete"])
def test_cache_failure_falls_back(cache_case, tmp_path, broken):
    store = cache_store()
    result = validate(cache_case)
    path = Path(result.facts["validation_cache"]["path"])
    if broken == "corrupt":
        path.write_bytes(b"truncated")
    elif broken == "unwritable":
        path.parent.rename(tmp_path / "previous-plans")
        path.parent.write_text("occupied")
    else:
        with path.open("wb") as stream:
            codec().write_archive(stream, {"format": 1, "prepared": {}})
    conf = configuration(cache_case)
    prepared, info = store.restore_validation(conf)
    assert prepared is None and info["status"] == "miss"
    assert conf.source_requests["weather"]["binding"] is None


def test_failed_revalidation_revokes_previous_clearance(cache_case, monkeypatch):
    from frameit.core import coupled, preflight

    store = cache_store()
    validate(cache_case)

    def failure(*args, **kwargs):
        raise ValueError("required scientific metadata no longer available")

    monkeypatch.setattr(coupled, "bind_sources", failure)
    assert preflight.collect_preflight(configuration(cache_case)).errors
    prepared, info = store.restore_validation(configuration(cache_case))
    assert prepared is None and info["status"] == "miss"


def test_changed_inputs_during_validation_are_not_cached(cache_case, tmp_path, monkeypatch):
    from frameit.core import coupled

    original = coupled.bind_sources

    def changed(*args, **kwargs):
        result = original(*args, **kwargs)
        with (tmp_path / "input.nc").open("ab") as stream:
            stream.write(b"\x00")
        return result

    monkeypatch.setattr(coupled, "bind_sources", changed)
    result = validate(cache_case)
    assert result.facts["validation_cache"]["status"] == "unavailable"
    assert not list(Path(cache_case["output"]["directory"]).glob("preflight/*.npz"))


def test_hit_uses_current_resources_and_permissions(cache_case, monkeypatch):
    from frameit.core import runtime

    store = cache_store()
    validate(cache_case)
    monkeypatch.setattr(runtime, "cpu_budget", lambda: (2, {"test": 2}))
    prepared, info = store.restore_validation(configuration(cache_case))
    assert info["status"] == "reused", info
    assert prepared[0]["execution_resources"]["available_cpus"] == 2
    access = os.access
    blocked = Path(cache_case["output"]["directory"])
    monkeypatch.setattr(os, "access", lambda path, mode: (
        False if Path(path) == blocked else access(path, mode)))
    prepared, info = store.restore_validation(configuration(cache_case))
    assert prepared is None and info["status"] == "miss"


@pytest.mark.parametrize("case", ["wind", "coupled", "coupled_polar", "polar", "track", "calendar"])
def test_prepared_variants_reuse_without_binding(tmp_path, monkeypatch, case):
    from frameit.core import coupled
    from frameit.core.execution import execute_simulation
    from frameit.core.preflight import collect_preflight
    from frameit.testing.numerical.test_v3_polar import configuration as polar_config
    from frameit.testing.numerical.test_v3_polar import scene

    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    ds = scene()
    if case == "wind":
        ds["u"] = xr.full_like(ds.q, 3.).assign_attrs(
            units="m s-1", standard_name="eastward_wind")
        ds["v"] = xr.full_like(ds.q, 4.).assign_attrs(
            units="m s-1", standard_name="northward_wind")
    if case == "calendar":
        ds = ds.assign_coords(time=[cftime.Datetime360Day(2000, 2, 30, hour)
                                    for hour in range(3)])
    ds.to_netcdf(tmp_path / "input.nc", engine="h5netcdf")
    conf = polar_config(tmp_path, products=(
        None if case in {"polar", "coupled_polar"} else {"model_grid": True}))
    raw = deepcopy(conf.yaml_config)
    if case == "calendar":
        raw["region"] = {}
    if case == "wind":
        raw["sources"]["atmosphere"].update(
            variables={}, wind_pairs=[{"u": "u", "v": "v", "basis": "earth"}],
            derived={"speed": {"method": "wind_speed", "inputs": {"u": "u", "v": "v"}}})
    if case in {"coupled", "coupled_polar"}:
        ds.rename(time="time_counter", nj="y", ni="x",
                  latitude="nav_lat", longitude="nav_lon").to_netcdf(tmp_path / "ocean.nc")
        raw["sources"]["ocean"] = {
            "model": "nemo", "files": str(tmp_path / "ocean.nc"),
            "variables": {"2d": ["q"]}}
        if case == "coupled":
            raw["region"]["width_km"] = {"x": 2., "y": 2.}
        else:
            raw["products"]["polar"]["shared_grid"] = True
    if case == "track":
        track = xr.Dataset({"latitude": ("time", [-20.] * 3, {"units": "degrees_north"}),
                            "longitude": ("time", [60.] * 3, {"units": "degrees_east"})},
                           coords={"time": ds.time})
        track.to_netcdf(tmp_path / "track.nc")
        raw["region"] = {"track": {"file": str(tmp_path / "track.nc")}}
        raw["products"]["track"] = True
    validated = collect_preflight(configuration(raw))
    assert not validated.errors, validated.errors
    info = validated.facts["validation_cache"]
    assert info["status"] == "saved", info

    def forbidden(*args, **kwargs):
        pytest.fail(f"{case}: repeated prepared metadata work")

    monkeypatch.setattr(coupled, "bind_sources", forbidden)
    result = execute_simulation(configuration(raw))
    assert result.ok
    for product in result.products:
        with xr.open_dataset(product["path"]) as output:
            if case == "wind":
                np.testing.assert_array_equal(output.speed, np.full((3, 9, 9), 5.))
            elif "q" in output:
                np.testing.assert_allclose(output.q, 7.)
            if case == "calendar":
                assert output.time.values[0] == cftime.Datetime360Day(2000, 2, 30)


def test_cross_process_cli_reuse_and_independent_reader(cache_case, tmp_path):
    import yaml

    request = tmp_path / "request.yaml"
    request.write_text(yaml.safe_dump(cache_case))
    validate_script = """
import sys
from frameit.cli import main
raise SystemExit(main(["validate", sys.argv[1], "--cli"]))
"""
    run_script = """
import sys
from frameit.core import coupled, preflight
def forbidden(*args, **kwargs):
    raise AssertionError("repeated full validation")
coupled.bind_sources = forbidden
preflight.inventory_source = forbidden
from frameit.cli import main
raise SystemExit(main(["run", sys.argv[1]]))
"""
    for script in (validate_script, run_script):
        result = subprocess.run([sys.executable, "-c", script, str(request)],
                                capture_output=True, text=True, timeout=60)
        assert result.returncode == 0, result.stdout + result.stderr
    product = tmp_path / "out" / "products" / "analysis.weather.model_grid.nc"
    reader = subprocess.run([sys.executable, "-c", """
import sys, numpy as np, xarray as xr
assert not any(n == "frameit" or n.startswith("frameit.") for n in sys.modules)
with xr.open_dataset(sys.argv[1]) as output, xr.open_dataset(sys.argv[2]) as source:
    np.testing.assert_array_equal(output.temperature.values, source.temperature.values)
    assert output.temperature.attrs == source.temperature.attrs
    np.testing.assert_array_equal(output.time.values, source.time.values)
assert not any(n == "frameit" or n.startswith("frameit.") for n in sys.modules)
""", str(product), str(tmp_path / "input.nc")], capture_output=True, text=True, timeout=60)
    assert reader.returncode == 0, reader.stdout + reader.stderr


def test_hit_rechecks_selected_reader(cache_case, monkeypatch):
    store = cache_store()
    validate(cache_case)
    original = importlib.util.find_spec
    monkeypatch.setattr(importlib.util, "find_spec", lambda name, *args: (
        None if name == "h5netcdf" else original(name, *args)))
    prepared, info = store.restore_validation(configuration(cache_case))
    assert prepared is None and info["status"] == "miss"


def test_cache_write_failure_does_not_fail_validation(cache_case):
    root = Path(cache_case["output"]["directory"])
    root.mkdir()
    occupied = root / "preflight"
    occupied.write_text("not a directory")
    result = validate(cache_case)
    assert result.facts["validation_cache"]["status"] == "unavailable"
    assert occupied.read_text() == "not a directory"


def test_prescribed_track_change_invalidates_cache(tmp_path, monkeypatch):
    from frameit.testing.numerical.test_v3_polar import configuration as polar_config
    from frameit.testing.numerical.test_v3_polar import scene

    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    ds = scene()
    ds.to_netcdf(tmp_path / "input.nc")
    track = xr.Dataset({"latitude": ("time", [-20.] * 3, {"units": "degrees_north"}),
                        "longitude": ("time", [60.] * 3, {"units": "degrees_east"})},
                       coords={"time": ds.time})
    path = tmp_path / "track.nc"
    track.to_netcdf(path)
    raw = polar_config(tmp_path, products={"model_grid": True},
                       region={"track": {"file": str(path)}}).yaml_config
    result = validate(raw)
    assert result.facts["validation_cache"]["status"] == "saved"
    with path.open("ab") as stream:
        stream.write(b"\x00")
    prepared, info = cache_store().restore_validation(configuration(raw))
    assert prepared is None and info["status"] == "miss"


@pytest.mark.parametrize("kind", ["grib", "fa"])
def test_native_reader_prepared_handoff_reuses_cache(tmp_path, monkeypatch, kind):
    from frameit.core import coupled
    from frameit.core.execution import execute_simulation

    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    if kind == "grib":
        from frameit.testing.numerical.test_v3_grib_reads import write_messages

        path = write_messages(tmp_path / "input.grib", [{"hour": 1, "level": 850}])
        raw = {
            "schema_version": 3,
            "sources": {"weather": {"model": "arome", "files": str(path),
                                    "variables": {"3d": ["u"]}}},
            "output": {"directory": str(tmp_path / "out")},
            "resources": {"cpus": 1, "synchronous_export": True, "scheduler": "synchronous"},
        }
    else:
        from frameit.testing.numerical.test_fa_cubes import EPYTHON, document, fixtures

        if EPYTHON is None:
            pytest.skip("Optional EPyGrAM helper is unavailable")
        raw = document(tmp_path, fixtures(tmp_path))
        raw["resources"].update(cpus=1, scheduler="synchronous")
    validated = validate(raw)
    info = validated.facts["validation_cache"]
    assert info["status"] == "saved", info

    def forbidden(*args, **kwargs):
        pytest.fail(f"{kind}: execution repeated the validated metadata scan")

    monkeypatch.setattr(coupled, "bind_sources", forbidden)
    result = execute_simulation(configuration(raw))
    assert result.ok
    with xr.open_dataset(result.products[0]["path"]) as output:
        if kind == "grib":
            assert output.u.values.flat[0] == 0.
            assert np.isnan(output.u.values).any()
        else:
            assert output["level.temperature"].attrs["units"] == "K"
            assert np.isnan(output["level.temperature"].values).any()


def test_cache_retains_catalogue_evidence_and_warnings(tmp_path, monkeypatch, caplog):
    from frameit.core import coupled
    from frameit.core.execution import execute_simulation
    from frameit.testing.numerical.test_validate_catalogue import _request, _scene

    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    _scene().to_netcdf(tmp_path / "input.nc", engine="h5netcdf")
    raw = _request(tmp_path)
    validated = validate(raw)
    info = validated.facts["validation_cache"]
    assert info["status"] == "saved", info
    catalogue = deepcopy(validated.facts["metadata_catalogue"])

    def forbidden(*args, **kwargs):
        pytest.fail("execution repeated catalogue resolution/binding")

    monkeypatch.setattr(coupled, "bind_sources", forbidden)
    caplog.clear()
    prepared, info = cache_store().restore_validation(configuration(raw))
    assert info["status"] == "reused", info
    assert prepared[0]["metadata_catalogue"] == catalogue
    assert "[W1306]" in caplog.text
    result = execute_simulation(configuration(raw))
    assert result.ok


def test_cache_miss_provenance_does_not_disclose_cache_location(cache_case, tmp_path):
    import yaml

    from frameit.core.execution import execute_simulation

    conf = configuration(cache_case)
    assert execute_simulation(conf).ok
    recorded = yaml.safe_load((conf.output_dir / "run-provenance.yaml").read_text())
    assert recorded["validation_cache"]["status"] == "miss"
    assert str(tmp_path) not in json.dumps(recorded["validation_cache"])


def test_spawn_equivalent_import_path_can_reuse(cache_case, monkeypatch):
    with monkeypatch.context() as context:
        context.setattr(sys, "path", ["", *sys.path[1:]])
        validate(cache_case)
        context.setattr(sys, "path", [str(Path.cwd()), *sys.path[1:]])
        prepared, info = cache_store().restore_validation(configuration(cache_case))
        assert prepared is not None and info["status"] == "reused", info


def test_preparation_fingerprint_includes_tracker_checkpoint(cache_case, tmp_path):
    checkpoint = tmp_path / "weights.pt"
    checkpoint.write_bytes(b"fixture checkpoint identity; not a loadable model")
    cache_case["region"] = {"tracker": {"method": "utrack", "weights_file": str(checkpoint)}}
    conf = configuration(cache_case)
    first = cache_store().begin_validation(conf)
    checkpoint.write_bytes(b"changed checkpoint")
    second = cache_store().begin_validation(conf)
    assert first is not None and second is not None
    assert first["fingerprint"] != second["fingerprint"]


def test_cancelled_revalidation_revokes_cache(cache_case, monkeypatch):
    from frameit.core import coupled, preflight

    validate(cache_case)

    def cancelled(*args, **kwargs):
        raise KeyboardInterrupt

    monkeypatch.setattr(coupled, "bind_sources", cancelled)
    with pytest.raises(KeyboardInterrupt):
        preflight.collect_preflight(configuration(cache_case))
    prepared, info = cache_store().restore_validation(configuration(cache_case))
    assert prepared is None and info["status"] == "miss"


def test_archive_rejects_encrypted_members_without_password_handling():
    stream = io.BytesIO()
    codec().write_archive(stream, {"metadata": "only"})
    contents = bytearray(stream.getvalue())
    contents[6] |= 1
    central = contents.index(b"PK\x01\x02")
    contents[central + 8] |= 1
    with pytest.raises(ValueError):
        codec().read_archive(io.BytesIO(contents))


def test_existing_output_protection_is_retained_on_hit(cache_case):
    from frameit.core.execution import execute_simulation

    validate(cache_case)
    assert execute_simulation(configuration(cache_case)).ok
    with pytest.raises(FileExistsError, match="overwrite=False"):
        execute_simulation(configuration(cache_case))


def test_concurrent_cache_publication_remains_complete(cache_case, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    from frameit.core.coupled import bind_sources

    store = cache_store()
    conf = configuration(cache_case)
    ticket = store.begin_validation(conf)
    prepared = bind_sources(conf)
    barrier = Barrier(2)
    original = store.write_archive

    def together(stream, value):
        original(stream, value)
        barrier.wait(timeout=20)

    monkeypatch.setattr(store, "write_archive", together)
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(store.save_validation, ticket, conf, prepared) for _ in range(2)]
        results = [future.result(timeout=30) for future in futures]
    assert [result["status"] for result in results] == ["saved", "saved"], results
    restored, info = store.restore_validation(configuration(cache_case))
    assert restored is not None and info["status"] == "reused"
    assert Path(results[0]["path"]).stat().st_mode & 0o077 == 0
    assert not list(Path(results[0]["path"]).parent.glob(".preparing-*"))


def rewrite_cache(result, change):
    path = Path(result.facts["validation_cache"]["path"])
    with path.open("rb") as stream:
        value = codec().read_archive(stream)
    change(value)
    with path.open("wb") as stream:
        codec().write_archive(stream, value)


def test_object_array_members_do_not_expand_during_decode(monkeypatch):
    inner = np.arange(32, dtype="u1")
    outer = np.empty(8, dtype=object)
    for index in range(8):
        outer[index] = inner
    stream = io.BytesIO()
    codec().write_archive(stream, outer)
    monkeypatch.setattr(codec(), "MAX_BYTES", 128)
    stream.seek(0)
    restored = codec().read_archive(stream)
    assert restored.shape == (8,)
    assert restored[0] is restored[7]
    np.testing.assert_array_equal(restored[0], inner)


def test_object_arrays_share_the_total_allocation_budget(monkeypatch):
    stream = io.BytesIO()
    codec().write_archive(stream, [np.full(12, "x", dtype=object),
                                   np.full(12, "y", dtype=object)])
    monkeypatch.setattr(codec(), "MAX_BYTES", 128)
    stream.seek(0)
    with pytest.raises(ValueError, match="limit"):
        codec().read_archive(stream)


def test_effective_eccodes_configuration_changes_identity(tmp_path, cache_case):
    ec = pytest.importorskip("eccodes")
    from frameit.testing.numerical.test_v3_grib_reads import write_messages

    path = write_messages(tmp_path / "input.grib", [{"hour": 1, "level": 850}])
    cache_case["sources"]["weather"].update(files=str(path), format="grib")
    conf = configuration(cache_case)
    original = ec.codes_definition_path()
    alternate = tmp_path / "custom-definitions"
    alternate.mkdir()
    before = cache_store()._runtime_identity(conf)
    try:
        ec.codes_set_definitions_path(str(alternate))
        after = cache_store()._runtime_identity(conf)
        assert before != after
    finally:
        ec.codes_set_definitions_path(original)


@pytest.mark.parametrize("changed", ["path", "fields"])
def test_cached_products_must_match_current_request(cache_case, changed):
    result = validate(cache_case)

    def damage(value):
        product = value["parent"]["parameters"]["request_plan"]["products"][0]
        product[changed] = ("products/not-the-requested-name.nc" if changed == "path"
                            else ["not_the_requested_field"])

    rewrite_cache(result, damage)
    conf = configuration(cache_case)
    prepared, info = cache_store().restore_validation(conf)
    assert prepared is None and info["status"] == "miss"
    assert conf.source_requests["weather"]["binding"] is None


def test_readonly_cache_does_not_grant_unrevocable_clearance(cache_case):
    result = validate(cache_case)
    directory = Path(result.facts["validation_cache"]["path"]).parent
    permissions = directory.stat().st_mode
    try:
        directory.chmod(0o500)
        assert cache_store().begin_validation(configuration(cache_case)) is None
        prepared, info = cache_store().restore_validation(configuration(cache_case))
        assert prepared is None and info["status"] == "miss"
    finally:
        directory.chmod(permissions)


def test_cache_replays_binding_warnings(cache_case, tmp_path, caplog):
    from frameit.testing.numerical.test_inspect_metadata import v3_scene

    ds = v3_scene(model="AROME")
    ds["profile"] = (("time", "level", "y", "x"), np.ones((4, 2, 2, 3)), {"units": "K"})
    ds = ds.assign_coords(level=("level", [1., 2.], {"axis": "Z"}))
    ds.to_netcdf(tmp_path / "input.nc", engine="h5netcdf")
    cache_case["sources"]["weather"]["variables"] = {
        "3d": ["profile"], "levels": {"indices": [0]}}
    result = validate(cache_case)
    assert result.facts["validation_cache"]["status"] == "saved"
    assert "[W1303]" in caplog.text
    caplog.clear()
    prepared, info = cache_store().restore_validation(configuration(cache_case))
    assert prepared is not None and info["status"] == "reused"
    assert "[W1303]" in caplog.text


def test_malformed_warning_rejection_leaves_configuration_untouched(cache_case):
    result = validate(cache_case)
    rewrite_cache(result, lambda value: value["report"].update(warnings=[{}]))
    conf = configuration(cache_case)
    before_type = conf.file_type
    before_parameters = deepcopy(conf.simulation_parameter)
    prepared, info = cache_store().restore_validation(conf)
    assert prepared is None and info["status"] == "miss"
    assert conf.source_requests["weather"]["binding"] is None
    assert conf.file_type == before_type
    assert conf.simulation_parameter == before_parameters


def test_cached_tracker_preparation_still_calculates_centres(tmp_path, monkeypatch):
    from frameit.core import coupled
    from frameit.core.execution import execute_simulation
    from frameit.testing.numerical.test_v3_regions import pressure_wind_scene
    from frameit.tracking import tracker_core

    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    source = pressure_wind_scene(tmp_path / "input.nc")
    source["variables"] = {}
    raw = {"schema_version": 3, "sources": {"weather": source},
           "region": {"tracker": {"method": "pressure_wind"}},
           "products": {"track": True},
           "output": {"directory": str(tmp_path / "out")},
           "resources": {"cpus": 1, "scheduler": "synchronous", "synchronous_export": True}}
    validated = validate(raw)
    assert validated.facts["validation_cache"]["status"] == "saved"
    original, calculations = tracker_core.make_tracking_dataset, []

    def calculated(*args, **kwargs):
        calculations.append(True)
        return original(*args, **kwargs)

    def forbidden(*args, **kwargs):
        pytest.fail("calculated tracker repeated metadata binding")

    monkeypatch.setattr(coupled, "bind_sources", forbidden)
    monkeypatch.setattr(tracker_core, "make_tracking_dataset", calculated)
    result = execute_simulation(configuration(raw))
    assert result.ok and result.tracking_complete and calculations


def test_cached_parent_preserves_live_wind_preparation(cache_case):
    validate(cache_case)
    conf = configuration(cache_case)
    pairs = [{"u": "U", "v": "V", "group": "level", "reference_frame": "earth"}]
    conf.wind_pairs = deepcopy(pairs)
    conf.tracking_var_aliases = {"u10m": "U10", "v10m": "V10"}
    prepared, info = cache_store().restore_validation(conf)
    assert prepared is not None and info["status"] == "reused"
    assert conf.wind_pairs == pairs
    assert conf.tracking_var_aliases == {"u10m": "U10", "v10m": "V10"}
