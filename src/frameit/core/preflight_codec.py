"""Lossless prepared metadata only; never pickle or compute a lazy array."""

import hashlib
import json
import math
import zipfile
from datetime import date, datetime
from pathlib import Path

import cftime
import numpy as np
import xarray as xr

MAX_BYTES = 512 * 1024**2
MAX_JSON = 32 * 1024**2
MAX_MEMBERS = 100_000
MAX_DEPTH = 128
_CALENDARS = {name: getattr(cftime, name) for name in (
    "datetime", "Datetime360Day", "DatetimeAllLeap", "DatetimeGregorian",
    "DatetimeJulian", "DatetimeNoLeap", "DatetimeProlepticGregorian")}


class _HashWriter:
    def __init__(self, stream):
        self.stream = stream
        self.digest = hashlib.sha256()

    def write(self, data):
        self.digest.update(data)
        return self.stream.write(data)


def write_archive(stream, value):
    """Write a bounded, typed metadata tree and binary NPY members."""
    arrays, references, retained = {}, {}, []
    total = 0
    with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_STORED) as archive:
        def encode(value, depth=0):
            nonlocal total
            if depth > MAX_DEPTH:
                raise ValueError("Cache metadata nesting exceeds its limit")
            def child(item):
                return encode(item, depth + 1)

            if value is None or type(value) in (str, bool, int):
                return value
            if type(value) is float:
                return {"tag": "float", "value": value.hex()}
            if isinstance(value, np.ma.MaskedArray):
                return {"tag": "masked", "value": child((
                    value.data, np.ma.getmaskarray(value), value.fill_value))}
            if isinstance(value, np.ndarray):
                if value.dtype.hasobject:
                    total += value.nbytes
                    if total > MAX_BYTES:
                        raise ValueError("Object metadata arrays exceed their size limit")
                    return {"tag": "objects", "shape": list(value.shape),
                            "value": child(list(value.flat))}
                if value.dtype.fields or value.dtype.kind not in "biufcMmSU":
                    raise ValueError("Unsupported metadata array dtype")
                if id(value) not in references:
                    total += value.nbytes
                    if total > MAX_BYTES or len(arrays) + 2 > MAX_MEMBERS:
                        raise ValueError("Cache arrays exceed their size limit")
                    name = f"array{len(arrays)}.npy"
                    with archive.open(name, "w") as member:
                        writer = _HashWriter(member)
                        np.save(writer, value, allow_pickle=False)
                    arrays[name] = writer.digest.hexdigest()
                    references[id(value)] = name
                    retained.append(value)
                return {"tag": "array", "value": references[id(value)]}
            if isinstance(value, np.generic):
                return {"tag": "scalar", "value": child(np.asarray(value))}
            if isinstance(value, cftime.datetime):
                return {"tag": "cftime", "class": type(value).__name__,
                        "calendar": value.calendar, "year_zero": value.has_year_zero,
                        "value": [value.year, value.month, value.day, value.hour,
                                  value.minute, value.second, value.microsecond]}
            if isinstance(value, datetime):
                return {"tag": "datetime", "value": value.isoformat()}
            if isinstance(value, date):
                return {"tag": "date", "value": value.isoformat()}
            if isinstance(value, Path):
                return {"tag": "path", "value": str(value)}
            if isinstance(value, bytes):
                return {"tag": "bytes", "value": value.hex()}
            if isinstance(value, dict):
                return {"tag": "dict", "value": [[child(k), child(v)] for k, v in value.items()]}
            if type(value) in (list, tuple, set):
                return {"tag": type(value).__name__, "value": [child(v) for v in value]}
            if isinstance(value, xr.Dataset):
                if any(not var._in_memory for var in value.variables.values()):
                    raise ValueError("Cache metadata datasets must already be materialized")
                return {"tag": "dataset", "value": child({
                    "variables": {name: (tuple(var.dims), var.data, dict(var.attrs),
                                         dict(var.encoding))
                                  for name, var in value.variables.items()},
                    "coordinates": list(value.coords), "attrs": dict(value.attrs),
                    "encoding": dict(value.encoding)})}
            raise ValueError(f"Unsupported cache metadata type: {type(value).__name__}")

        manifest = json.dumps({"version": 1, "tree": encode(value), "arrays": arrays},
                              ensure_ascii=True, allow_nan=False).encode()
        if len(manifest) > MAX_JSON:
            raise ValueError("Cache manifest exceeds its size limit")
        archive.writestr("manifest.json", manifest)


