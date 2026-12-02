"""Exact synthetic atmosphere/ocean coupling does not authorise real time pairing."""

import json
import subprocess
import sys

import numpy as np
import pytest
import xarray as xr
import yaml

from frameit.core.coupled import bind_sources, prepare_sources
from frameit.core.configuration import write_template
from frameit.core.execution import execute_simulation
from frameit.core.preflight import collect_preflight, preflight
from frameit.core.settings_class import SimulationConfig
from frameit.testing.numerical.test_nemo_netcdf import component_scene, nemo_scene
from frameit.testing.numerical.test_pressure_centroid import vortex


def generated_tracker_document(directory, method):
    """Keep generated scientific declarations; request the track read by this test."""
    path = write_template("arome", directory / "frameit.yaml", coupling="nemo", tracking=method)
    raw = yaml.safe_load(path.read_text())
    ocean = nemo_scene().isel(time_counter=slice(0, 2))
    ocean.to_netcdf(directory / "ocean.nc", engine="h5netcdf")
    lon, lat, pressure, u, v = vortex()
    fraction = (np.log(pressure) - np.log(900.)) / (np.log(700.) - np.log(900.))
    lower = 2000. - 1000. * fraction
    horizontal = ("valid_time", "latitude", "longitude")
    vertical = ("valid_time", "isobaric", "latitude", "longitude")
    winds = {"units": "m s-1", "GRIB_uvRelativeToGrid": 0}
    atmosphere = xr.Dataset({
        "prmsl": (horizontal, np.stack([pressure * 100 + 20000] * 2), {"units": "Pa"}),
        "u10": (horizontal, np.stack([u] * 2), winds),
        "v10": (horizontal, np.stack([v] * 2), winds),
        "u": (vertical, np.broadcast_to(u, (2, 2, *u.shape)), winds),
        "v": (vertical, np.broadcast_to(v, (2, 2, *v.shape)), winds),
        "z": (vertical, np.stack([np.stack([lower, lower + 1000]) * 9.80665] * 2),
              {"units": "m2 s-2"}),
    }, coords={"valid_time": ocean.time_counter.values,
               "latitude": ("latitude", lat[:, 0], {"units": "degrees_north"}),
               "longitude": ("longitude", lon[0], {"units": "degrees_east"}),
               "isobaric": ("isobaric", [900., 700.], {"units": "hPa"})})
    if method == "mvc":
        atmosphere = atmosphere[["prmsl"]]
    elif method == "mslp_centroid":
        atmosphere = atmosphere[["prmsl", "u10", "v10"]]
    atmosphere.to_netcdf(directory / "atmosphere.nc", engine="h5netcdf")
    for name, source in raw["sources"].items():
        source["files"] = str(directory / f"{name}.nc")
    raw["region"]["width_km"] = {"x": 2., "y": 2.}
    raw["resources"] = {"native_threads": 1, "compute_workers": 1,
                        "synchronous_export": True, "export_workers": 1}
    raw["output"]["directory"] = str(directory / "out")
    raw["products"]["track"] = True
    return raw


@pytest.mark.parametrize("method", ["pressure_wind", "pressure_centroid", "mslp_centroid", "mvc"])
def test_generated_arome_nemo_tracker_runs(tmp_path, method):
    raw = generated_tracker_document(tmp_path, method)
    result = execute_simulation(SimulationConfig.from_mapping_with_model_preset(raw))
    assert result.ok, result
    track = next(p["path"] for p in result.products if p["role"] == "track")
    ocean = next(p["path"] for p in result.products if p["role"] == "model_grid" and p["source"] == "ocean")
    subprocess.run([sys.executable, "-c", """
import sys, numpy as np, xarray as xr, yaml
with xr.open_dataset(sys.argv[1]) as track:
    np.testing.assert_allclose(track.longitude, 60., atol=.01)
    np.testing.assert_allclose(track.latitude, -20., atol=.01)
    assert track.sizes['time'] == 2
    sources = yaml.safe_load(open(sys.argv[4]))['sources']
    assert sources['atmosphere']['tracker_support']['operation_time_count'] == 2
    assert sources['atmosphere']['tracker_support']['selected_time_count'] == 2
    atmosphere = next(grid for grid in sources['atmosphere']['region']['grids'].values()
                      if 'native_x_indices' in grid)
    ocean = next(grid for grid in sources['ocean']['region']['grids'].values()
                 if 'native_x_indices' in grid)
    assert not np.array_equal(atmosphere['native_x_indices'], ocean['native_x_indices'])
with xr.open_dataset(sys.argv[2]) as out, xr.open_dataset(sys.argv[3]) as source:
    for t in (0, 1):
        expected = source.votemper.isel(time_counter=t, deptht=[0],
            y=out.y_source_native_index[t].values.astype(int), x=out.x_source_native_index[t].values.astype(int))
        np.testing.assert_array_equal(out.votemper[t], expected)
    assert out.votemper.attrs['cell_methods'] == source.votemper.attrs['cell_methods']
    assert out.deptht.attrs['positive'] == 'down'
    assert not any(name in out for name in ('u10', 'v10', 'wind_speed'))
assert 'frameit' not in sys.modules
""", track, ocean, str(tmp_path / "ocean.nc"), str(tmp_path / "out/run-provenance.yaml")], check=True)


