"""Bounded before/after validation benchmark; no scientific payload decoding."""

import argparse
import hashlib
import json
import os
import resource
import statistics
import subprocess
import sys
import time
import zipfile
from collections import Counter
from pathlib import Path


def generate(root, size, times, files):
    import numpy as np
    import pyproj  # noqa: F401 — initialize PROJ before the native GRIB reader

    import eccodes as ec  # isort: skip

    declarations = [
        ("10u", "heightAboveGround", 10), ("10v", "heightAboveGround", 10),
        ("msl", "meanSea", 0),
        *((name, "heightAboveGround", level)
          for name in ("ciwc", "clwc", "crwc") for level in (100, 200, 300)),
    ]
    for part in range(files):
        path = root / f"part{part}.grib"
        with path.open("xb") as stream:
            for hour in range(part, times, files):
                for name, group, level in declarations:
                    handle = ec.codes_grib_new_from_samples("regular_ll_sfc_grib2")
                    try:
                        for key, value in {
                            "Ni": size, "Nj": size, "jScansPositively": 1,
                            "latitudeOfFirstGridPointInDegrees": -20.,
                            "latitudeOfLastGridPointInDegrees": -20. + .025 * (size - 1),
                            "longitudeOfFirstGridPointInDegrees": 60.,
                            "longitudeOfLastGridPointInDegrees": 60. + .025 * (size - 1),
                            "iDirectionIncrementInDegrees": .025,
                            "jDirectionIncrementInDegrees": .025,
                            "dataDate": 20260101, "dataTime": 0, "forecastTime": hour,
                            "shortName": name, "typeOfLevel": group, "level": level,
                            "uvRelativeToGrid": 0,
                        }.items():
                            ec.codes_set(handle, key, value)
                        ec.codes_set_values(handle, np.ones(size**2))
                        ec.codes_write(handle, stream)
                    finally:
                        ec.codes_release(handle)
        path.chmod(0o444)