def read_archive(stream):
    """Reject malformed/oversized archives before allocating their arrays."""
    try:
        with zipfile.ZipFile(stream) as archive:
            members = archive.infolist()
            names = [entry.filename for entry in members]
            if len(names) != len(set(names)) or len(names) > MAX_MEMBERS:
                raise ValueError("Invalid cache archive members")
            if any(entry.flag_bits & 1 or entry.compress_type != zipfile.ZIP_STORED
                   for entry in members):
                raise ValueError("Unsupported cache archive encoding")
            manifest_info = archive.getinfo("manifest.json")
            if manifest_info.file_size > MAX_JSON:
                raise ValueError("Cache manifest exceeds its size limit")
            manifest = json.loads(archive.read("manifest.json"))
            if type(manifest["version"]) is not int or manifest["version"] != 1:
                raise ValueError("Unknown metadata cache version")
            arrays = manifest["arrays"]
            if not isinstance(arrays, dict) or set(names) != {"manifest.json", *arrays}:
                raise ValueError("Unexpected cache archive members")
            if sum(entry.file_size for entry in members) > MAX_BYTES + MAX_JSON:
                raise ValueError("Cache archive exceeds its size limit")
            loaded, total = {}, 0

            def array(name):
                nonlocal total
                if name not in arrays or not name.startswith("array") or "/" in name:
                    raise ValueError("Invalid cache array reference")
                if name not in loaded:
                    with archive.open(name) as member:
                        digest = hashlib.sha256()
                        while block := member.read(1024**2):
                            digest.update(block)
                    if digest.hexdigest() != arrays[name]:
                        raise ValueError("Cache array integrity check failed")
                    with archive.open(name) as member:
                        version = np.lib.format.read_magic(member)
                        readers = {(1, 0): np.lib.format.read_array_header_1_0,
                                   (2, 0): np.lib.format.read_array_header_2_0}
                        shape, _, dtype = readers[version](member)
                        if dtype.hasobject or dtype.fields or dtype.kind not in "biufcMmSU":
                            raise ValueError("Unsafe metadata array dtype")
                        size = math.prod(shape) * dtype.itemsize
                        total += size
                        remaining = archive.getinfo(name).file_size - member.tell()
                        if total > MAX_BYTES or size != remaining:
                            raise ValueError("Cache array shape/size exceeds its limit")
                    with archive.open(name) as member:
                        loaded[name] = np.lib.format.read_array(member, allow_pickle=False)
                return loaded[name]

            def decode(node, depth=0):
                nonlocal total
                if depth > MAX_DEPTH:
                    raise ValueError("Cache metadata nesting exceeds its limit")
                def child(item):
                    return decode(item, depth + 1)

                if node is None or type(node) in (str, bool, int):
                    return node
                if not isinstance(node, dict):
                    raise ValueError("Invalid cache metadata node")
                tag, value = node["tag"], node.get("value")
                if tag == "float":
                    return float.fromhex(value)
                if tag == "array":
                    return array(value)
                if tag == "scalar":
                    result = child(value)
                    if not isinstance(result, np.ndarray) or result.shape != ():
                        raise ValueError("Invalid cache scalar")
                    return result[()]
                if tag in {"list", "tuple", "set"}:
                    return {"list": list, "tuple": tuple, "set": set}[tag](child(v) for v in value)
                if tag == "dict":
                    result = {}
                    for key, item in value:
                        key = child(key)
                        if key in result:
                            raise ValueError("Duplicate cache mapping key")
                        result[key] = child(item)
                    return result
                if tag == "objects":
                    shape = node["shape"]
                    if any(type(n) is not int or n < 0 for n in shape):
                        raise ValueError("Invalid object metadata array shape")
                    total_size = math.prod(shape)
                    total += total_size * np.dtype(object).itemsize
                    if total > MAX_BYTES:
                        raise ValueError("Object metadata array exceeds its limit")
                    values = child(value)
                    if total_size != len(values):
                        raise ValueError("Invalid object metadata array size")
                    result = np.empty(shape, dtype=object)
                    for index, item in enumerate(values):
                        result.flat[index] = item
                    return result
                if tag == "masked":
                    data, mask, fill = child(value)
                    return np.ma.array(data, mask=mask, fill_value=fill)
                if tag == "path":
                    return Path(value)
                if tag == "bytes":
                    return bytes.fromhex(value)
                if tag == "date":
                    return date.fromisoformat(value)
                if tag == "datetime":
                    return datetime.fromisoformat(value)
                if tag == "cftime":
                    constructor = _CALENDARS[node["class"]]
                    options = {"has_year_zero": node["year_zero"]}
                    if constructor is cftime.datetime:
                        options["calendar"] = node["calendar"]
                    result = constructor(*value, **options)
                    if result.calendar != node["calendar"]:
                        raise ValueError("Conflicting cached calendar")
                    return result
                if tag == "dataset":
                    value = child(value)
                    variables = {name: xr.Variable(dims, data, attrs=attrs, encoding=encoding)
                                 for name, (dims, data, attrs, encoding)
                                 in value["variables"].items()}
                    coordinates = value["coordinates"]
                    result = xr.Dataset(
                        {n: v for n, v in variables.items() if n not in coordinates},
                        coords={n: variables[n] for n in coordinates}, attrs=value["attrs"])
                    result.encoding = value["encoding"]
                    return result
                raise ValueError("Unknown cache metadata tag")

            return decode(manifest["tree"])
    except (OSError, EOFError, KeyError, TypeError, OverflowError, RecursionError,
            zipfile.BadZipFile, NotImplementedError) as exc:
        raise ValueError("Unreadable prepared metadata archive") from exc
