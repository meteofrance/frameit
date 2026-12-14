"""Independent P5 columns, native indices/masks and isolated EPyGrAM admission."""

from __future__ import annotations

import copy
import importlib.util
import json
import os
import subprocess
import sys
from importlib.metadata import PackageNotFoundError
from types import SimpleNamespace

import numpy as np
import pytest
import xarray as xr
import yaml

from frameit.core.configuration import resolved_configuration
from frameit.core.coupled import bind_sources
from frameit.core.execution import execute_simulation
from frameit.core.preflight import bind_source, collect_preflight, inventory_source
from frameit.core.settings_class import SimulationConfig
from frameit.io.fa_backend import request_fa
from frameit.io.fa_cubes import cube_layouts, hybrid_contract
from frameit.io.fa_utils import concat_fa2ds_by_vert_coord
from frameit.testing.numerical.test_fa_geometry import spherical_lambert

EPYTHON = os.environ.get("FRAMEIT_TEST_EPYGRAM_PYTHON") or (
    sys.executable if importlib.util.find_spec("epygram") is not None else None)
NATIVE = pytest.mark.skipif(EPYTHON is None, reason="optional EPyGrAM helper not installed")
HYBRID = {"a_normalized": [0., .1, .2, 0.], "b": [0., .2, .6, 1.],
          "reference_pressure_pa": 100000.}
DECLARATION = {"units": "K", "kind": "continuous", "temporal_kind": "instantaneous"}


def document(directory, files, *, latitude=-20., synchronous=True):
    return {
        "schema_version": 3, "run": {"name": "native-cubes"},
        "sources": {"atmosphere": {
            "model": "arome", "format": "fa", "files": [str(p) for p in files],
            "profile": "arome_history",
            "reader": {"python_executable": EPYTHON} if EPYTHON is not None else {},
            "fa": {"earth_radius_m": 6371229.},
            "field_metadata": {
                "level.temperature": DECLARATION,
                "level_w.w_if": {**DECLARATION, "units": "m s-1"}},
            "native_cubes": {
                "temperature": {"records": [f"S{k:03d}TEMPERATURE" for k in (1, 2, 3)],
                                "vertical_position": "mass", "sampling": "center"},
                "w_if": {"records": [f"S{k:03d}VERTIC.VELOC" for k in range(1, 5)],
                         "vertical_position": "interface", "sampling": "center"}},
            "variables": {"3d": {
                "level": {"names": ["temperature"], "levels": {"indices": [2, 0]}},
                "level_w": {"names": ["w_if"], "levels": {"indices": [3, 0]}}}}}},
        "region": {"center": {"latitude": latitude, "longitude": 50.},
                   "width_km": {"x": 6., "y": 4.}},
        "resources": {"synchronous_export": synchronous, "export_workers": 1},
        "output": {"directory": str(directory / "run")},
    }


