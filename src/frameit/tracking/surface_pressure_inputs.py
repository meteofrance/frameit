"""Bind the surface trackers to selected, physically compatible NetCDF samples."""

from pathlib import Path

import xarray as xr

from frameit.core.configuration import field_selection
from frameit.processing.requests import source_field_metadata
from frameit.processing.wind_reference import (
    _metadata_frames,
    validate_pair_frame,
    wind_frame_override,
)
from frameit.utils.units import convert_units, unit_key, unit_metadata, validity_limits
from frameit.utils.validation_progress import validation_items

from .tracker_core import _tracker_horizontal_identity, _utrack_vertical_label


def require_mean_sea_level_pressure(attrs):
    """Canonical model field names are admitted only with compatible metadata."""
    if (attrs.get("standard_name") not in {
            None, "", "air_pressure_at_mean_sea_level", "air_pressure_at_sea_level"
    } or attrs.get("GRIB_typeOfLevel") not in {None, "", "meanSea"}
            or attrs.get("GRIB_level", 0) != 0):
        raise ValueError("Pressure metadata must describe mean sea-level pressure")


def require_instantaneous(name, attrs, record=None):
    if (attrs.get("temporal_kind") not in {None, "", "instantaneous"}
            or record is not None and record["time_bounds"] is not None
            and any(endpoint != record["time"] for endpoint in record["time_bounds"])):
        raise ValueError(f"{name}: surface tracking requires instantaneous values and time support")
    if attrs.get("kind") == "categorical":
        raise ValueError(f"{name}: surface tracking requires continuous physical values")


def _validate_vertical_labels(dataset, field, attrs, *, pressure):
    """Inspect only linked coordinates and actual dimensions of this field."""
    if pressure:
        require_mean_sea_level_pressure(attrs)
    elif (attrs.get("GRIB_typeOfLevel") not in {None, "", "heightAboveGround"}
          or attrs.get("GRIB_level", 10) != 10):
        raise ValueError(f"{field.name}: requires 10 m above-ground wind")
    linked = set(str(field.attrs.get(
        "coordinates", field.encoding.get("coordinates", ""))).split()) | set(field.dims)
    for name in linked:
        if name not in dataset:
            continue  # The ordinary request binding checks unresolved dependencies.
        coord = dataset[name]
        if not _utrack_vertical_label(name, coord.attrs):
            continue
        meta = coord.attrs
        if pressure:
            if (name != "meanSea" or coord.ndim or unit_key(meta.get("units")) != "1"
                    or coord.item() != 0):
                raise ValueError(
                    f"{field.name}: vertical metadata must describe mean sea-level pressure")
        elif (coord.ndim or meta.get("standard_name") != "height"
              or meta.get("positive", "up") != "up"
              or convert_units(coord, "distance").item() != 10.):
            raise ValueError(f"{field.name}: requires a scalar 10 m above-ground height")


