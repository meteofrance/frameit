"""Prepared metadata reuse; synthetic cases are not scientific qualification."""

import importlib
import io
import json
import zipfile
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
