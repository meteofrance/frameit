"""Bounded metadata codec regressions; no scientific payloads or timing thresholds."""

import hashlib
import io
import json
import zipfile

import cftime
import numpy as np
import pytest
import xarray as xr

from frameit.core import preflight_codec as codec


def archive(value):
    stream = io.BytesIO()
    codec.write_archive(stream, value)
    stream.seek(0)
    return stream


def manifest_archive(tree, version=2, arrays=None):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as output:
        output.writestr("manifest.json", json.dumps({
            "version": version, "tree": tree, "arrays": arrays or {}}))
    stream.seek(0)
    return stream


def test_numpy_scalars_do_not_create_individual_archive_members():
    stream = archive([np.int64(index) for index in range(4096)])
    with zipfile.ZipFile(stream) as output:
        assert output.namelist() == ["manifest.json"]
        assert output.getinfo("manifest.json").file_size < 512 * 1024
    stream.seek(0)
    restored = codec.read_archive(stream)
    assert len(restored) == 4096
    assert all(type(item) is np.int64 for item in restored)
    assert restored[0] == 0 and restored[-1] == 4095


def test_copied_records_retain_shared_metadata_without_manifest_expansion(monkeypatch):
    metadata = {
        "levels": tuple(np.int32(index) for index in range(200)),
        "attrs": {"units": "K", "calendar": cftime.Datetime360Day(2000, 2, 30)},
        "grid": np.arange(8, dtype=">f4"),
    }
    records = [dict(metadata) for _ in range(128)]
    monkeypatch.setattr(codec, "MAX_JSON", 96 * 1024)
    stream = archive(records)
    with zipfile.ZipFile(stream) as output:
        assert len(output.namelist()) == 2
    stream.seek(0)
    restored = codec.read_archive(stream)
    assert len(restored) == 128
    assert restored[0] is not restored[-1]
    for key in ("levels", "attrs", "grid"):
        assert restored[0][key] is restored[-1][key]
    assert restored[0]["levels"] == tuple(range(200))
    assert restored[0]["attrs"]["calendar"].calendar == "360_day"
    np.testing.assert_array_equal(restored[0]["grid"], np.arange(8))
    assert restored[0]["grid"].dtype == np.dtype(">f4")


@pytest.mark.parametrize("value", [
    np.bool_(True), np.int8(-128), np.uint64(2**64 - 1),
    np.float16(-0.), np.float32(np.nan), np.float64(np.inf),
    np.longdouble("1.234567890123456789"), np.complex64(complex(-0., np.inf)),
    np.clongdouble("1.234567890123456789"),
    np.str_("météo"), np.str_(""), np.str_("x\x00"), np.str_("\udcff"),
    np.bytes_(b"\x00\xff"), np.bytes_(b""), np.bytes_(b"x\x00"),
    np.datetime64("NaT", "ns"), np.datetime64("2000-02", "M"),
    np.timedelta64(-17, "ms"), np.timedelta64("NaT", "D"),
    np.frombuffer(bytes.fromhex("010000000000f87f"), dtype="<f8")[0],
])
def test_compact_scalars_preserve_dtype_and_value(value):
    restored = codec.read_archive(archive(value))
    assert type(restored) is type(value)
    assert restored.dtype == value.dtype
    np.testing.assert_equal(restored, value)
    if value.dtype.kind in "SU" or value.dtype.itemsize <= 8:
        assert restored.tobytes() == value.tobytes()


@pytest.mark.parametrize("value", [
    {"levels": [1, 2]}, [1, 2], (1, 2), {1, 2},
    np.array(["label", cftime.DatetimeNoLeap(2001, 2, 28)], dtype=object),
    np.ma.array([1., 2.], mask=[False, True], fill_value=-99.),
    xr.Dataset({"x": ("row", [1., 2.])}),
])
def test_repeated_containers_preserve_identity(value):
    restored = codec.read_archive(archive([value, value]))
    assert restored[0] is restored[1]
    if isinstance(value, xr.Dataset):
        assert restored[0].identical(value)
    elif isinstance(value, np.ma.MaskedArray):
        np.testing.assert_array_equal(restored[0].mask, value.mask)
        assert restored[0].fill_value == -99.
    elif isinstance(value, np.ndarray):
        np.testing.assert_array_equal(restored[0], value)
    else:
        assert restored[0] == value


def test_equal_but_distinct_containers_are_not_aliased():
    restored = codec.read_archive(archive([[1], [1]]))
    restored[0].append(2)
    assert restored[1] == [1]


def test_reader_accepts_legacy_scalar_and_shared_array():
    data = io.BytesIO()
    np.save(data, np.asarray(np.int16(42)), allow_pickle=False)
    payload = data.getvalue()
    tree = {"tag": "list", "value": [
        {"tag": "scalar", "value": {"tag": "array", "value": "array0.npy"}},
        {"tag": "array", "value": "array0.npy"},
        {"tag": "array", "value": "array0.npy"},
    ]}
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as output:
        output.writestr("array0.npy", payload)
        output.writestr("manifest.json", json.dumps({
            "version": 1, "tree": tree,
            "arrays": {"array0.npy": hashlib.sha256(payload).hexdigest()}}))
    stream.seek(0)
    restored = codec.read_archive(stream)
    assert type(restored[0]) is np.int16 and restored[0] == 42
    assert restored[1] is restored[2]
    assert restored[1].shape == ()


