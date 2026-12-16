"""Best-effort reuse of complete prepared metadata, never execution clearance."""

import hashlib
import importlib.metadata
import json
import logging
import os
import platform
import stat
import subprocess
import sys
import tempfile
from copy import copy
from datetime import UTC, datetime
from pathlib import Path

from frameit.core.preflight_codec import read_archive, write_archive
from frameit.io.loader import inventory_source_files
from frameit.utils.validation_progress import (
    validation_history,
    validation_items,
    validation_progress,
)

log = logging.getLogger("frameit")
FORMAT = 1
STRATEGY = "inventory, resolved paths, device/inode, size, mtime_ns, ctime_ns; no input checksums"
_SETTINGS = (
    "file_type", "atm_model", "input_files", "fa_options",
    "name_time_dim", "name_vertical_dim", "name_lat_dim", "name_lon_dim",
    "name_latitude", "name_longitude", "tracking_source", "tracking_method",
)
# Source-local wind preparation must not replace caller-owned parent declarations.
_CHILD_SETTINGS = (*_SETTINGS, "wind_pairs", "tracking_var_aliases")
_PARAMETERS = (
    "request_plan", "input_inventory", "time_alignment", "region_alignment",
    "region_centres", "common_polar_target", "pressure_centroid_inputs",
    "multifield_vortex_inputs", "multifield_inputs", "mslp_centroid_inputs", "mvc_inputs",
)
_RESOURCE_ENV = ("ECCODES_DEFINITION_PATH", "ECCODES_SAMPLES_PATH",
                 "GRIB_DEFINITION_PATH", "GRIB_SAMPLES_PATH", "PROJ_DATA", "PROJ_LIB")
_ERRORS = (OSError, ValueError, TypeError, KeyError, AttributeError, RecursionError,
           OverflowError, ImportError, subprocess.SubprocessError)


def _digest(value):
    from frameit.core.preflight import _metadata_json

    return hashlib.sha256(_metadata_json(value).encode()).hexdigest()


def _cache_path(conf, key):
    from frameit.core.configuration import DEFAULTS

    path = conf.output_dir / "preflight" / f"{key}.npz"
    selected = conf.output_dir
    context = conf.request_context
    if (authored := context.get("authored_configuration")) is not None:
        bases, overrides = context["path_bases"], context["overrides"]
        # Configuration resolves symlinks; inspect the original selected path too.
        if "output_directory" in overrides:
            selected = Path(bases["launch_directory"]) / overrides["output_directory"]
        else:
            selected = Path(bases["configuration_directory"]) / authored.get("output", {}).get(
                "directory", DEFAULTS["output"]["directory"])
    if any(directory.is_symlink() for directory in (selected, conf.output_dir, path.parent)):
        raise ValueError("Validation plan directory contains a symlink")
    return path


def _implementation_digest():
    root = Path(__file__).resolve().parents[1]
    digest = hashlib.sha256()
    paths = []
    for directory, subdirectories, files in os.walk(root):
        subdirectories[:] = [name for name in subdirectories
                             if name not in {"__pycache__", "testing"}]
        paths.extend(Path(directory) / name for name in files)
    for path in validation_items("implementation", sorted(paths), unit="entries",
                                 label=lambda path: path.name):
        if ("__pycache__" in path.parts or "testing" in path.relative_to(root).parts
                or not path.is_file() or path.suffix not in {".py", ".yaml", ".json", ".xz"}):
            continue
        digest.update(path.relative_to(root).as_posix().encode())
        with path.open("rb") as stream:
            while block := stream.read(1024**2):
                digest.update(block)
    return digest.hexdigest()


