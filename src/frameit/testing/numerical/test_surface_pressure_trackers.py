from types import SimpleNamespace

import numpy as np
import pytest
import xarray as xr
from pyproj import CRS, Geod, Transformer

from frameit.core.execution import execute_simulation
from frameit.core.preflight import collect_preflight
from frameit.core.settings_class import SimulationConfig
from frameit.tracking.tracker_core import TRACKER_REGISTRY

GEOD = Geod(ellps="WGS84")
EYE = (62.017, -16.017)


def _vortex(center=EYE, *, half_width_deg=5.2, winds=True):
    lon0, lat0 = center
    steps = np.arange(-half_width_deg, half_width_deg + .01, .05)
    x = (round(lon0) + steps + 180) % 360 - 180
    y = round(lat0) + steps
    lon, lat = np.meshgrid(x, y)
    _, back_az, distance = GEOD.inv(
        np.full(lon.shape, lon0), np.full(lat.shape, lat0), lon, lat)
    dims = ("time", "nj", "ni")
    ds = xr.Dataset(
        {"MSLP": (dims, (95000 + 1e-8 * distance**2)[None],
                  {"units": "Pa", "standard_name": "air_pressure_at_mean_sea_level"})},
        coords={
            "longitude": (("nj", "ni"), lon, {"units": "degrees_east"}),
            "latitude": (("nj", "ni"), lat, {"units": "degrees_north"}),
            "ni": ("ni", steps * 110000, {"units": "m"}),
            "nj": ("nj", steps * 110000, {"units": "m"}),
            "time": [np.datetime64("2022-02-01T00:10:00")],
        },
    )
    if winds:
        # The cyclonic wind peaks at 50 km and first reaches 80% at 40 km.
        speed = np.interp(distance / 1000, [0, 50, 100, 250, 500], [0, 50, 40, 10, 0])
        angle = np.deg2rad(back_az + 180)
        ds["UM10"] = (dims, (speed * np.cos(angle))[None],
                      {"units": "m s-1", "standard_name": "eastward_wind"})
        ds["VM10"] = (dims, (-speed * np.sin(angle))[None],
                      {"units": "m s-1", "standard_name": "northward_wind"})
    return ds


def _track(method, ds, *, resolution=5500., radius_km=90.):
    assert method in TRACKER_REGISTRY
    conf = SimpleNamespace(
        atm_model="MNH", name_latitude="latitude", name_longitude="longitude",
        name_lat_dim="nj", name_lon_dim="ni", resolution=resolution, mvc_radius_km=radius_km,
        tracking_var_aliases={"mslp": "MSLP", "u10m": "UM10", "v10m": "VM10"},
        wind_pairs=[dict(group="surface", u="UM10", v="VM10", reference_frame="earth")],
    )
    return TRACKER_REGISTRY[method].from_config(conf)({method: {"surface": ds}})


def test_mslp_centroid_recovers_wrapped_vortex():
    eye = (179.98, -16.02)
    ds = _vortex(eye)
    values = ds.MSLP.values[0]
    row, col = np.unravel_index(np.argmin(values), values.shape)
    # A grid point with pressure above P500 still contributes a signed weight.
    values[row, col + 8] = 99000.
    track = _track("mslp_centroid", ds)
    assert track.r80_km.item() == pytest.approx(40, abs=2)
    assert track.radius_km.item() == pytest.approx(2 * track.r80_km.item())
    # P(500 km) = 95000 + 1e-8 * 500000**2 Pa.
    assert track.environment_hpa.item() == pytest.approx(975, abs=.03)
    lon, lat = ds.longitude.values, ds.latitude.values
    seed_lon, seed_lat = lon[row, col], lat[row, col]
    _, _, distance = GEOD.inv(np.full(lon.shape, seed_lon), np.full(lat.shape, seed_lat), lon, lat)
    inside = distance <= 1000 * track.radius_km.item()
    weights = 97500. - values[inside]
    unwrapped = seed_lon + (lon[inside] - seed_lon + 180) % 360 - 180
    expected = np.average(unwrapped, weights=weights), np.average(lat[inside], weights=weights)
    assert track.iterations.item() == 1
    assert GEOD.inv(*expected, track.lon.item(), track.lat.item())[2] < 1