@pytest.mark.parametrize("problem,message", [
    ("missing_height", "z"), ("wind_basis", "Conflicting"), ("one_common_time", "at least two"),
])
def test_generated_arome_nemo_centroid_rejects_invalid_inputs(tmp_path, problem, message):
    raw = generated_tracker_document(tmp_path, "pressure_centroid")
    name = "ocean" if problem == "one_common_time" else "atmosphere"
    path = tmp_path / f"{name}.nc"
    with xr.open_dataset(path, engine="h5netcdf") as source:
        source = source.load()
    if problem == "missing_height":
        source = source.drop_vars("z")
    elif problem == "wind_basis":
        source.u.attrs["GRIB_uvRelativeToGrid"] = 1
    else:
        source = source.isel(time_counter=[0])
    source.to_netcdf(path, engine="h5netcdf", mode="w")
    with pytest.raises(ValueError, match=message):
        bind_sources(SimulationConfig.from_mapping_with_model_preset(raw))
    assert not (tmp_path / "out").exists()


def coupled_document(directory, *, moving=False, exact=True, scalar_polar=False):
    sources = {}
    times = nemo_scene().time_counter.values[:2]
    atmospheric_times = times if exact else times - np.timedelta64(30, "m")
    atmosphere = []
    for name, value in (("prmsl", 100000.), ("u10", 0.), ("v10", 3.)):
        ds = xr.Dataset({name: (("valid_time", "latitude", "longitude"),
                                np.full((2, 9, 9), value), {
                                    "units": "Pa" if name == "prmsl" else "m s-1"})},
                        coords={"valid_time": atmospheric_times,
                                "time": xr.DataArray(np.datetime64("2024-12-11", "ns"),
                                                     attrs={"standard_name": "forecast_reference_time"}),
                                "latitude": ("latitude", -20. + np.arange(-4, 5)*.008, {"units": "degrees_north"}),
                                "longitude": ("longitude", 60. + np.arange(-4, 5)*.008/np.cos(np.deg2rad(20.)),
                                              {"units": "degrees_east"})})
        path = directory / f"{name}.nc"
        ds.to_netcdf(path)
        atmosphere.append(str(path))
    sources["atmosphere"] = {"model": "arome", "format": "netcdf", "files": atmosphere,
        "wind_pairs": [{"u": "u10", "v": "v10", "basis": "earth"}],
        "variables": {"2d": ["prmsl", "u10", "v10"]}}
    ocean_files = []
    for source, depth, field, dx, dy in (("nemo_t", "deptht", "votemper", 0., 0.),
                                       ("nemo_u", "depthu", "vozocrtx", .006, 0.),
                                       ("nemo_v", "depthv", "vomecrty", 0., .006),
                                       ("nemo_w", "depthw", "vovecrtz", 0., 0.)):
        ds = nemo_scene() if source == "nemo_t" else component_scene(depth, field, shift_x=dx, shift_y=dy)
        ds = ds.isel(time_counter=slice(0, 2))
        if scalar_polar and source == "nemo_t":
            ds.votemper.values[0, :, 3, 3] = np.nan
        path = directory / f"{source}.nc"
        ds.to_netcdf(path)
        ocean_files.append(str(path))
    sources["ocean"] = {"model": "nemo", "format": "netcdf", "files": ocean_files,
        "variables": {"3d": ["votemper", "vozocrtx", "vomecrty", "vovecrtz"]}}
    raw = {"schema_version": 3, "run": {"name": "coupled-ocean"},
           "sources": sources,
           "region": {"center": {"latitude": -20., "longitude": 60.},
                      "width_km": {"x": 2., "y": 2.},
                      "sources_coupling_time_association": "common"},
           "products": {"model_grid": True, "track": True},
           "resources": {"native_threads": 1, "compute_workers": 1,
                         "synchronous_export": True, "export_workers": 1},
           "output": {"directory": str(directory / "out"), "overwrite": False}}
    if moving:
        track = directory / "track.nc"
        xr.Dataset({"latitude": ("time", [-20., -19.99], {"units": "degrees_north"}),
                    "longitude": ("time", [60., 60. + .01/np.cos(np.deg2rad(20.))],
                                  {"units": "degrees_east"})},
                   coords={"time": times}).to_netcdf(track)
        raw["region"].pop("center")
        raw["region"]["track"] = {"file": str(track)}
    if scalar_polar:
        raw["region"]["width_km"] = {"x": 4., "y": 4.}
        raw["products"]["polar"] = {"radius_km": 2., "shared_grid": True, "azimuth_count": 8,
            "fields": {"atmosphere": ["prmsl"], "ocean": ["votemper"]}}
        sources["atmosphere"]["field_metadata"] = {"prmsl": {"kind": "continuous"}}
        sources["ocean"]["field_metadata"] = {"votemper": {"kind": "continuous"}}
    return raw