def _file_identity(path, *, resolved=None):
    path = Path(path)
    target, link = path.stat(), path.lstat()
    if not stat.S_ISREG(target.st_mode):
        raise ValueError(f"Not a regular preparation input: {path.name}")
    resolved = path.resolve() if resolved is None or stat.S_ISLNK(link.st_mode) else resolved
    return {"path": str(path), "resolved": str(resolved),
            "identity": [target.st_dev, target.st_ino, target.st_size,
                         target.st_mtime_ns, target.st_ctime_ns],
            "link": [link.st_dev, link.st_ino, link.st_mtime_ns, link.st_ctime_ns]}


def _resource_identity(path):
    path = Path(path)
    if path.is_file():
        return [_file_identity(path)]
    if not path.is_dir():
        raise ValueError("Selected decoding resources are unavailable")
    digest, count, parents = hashlib.sha256(), 0, {}
    for entry in validation_items(
            "reader_resources", sorted(path.rglob("*")), unit="entries",
            task=path.name, label=lambda entry: entry.name):
        if entry.is_file():
            parent = entry.parent
            if parent not in parents:
                parents[parent] = parent.resolve(), parent.stat()
            resolved = parents[parent][0] / entry.name
            digest.update(json.dumps(
                _file_identity(entry, resolved=resolved), sort_keys=True).encode())
            count += 1
            if count > 100_000:
                raise ValueError("Decoding-resource inventory exceeds cache limit")
    # Reuse directory resolution only inside this scan, and reject a changed parent.
    for parent, (resolved, identity) in parents.items():
        if parent.resolve() != resolved or parent.stat() != identity:
            raise ValueError("Decoding-resource directory changed during its inventory")
    return {"root": str(path.resolve()), "files": count, "metadata_sha256": digest.hexdigest()}


def _runtime_identity(conf, *, inputs=None):
    from pyproj import datadir, network

    from frameit.core.preflight import infer_format

    validation_progress("readers", detail="Checking installed reader versions")
    identities = {}

    def resource_identity(path):
        key = str(Path(path))
        if key not in identities:
            identities[key] = _resource_identity(path)
        return identities[key]

    inputs = _inputs(conf) if inputs is None else inputs
    formats = {name: infer_format(
        [inputs["sources"][name]["entries"][0]["path"]],
        source.get("format") or ("fa" if source.get("profile") else None))
        for name, source in conf.sources.items()}
    packages = sorted((dist.metadata["Name"], dist.version, str(dist.locate_file("")))
                      for dist in importlib.metadata.distributions())
    environment = {key: os.environ.get(key) for key in (
        *_RESOURCE_ENV, "PYTHONPATH", "LD_LIBRARY_PATH", "HDF5_PLUGIN_PATH", "PROJ_NETWORK")}
    resources = {"proj": resource_identity(datadir.get_data_dir())}
    user_data = Path(datadir.get_user_data_dir())
    resources["proj_user"] = resource_identity(user_data) if user_data.is_dir() else None
    for name in _RESOURCE_ENV:
        if name in _RESOURCE_ENV[:4] and "grib" not in formats.values():
            continue
        if value := environment[name]:
            resources[name] = [resource_identity(part) for part in value.split(os.pathsep)]
    grib = None
    if "grib" in formats.values():
        import eccodes

        try:
            grib = {
                "versions": eccodes.codes_get_version_info(),
                "library": _file_identity(eccodes.codes_get_library_path()),
                "definitions": [resource_identity(part) for part in
                                eccodes.codes_definition_path().split(os.pathsep)],
                "samples": [resource_identity(part) for part in
                            eccodes.codes_samples_path().split(os.pathsep)],
            }
        except eccodes.CodesInternalError as exc:
            raise ValueError("Effective ecCodes runtime cannot be identified") from exc
    external = {}
    for source in conf.sources.values():
        executable = source.get("reader", {}).get("python_executable")
        if executable is None and (source.get("format") == "fa" or source.get("profile")):
            executable = sys.executable
        if executable and executable not in external:
            validation_progress("readers", detail="Checking isolated FA reader environment",
                                task="fa")
            # Inspect the helper environment without importing any native decoder.
            script = """
import hashlib, importlib.metadata as m, importlib.util, json, pathlib, sys
spec = importlib.util.find_spec("frameit")
if spec is None or spec.origin is None:
    raise RuntimeError("helper FrameIt installation is unavailable")
root = pathlib.Path(spec.origin).parent
h = hashlib.sha256()
for p in sorted(root.rglob("*")):
    if (p.is_file() and p.suffix in {".py", ".yaml", ".json", ".xz"}
            and "__pycache__" not in p.parts and "testing" not in p.relative_to(root).parts):
        h.update(p.relative_to(root).as_posix().encode())
        with p.open("rb") as f:
            while b := f.read(1048576):
                h.update(b)
print(json.dumps([sys.version, str(pathlib.Path(sys.executable).resolve()),
                  [str(pathlib.Path(p or ".").resolve()) for p in sys.path],
                  sorted((d.metadata["Name"], d.version, str(d.locate_file("")))
                         for d in m.distributions()), h.hexdigest()]))
"""
            env = dict(os.environ, PYTHONNOUSERSITE="1")
            for name in _RESOURCE_ENV[:4]:
                env.pop(name, None)
            result = subprocess.run([executable, "-c", script], env=env, text=True,
                                    capture_output=True, timeout=10, check=True)
            external[executable] = json.loads(result.stdout)
    return {"python": sys.version, "executable": str(Path(sys.executable).resolve()),
            "platform": platform.platform(), "packages": packages,
            "path": [str(Path(entry or ".").resolve()) for entry in sys.path],
            "environment": environment, "resources": resources, "external": external,
            "proj_network": network.is_network_enabled(), "grib": grib}