def fixtures(directory, *, hours=(0,), latitude=-20., winds=False, second_reference=None,
             zero_cell=True):
    j, i = np.indices((7, 9))
    xx, yy = np.meshgrid(np.arange(-4, 5) * 1000., np.arange(-3, 4) * 1000.)
    lon, _ = spherical_lambert(xx, yy, 6371229., latitude)
    # Independent spherical conformal-grid convergence, not FrameIt's rotation.
    angle = -np.sin(np.deg2rad(latitude)) * np.deg2rad(lon - 50.)
    requests, paths = [], []
    for index, hour in enumerate(hours):
        path = directory / f"cube-{hour}.fa"
        paths.append(path)
        fields = []
        for k in (1, 2, 3):
            values = 280. + 10 * k + 10 * j + i + hour * .5
            values[1, 1] = np.nan
            if zero_cell:
                values[2, 2] = 0.
            fields.append({"name": f"S{k:03d}TEMPERATURE", "values": values.tolist()})
            if winds:
                for component, values in (
                    ("U", 3 * np.cos(angle) + 4 * np.sin(angle)),
                    ("V", -3 * np.sin(angle) + 4 * np.cos(angle)),
                ):
                    values[1, 1] = np.nan
                    fields.append({"name": f"S{k:03d}WIND.{component}.PHYS",
                                   "values": values.tolist()})
        for k in range(1, 5):
            values = k + j * .1 + i * .01 + hour * .5
            values[1, 1] = np.nan
            fields.append({"name": f"S{k:03d}VERTIC.VELOC", "values": values.tolist()})
        hybrid = copy.deepcopy(HYBRID)
        if index and second_reference is not None:
            hybrid["reference_pressure_pa"] = second_reference
        requests.append({"path": str(path), "hours": hour, "projection_latitude": latitude,
                         "atmospheric_fields": fields, "hybrid_header": hybrid})
    result = subprocess.run([EPYTHON, "-m", "frameit.testing.fa_fixture"],
                            input=json.dumps(requests), capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stdout + result.stderr
    for path in paths:
        path.chmod(0o444)
    return paths


def test_explicit_cube_schema_replay_and_admission_failures(tmp_path):
    raw = document(tmp_path, [tmp_path / "unopened.fa"])
    conf = SimulationConfig.from_mapping_with_model_preset(raw)
    restored = SimulationConfig.from_mapping_with_model_preset(resolved_configuration(conf))
    assert restored.fa_options == conf.fa_options
    assert conf.fa_options["python_executable"] == EPYTHON  # Preserve venv symlinks.
    for key, value, message in (
        ("backend", "other", "backend"),
        ("python_executable", "", "nonempty string"),
    ):
        bad = copy.deepcopy(raw)
        bad["sources"]["atmosphere"]["fa" if key == "backend" else "reader"][key] = value
        with pytest.raises(ValueError, match=message):
            SimulationConfig.from_mapping_with_model_preset(bad)
    for key, value, message in (
        ("sampling", "u_face", "center sampling"),
        ("component_scaling", "map_scaled", "scaling is gated"),
        ("vertical_position", "pressure", "mass or interface|group does not match"),
        ("records", ["S*TEMPERATURE"], "invalid or repeated"),
    ):
        bad = copy.deepcopy(raw)
        bad["sources"]["atmosphere"]["native_cubes"]["temperature"][key] = value
        with pytest.raises(ValueError, match=message):
            SimulationConfig.from_mapping_with_model_preset(bad)
    bad = copy.deepcopy(raw)
    bad["sources"]["atmosphere"]["variables"]["3d"]["level"]["levels"] = {"domain": "physical"}
    with pytest.raises(ValueError, match="FA physical-domain selection is gated"):
        SimulationConfig.from_mapping_with_model_preset(bad)
    assert not (tmp_path / "unopened.fa").exists()


def test_hybrid_units_reference_pressure_and_invalid_columns():
    header = {"KNIVER": 3, "PREFER": 100000., "PAHYBR": [0., .1, .2, 0.],
              "PBHYBR": [0., .2, .6, 1.]}
    vertical = SimpleNamespace(grid={"ABgrid_position": "flux", "gridlevels": [
        (1, {"Ai": 0., "Bi": 0.}), (2, {"Ai": 10000., "Bi": .2}),
        (3, {"Ai": 20000., "Bi": .6}), (4, {"Ai": 0., "Bi": 1.})]})
    contract = hybrid_contract(header, vertical)
    assert contract["a_pa"] == [0., 10000., 20000., 0.]
    assert contract["reference_pressure_pa"] == 100000.  # not EPyGrAM's 101325 default
    assert contract["interface_indices"] == [1, 2, 3, 4]
    assert contract["coefficient_storage_indices"] == [0, 1, 2, 3]
    assert contract["mass_coefficient_policy"] == "not inferred"
    assert contract["physical_coordinates"] == "not computed"
    for change in ({"PREFER": 0.}, {"PAHYBR": [0., .1]}, {"PBHYBR": [0., np.nan, .6, 1.]}):
        with pytest.raises(ValueError, match="Invalid FA native hybrid header"):
            hybrid_contract({**header, **change}, vertical)
    info = {"geometry": header, "field_descriptors": {"S001X": {"sampling": {"epygram": {
        "type_of_first_fixed_surface": 100, "levels": [850]}}}}}
    options = {"native_cubes": {"x": {"records": ["S001X"], "vertical_position": "mass",
                                     "sampling": "center"}}}
    with pytest.raises(ValueError, match="evidenced native hybrid level"):
        cube_layouts(info, options, ["x"])


def test_epygram_optionality_and_native_contradictions(tmp_path, monkeypatch):
    from frameit.io import fa_epygram

    def missing(name):
        raise PackageNotFoundError(name)

    monkeypatch.setattr(fa_epygram, "version", missing)
    with pytest.raises(ValueError, match="install FrameIt\\[fa\\]"):
        fa_epygram.initialize(tmp_path, None)
    with pytest.raises(ValueError, match="Cannot launch the FA helper"):
        request_fa({"operation": "inspect", "path": "unopened.fa",
                    "python_executable": str(tmp_path / "missing-python")})
    vertical = SimpleNamespace(typeoffirstfixedsurface=119, levels=[2], position_on_grid="mass",
                               grid={"ABgrid_position": "flux", "gridlevels": [
                                   (1, {"Ai": 0., "Bi": 0.}), (2, {"Ai": 1., "Bi": 1.})]})
    with pytest.raises(ValueError, match="contradict native PREFER/A/B"):
        hybrid_contract({"KNIVER": 1, "PAHYBR": [0., .1], "PBHYBR": [0., 1.],
                         "PREFER": 100000.}, vertical)


@NATIVE
@pytest.mark.parametrize("synchronous", [True, False])
@pytest.mark.parametrize("backend", ["epygram"])
def test_native_cube_export_indices_coefficients_masks_and_sparse_decodes(
    tmp_path, synchronous, backend,
):
    from netCDF4 import Dataset
    # Parent GRIB remains usable before and after the different FA native stack.
    ec = pytest.importorskip("eccodes")
    message = ec.codes_grib_new_from_samples("regular_ll_sfc_grib2")
    ec.codes_release(message)

    paths = fixtures(tmp_path, hours=(0, 1))
    before = [p.read_bytes() for p in paths]
    raw = document(tmp_path, paths, synchronous=synchronous)
    assert backend == "epygram"  # The admitted public FA backend is not a selector.
    conf = SimulationConfig.from_mapping_with_model_preset(raw)
    checked = collect_preflight(conf)
    assert not checked.errors, checked.errors
    preview = checked.facts
    assert not (conf.output_dir / "products").exists()
    source = preview["sources"]["atmosphere"]
    selected = source["requests"]["binding"]["products"]["model_grid"]["level.temperature"]
    assert selected["records"][0]["vertical"]["source_native_indices"] == [2, 0]
    grid = source["native_grids"][selected["records"][0]["grid_id"]]
    assert grid["fa_hybrid_contract"]["a_pa"] == [0., 10000., 20000., 0.]
    result = execute_simulation(conf)
    assert result.ok, result.error
    products = {p["role"]: p["path"] for p in result.products if p["role"] == "model_grid"}
    assert set(products) == {"model_grid"}
    j, i = np.indices((7, 9))
    with Dataset(products["model_grid"]) as data:
        assert data.variables["level"][:].tolist() == [3, 1]
        assert data.variables["level_source_native_index"][:].tolist() == [2, 0]
        assert data.variables["level"].units == "1"
        assert data.variables["fa_hybrid_a"].units == "Pa"
        np.testing.assert_array_equal(data.variables["fa_hybrid_a"][:], [0, 10000, 20000, 0])
        assert data.variables["fa_reference_pressure"][...] == 100000.
        records = data.variables["temperature_native_record"][:].tolist()
        assert records == ["S003TEMPERATURE", "S001TEMPERATURE"]
        expected = np.stack([280. + 10 * k + 10 * j + i for k in (3, 1)])
        expected[:, 1, 1] = np.nan
        expected[:, 2, 2] = 0.
        np.testing.assert_allclose(data.variables["level.temperature"][0].filled(np.nan),
                                   expected[:, 1:6, 1:8], rtol=0, atol=0, equal_nan=True)
        assert not {"pressure", "height", "altitude", "surface_pressure"} & data.variables.keys()
    with Dataset(products["model_grid"]) as data:
        assert data.variables["level_w"][:].tolist() == [4, 1]
        assert data.variables["level_w_source_native_index"][:].tolist() == [3, 0]
        assert data.dimensions["fa_hybrid_interface"].size == 4
        assert "level" not in data.variables["level_w.w_if"].dimensions
    reader = subprocess.run([sys.executable, "-c", """
import json, sys, numpy as np
from netCDF4 import Dataset
products = json.loads(sys.argv[1])
with Dataset(products['model_grid']) as ds:
    assert ds.variables['level'][:].tolist() == [3, 1]
    assert ds.variables['fa_hybrid_a'].units == 'Pa'
    np.testing.assert_array_equal(ds.variables['fa_hybrid_a'][:], [0, 10000, 20000, 0])
    values = ds.variables['level.temperature'][0].filled(np.nan)
    assert np.isnan(values[0, 0, 0]) and values[0, 1, 1] == 0
with Dataset(products['model_grid']) as ds:
    assert ds.variables['level_w'][:].tolist() == [4, 1]
    assert ds.dimensions['fa_hybrid_interface'].size == 4
assert not {'frameit', 'epygram', 'falfilfa4py'} & sys.modules.keys()
""", json.dumps(products)], capture_output=True, text=True, timeout=30)
    assert reader.returncode == 0, reader.stdout + reader.stderr
    provenance = yaml.safe_load((conf.output_dir / "run-provenance.yaml").read_text())
    decoder = provenance["sources"]["atmosphere"]["fa_decoder"]
    assert decoder["backend_versions"]["EPyGrAM"] == "2.1.0"
    assert decoder["backend_versions"]["FA_backend"] == "epygram"
    assert conf.fa_options["backend"] == backend
    logs = [json.loads(line) for log in (conf.output_dir / "logs").glob("fa-decoder-*.jsonl")
            for line in log.read_text().splitlines()]
    decoded = {name for record in logs for name in record["fields"]}
    assert decoded == {"S003TEMPERATURE", "S001TEMPERATURE",
                       "S004VERTIC.VELOC", "S001VERTIC.VELOC"}
    assert [p.read_bytes() for p in paths] == before
    assert "epygram" not in sys.modules and "falfilfa4py" not in sys.modules
    message = ec.codes_grib_new_from_samples("regular_ll_sfc_grib2")
    ec.codes_release(message)


@NATIVE
def test_source_vertical_conflicts_and_unavailable_labels_fail(tmp_path):
    paths = fixtures(tmp_path, hours=(0, 1), second_reference=101325.)
    conf = SimulationConfig.from_mapping_with_model_preset(document(tmp_path, paths))
    with pytest.raises(ValueError, match="incompatible native vertical|distinct fields"):
        bind_sources(conf)
    # A selected numerical reader cannot admit a vertically ambiguous binding.
    with pytest.raises(ValueError, match="incompatible native vertical|distinct fields"):
        inventory_source(conf, "atmosphere")
        bind_source(conf, "atmosphere")
    raw = document(tmp_path, paths[:1])
    raw["sources"]["atmosphere"]["variables"]["3d"]["level"]["levels"] = {"values": [850]}
    with pytest.raises(ValueError, match="unavailable|no pressure matching"):
        bind_sources(SimulationConfig.from_mapping_with_model_preset(raw))


@NATIVE
@pytest.mark.parametrize("latitude", [-20., 20.])
def test_native_and_analysis_winds_basis_masks_neighbours_and_idempotence(tmp_path, latitude):
    from frameit.io.loader import DatasetResources
    from frameit.processing.derived.wind import normalize_winds, prepare_source_operation

    paths = fixtures(tmp_path, latitude=latitude, winds=True)
    raw = document(tmp_path, paths, latitude=latitude)
    source = raw["sources"]["atmosphere"]
    source["variables"] = {"3d": ["u"], "levels": {"indices": [2]}}
    source["field_metadata"] = {
        "temperature": DECLARATION, "w_if": {**DECLARATION, "units": "m s-1"}}
    source["wind_pairs"] = [{"u": "u", "v": "v", "basis": "grid",
                             "rotation": {"method": "geolocation"}}]
    # FA cubes are already collocated at their declared native sampling points.
    source["transforms"] = [{"fields": ["u"], "basis": "earth"}]
    for variable, component in (("u", "U"), ("v", "V")):
        source["field_metadata"][variable] = {**DECLARATION, "units": "m s-1"}
        source["native_cubes"][variable] = {
            "records": [f"S{k:03d}WIND.{component}.PHYS" for k in (1, 2, 3)],
            "vertical_position": "mass", "sampling": "center", "vector_basis": "grid",
            "component_scaling": "physical_velocity"}
    conf = SimulationConfig.from_mapping_with_model_preset(raw)
    with DatasetResources() as resources:
        _, children, sources = bind_sources(conf, resources=resources)
        child = children["atmosphere"]
        binding = child.source_requests["atmosphere"]["binding"]
        _, internal = concat_fa2ds_by_vert_coord(
            paths, {}, {}, wind_conf=child, resources=resources,
            selected_records=binding, source_plan=sources["atmosphere"])
        native, = internal["internal"].values()
        assert set(native.data_vars) == {"u", "v"}  # required companion, selected level only
        assert native.level.values.tolist() == [3]
        operation, = binding["operations"]
        analyzed = prepare_source_operation(
            operation, internal["internal"], sources["atmosphere"], child)[0].compute()
    # Finite-neighbour WGS84 geolocation differs slightly from exact spherical
    # convergence. At 1-km spacing/8-km extent, 5e-4 m/s bounds one-sided direction
    # and ellipsoid effects for this 5-m/s vector; it is not a production error bound.
    for name, truth in (("u", 3.), ("v", 4.)):
        values = analyzed[name].values
        assert np.isnan(values[0, 0, 1, 1])
        assert np.count_nonzero(np.isfinite(values)) == 62
        np.testing.assert_allclose(values[np.isfinite(values)], truth, rtol=0, atol=5.e-4)
    child.wind_pairs = [operation["pair"]]
    xr.testing.assert_identical(normalize_winds(analyzed, child, "operation"), analyzed)
    assert native.u.attrs["wind_reference_frame"] == "grid"
    assert "frameit_wind_prepared" not in native.u.attrs
    source["variables"]["3d"] = ["u", "v"]
    source.pop("transforms")
    result = execute_simulation(SimulationConfig.from_mapping_with_model_preset(raw))
    product = next(p["path"] for p in result.products if p["role"] == "model_grid")
    with xr.open_dataset(product, engine="netcdf4") as data:
        assert "wind_speed" not in data
        assert data.u.attrs["wind_reference_frame"] == "grid"
        assert "frameit_wind_prepared" not in data.u.attrs
        assert data.level.values.tolist() == [3]
    if latitude > 0:
        speed = copy.deepcopy(raw)
        speed["sources"]["atmosphere"]["variables"].pop("3d")
        speed["sources"]["atmosphere"]["derived"] = {
            "wind_speed": {"method": "wind_speed", "inputs": {"u": "u", "v": "v"}}}
        speed["output"]["directory"] = str(tmp_path / "selected-speed")
        result = execute_simulation(SimulationConfig.from_mapping_with_model_preset(speed))
        product = next(p["path"] for p in result.products if p["role"] == "model_grid")
        with xr.open_dataset(product, engine="netcdf4") as data:
            assert not {"u", "v"} & set(data.data_vars)
            values = data.wind_speed.values
            assert np.isfinite(values).any()
            np.testing.assert_allclose(values[np.isfinite(values)], 5., rtol=0, atol=1.e-12)
    source["transforms"] = [{"fields": ["u"], "basis": "earth"}]
    source["native_cubes"]["u"]["vector_basis"] = "earth"
    with pytest.raises(ValueError, match="wind basis/scaling must match|Conflicting wind reference"):
        bind_sources(SimulationConfig.from_mapping_with_model_preset(raw))
    source["native_cubes"]["u"]["vector_basis"] = "grid"
    source["field_metadata"]["u"]["units"] = "K"
    with pytest.raises(ValueError, match="velocity|units"):
        bind_sources(SimulationConfig.from_mapping_with_model_preset(raw))


@NATIVE
def test_private_epygram_configuration_and_metadata_only_cli(tmp_path, monkeypatch, capsys):
    from frameit.cli import _build_parser, _cmd_inspect

    paths = fixtures(tmp_path)
    home = tmp_path / "private-home"
    (home / ".epygram").mkdir(parents=True)
    (home / ".epygram" / "userconfig.py").write_text("raise RuntimeError('private config used')")
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("GRIB_DEFINITION_PATH", "/invalid-parent-only")
    request = tmp_path / "inspect.yaml"
    request.write_text(yaml.safe_dump({
        "schema_version": 3, "sources": {"atmosphere": {
            "model": "arome", "format": "fa", "profile": "arome_history",
            "files": str(tmp_path / "cube-*.fa"),
            "reader": {"python_executable": EPYTHON},
            "fa": {"earth_radius_m": 6371229.},
            "variables": {"2d": ["S003TEMPERATURE"]},
        }},
    }))
    before = {path: path.read_bytes() for path in paths}
    original, calls = subprocess.run, []

    def observed(argv, **kwargs):
        if "frameit.io.fa_worker" in argv:
            calls.append((argv, json.loads(kwargs["input"])))
        return original(argv, **kwargs)

    monkeypatch.setattr(subprocess, "run", observed)
    args = _build_parser().parse_args(["inspect", str(request), "--json"])
    assert _cmd_inspect(args) == 0
    report = yaml.safe_load(capsys.readouterr().out)
    source = report["data"]["plan"]["sources"]["atmosphere"]
    metadata = next(field["native_descriptor"] for field in source["fields"].values()
                    if field["name"] == "S003TEMPERATURE")
    assert metadata["sampling"]["epygram"]["levels"] == [3]
    assert metadata["mask"]["undefined"] == "not_read"
    assert source["metadata_origins"]["model"]["evidence"][0]["backend_versions"][
        "EPyGrAM"] == "2.1.0"
    assert calls and all(call["operation"] == "inspect" for _, call in calls)
    assert all(os.path.samefile(argv[0], EPYTHON) for argv, _ in calls)
    assert {path: path.read_bytes() for path in paths} == before
    assert os.environ["HOME"] == str(home) and paths[0].exists()


@NATIVE
def test_polar_cube_keeps_native_full_and_interface_axes(tmp_path):
    pytest.importorskip("xesmf")
    # This case uses exactly additive vertical offsets for a bilinear linearity
    # oracle. The independent native-export cases above separately retain zeros.
    paths = fixtures(tmp_path, zero_cell=False)
    raw = document(tmp_path, paths)
    raw["products"] = {"model_grid": True, "polar": {
        "radius_km": 2., "radial_step_km": 1., "azimuth_count": 8}}
    conf = SimulationConfig.from_mapping_with_model_preset(raw)
    checked = collect_preflight(conf)
    assert not checked.errors, checked.errors
    preview = checked.facts
    assert any(path.endswith(".atmosphere.polar.nc") for path in preview["planned_products"])
    result = execute_simulation(conf)
    products = {p["role"]: p["path"] for p in result.products if p["role"] == "polar"}
    assert set(products) == {"polar"}
    with xr.open_dataset(products["polar"], engine="netcdf4") as data:
        assert data.level.values.tolist() == [3, 1]
        assert data.fa_hybrid_a.attrs["units"] == "Pa"
        difference = (data["level.temperature"].isel(level=0)
                      - data["level.temperature"].isel(level=1)).values
        assert np.isfinite(difference).all()
        np.testing.assert_allclose(difference[np.isfinite(difference)], 20., rtol=0, atol=1.e-12)
    with xr.open_dataset(products["polar"], engine="netcdf4") as data:
        assert data.level_w.values.tolist() == [4, 1]
        assert data["level_w.w_if"].attrs["fa_vertical_position"] == "interface"
        assert data.fa_hybrid_interface.values.tolist() == [1, 2, 3, 4]


@pytest.fixture
def native_wind_singleton(tmp_path):
    path = tmp_path / "native-wind.fa"
    j, i = np.indices((7, 9))
    fields = []
    for level in (1, 2, 3):
        for component, offset in (("U", 0.), ("V", 100.)):
            values = offset + 10 * level + j + i
            values[1, 1], values[2, 2] = np.nan, 0.
            fields.append({"name": f"S{level:03d}WIND.{component}.PHYS",
                           "values": values.tolist()})
    written = subprocess.run([EPYTHON, "-m", "frameit.testing.fa_fixture"], input=json.dumps([{
        "path": str(path), "hours": 0, "projection_latitude": -20.,
        "atmospheric_fields": fields, "hybrid_header": HYBRID,
    }]), capture_output=True, text=True, timeout=30)
    assert written.returncode == 0, written.stdout + written.stderr
    path.chmod(0o444)
    conf = SimulationConfig(
        simulation_name="native-fa-singleton", file_name_prefix="", file_name="",
        file_name_suffix="", file_type="fa", atm_model="AROME", ocean_model="",
        wave_model="", resolution=1000, comment="", input_files=[str(path)],
        simulation_output_dir=str(tmp_path),
        frameit_output_dir=str(tmp_path / "output"), tracking_method="fixed_box",
        fix_subdomain_center=[50., -20.], name_vertical_dim="level",
        cartesian_horizontal_winds="native",
        velocity_aliases={"u_velocity": "u", "v_velocity": "v", "w_velocity": "w"},
        requested_variables_user={"level": {
            "variables": ["u"], "level_selection": "indices", "level_indices": [2, 0]}},
        fa_options={"profile": "arome_history", "python_executable": EPYTHON,
                    "earth_radius_m": 6371229., "max_points": 1000, "timeout_seconds": 30,
                    "field_metadata": {"u": {**DECLARATION, "units": "knots"}},
                    "native_cubes": {"u": {
                        "records": [f"S{k:03d}WIND.U.PHYS" for k in (1, 2, 3)],
                        "vertical_position": "mass", "sampling": "center"}}})
    return path, conf


@NATIVE
def test_native_wind_cube_singleton_metadata_and_numerical_copy(
        tmp_path, monkeypatch, native_wind_singleton):
    from frameit.core.preflight import open_metadata, selected_level_records
    from frameit.io.loader import DatasetResources
    from frameit.testing.numerical.test_v3_interpretation import _fa_requests

    path, conf = native_wind_singleton
    before = path.read_bytes()
    assert conf.schema_version == 1 and not conf.yaml_config  # Direct numerical constructor.
    assert not conf.wind_pairs and conf.wind_reference_frame is None
    assert "vector_basis" not in conf.fa_options["native_cubes"]["u"]
    assert "component_scaling" not in conf.fa_options["native_cubes"]["u"]
    calls = _fa_requests(monkeypatch)
    with DatasetResources() as resources:
        _, datasets = next(open_metadata([path], conf, resources))
        assert set(datasets[0].data_vars) == {"u"}
        assert selected_level_records(datasets, conf.requests_user(), path)[0][
            "source_native_indices"] == [2, 0]
    assert calls and all(call["operation"] == "inspect" for call in calls)
    native = {}
    groups, _ = concat_fa2ds_by_vert_coord(
        [path], conf.requests_user(), {}, wind_conf=conf, native_output_groups=native)
    assert all(call["operation"] == "inspect" for call in calls)
    out = groups["level"].compute(scheduler="synchronous")
    assert set(out.data_vars) == set(native["level"].data_vars) == {"u"}
    reads = [call for call in calls if call["operation"] == "read"]
    assert reads and {tuple(call["fields"]) for call in reads} == {
        ("S003WIND.U.PHYS",), ("S001WIND.U.PHYS",)}
    assert {call["path"] for call in reads} == {str(path)}
    assert out.u.attrs["units"] == "knots"
    assert "wind_reference_frame" not in out.u.attrs
    assert "frameit_wind_prepared" not in out.u.attrs
    product = tmp_path / "native-copy.nc"
    out.to_netcdf(product)
    subprocess.run([sys.executable, "-c", """
import sys, numpy as np, xarray as xr
j, i = np.indices((7, 9))
expected = np.stack([30. + j + i, 10. + j + i])[None]
expected[:, :, 1, 1], expected[:, :, 2, 2] = np.nan, 0.
with xr.open_dataset(sys.argv[1]) as out:
    assert set(out.data_vars) == {'u'}
    np.testing.assert_array_equal(out.u.values, expected)
    np.testing.assert_array_equal(out.level, [3, 1])
    np.testing.assert_array_equal(out.level_source_native_index, [2, 0])
    assert out.u.attrs['units'] == 'knots'
    assert 'wind_reference_frame' not in out.u.attrs
    assert out.fa_hybrid_interface.size == 4 and 'crs' in out
assert not any(n == 'frameit' or n.startswith('frameit.') for n in sys.modules)
""", str(product)], check=True, capture_output=True, text=True)
    assert path.read_bytes() == before and not conf.output_dir.exists()


@NATIVE
@pytest.mark.parametrize("problem", [
    None, "pair", "basis", "scaling", "companion", "speed", "polar",
])
def test_explicit_wind_cube_analysis_retains_metadata_requirements(
        monkeypatch, native_wind_singleton, problem):
    from frameit.core.preflight import open_metadata
    from frameit.io.loader import DatasetResources
    from frameit.testing.numerical.test_v3_interpretation import _fa_requests

    path, conf = native_wind_singleton
    before = path.read_bytes()
    conf.cartesian_horizontal_winds = "mass_earth"
    conf.wind_pairs = [{"group": "level", "u": "u", "v": "v", "reference_frame": "grid",
                        "rotation": {"method": "geolocation"}}]
    options = conf.fa_options
    options["field_metadata"]["v"] = {**DECLARATION, "units": "knots"}
    options["native_cubes"]["v"] = {
        "records": [f"S{k:03d}WIND.V.PHYS" for k in (1, 2, 3)],
        "vertical_position": "mass", "sampling": "center"}
    for cube in options["native_cubes"].values():
        cube.update(vector_basis="grid", component_scaling="physical_velocity")
    message = "wind basis/scaling"
    if problem == "pair":
        conf.wind_pairs = []
        message = "wind_pairs"
    elif problem == "basis":
        options["native_cubes"]["u"]["vector_basis"] = "earth"
    elif problem == "scaling":
        options["native_cubes"]["u"].pop("component_scaling")
    elif problem == "companion":
        options["native_cubes"]["v"]["records"] = [f"S{k:03d}WIND.V.NONE" for k in (1, 2, 3)]
        message = "field|record|missing|found"
    elif problem == "speed":
        conf.cartesian_horizontal_winds = "native"
        conf.requested_variables_user["level"]["variables"] = ["wind_speed"]
        options["native_cubes"]["u"].pop("vector_basis")
    elif problem == "polar":
        conf.cartesian_horizontal_winds = "native"
        conf.compute_polar_proj = True
        options["native_cubes"]["u"].pop("vector_basis")
    calls = _fa_requests(monkeypatch)
    with DatasetResources() as resources:
        if problem is None:
            list(open_metadata([path], conf, resources))
        else:
            with pytest.raises(ValueError, match=message):
                list(open_metadata([path], conf, resources))
    assert all(call["operation"] == "inspect" for call in calls)
    assert path.read_bytes() == before and not conf.output_dir.exists()