@pytest.mark.parametrize("moving", [False, True])
@pytest.mark.parametrize("synchronous", [True, False])
def test_nemo_arome_exact_track_maps_each_grid_independently(tmp_path, moving, synchronous, monkeypatch):
    import builtins

    raw = coupled_document(tmp_path, moving=moving)
    raw["resources"]["synchronous_export"] = synchronous
    original = builtins.__import__

    def base_only(name, *args, **kwargs):
        if name.split(".")[0] in {"xesmf", "ESMF", "esmpy", "epygram", "cfgrib", "eccodes", "zarr"}:
            raise AssertionError(f"Base coupled path attempted {name}")
        return original(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", base_only)
    result = execute_simulation(SimulationConfig.from_mapping_with_model_preset(raw))
    assert result.ok, result
    products = {p["source"]: p["path"] for p in result.products if p["role"] == "model_grid"}
    assert set(products) == {"atmosphere", "ocean"}
    subprocess.run([sys.executable, "-c", """
import json, sys, xarray as xr, numpy as np
from pathlib import Path
paths, moving = json.loads(sys.argv[1]), sys.argv[2] == 'True'
datasets = {name: xr.open_dataset(path) for name,path in paths.items()}
try:
    a = datasets['atmosphere']
    assert a.forecast_reference_time.values == np.datetime64('2024-12-11')
    for name, data in datasets.items():
        np.testing.assert_array_equal(data.time, a.time)
        assert data.attrs['source_id'] == name
    for name, x0, y0 in [('nemo_t',2,2),('nemo_u',1,2),('nemo_v',2,1),('nemo_w',2,2)]:
        data = datasets['ocean']
        field = {'nemo_t':'votemper','nemo_u':'vozocrtx','nemo_v':'vomecrty','nemo_w':'vovecrtz'}[name]
        yd, xd = data[field].dims[-2:]
        x = next(value for key,value in data[field].coords.items()
                 if key.endswith('_source_native_index') and value.dims == ('time',xd))
        y = next(value for key,value in data[field].coords.items()
                 if key.endswith('_source_native_index') and value.dims == ('time',yd))
        np.testing.assert_array_equal(x[0], np.arange(x0,x0+3))
        np.testing.assert_array_equal(y[0], np.arange(y0,y0+3))
        np.testing.assert_array_equal(x[1], np.arange(x0,x0+3) + int(moving))
        np.testing.assert_array_equal(y[1], np.arange(y0,y0+3) + int(moving))
        assert data.time.attrs['bounds'] in data
        assert 'time_centered_bounds' in data
        assert 'horizontal_wind_representation' not in data.attrs
        with xr.open_dataset(Path(sys.argv[3])/f'{name}.nc') as source:
            for t in (0,1):
                expected = source[field].isel(time_counter=t,y=y[t].values.astype(int),
                                               x=x[t].values.astype(int))
                np.testing.assert_array_equal(data[field][t],expected)
finally:
    for data in datasets.values(): data.close()
assert 'frameit' not in sys.modules
""", json.dumps(products), str(moving), str(tmp_path)], check=True)
    provenance = yaml.safe_load((tmp_path / "out/run-provenance.yaml").read_text())
    assert provenance["time_alignment"]["policy"] == "common"
    assert provenance["sources"]["ocean"]["model"] == "nemo"


def test_real_layout_half_hour_means_have_no_exact_overlap(tmp_path):
    raw = coupled_document(tmp_path, exact=False)
    with pytest.raises(ValueError, match="no exact common timestamps"):
        prepare_sources(SimulationConfig.from_mapping_with_model_preset(raw))
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize("strict", [False, True])
def test_nemo_arome_missing_records_and_retired_policy_fail_before_alignment(tmp_path, strict):
    raw = coupled_document(tmp_path)
    path = tmp_path / "nemo_t.nc"
    with xr.open_dataset(path) as source:
        subset = source.isel(time_counter=[0]).load()
    short = tmp_path / "short.nc"
    subset.to_netcdf(short)
    raw["sources"]["ocean"]["files"][0] = str(short)
    if strict:
        # V3 has no equal-timeline policy; do not silently substitute its different exact policy.
        raw["region"]["sources_coupling_time_association"] = "strict"
        with pytest.raises(ValueError, match="region.sources_coupling_time_association"):
            prepare_sources(SimulationConfig.from_mapping_with_model_preset(raw))
    else:
        conf = SimulationConfig.from_mapping_with_model_preset(raw)
        with pytest.raises(ValueError, match="votemper unavailable at selected times"):
            prepare_sources(conf)
    assert not (tmp_path / "out").exists()


def test_nemo_arome_outside_grid_fails_without_edge_substitution(tmp_path):
    raw = coupled_document(tmp_path)
    raw["region"]["center"] = {"latitude": -20.031, "longitude": 60.}
    with pytest.raises(ValueError, match="outside a selected source grid|outside"):
        execute_simulation(SimulationConfig.from_mapping_with_model_preset(raw))
    assert not (tmp_path / "out").exists()


def test_nemo_arome_shared_scalar_targets_preserve_source_times_and_masks(tmp_path, monkeypatch):
    pytest.importorskip("xesmf")
    from frameit.processing.polar import polar_proj

    for name in ("wind_names", "normalize_winds", "add_speed_from_uv_dict", "add_vrad_vtan_from_polar_dict"):
        original = getattr(polar_proj, name)
        conf_index = 0 if name == "wind_names" else 1

        def atmosphere_only(*args, _original=original, _index=conf_index, **kwargs):
            if args[_index].atm_model == "NEMO":
                raise AssertionError("NEMO scalar polar sampling called an atmospheric wind helper")
            return _original(*args, **kwargs)

        monkeypatch.setattr(polar_proj, name, atmosphere_only)
    raw = coupled_document(tmp_path, scalar_polar=True)
    result = execute_simulation(SimulationConfig.from_mapping_with_model_preset(raw))
    assert result.ok, result
    products = {p["source"]: p["path"] for p in result.products if p["role"] == "polar"}
    assert set(products) == {"atmosphere", "ocean"}
    subprocess.run([sys.executable, "-c", """
import json, sys, xarray as xr, numpy as np
paths = json.loads(sys.argv[1])
with xr.open_dataset(paths['atmosphere']) as a, xr.open_dataset(paths['ocean']) as n:
    for name in ['time','radius','azimuth','center_longitude','center_latitude']:
        np.testing.assert_array_equal(a[name],n[name])
    np.testing.assert_array_equal(a.longitude,n.longitude)
    np.testing.assert_array_equal(a.latitude,n.latitude)
    assert n.time.attrs['bounds'] in n and 'time_centered_bounds' in n
    assert n.votemper.attrs['cell_methods'] == 'time: mean (interval: 240 s)'
    assert np.isfinite(a.prmsl).all()
    assert np.isnan(n.votemper.isel(time=0,radius=0)).all()
assert 'frameit' not in sys.modules
""", json.dumps(products)], check=True)
    provenance = yaml.safe_load((tmp_path / "out/run-provenance.yaml").read_text())
    assert provenance["common_polar_target"]["verification"] == (
        "exact_coordinates_at_associated_centres")


def test_nemo_arome_shared_target_budget_fails_before_outputs(tmp_path):
    raw = coupled_document(tmp_path, scalar_polar=True)
    raw["products"]["polar"]["processing"] = {"max_target_points": 1}
    with pytest.raises(ValueError, match="requires .* points|max_target_points"):
        preflight(SimulationConfig.from_mapping_with_model_preset(raw))
    assert not (tmp_path / "out").exists()


def test_nemo_arome_forecast_cycle_identity_is_not_the_sample_clock(tmp_path):
    raw = coupled_document(tmp_path)
    with xr.open_dataset(tmp_path / "u10.nc") as source:
        changed = source.load().assign_coords(time=np.datetime64("2024-12-11T06", "ns"))
    changed.time.attrs["standard_name"] = "forecast_reference_time"
    path = tmp_path / "different-cycle.nc"
    changed.to_netcdf(path)
    raw["sources"]["atmosphere"]["files"][1] = str(path)
    with pytest.raises(ValueError, match="forecast cycle"):
        prepare_sources(SimulationConfig.from_mapping_with_model_preset(raw))


@pytest.mark.parametrize("strict", [False, True])
def test_nemo_arome_prescribed_track_coverage_remains_exact(tmp_path, strict):
    raw = coupled_document(tmp_path, moving=True)
    with xr.open_dataset(tmp_path / "track.nc") as source:
        short = source.isel(time=[0]).load()
    path = tmp_path / "short-track.nc"
    short.to_netcdf(path)
    raw["region"]["track"]["file"] = str(path)
    raw["region"]["sources_coupling_time_association"] = "strict" if strict else "common"
    if strict:
        with pytest.raises(ValueError, match="region.sources_coupling_time_association"):
            SimulationConfig.from_mapping_with_model_preset(raw)
    else:
        conf = SimulationConfig.from_mapping_with_model_preset(raw)
        prepare_sources(conf)
        assert len(conf.simulation_parameter["region_alignment"]["selected_times"]) == 1


def test_nemo_arome_interrupted_export_and_overwrite_protection(tmp_path, monkeypatch):
    from frameit.io import netcdf_export

    raw = coupled_document(tmp_path)
    original = netcdf_export.write_dataset_netcdf

    def interrupted(ds, path, **kwargs):
        if ".ocean.model_grid." in str(path):
            raise OSError("synthetic interrupted ocean export")
        return original(ds, path, **kwargs)

    monkeypatch.setattr(netcdf_export, "write_dataset_netcdf", interrupted)
    conf = SimulationConfig.from_mapping_with_model_preset(raw)
    with pytest.raises(OSError, match="interrupted ocean export"):
        execute_simulation(conf)
    status = yaml.safe_load((conf.output_dir / "run-status.yaml").read_text())
    assert status["state"] == "failed"
    complete = conf.output_dir / "products/coupled-ocean.atmosphere.model_grid.nc"
    assert complete.exists()
    with xr.open_dataset(complete) as out:
        assert out.sizes["time"] == 2
    assert not list(conf.output_dir.rglob("*.tmp"))
    assert not (conf.output_dir / "products/coupled-ocean.ocean.model_grid.nc").exists()
    before = complete.read_bytes()
    monkeypatch.setattr(netcdf_export, "write_dataset_netcdf", original)
    with pytest.raises(FileExistsError):
        execute_simulation(SimulationConfig.from_mapping_with_model_preset(raw))
    assert complete.read_bytes() == before


def test_nemo_products_zarr_roundtrip(tmp_path):
    pytest.importorskip("zarr")
    raw = coupled_document(tmp_path, moving=True)
    raw["output"]["format"] = "zarr"
    preview = collect_preflight(raw, check_output=False)
    assert not preview.errors, "\n".join(error.message for error in preview.errors)
    horizontal = {dimension for product in preview.facts["products"]
                  if product["product"] == "model_grid"
                  for dimensions in product["dimensions"].values() for dimension in dimensions[-2:]}
    raw["output"]["writer"] = {
        "chunks": {"time": 1, "deptht": 1, "depthu": 1, "depthv": 1, "depthw": 1,
                   **dict.fromkeys(horizontal, 2)},
        "shards": {"time": 2, "deptht": 2, "depthu": 2, "depthv": 2, "depthw": 2,
                   **dict.fromkeys(horizontal, 4)}}
    result = execute_simulation(SimulationConfig.from_mapping_with_model_preset(raw))
    assert result.ok, result
    products = {p["source"]: p["path"] for p in result.products if p["role"] == "model_grid"}
    subprocess.run([sys.executable, "-c", """
import json,sys,xarray as xr,numpy as np,zarr
from pathlib import Path
paths=json.loads(sys.argv[1]); root=Path(sys.argv[2])
for source,field,depth in [('nemo_t','votemper','deptht'),('nemo_u','vozocrtx','depthu'),('nemo_v','vomecrty','depthv'),('nemo_w','vovecrtz','depthw')]:
    with xr.open_zarr(paths['ocean'],consolidated=False) as out,xr.open_dataset(root/f'{source}.nc') as src:
        yd,xd=out[field].dims[-2:]
        x=next(value for key,value in out[field].coords.items()
               if key.endswith('_source_native_index') and value.dims==('time',xd))
        y=next(value for key,value in out[field].coords.items()
               if key.endswith('_source_native_index') and value.dims==('time',yd))
        for t in (0,1):
            expected=src[field].isel(time_counter=t,y=y[t].values.astype(int),x=x[t].values.astype(int))
            np.testing.assert_array_equal(out[field][t],expected)
        np.testing.assert_array_equal(out.time,src.time_counter)
        np.testing.assert_array_equal(out[depth],src[depth])
        np.testing.assert_array_equal(out[f'{depth}_source_native_index'],[0,1])
        for bounds in [f'{depth}_bounds','time_counter_bounds','time_centered_bounds']:
            np.testing.assert_array_equal(out[bounds],src[bounds])
        for attr in ['units','standard_name','long_name','cell_methods']:
            assert out[field].attrs.get(attr)==src[field].attrs.get(attr)
        assert out.attrs['source_id']=='ocean'
        assert 'horizontal_wind_representation' not in out.attrs
        array=zarr.open_group(paths['ocean'],mode='r')[field]
        assert array.chunks==(1,1,2,2) and array.shards==(2,2,4,4)
with xr.open_zarr(paths['atmosphere'],consolidated=False) as a:
    assert a.forecast_reference_time.values==np.datetime64('2024-12-11')
assert 'frameit' not in sys.modules
""", json.dumps(products), str(tmp_path)], check=True)


def preceding_inventory():
    target = [f"2024-12-11T0{h}:00:00.000000000" for h in (0, 1, 2)]
    source = ["2024-12-11T00:30:00.000000000", "2024-12-11T01:30:00.000000000"]
    return {"atmosphere": [{"path": "atmosphere.nc", "times": target, "reference_times": [target[0]],
                            "temporal_fields": {"pressure": {"GRIB_stepType": "instant"}}}],
            "ocean": [{"path": "ocean.nc", "times": source, "reference_times": [],
                        "temporal_fields": {"temperature": {"cell_methods": "time: mean (interval: 240 s)",
                                                              "online_operation": "average"}},
                        "time_cells": [{"source_time": source[i], "start": target[i], "end": target[i+1]}
                                       for i in (0, 1)]}]}


def preceding_document(directory, *, moving=False, scalar_polar=False):
    raw = coupled_document(directory, scalar_polar=scalar_polar)
    raw["region"]["sources_coupling_time_association"] = "preceding_hour"
    times = np.array(["2024-12-11T00", "2024-12-11T01", "2024-12-11T02"], dtype="datetime64[ns]")
    for name in ("prmsl", "u10", "v10"):
        path = directory / f"{name}.nc"
        with xr.open_dataset(path) as source:
            ds = source.isel(valid_time=[0, 0, 1]).load().assign_coords(valid_time=times)
        ds[name].attrs["GRIB_stepType"] = "instant"
        ds.to_netcdf(path)
    if moving:
        track = directory / "track.nc"
        xr.Dataset({"latitude": ("time", [-20., -20., -19.99], {"units": "degrees_north"}),
                    "longitude": ("time", [60., 60., 60. + .01/np.cos(np.deg2rad(20.))],
                                  {"units": "degrees_east"})},
                   coords={"time": times}).to_netcdf(track)
        raw["region"].pop("center")
        raw["region"]["track"] = {"file": str(track)}
    return raw


@pytest.mark.parametrize("moving,synchronous,engine", [
    (False, True, "h5netcdf"), (True, True, "h5netcdf"),
    (False, False, "h5netcdf"), (True, False, "h5netcdf"), (True, True, "zarr")])
def test_preceding_hour_coupled_native_copies_and_replay(
        tmp_path, moving, synchronous, engine, capfd):
    if engine == "zarr":
        pytest.importorskip("zarr")
    raw = preceding_document(tmp_path, moving=moving)
    raw["resources"]["synchronous_export"] = synchronous
    raw["output"]["format"] = "zarr" if engine == "zarr" else "netcdf"
    if engine != "zarr":
        raw["output"]["writer"] = {"engine": engine}
    conf = SimulationConfig.from_mapping_with_model_preset(raw)
    result = execute_simulation(conf)
    assert result.ok, result
    assert "preceding_hour omits" in capfd.readouterr().err
    alignment = yaml.safe_load((conf.output_dir / "run-provenance.yaml").read_text())["time_alignment"]
    assert alignment["omitted_pairings"] == [{"coupling_time": "2024-12-11T00:00:00.000000000",
                                            "missing_sources": ["ocean"]}]
    products = {p["source"]: p["path"] for p in result.products if p["role"] == "model_grid"}
    subprocess.run([sys.executable, "-c", """
import json, sys, numpy as np, xarray as xr
from pathlib import Path
products = json.loads(sys.argv[1]); root = Path(sys.argv[2]); engine = sys.argv[3]
target = np.array(['2024-12-11T01','2024-12-11T02'],dtype='datetime64[ns]')
native = np.array(['2024-12-11T00:30','2024-12-11T01:30'],dtype='datetime64[ns]')
for name,path in products.items():
    with (xr.open_zarr(path,consolidated=False) if engine == 'zarr' else xr.open_dataset(path)) as out:
        if name == 'atmosphere':
            np.testing.assert_array_equal(out.time,target)
            assert out.forecast_reference_time.values == np.datetime64('2024-12-11')
            continue
        np.testing.assert_array_equal(out.time,native)
        np.testing.assert_array_equal(out.center_time,target)
        np.testing.assert_array_equal(out.time_centered,native)
        assert out.time.attrs['bounds'] == 'time_counter_bounds'
        for source,field in [('nemo_t','votemper'),('nemo_u','vozocrtx'),('nemo_v','vomecrty'),('nemo_w','vovecrtz')]:
            yd,xd=out[field].dims[-2:]
            x=next(value for key,value in out[field].coords.items()
                   if key.endswith('_source_native_index') and value.dims==('time',xd))
            y=next(value for key,value in out[field].coords.items()
                   if key.endswith('_source_native_index') and value.dims==('time',yd))
            with xr.open_dataset(root/f'{source}.nc') as src:
                for t in (0,1):
                    expected = src[field].isel(time_counter=t,y=y[t].values.astype(int),x=x[t].values.astype(int))
                    np.testing.assert_array_equal(out[field][t],expected)
                for bound in ['time_counter_bounds','time_centered_bounds']:
                    np.testing.assert_array_equal(out[bound],src[bound])
                assert out[field].attrs['cell_methods'] == src[field].attrs['cell_methods']
        assert out.attrs['time_association'] == 'preceding_hour'
assert 'frameit' not in sys.modules
""", json.dumps(products), str(tmp_path), engine], check=True)
    replay = SimulationConfig.from_yaml_with_model_preset(conf.output_dir / "resolved-config.yaml")
    assert replay.time_alignment == "preceding_hour"
    prepare_sources(replay, check_output=False)
    assert replay.simulation_parameter["time_alignment"] == alignment


@pytest.mark.parametrize("problem", ["mean", "instant", "bounds", "format"])
def test_preceding_hour_inventory_validates_raw_selected_field_metadata(tmp_path, problem):
    raw = preceding_document(tmp_path)
    if problem == "format":
        raw["sources"]["atmosphere"]["format"] = "grib"
    else:
        path = tmp_path / ("u10.nc" if problem == "instant" else "nemo_t.nc")
        with xr.open_dataset(path) as source:
            ds = source.load()
        if problem == "instant":
            ds.u10.attrs.pop("GRIB_stepType")
        elif problem == "mean":
            ds.votemper.attrs["cell_methods"] = "time: point"
        else:
            ds = ds.drop_vars(["time_counter_bounds", "time_centered_bounds"])
        ds.to_netcdf(path)
    with pytest.raises(ValueError, match="instant|mean|bounds|NetCDF|format"):
        prepare_sources(SimulationConfig.from_mapping_with_model_preset(raw))
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize("shared", [False, True])
def test_preceding_hour_polar_budget_counts_selected_pairs(tmp_path, shared):
    raw = preceding_document(tmp_path, scalar_polar=True)
    raw["products"]["polar"].update(shared_grid=shared, processing={"max_target_points": 48},
                                   radial_step_km=1.2)
    conf = SimulationConfig.from_mapping_with_model_preset(raw)
    plan, _, _ = bind_sources(conf)
    assert len(conf.simulation_parameter["region_alignment"]["selected_times"]) == 2
    for name in ("atmosphere", "ocean"):
        assert len(plan["sources"][name]["requests"]["binding"]["polar_plan"]["source_times"]) == 2
    raw["products"]["polar"]["processing"]["max_target_points"] = 47
    with pytest.raises(ValueError, match="requires .* points|max_target_points"):
        bind_sources(SimulationConfig.from_mapping_with_model_preset(raw))
    assert not (tmp_path / "out").exists()


def test_preceding_hour_scalar_polar_keeps_native_clock_and_bounds(tmp_path):
    pytest.importorskip("xesmf")
    raw = preceding_document(tmp_path, moving=True, scalar_polar=True)
    for path in raw["sources"]["ocean"]["files"]:
        with xr.open_dataset(path) as source:
            ds = source.load()
        for name in ("time_counter", "time_centered",
                     "time_counter_bounds", "time_centered_bounds"):
            ds[name].encoding.update(calendar="gregorian", units="seconds since 1800-01-01")
        ds.to_netcdf(path)
    result = execute_simulation(SimulationConfig.from_mapping_with_model_preset(raw))
    assert result.ok, result
    products = {p["source"]: p["path"] for p in result.products if p["role"] == "polar"}
    with xr.open_dataset(products["atmosphere"]) as a, xr.open_dataset(products["ocean"]) as n:
        for name in ("radius", "azimuth", "center_time", "center_longitude", "center_latitude"):
            np.testing.assert_array_equal(a[name], n[name])
        np.testing.assert_array_equal(n.time, np.array([
            "2024-12-11T00:30", "2024-12-11T01:30"], dtype="datetime64[ns]"))
        np.testing.assert_array_equal(n.center_time, a.time)
        np.testing.assert_array_equal(n.time_centered, n.time)
        assert n.time.attrs["bounds"] in n
        assert n.votemper.attrs["cell_methods"] == "time: mean (interval: 240 s)"
        assert n.time_centered.encoding["calendar"] == "gregorian"
        assert n.time.encoding["calendar"] == "gregorian"
        assert np.isnan(n.votemper.isel(time=0, radius=0)).all()


def test_preceding_hour_file_selection_uses_native_not_reference_times(tmp_path):
    raw = preceding_document(tmp_path)
    paths = []
    with xr.open_dataset(tmp_path / "nemo_t.nc") as source:
        for index in (0, 1):
            path = tmp_path / f"part-{index}.nc"
            source.isel(time_counter=[index]).to_netcdf(path)
            paths.append(str(path))
    raw["sources"]["ocean"]["files"][:1] = paths
    conf = SimulationConfig.from_mapping_with_model_preset(raw)
    _, children, _ = prepare_sources(conf)
    selected = children["ocean"].input_files
    assert [path for path in selected if path in paths] == paths
    assert set(selected) == set(paths + [str(tmp_path / f"nemo_{grid}.nc") for grid in ("u", "v", "w")])
    assert len(conf.simulation_parameter["region_alignment"]["selected_times"]) == 2


def test_preceding_hour_polar_fractional_packed_depths_are_not_rounded(tmp_path):
    pytest.importorskip("xesmf")
    raw = preceding_document(tmp_path, scalar_polar=True)
    path = tmp_path / "nemo_t.nc"
    with xr.open_dataset(path) as source:
        ds = source.load()
    attrs = dict(ds.deptht.attrs)
    ds = ds.assign_coords(deptht=("deptht", [1.25, 3.75], attrs))
    ds.deptht.encoding.update(dtype="int16", scale_factor=.25, _FillValue=-32768)
    ds.to_netcdf(path)
    result = execute_simulation(SimulationConfig.from_mapping_with_model_preset(raw))
    assert result.ok, result
    product = next(p["path"] for p in result.products if p["role"] == "polar" and p["source"] == "ocean")
    subprocess.run([sys.executable, "-c", """
import sys, xarray as xr, numpy as np
with xr.open_dataset(sys.argv[1]) as out:
    np.testing.assert_array_equal(out.deptht,[1.25,3.75])
assert 'frameit' not in sys.modules
""", product], check=True)


@pytest.mark.parametrize("across_files", [False, True])
def test_preceding_hour_duplicate_physical_records_fail_instead_of_deduplicating(tmp_path, across_files):
    raw = preceding_document(tmp_path)
    path = tmp_path / "nemo_t.nc"
    with xr.open_dataset(path) as source:
        ds = source.load()
    if across_files:
        other = tmp_path / "duplicate.nc"
        ds["votemper"] = ds.votemper + 100.
        ds.votemper.attrs["cell_methods"] = "time: mean (interval: 240 s)"
        ds.votemper.attrs["units"] = "degC"
        ds.to_netcdf(other)
        raw["sources"]["ocean"]["files"].append(str(other))
    else:
        duplicate = ds.isel(time_counter=[0, 0, 1])
        duplicate.votemper.values[1] += 100.
        duplicate.to_netcdf(path)
    with pytest.raises(ValueError, match="[Dd]uplicate|[Oo]verlapping"):
        prepare_sources(SimulationConfig.from_mapping_with_model_preset(raw))
    assert not (tmp_path / "out").exists()


def test_preceding_hour_complementary_providers_can_repeat_clock_metadata(tmp_path):
    raw = preceding_document(tmp_path)
    path = tmp_path / "nemo_t.nc"
    with xr.open_dataset(path) as source:
        extra = source.load().rename({"votemper": "other_temperature"})
    other = tmp_path / "complement.nc"
    extra.to_netcdf(other)
    spec = raw["sources"]["ocean"]
    spec["files"].append(str(other))
    spec["variables"]["3d"].append("other_temperature")
    conf = SimulationConfig.from_mapping_with_model_preset(raw)
    prepare_sources(conf)
    assert len(conf.simulation_parameter["region_alignment"]["selected_times"]) == 2


def test_preceding_hour_selects_bounds_not_nearest_and_warns(caplog):
    from frameit.core.time_association import align_preceding_hour

    inventory = preceding_inventory()
    result = align_preceding_hour(inventory, "atmosphere", {"atmosphere": "AROME", "ocean": "NEMO"})
    target = inventory["atmosphere"][0]["times"]
    assert result["selected_times"] == target[1:]
    assert result["omitted_pairings"] == [{"coupling_time": target[0], "missing_sources": ["ocean"]}]
    assert "[W1402]" in caplog.text and "omit" in caplog.text.lower()
    assert target[0] in caplog.text
    mappings = result["sources"]["ocean"]["associations"]
    assert [m["source_time"] for m in mappings] == inventory["ocean"][0]["times"]
    assert [m["interval_end"] for m in mappings] == target[1:]
    assert [m["interval_start"] for m in mappings] == target[:2]
    assert [m["offset_seconds"] for m in mappings] == [-1800., -1800.]


@pytest.mark.parametrize("problem", ["no_bounds", "duration", "outside", "ambiguous", "mean", "instant", "profile", "collision"])
def test_preceding_hour_rejects_unresolved_inputs(problem):
    from frameit.core.time_association import align_preceding_hour

    inventory = preceding_inventory()
    ocean = inventory["ocean"][0]
    models = {"atmosphere": "AROME", "ocean": "NEMO"}
    if problem == "no_bounds":
        ocean.pop("time_cells")
    elif problem == "duration":
        ocean["time_cells"][0]["start"] = "2024-12-11T00:15:00.000000000"
    elif problem == "outside":
        ocean["time_cells"][0]["source_time"] = "2024-12-10T23:30:00.000000000"
    elif problem == "ambiguous":
        other = dict(ocean["time_cells"][0], source_time="2024-12-11T00:45:00.000000000")
        ocean["time_cells"].append(other)
        ocean["times"].append(other["source_time"])
    elif problem == "mean":
        ocean["temporal_fields"]["temperature"]["cell_methods"] = "time: point"
    elif problem == "instant":
        inventory["atmosphere"][0]["temporal_fields"]["pressure"]["GRIB_stepType"] = "avg"
    elif problem == "profile":
        models["atmosphere"] = "NEMO"
    else:
        ocean["source_time_conflict"] = True
    with pytest.raises(
        ValueError, match="bounds|hour|interval|mean|instant|AROME|source_time"
    ) as exc:
        align_preceding_hour(inventory, "atmosphere", models)
    assert exc.value.frameit_code == "E1405"


def test_preceding_hour_exact_participants_track_subset_and_empty_failure():
    from frameit.core.time_association import align_preceding_hour

    inventory = preceding_inventory()
    target = inventory["atmosphere"][0]["times"]
    inventory["other"] = [dict(inventory["atmosphere"][0], path="other.nc", times=target[::2])]
    models = {"atmosphere": "AROME", "ocean": "NEMO", "other": "AROME"}
    result = align_preceding_hour(inventory, "atmosphere", models, track_times=set(target[1:]))
    assert result["selected_times"] == [target[2]]
    assert result["track_excluded_times"] == [target[0]]
    assert result["omitted_pairings"] == [{"coupling_time": target[1], "missing_sources": ["other"]}]
    with pytest.raises(ValueError, match="No.*preceding.hour.*pair"):
        align_preceding_hour(inventory, "atmosphere", models, track_times={target[0]})


def test_preceding_hour_relabels_coordinates_without_recomputing_values():
    from frameit.core.time_association import align_preceding_hour, associate_preceding_times

    inventory = preceding_inventory()
    mappings = align_preceding_hour(inventory, "atmosphere", {
        "atmosphere": "AROME", "ocean": "NEMO"})["sources"]["ocean"]["associations"]
    native = np.array(inventory["ocean"][0]["times"], dtype="datetime64[ns]")
    ds = xr.Dataset({"temperature": ("time", [10., 20.], {"cell_methods": "time: mean", "units": "degC"}),
                     "missing": ("time", [0., np.nan])},
                    coords={"time": ("time", native, {"bounds": "time_bounds", "axis": "T"}),
                            "time_centered": ("time", native),
                            "time_bounds": (("time", "nv"), np.array([
                                [m["interval_start"], m["interval_end"]] for m in mappings], dtype="datetime64[ns]"))}).chunk({"time": 1})
    ds.time.encoding.update(units="seconds since 1800-01-01", calendar="gregorian")
    result = associate_preceding_times({"deptht": ds}, mappings)["deptht"]
    assert hasattr(result.temperature.data, "dask")
    np.testing.assert_array_equal(result.temperature, [10., 20.])
    np.testing.assert_array_equal(result.missing, [0., np.nan])
    np.testing.assert_array_equal(result.time, np.array([m["coupling_time"] for m in mappings], dtype="datetime64[ns]"))
    np.testing.assert_array_equal(result.source_time, native)
    np.testing.assert_array_equal(result.time_centered, native)
    np.testing.assert_array_equal(result.time_bounds, ds.time_bounds)
    assert result.time.attrs["bounds"] == result.source_time.attrs["bounds"] == "time_bounds"
    assert "coupling" in result.time.attrs["long_name"]
    assert "axis" not in result.source_time.attrs
    assert result.source_time.encoding["calendar"] == "gregorian"
    assert result.temperature.attrs["cell_methods"] == "time: mean"
    assert "source_time" not in ds
    with pytest.raises(ValueError, match="source_time"):
        associate_preceding_times(ds.assign_coords(source_time=("time", native)), mappings)