def test_mvc_recovers_off_grid_eye():
    ds = _vortex(half_width_deg=1.2, winds=False)
    cy, cx = np.unravel_index(np.argmin(ds.MSLP.values), ds.MSLP.shape[-2:])
    native = (ds.longitude.values[cy, cx], ds.latitude.values[cy, cx])
    assert GEOD.inv(*EYE, *native)[2] > 2000

    track = _track("mvc", ds)
    assert GEOD.inv(*EYE, track.lon.item(), track.lat.item())[2] < 350
    assert (track.cy.item(), track.cx.item()) == (cy, cx)
    # A displaced radial paraboloid has ring variance 2*a**2*r**2*offset**2
    # in local Cartesian geometry; the >2 km seed gives >2 Pa² on average.
    assert 0 <= track.pressure_variance.item() < .2
    assert track.pressure_variance.attrs["units"] == "Pa2"


@pytest.mark.parametrize(
    ("method", "message"), [("mslp_centroid", "500-km.*ring"), ("mvc", "complete.*rings")])
def test_missing_ring_support(method, message):
    with pytest.raises(ValueError, match=message):
        _track(method, _vortex(half_width_deg=.5, winds=method == "mslp_centroid"))


def _config(tmp_path, method, model="mesonh", **settings):
    return {
        "schema_version": 3,
        "sources": {"atm": {"model": model, "files": str(tmp_path / "scene.nc")}},
        "region": {"tracker": {"method": method, **settings}},
        "products": {"track": True},
        "output": {"directory": str(tmp_path / "out")},
        "resources": {"cpus": 1, "scheduler": "synchronous", "synchronous_export": True},
    }


@pytest.mark.parametrize(("method", "diagnostic"), [
    ("mslp_centroid", "r80_km"), ("mvc", "pressure_variance")])
@pytest.mark.parametrize("model", ["mesonh", "arome"])
def test_surface_tracker_run(tmp_path, model, method, diagnostic):
    wind = method == "mslp_centroid"
    centers = [(62.0, -16.0), (62.05, -16.0)]
    time = np.array(["2022-02-01T00:10:00", "2022-02-01T00:20:00"], dtype="datetime64[ns]")
    slices = [_vortex(c, half_width_deg=5.2 if wind else 1.2, winds=wind)
              .assign_coords(time=[stamp]) for c, stamp in zip(centers, time, strict=True)]
    ds = xr.concat(slices, dim="time", coords="minimal", compat="equals", join="exact")
    ds["MSLP"] = (ds.MSLP / 100).assign_attrs(ds.MSLP.attrs, units="hPa")
    if model == "arome":
        ds = ds.rename({"MSLP": "prmsl", "nj": "y", "ni": "x",
                        **({"UM10": "u10", "VM10": "v10"} if wind else {})})
    else:
        # The halo has a spurious low; native indices in the track must retain its offset.
        for axis in ("ni", "nj"):
            ds[axis].attrs["c_grid_dynamic_range"] = f"2:{ds.sizes[axis] - 1}"
        ds.MSLP.values[:, 0, 0] = 1.
    ds.to_netcdf(tmp_path / "scene.nc", engine="h5netcdf")
    raw = _config(tmp_path, method, model, **({"radius_km": 70.} if not wind else {}))
    report = collect_preflight(raw)
    assert not report.errors, [error.message for error in report.errors]
    conf = SimulationConfig.from_mapping_with_model_preset(raw)
    result = execute_simulation(conf)
    required = conf.simulation_parameter["source_provenance"]["atm"]["tracker_support"]["inputs"]
    assert set(required) == set(ds.data_vars)

    product, = result.products
    assert product["role"] == "track"
    with xr.open_dataset(product["path"]) as track:
        assert track.attrs["tracking_method"] == method
        assert track.attrs["pressure_reference"] == "mean_sea_level"
        assert track.attrs["pressure_source_units"] == "hPa"
        np.testing.assert_array_equal(track.time, time)
        assert np.isfinite(track[diagnostic]).all()
        np.testing.assert_allclose(track.longitude, [c[0] for c in centers], atol=.01)
        np.testing.assert_allclose(track.latitude, [c[1] for c in centers], atol=.01)
        rows = np.asarray(track.cy, dtype=int)
        cols = np.asarray(track.cx, dtype=int)
        np.testing.assert_allclose(ds.longitude.values[rows, cols], [c[0] for c in centers])
        if not wind:
            np.testing.assert_allclose(track.radius_km, 70.)