def _inputs(conf):
    sources = {}
    for name, source in conf.sources.items():
        entries, excluded, overlaps = inventory_source_files(source)
        sources[name] = {
            "entries": entries, "excluded": excluded, "overlaps": overlaps,
            "files": [_file_identity(path) for entry in validation_items(
                "freshness", entries, source=name, unit="files",
                label=lambda entry: Path(entry["path"]).name)
                      for path in (entry["path"], *entry["aliases"])],
        }
    auxiliary = []
    region = conf.yaml_config["region"]
    if "track" in region:
        auxiliary.append(_file_identity(region["track"]["file"]))
    if checkpoint := region.get("tracker", {}).get("weights_file"):
        auxiliary.append(_file_identity(checkpoint))
    return {"sources": sources, "auxiliary": auxiliary}


def _fingerprint(conf):
    validation_progress("freshness", detail="Checking input-file identities")
    inputs = _inputs(conf)
    validation_progress("freshness", detail="Checking implementation and reader environment",
                        task="runtime")
    return {"implementation": _implementation_digest(),
            "runtime": _runtime_identity(conf, inputs=inputs), "inputs": inputs}


def _state(conf, *, child=False):
    settings = _CHILD_SETTINGS if child else _SETTINGS
    return {"settings": {key: getattr(conf, key) for key in settings},
            "parameters": {key: conf.simulation_parameter[key] for key in _PARAMETERS
                           if key in conf.simulation_parameter},
            "requests": conf.source_requests,
            "output_layouts": getattr(conf, "_bound_output_layouts", {})}


def _attach(conf, state, *, child=False):
    settings = _CHILD_SETTINGS if child else _SETTINGS
    if set(state) != {"settings", "parameters", "requests", "output_layouts"}:
        raise ValueError("Invalid prepared configuration state")
    if set(state["settings"]) != set(settings) or set(state["parameters"]) - set(_PARAMETERS):
        raise ValueError("Unexpected prepared settings")
    if set(state["requests"]) != set(conf.sources):
        raise ValueError("Prepared sources differ from the request")
    for key, value in state["settings"].items():
        setattr(conf, key, value)
    conf.simulation_parameter = {**conf.simulation_parameter, **state["parameters"]}
    conf.source_requests = state["requests"]
    conf._bound_output_layouts = state["output_layouts"]