def worker(root, input_file=None):
    from frameit.core import preflight
    from frameit.core.preflight import collect_preflight
    from frameit.report_check import collect_projection

    import eccodes as ec  # isort: skip
    import numpy as np

    reads, hashes, events = Counter(), Counter(), Counter()
    original_array, original_id = ec.codes_get_array, preflight._metadata_id
    original_message = ec.codes_grib_new_from_file

    def array(handle, key, *args, **kwargs):
        assert key not in {"values", "codedValues", "packedValues"}, key
        reads[key] += 1
        return original_array(handle, key, *args, **kwargs)

    def no_payload(*args, **kwargs):
        raise AssertionError("Validation decoded a scientific field")

    def identity(prefix, value, **kwargs):
        hashes[prefix] += 1
        return original_id(prefix, value, **kwargs)

    def message(*args, **kwargs):
        handle = original_message(*args, **kwargs)
        if handle is not None:
            reads["messages"] += 1
        return handle

    ec.codes_get_array, ec.codes_get_values = array, no_payload
    ec.codes_grib_new_from_file = message
    preflight._metadata_id = identity
    request = {
        "schema_version": 3,
        "sources": {"atmosphere": {
            "model": "arome", "format": "grib",
            "files": str(input_file) if input_file else str(root / "*.grib"),
            "variables": {"2d": ["u10", "v10", "prmsl"],
                          "3d": {"heightAboveGround": {"names": ["ciwc", "clwc", "crwc"]}}},
            "wind_pairs": [{"u": "u10", "v": "v10", "basis": "earth"}],
            "transforms": [{"fields": ["u10", "v10"], "sampling": "native", "basis": "earth"}],
        }},
        "region": {"tracker": {"method": "pressure_wind"}, "width_km": {"x": 500, "y": 500}},
        "products": {"model_grid": True},
        "output": {"directory": str(root / "output")},
        "resources": {"cpus": 1, "scheduler": "synchronous", "native_threads": 1},
    }
    results = []

    def collect(**kwargs):
        result = collect_preflight(request, **kwargs)
        assert not result.errors, result.errors
        results.append(result)
        return result

    def notify(stage, *args):
        events[stage] += 1

    start = time.perf_counter()
    collect_projection(collect, notify, lambda: False, detailed=True)
    elapsed = time.perf_counter() - start
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
    result = results[0]
    semantics = {}
    for name, source in result.facts["sources"].items():
        binding = source["requests"]["binding"]
        semantics[name] = {
            **{key: source[key] for key in (
                "fields", "native_grids", "records", "record_inventory", "selected_times")},
            "binding": {key: binding[key] for key in ("products", "dependencies", "records")},
        }
    cache = result.facts["validation_cache"]
    sizes = {}
    if cache["status"] == "saved":
        path = Path(cache["path"])
        with zipfile.ZipFile(path) as archive:
            sizes = {"archive_bytes": path.stat().st_size,
                     "manifest_bytes": archive.getinfo("manifest.json").file_size,
                     "array_members": len(archive.infolist()) - 1}
    print(json.dumps({
        "seconds": elapsed, "peak_rss_bytes": peak, "cache": cache["status"], **sizes,
        "cache_reason": cache.get("reason"),
        "grid_hashes": hashes["grid_"], "coordinate_reads": dict(reads),
        "progress_notifications": sum(events.values()),
        "selected_records": sum(len(s["records"]) for s in result.facts["sources"].values()),
        "grid_shapes": sorted({tuple(grid["dimensions"][dim] for dim in ("y", "x"))
                               for source in result.facts["sources"].values()
                               for grid in source["native_grids"].values()}),
        "semantics_sha256": hashlib.sha256(
            preflight._metadata_json(semantics).encode()).hexdigest(),
        "environment": {"python": sys.version.split()[0], "numpy": np.__version__,
                        "eccodes_python": ec.__version__,
                        "eccodes_c": str(ec.codes_get_api_version())},
    }))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, help="Baseline src directory")
    parser.add_argument("--candidate", type=Path, help="Candidate src directory")
    parser.add_argument("--output", type=Path, required=True, help="New, owned benchmark directory")
    parser.add_argument("--size", type=int, default=512)
    parser.add_argument("--times", type=int, default=8)
    parser.add_argument("--files", type=int, default=4)
    parser.add_argument("--repeat", type=int, default=3)
    parser.add_argument("--input-file", type=Path,
                        help="Read this existing GRIB instead of fixtures")
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        worker(args.output.resolve(), args.input_file.resolve() if args.input_file else None)
        return
    if (args.baseline is None or args.candidate is None or not (
            8 <= args.size <= 1024 and 1 <= args.files <= args.times <= 72
            and 1 <= args.repeat <= 5)):
        parser.error("Provide both src directories and bounded dimensions/repetitions")
    root = args.output.resolve()
    input_file = args.input_file.resolve() if args.input_file else None
    if input_file is not None and not input_file.is_file():
        parser.error("The selected GRIB file is unavailable")
    root.mkdir(parents=True, exist_ok=False)
    if input_file is None:
        generate(root, args.size, args.times, args.files)
    else:
        before = input_file.stat()
    samples = {"baseline": [], "candidate": []}
    script = str(Path(__file__).resolve())
    for iteration in range(args.repeat):
        order = ("baseline", "candidate") if iteration % 2 == 0 else ("candidate", "baseline")
        for variant in order:
            env = dict(os.environ, PYTHONPATH=str(getattr(args, variant).resolve()),
                       OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1")
            command = [sys.executable, script, "--worker", "--output", str(root)]
            if input_file:
                command.extend(("--input-file", str(input_file)))
            run = subprocess.run(command, env=env, text=True, capture_output=True,
                                 check=True, timeout=900)
            samples[variant].append(json.loads(run.stdout))
    signatures = {sample["semantics_sha256"] for group in samples.values() for sample in group}
    assert len(signatures) == 1, "Selected metadata or grid identities changed"
    medians = {variant: statistics.median(s["seconds"] for s in group)
               for variant, group in samples.items()}
    report = {
        "workload": {"size": args.size, "times": args.times, "files": args.files,
                     "messages": 12 * args.times,
                     "input_bytes": sum(p.stat().st_size for p in root.glob("*.grib"))},
        "samples": samples, "median_seconds": medians,
        "speedup": medians["baseline"] / medians["candidate"],
        "metadata_identical": True,
    }
    if input_file is not None:
        after = input_file.stat()
        assert all(getattr(before, key) == getattr(after, key) for key in (
            "st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")), "Input changed"
        report["workload"] = {
            "input_file": input_file.name, "input_bytes": before.st_size,
            "messages": samples["baseline"][0]["coordinate_reads"]["messages"],
            "selected_records": samples["baseline"][0]["selected_records"],
            "grid_shapes": samples["baseline"][0]["grid_shapes"],
        }
    (root / "benchmark.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