def test_invalid_pressure_metadata(tmp_path):
    ds = _vortex(half_width_deg=1.2, winds=False)
    ds.MSLP.attrs["standard_name"] = "surface_air_pressure"
    ds.to_netcdf(tmp_path / "scene.nc", engine="h5netcdf")
    report = collect_preflight(_config(tmp_path, "mvc"))
    assert any("must describe mean sea-level pressure" in error.message for error in report.errors)


@pytest.mark.parametrize("method", ["mslp_centroid", "mvc"])
def test_declared_pressure_validity_masks_rings(method):
    ds = _vortex(half_width_deg=5.2 if method == "mslp_centroid" else 1.2,
                 winds=method == "mslp_centroid")
    ds.MSLP.attrs["valid_max"] = 95020.
    with pytest.raises(ValueError, match="ring"):
        _track(method, ds)


def test_ambiguous_packed_pressure_validity(tmp_path):
    ds = _vortex(half_width_deg=1.2, winds=False)
    ds.MSLP.attrs["valid_range"] = np.array([0, 32767], dtype=np.int16)
    ds.MSLP.encoding.update(dtype="int16", scale_factor=5., add_offset=0., _FillValue=-32768)
    ds.to_netcdf(tmp_path / "scene.nc", engine="h5netcdf")
    report = collect_preflight(_config(tmp_path, "mvc"))
    assert any("packed validity" in error.message for error in report.errors)


def test_declared_pressure_quantity_and_units(tmp_path):
    ds = _vortex(half_width_deg=1.2, winds=False)
    ds.MSLP.attrs.pop("standard_name")
    ds.MSLP.attrs.pop("units")
    raw = _config(tmp_path, "mvc")
    raw["sources"]["atm"]["field_metadata"] = {
        "MSLP": {"units": "Pa", "standard_name": "surface_air_pressure"}}
    ds.to_netcdf(tmp_path / "scene.nc", engine="h5netcdf")
    report = collect_preflight(raw)
    assert any("mean sea-level pressure" in error.message for error in report.errors)
    raw["sources"]["atm"]["field_metadata"]["MSLP"]["standard_name"] = (
        "air_pressure_at_mean_sea_level")
    assert not collect_preflight(raw).errors
    result = execute_simulation(SimulationConfig.from_mapping_with_model_preset(raw))
    with xr.open_dataset(result.products[0]["path"]) as track:
        assert track.attrs["pressure_source_units"] == "Pa"
        assert GEOD.inv(*EYE, track.longitude.item(), track.latitude.item())[2] < 350.


def test_pressure_level_must_be_sea_level(tmp_path):
    ds = _vortex(half_width_deg=1.2, winds=False).rename(
        {"MSLP": "prmsl", "nj": "y", "ni": "x"})
    ds = ds.assign_coords(
        height=xr.DataArray(1500., attrs={
            "standard_name": "height", "positive": "up", "units": "m"}))
    ds.to_netcdf(tmp_path / "scene.nc", engine="h5netcdf")
    report = collect_preflight(_config(tmp_path, "mvc", "arome"))
    assert any("mean sea-level pressure" in error.message for error in report.errors)


@pytest.mark.parametrize(("method", "field"), [
    ("mvc", "MSLP"), ("mslp_centroid", "MSLP"), ("mslp_centroid", "UM10")])
def test_tracker_rejects_time_means(tmp_path, method, field):
    ds = _vortex(winds=method == "mslp_centroid")
    ds[field].attrs["cell_methods"] = "time: mean"
    ds.to_netcdf(tmp_path / "scene.nc", engine="h5netcdf")
    report = collect_preflight(_config(tmp_path, method))
    assert any("instantaneous" in error.message for error in report.errors)


