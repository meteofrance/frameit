"""Canonical IDs must survive reuse, eviction and independent preparation calls."""

import hashlib
import weakref

import numpy as np
import pytest

from frameit.core import preflight
from frameit.io.netcdf_export import output_grid_layout
from frameit.testing.numerical.test_static_layout_reuse import source


class CountedArray(np.ndarray):
    serializations = 0

    def tolist(self):
        type(self).serializations += 1
        return super().tolist()


@pytest.mark.parametrize("value", [
    {"b": [True, None, False], "a": 'é"\\\n'},
    {"nan": float("nan"), "inf": float("inf"), "negative_zero": -0.0},
    {"array": np.array([[0., -0., np.nan], [np.inf, -np.inf, 1.e-30]])},
    {"array": np.arange(12, dtype=">i4").reshape(3, 4)[:, ::-2]},
    {"array": np.empty((0, 3))},
    {"array": np.array(3.125)},
    {"array": np.array(["2026-01-01", "NaT"], dtype="datetime64[D]")},
    {"array": np.array(["é", '",[]', "\\", "\n"])},
    {"array": np.array([None, {"nested": (np.int64(2), np.float32(0.1))}], dtype=object)},
    {"values": (np.int64(3), np.bool_(True), np.datetime64("2026-01-01"))},
    {1: np.arange(3), 2: ("a", "b")},
    [np.arange(3), (np.arange(3), {"x": np.arange(3)})],
])
def test_fragment_hash_is_exactly_the_legacy_json_digest(value):
    expected = "grid_" + hashlib.sha256(preflight._metadata_json(value).encode()).hexdigest()
    cache = {}
    for _ in range(2):
        assert preflight._metadata_id("grid_", value, array_cache=cache) == expected


def test_repeated_array_is_serialized_once_without_aliasing_distinct_arrays():
    a = np.arange(12).reshape(3, 4).view(CountedArray)
    b = a.copy()
    cache = {}
    CountedArray.serializations = 0
    first = preflight._metadata_id("", {"grid": a, "same": a}, array_cache=cache)
    assert CountedArray.serializations == 1
    second = preflight._metadata_id("", {"grid": b, "same": b}, array_cache=cache)
    assert first == second
    assert CountedArray.serializations == 2
    reference = weakref.ref(a)
    del a
    assert reference() is not None
    cache.clear()
    assert reference() is None


def test_fragment_cache_is_bounded_and_eviction_cannot_change_ids(monkeypatch):
    monkeypatch.setattr(preflight, "_METADATA_ARRAY_CACHE_BYTES", 16)
    cache = {}
    for value in (np.arange(3), np.arange(4), np.arange(20), np.arange(3)):
        expected = preflight._metadata_id("", value)
        assert preflight._metadata_id("", value, array_cache=cache) == expected
        assert sum(len(fragment) for _, fragment in cache.values()) <= 16
    oversized = {}
    preflight._metadata_id("", np.arange(20), array_cache=oversized)
    assert not oversized


@pytest.mark.parametrize("kind", ["dict", "list"])
def test_streamed_hash_rejects_circular_metadata(kind):
    value = {}
    if kind == "dict":
        value["self"] = value
    else:
        value = []
        value.append(value)
    with pytest.raises(ValueError, match="Circular reference"):
        preflight._metadata_id("", value, array_cache={})


def test_layout_reuses_array_json_but_preserves_the_complete_legacy_layout(monkeypatch):
    declaration = source()
    coordinates = declaration["native_grids"]["isobaric"]["coordinates"]
    for coordinate in coordinates.values():
        coordinate["values"] = coordinate["values"].view(CountedArray)
    original = preflight._metadata_id
    with monkeypatch.context() as legacy:
        legacy.setattr(preflight, "_metadata_id",
                       lambda prefix, value, **kw: original(prefix, value))
        expected = output_grid_layout(declaration)
    CountedArray.serializations = 0
    actual = output_grid_layout(declaration)
    assert actual == expected
    assert CountedArray.serializations == 2
    coordinates["latitude"]["values"] += 1
    changed = output_grid_layout(declaration)
    assert changed["isobaric"]["horizontal_identity"] != actual["isobaric"]["horizontal_identity"]
    assert CountedArray.serializations == 4


def test_grib_groups_share_serialized_coordinates_only_within_the_inventory(tmp_path, monkeypatch):
    from frameit.testing.numerical.test_inspect_metadata import v3_config
    from frameit.testing.numerical.test_v3_grib_reads import write_messages

    ec = pytest.importorskip("eccodes")
    path = write_messages(tmp_path / "input.grib", [
        {"hour": 1, "level": 850},
        {"hour": 1, "group": "heightAboveGround", "level": 100, "param": 133},
    ])
    original, serialize = ec.codes_get_array, preflight._metadata_json
    arrays = []

    def observe(handle, key, *args, **kwargs):
        assert key in {"latitudes", "longitudes"}
        return original(handle, key, *args, **kwargs)

    def observe_json(value):
        if isinstance(value, np.ndarray):
            arrays.append(id(value))
        return serialize(value)

    monkeypatch.setattr(ec, "codes_get_array", observe)
    monkeypatch.setattr(preflight, "_metadata_json", observe_json)
    conf = v3_config(tmp_path, [path], model="arome", variables={
        "3d": {"isobaric": {"names": ["u"]}, "heightAboveGround": {"names": ["q"]}}})
    for _ in range(2):
        arrays.clear()
        result = preflight.inventory_source(conf, "weather")
        assert len(result["native_grids"]) == 2
        assert len(arrays) == 2
        for grid_id, grid in result["native_grids"].items():
            assert preflight._metadata_id("grid_", {
                key: value for key, value in grid.items()
                if key != "coordinate_providers"}) == grid_id