def begin_validation(conf):
    """Capture input identity before fresh binding and revoke earlier clearance."""
    try:
        key = _digest(conf.yaml_config)
        path = _cache_path(conf, key)
        if path.is_symlink() or path.exists():
            path.unlink()
        ticket = {"key": key, "path": path, "fingerprint": _fingerprint(conf)}
        validation_history(conf, ticket)
        return ticket
    except _ERRORS as exc:
        log.info("Validation cache unavailable: %s", exc)
        return None


def _complete(conf, children, plans):
    if set(children) != set(conf.sources) or set(plans) != set(conf.sources):
        raise ValueError("Incomplete prepared source inventory")
    products = conf.simulation_parameter["request_plan"]["products"]
    if not products:
        raise ValueError("No complete selected products")
    for name, source in plans.items():
        binding = source["requests"]["binding"]
        if binding["status"] != "bound" or binding.get("deferred_checks"):
            raise ValueError("Unfinished prepared binding")
        if binding is not children[name].source_requests[name]["binding"]:
            raise ValueError("Prepared child binding differs from its source")
        for product in products:
            if product["source"] == name and product["product"] != "track":
                if product["product"] not in children[name]._bound_output_layouts:
                    raise ValueError("Missing prepared output layout")


def save_validation(ticket, conf, prepared):
    """Publish only a successful, unchanged, complete full-validation handoff."""
    try:
        if ticket is None:
            raise ValueError("Freshness identity unavailable")
        report, children, plans = prepared
        _complete(conf, children, plans)
        if _fingerprint(conf) != ticket["fingerprint"]:
            raise ValueError("Inputs or environment changed during validation")
        value = {"format": FORMAT, "key": ticket["key"],
                 "fingerprint": ticket["fingerprint"],
                 "validated_at": datetime.now(UTC).isoformat(),
                 "parent": _state(conf),
                 "children": {n: _state(c, child=True) for n, c in children.items()},
                 "report": {k: v for k, v in report.items() if k not in {
                     "sources", "products", "common_polar_target", "execution_resources",
                     "configuration", "setting_sources", "layouts", "memory_estimate",
                     "validation_cache"}}}
        path = _cache_path(conf, ticket["key"])
        path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
        fd, temporary = tempfile.mkstemp(prefix=".preparing-", dir=path.parent)
        try:
            with os.fdopen(fd, "w+b") as stream:
                validation_progress("cache_write", detail="Writing prepared metadata plan")
                write_archive(stream, value)
                stream.flush()
                stream.seek(0)
                validation_progress("cache_verify", detail="Reopening and verifying metadata plan")
                read_archive(stream)
                validation_progress("cache_publish", detail="Finalizing prepared metadata plan")
                os.fsync(stream.fileno())
            if _inputs(conf) != ticket["fingerprint"]["inputs"]:
                raise ValueError("Inputs changed during cache publication")
            validation_progress("cache_publish", detail="Publishing verified metadata plan")
            os.replace(temporary, path)
        finally:
            Path(temporary).unlink(missing_ok=True)
        return {"status": "saved", "key": ticket["key"], "format": FORMAT,
                "validated_at": value["validated_at"], "strategy": STRATEGY, "path": str(path)}
    except _ERRORS as exc:
        return {"status": "unavailable", "reason": str(exc)}