def test_tracker_rejects_interval_pressure_support(tmp_path):
    ds = _vortex(half_width_deg=1.2, winds=False)
    ds["time_bounds"] = (("time", "bnds"),
                         [[ds.time.values[0] - np.timedelta64(10, "m"), ds.time.values[0]]])
    ds.time.attrs["bounds"] = "time_bounds"
    ds.time.encoding["units"] = ds.time_bounds.encoding["units"] = (
        "seconds since 2022-02-01 00:00:00")
    ds.to_netcdf(tmp_path / "scene.nc", engine="h5netcdf")
    report = collect_preflight(_config(tmp_path, "mvc"))
    assert any("instantaneous" in error.message for error in report.errors)


@pytest.mark.parametrize("projection_as_variables", [False, True])
def test_grid_winds_with_projection_require_rotation(tmp_path, projection_as_variables):
    ds = _vortex((62., -16.))
    ds.UM10.attrs.update(standard_name="x_wind", GRIB_uvRelativeToGrid=1)
    ds.VM10.attrs.update(standard_name="y_wind", GRIB_uvRelativeToGrid=1)
    for name, value in {"BETA": 0., "RPK": .5, "LON0": 60.}.items():
        if projection_as_variables:
            ds[name] = xr.DataArray(value)
        else:
            ds.attrs[name] = value
    ds.to_netcdf(tmp_path / "scene.nc", engine="h5netcdf")
    raw = _config(tmp_path, "mslp_centroid")
    raw["sources"]["atm"]["wind_pairs"] = [{"u": "UM10", "v": "VM10", "basis": "earth"}]
    report = collect_preflight(raw)
    assert any("Conflicting wind reference metadata" in error.message for error in report.errors)


def test_missing_projection_override_is_recorded(tmp_path):
    ds = _vortex((62., -16.))
    ds.UM10.attrs.update(standard_name="x_wind", GRIB_uvRelativeToGrid=1)
    ds.VM10.attrs.update(standard_name="y_wind", GRIB_uvRelativeToGrid=1)
    ds["BETA"] = xr.DataArray(0.)
    ds["LON0"] = xr.DataArray(60.)
    ds.to_netcdf(tmp_path / "scene.nc", engine="h5netcdf")
    raw = _config(tmp_path, "mslp_centroid")
    raw["sources"]["atm"]["wind_pairs"] = [{"u": "UM10", "v": "VM10", "basis": "earth"}]
    conf = SimulationConfig.from_mapping_with_model_preset(raw)
    execute_simulation(conf)
    support = conf.simulation_parameter["source_provenance"]["atm"]["tracker_support"]
    overrides = support["wind_reference_frame_overrides"]
    assert len(overrides) == 1
    assert "parameters are missing: RPK." in overrides[0]["message"]


def test_mvc_with_unrelated_wind_speed_product(tmp_path):
    ds = _vortex((62., -16.), half_width_deg=1.2).rename(
        {"MSLP": "prmsl", "UM10": "u10", "VM10": "v10", "nj": "y", "ni": "x"})
    ds.to_netcdf(tmp_path / "scene.nc", engine="h5netcdf")
    raw = _config(tmp_path, "mvc", "arome")
    source = raw["sources"]["atm"]
    source["wind_pairs"] = [{"u": "u10", "v": "v10", "basis": "earth"}]
    source["derived"] = {"speed": {"method": "wind_speed", "inputs": {"u": "u10", "v": "v10"}}}
    raw["products"]["model_grid"] = {"fields": {"atm": ["speed"]}}
    result = execute_simulation(SimulationConfig.from_mapping_with_model_preset(raw))
    product = next(p for p in result.products if p["role"] == "model_grid")
    with xr.open_dataset(product["path"]) as out:
        np.testing.assert_allclose(out.speed, np.hypot(ds.u10, ds.v10), rtol=1e-6)