def _bind_wind_pair(conf, names, owners):
    request = conf.source_requests[conf.source_name]
    declarations = []
    for pair in conf.sources[conf.source_name]["wind_pairs"]:
        selected = [field_selection(request, pair[key])[:2] for key in ("u", "v")]
        if tuple(item[0] for item in selected) == names and all(
                item[1] in {None, "surface"} for item in selected):
            declarations.append({**pair, "u": names[0], "v": names[1]})
    if len(declarations) > 1:
        raise ValueError("mslp_centroid: ambiguous 10-m wind declarations")
    if declarations:
        pair = dict(declarations[0], group="surface", reference_frame=declarations[0]["basis"])
        pair.pop("basis")
    else:
        evidence = {name: set() for name in names}
        for _, (owner, headers) in owners.items():
            for name in names:
                if name in headers:
                    evidence[name].update(_metadata_frames(headers[name], name)
                                          + _metadata_frames(owner.attrs, "Dataset"))
        if any(frames != {"earth"} for frames in evidence.values()):
            raise ValueError("mslp_centroid: wind basis is missing or conflicting; "
                             "declare sources.*.wind_pairs")
        pair = dict(group="surface", u=names[0], v=names[1], reference_frame="earth")
    if pair["reference_frame"] != "earth":
        raise ValueError("mslp_centroid requires Earth-relative 10-m winds; "
                         "prepare grid winds first")

    overrides = []
    for (path, _, _), (owner, headers) in owners.items():
        present = set(names) & headers.keys()
        if not present:
            continue
        # Validate against the owning file, including real projection scalars.
        # Split files may supply Earth-relative components but cannot establish
        # the special missing-projection exception for a complete MNH pair.
        probe = owner.copy(deep=False)
        for name in names:
            if name in present:
                probe[name].attrs = headers[name]
            else:
                probe[name] = xr.DataArray(0.)
        declaration = pair if present == set(names) else {**pair, "declaration": "split_pair"}
        validate_pair_frame(probe, declaration, conf)
        override = wind_frame_override(probe, declaration, conf)
        if override and (fact := {"file": path, "message": override}) not in overrides:
            overrides.append(fact)
    conf.wind_pairs = [pair]
    return overrides


def resolve_surface_tracker_support(conf, source, resources):
    method = conf.tracking_method
    if source["format"] != "netcdf" or source["model"] not in {"arome", "mesonh"}:
        raise ValueError(f"{method} requires an AROME or Meso-NH NetCDF source")
    native = source["model"] == "mesonh"
    pressure = "MSLP" if native else "prmsl"
    winds = (() if method == "mvc" else
             ("UM10", "VM10") if native else ("u10", "v10"))
    names = (pressure, *winds)
    pool = source["record_inventory"]
    grids = {}
    owners = {}
    reference_grid_id = None
    for name in names:
        records = [record for record in pool if record["name"] == name]
        identities = {record["field_id"] for record in records}
        if len(identities) != 1:
            raise ValueError(f"{method}: required input {name} missing or ambiguous "
                             "in selected metadata")
        field = source["fields"][next(iter(identities))]
        if name == pressure:
            reference_grid_id = records[0]["grid_id"]
        for record in validation_items(
                "tracker", records, source=conf.source_name, unit="samples",
                task=f"{method}:{name}",
                label=lambda record, name=name: (
                    f"{method} · {name} · {Path(record['locator']['path']).name}")):
            locator = record["locator"]
            path = locator["path"]
            owner = resources.open_netcdf(path, engine=conf.netcdf_engine)
            raw = owner[locator["variable"]]
            metadata = source_field_metadata(source, field, record=record, check_native=True)
            attrs = metadata["attributes"]
            require_instantaneous(name, attrs, record)
            _validate_vertical_labels(owner, raw, attrs, pressure=name == pressure)
            header = xr.DataArray(0., name=name, attrs=attrs)
            unit_metadata(header, "pressure" if name == pressure else "velocity")
            validity_limits(raw, packed=record.get("packed_validity", False))
            key = record["grid_id"]
            if key not in grids:
                grids[key] = _tracker_horizontal_identity(source, record, method)
            context = (path, record["time"], record.get("cycle"))
            owners.setdefault(context, (owner, {}))[1][name] = attrs
    if len(set(grids.values())) != 1:
        raise ValueError(f"{method}: required inputs must share the same horizontal grid")

    conf.wind_pairs = []
    conf.tracking_var_aliases = {"mslp": pressure}
    overrides = []
    if winds:
        conf.tracking_var_aliases.update(zip(("u10m", "v10m"), winds, strict=True))
        overrides = _bind_wind_pair(conf, winds, owners)
    return {
        "method": method, "inputs": {name: {} for name in names},
        "reference_grid_id": reference_grid_id,
        **({"wind_basis": "earth"} if winds else {}),
        **({"wind_reference_frame_overrides": overrides} if overrides else {}),
        "selected_time_count": len(source["selected_times"]),
        "value_checks": "pending execution; no scientific payload read during binding",
    }