def restore_validation(conf, execution_options=None):
    """Restore a fresh handoff or return a miss without modifying configuration."""
    from frameit.core.configuration import resolved_configuration
    from frameit.core.coupled import _source_child
    from frameit.core.execution import ExecutionOptions
    from frameit.core.preflight import (
        _installed_dependency,
        _required_dependencies,
        describe_v3_resources,
    )

    try:
        key = _digest(conf.yaml_config)
        path = _cache_path(conf, key)
        if path.is_symlink():
            raise ValueError("Cache artifact is a symlink")
        if not path.parent.is_dir() or not os.access(path.parent, os.W_OK | os.X_OK):
            raise ValueError("Cache store is not writable; validation clearance is not revocable")
        with path.open("rb") as stream:
            value = read_archive(stream)
        if value["format"] != FORMAT or value["key"] != key:
            raise ValueError("Cache format or request differs")
        if value["fingerprint"] != _fingerprint(conf):
            raise ValueError("Input inventory, implementation or reader environment changed")
        current = resolved_configuration(conf, execution_options)
        expected = resolved_configuration(conf, ExecutionOptions.from_config(conf))
        if execution_options is None:
            current = expected
        for section in ("output", "metadata"):
            if current[section] != expected[section]:
                raise ValueError("Execution overrides differ from the validated request")
        _, errors = _required_dependencies(conf, execution_options)
        if errors:
            raise ValueError("Current selected dependencies are unavailable")
        destination = conf.output_dir
        while not destination.exists():
            destination = destination.parent
        if not destination.is_dir() or not os.access(destination, os.W_OK):
            raise ValueError("Current output destination is unwritable")
        requested_products = conf.simulation_parameter["request_plan"]["products"]
        stored_products = value["parent"]["parameters"]["request_plan"]["products"]
        for stored, requested in zip(stored_products, requested_products, strict=True):
            if any(stored[key] != requested[key]
                   for key in ("source", "product", "path", "fields")):
                raise ValueError("Cached products differ from the current request")
        candidate = copy(conf)
        candidate.simulation_parameter = dict(conf.simulation_parameter)
        _attach(candidate, value["parent"])
        children = {name: _source_child(conf, name) for name in conf.sources}
        if set(value["children"]) != set(children):
            raise ValueError("Cached child inventory differs")
        for name, child in children.items():
            _attach(child, value["children"][name], child=True)
        plans = candidate.simulation_parameter["request_plan"]["sources"]
        # Restore the shared binding references the binder normally publishes.
        for name, child in children.items():
            child.source_requests[name]["binding"] = plans[name]["requests"]["binding"]
            module = ({"netcdf4": "netCDF4"}.get(child.netcdf_engine, child.netcdf_engine)
                      if plans[name]["format"] == "netcdf" else
                      "eccodes" if plans[name]["format"] == "grib" else None)
            if module:
                _, error = _installed_dependency(
                    f"sources.{name}.reader", module, "Restore the selected reader.", code="E1006")
                if error:
                    raise ValueError("Current selected reader is unavailable")
        _complete(candidate, children, plans)
        report = value["report"]
        report.update(
            sources=plans, products=candidate.simulation_parameter["request_plan"]["products"],
            common_polar_target=candidate.simulation_parameter.get("common_polar_target"))
        report.update(describe_v3_resources(
            candidate, plans, execution_options,
            output_layouts={n: c._bound_output_layouts for n, c in children.items()}))
        for name, child in children.items():
            chunks = report["layouts"]["products"].get(f"{name}.polar")
            if chunks is not None:
                child.polar_output_chunks = dict(chunks["applied_settings"])
        info = {"status": "reused", "key": key, "format": FORMAT,
                "validated_at": value["validated_at"], "strategy": STRATEGY}
        warning_lists = [report.get("warnings", []),
                         candidate.simulation_parameter["request_plan"].get("warnings", []),
                         *(source["requests"]["binding"].get("warnings", [])
                           for source in plans.values())]
        if any(not isinstance(messages, list) or not all(isinstance(item, str) for item in messages)
               for messages in warning_lists):
            raise ValueError("Invalid cached warning records")
        for warning in dict.fromkeys(item for messages in warning_lists for item in messages):
            log.warning("%s", warning)
        report["validation_cache"] = info
        _attach(conf, value["parent"])
        return (report, children, plans), info
    except _ERRORS as exc:
        return None, {"status": "miss", "reason": str(exc)}