def _rotated_vortex(*, dx=8000., dy=8000.):
    projection = CRS.from_proj4("+proj=aeqd +lat_0=-50 +lon_0=62 +datum=WGS84")
    transform = Transformer.from_crs(projection, "EPSG:4326", always_xy=True)
    x, y = dx * np.arange(-16, 17), dy * np.arange(-16, 17)
    xx, yy = np.meshgrid(x, y)
    lon, lat = transform.transform((xx - yy) / np.sqrt(2), (xx + yy) / np.sqrt(2))
    east, north = (.42 * dx + .43 * dy) / np.sqrt(2), (.42 * dx - .43 * dy) / np.sqrt(2)
    eye = transform.transform(east, north)
    _, _, distance = GEOD.inv(
        np.full(lon.shape, eye[0]), np.full(lat.shape, eye[1]), lon, lat)
    ds = xr.Dataset({
        "MSLP": (("time", "nj", "ni"), (95000 + 1e-8 * distance**2)[None],
                 {"units": "Pa", "standard_name": "air_pressure_at_mean_sea_level"})},
        coords={"time": [np.datetime64("2022-02-01")],
                "ni": ("ni", x, {"units": "m"}), "nj": ("nj", y, {"units": "m"}),
                "longitude": (("nj", "ni"), lon, {"units": "degrees_east"}),
                "latitude": (("nj", "ni"), lat, {"units": "degrees_north"})})
    return ds, eye


def test_mvc_cartesian_crop_uses_track_indices(tmp_path):
    ds, eye = _rotated_vortex()
    ds.to_netcdf(tmp_path / "scene.nc", engine="h5netcdf")
    raw = _config(tmp_path, "mvc")
    raw["sources"]["atm"]["variables"] = {"2d": ["MSLP"]}
    raw["products"]["model_grid"] = True
    raw["region"]["width_km"] = {"x": 48, "y": 48}
    result = execute_simulation(SimulationConfig.from_mapping_with_model_preset(raw))
    paths = {p["role"]: p["path"] for p in result.products}
    with xr.open_dataset(paths["track"]) as track, xr.open_dataset(paths["model_grid"]) as out:
        assert GEOD.inv(*eye, track.longitude.item(), track.latitude.item())[2] < 350.
        j, i = track.cy.item(), track.cx.item()
        assert out.grid_selected_longitude.item() == ds.longitude.values[j, i]
        assert out.grid_selected_latitude.item() == ds.latitude.values[j, i]


def test_mvc_requires_nonzero_coarse_refinement():
    ds, _ = _rotated_vortex(dx=14824., dy=15824.)
    with pytest.raises(ValueError, match="spacing"):
        _track("mvc", ds, resolution=15324.)


@pytest.mark.parametrize("model", ["mesonh", "arome"])
def test_declared_10m_coordinate_and_wind_units(tmp_path, model):
    ds = _vortex((62., -16.))
    ds["UM10"] = (ds.UM10 / .5144444444444445).assign_attrs(ds.UM10.attrs)
    ds.UM10.attrs.pop("units")
    ds = ds.assign_coords(
        height=xr.DataArray(10., attrs={"standard_name": "height", "positive": "up", "units": "m"}))
    ds.MSLP.encoding["coordinates"] = "latitude longitude"
    for wind in ("UM10", "VM10"):
        ds[wind].encoding["coordinates"] = "latitude longitude height"
    if model == "arome":
        ds = ds.rename({"MSLP": "prmsl", "UM10": "u10", "VM10": "v10", "nj": "y", "ni": "x"})
    ds.to_netcdf(tmp_path / "scene.nc", engine="h5netcdf")
    raw = _config(tmp_path, "mslp_centroid", model)
    raw["sources"]["atm"]["field_metadata"] = {"u10" if model == "arome" else "UM10": {
        "units": "knots"}}
    result = execute_simulation(SimulationConfig.from_mapping_with_model_preset(raw))
    with xr.open_dataset(result.products[0]["path"]) as track:
        assert track.r80_km.item() == pytest.approx(40., abs=2.)


def test_flat_pressure_cannot_identify_a_storm():
    ds = _vortex(half_width_deg=1.2, winds=False)
    ds.MSLP.values[:] = 95000.
    with pytest.raises(ValueError, match="constant pressure"):
        _track("mvc", ds, radius_km=1.)