@pytest.mark.parametrize("reference", [-1, 0, 1, True, "0", None, 0.0, [], {}])
def test_reader_rejects_undefined_or_malformed_references(reference):
    with pytest.raises(ValueError):
        codec.read_archive(manifest_archive({"tag": "ref", "value": reference}))


@pytest.mark.parametrize("tree", [
    {"tag": "shared", "id": 1, "value": {"tag": "list", "value": []}},
    {"tag": "shared", "id": True, "value": {"tag": "list", "value": []}},
    {"tag": "shared", "id": 0, "value": 1},
    {"tag": "shared", "id": 0, "value": {"tag": "ref", "value": 0}},
    {"tag": "shared", "id": 0, "value": {
        "tag": "list", "value": [{"tag": "ref", "value": 0}]}},
    {"tag": "list", "value": [
        {"tag": "ref", "value": 0},
        {"tag": "shared", "id": 0, "value": {"tag": "list", "value": []}}]},
    {"tag": "list", "value": [
        {"tag": "shared", "id": 0, "value": {"tag": "list", "value": []}},
        {"tag": "shared", "id": 0, "value": {"tag": "list", "value": []}}]},
    {"tag": "list", "value": [
        {"tag": "shared", "id": 0, "value": {"tag": "list", "value": []}},
        {"tag": "ref", "value": 0, "unexpected": True}]},
])
def test_reader_rejects_cycles_forward_and_duplicate_definitions(tree):
    with pytest.raises(ValueError):
        codec.read_archive(manifest_archive(tree))


def test_references_cannot_bypass_decoded_depth_limit(monkeypatch):
    definitions = [{"tag": "shared", "id": 0, "value": {"tag": "list", "value": []}}]
    for index in range(1, 6):
        definitions.append({"tag": "shared", "id": index, "value": {
            "tag": "list", "value": [{"tag": "ref", "value": index - 1}]}})
    monkeypatch.setattr(codec, "MAX_DEPTH", 4)
    with pytest.raises(ValueError, match="nesting"):
        codec.read_archive(manifest_archive({"tag": "list", "value": definitions}))


@pytest.mark.parametrize("kind", ["masked-data", "masked-mask", "dataset"])
def test_reconstruction_cannot_expand_unbudgeted_shared_lists(monkeypatch, kind):
    values = [1, 2]
    for _ in range(7):
        values = [values, values]
    if kind == "masked-data":
        payload, tag, budget = (values, False, 0), "masked", 8
    elif kind == "masked-mask":
        payload, tag, budget = (np.arange(2, dtype="i8"), [False, True], 0), "masked", 16
    else:
        payload, tag, budget = {
            "variables": {"field": (tuple(f"d{i}" for i in range(8)), values, {}, {})},
            "coordinates": [], "attrs": {}, "encoding": {},
        }, "dataset", 8
    stream = archive(payload)
    with zipfile.ZipFile(stream) as source:
        entries = {name: source.read(name) for name in source.namelist()}
    manifest = json.loads(entries["manifest.json"])
    manifest["tree"] = {"tag": tag, "value": manifest["tree"]}
    entries["manifest.json"] = json.dumps(manifest).encode()
    forged = io.BytesIO()
    with zipfile.ZipFile(forged, "w") as output:
        for name, value in entries.items():
            output.writestr(name, value)
    forged.seek(0)
    monkeypatch.setattr(codec, "MAX_BYTES", budget)
    with pytest.raises(ValueError):
        codec.read_archive(forged)


def test_writer_rejects_cycles_and_shared_deep_structures(monkeypatch):
    cyclic = np.empty(1, dtype=object)
    cyclic[0] = cyclic
    with pytest.raises(ValueError):
        archive(cyclic)
    values = [[]]
    for _ in range(6):
        values.append([values[-1]])
    monkeypatch.setattr(codec, "MAX_DEPTH", 4)
    with pytest.raises(ValueError, match="nesting"):
        archive(values)


@pytest.mark.parametrize("dtype, value", [
    ("O", "00"), ("V8", "00" * 8), ("U1000000000", ""), ("f8", "00"),
    ("f8", "zz" * 8), ("f8", "0" * 17), ("f8", None),
    ("M8[not-a-unit]", "00" * 8), (["f8"], "00" * 8),
])
def test_reader_rejects_unsafe_or_malformed_inline_scalars(dtype, value):
    with pytest.raises(ValueError):
        codec.read_archive(manifest_archive({
            "tag": "numpy_scalar", "dtype": dtype, "value": value}))


def test_inline_scalars_share_the_allocation_budget(monkeypatch):
    value = [np.int64(1), np.int64(2)]
    stream = archive(value)
    monkeypatch.setattr(codec, "MAX_BYTES", 8)
    with pytest.raises(ValueError, match="limit"):
        archive(value)
    with pytest.raises(ValueError, match="limit"):
        codec.read_archive(stream)


def test_shared_object_array_is_charged_once(monkeypatch):
    value = np.full(8, "label", dtype=object)
    monkeypatch.setattr(codec, "MAX_BYTES", 64)
    restored = codec.read_archive(archive([value, value]))
    assert restored[0] is restored[1]
    assert restored[0].tolist() == ["label"] * 8
