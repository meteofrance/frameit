"""Automatic budgets count selected logical exports, not all available CPUs."""

import numpy as np
import pytest
import xarray as xr
import yaml

from frameit.core.configuration import to_runtime
from frameit.core.execution import ExecutionOptions, execute_simulation
from frameit.core.preflight import collect_preflight
from frameit.core.runtime import resolve_execution_resources
from frameit.core.settings_class import SimulationConfig
from frameit.testing.numerical.test_v3_polar import scene


@pytest.fixture
def allocation(monkeypatch):
    import os

    monkeypatch.setattr(os, "cpu_count", lambda: 16)
    monkeypatch.setattr(os, "sched_getaffinity", lambda _: set(range(8)))
    monkeypatch.setenv("SLURM_CPUS_PER_TASK", "8")


@pytest.fixture
def document(tmp_path):
    return {
        "schema_version": 3,
        "sources": {name: {
            "model": "mesonh", "files": str(tmp_path / "input.nc"),
            "variables": {"2d": ["q"]},
        } for name in ("a", "b", "c")},
        "region": {"center": {"latitude": -20., "longitude": 60.}},
        "products": {"model_grid": True},
        "resources": {},
        "output": {"directory": str(tmp_path / "output")},
    }


@pytest.mark.parametrize("products,expected", [
    ({"model_grid": True}, 3),
    ({"polar": {"radius_km": 2.5, "azimuth_count": 8}}, 3),
    ({"track": True}, 1),
    ({"model_grid": True, "polar": {"radius_km": 2.5, "azimuth_count": 8}}, 6),
    ({"model_grid": True, "polar": {"radius_km": 2.5, "azimuth_count": 8},
      "track": True}, 7),
    ({"model_grid": {"fields": {"a": ["q"]}},
      "polar": {"radius_km": 2.5, "azimuth_count": 8, "fields": {"b": ["q"]}},
      "track": True}, 3),
])
def test_default_counts_only_enabled_exports(allocation, document, products, expected):
    document["products"] = products
    conf = SimulationConfig(**to_runtime(document))
    effective, facts = resolve_execution_resources(ExecutionOptions.from_config(conf), config=conf)
    assert effective.cpus == facts["cpu_budget"] == expected
    assert effective.max_workers == expected
    assert facts["setting_sources"]["resources.cpus"] == "automatic"
    assert facts["setting_sources"]["resources.export_workers"] == "automatic"


@pytest.mark.parametrize("overrides,expected", [
    ({"export_cart": False}, 4),
    ({"export_polar": False}, 4),
    ({"export_cart": False, "export_polar": False}, 1),
    ({"export_netcdf": False}, 1),
])
def test_publication_flags_reduce_automatic_budget(allocation, document, overrides, expected):
    document["products"].update(
        polar={"radius_km": 2.5, "azimuth_count": 8}, track=True)
    conf = SimulationConfig(**to_runtime(document))
    options = ExecutionOptions.from_config(conf, **overrides)
    effective, _ = resolve_execution_resources(options, config=conf)
    assert effective.cpus == expected


@pytest.mark.parametrize("slurm,affinity,expected", [(1, 8, 1), (4, 8, 4), (8, 2, 2), (8, 8, 7)])
def test_output_count_is_capped_by_allocation(
        allocation, document, monkeypatch, slurm, affinity, expected):
    import os

    monkeypatch.setenv("SLURM_CPUS_PER_TASK", str(slurm))
    monkeypatch.setattr(os, "sched_getaffinity", lambda _: set(range(affinity)))
    document["products"].update(
        polar={"radius_km": 2.5, "azimuth_count": 8}, track=True)
    conf = SimulationConfig(**to_runtime(document))
    effective, _ = resolve_execution_resources(ExecutionOptions.from_config(conf), config=conf)
    assert effective.cpus == expected


@pytest.mark.parametrize("cli", [False, True])
def test_explicit_cpu_budget_still_overrides_export_count(allocation, document, cli):
    overrides = {"cpus": 6} if cli else {}
    if not cli:
        document["resources"]["cpus"] = 6
    conf = SimulationConfig(**to_runtime(document))
    effective, facts = resolve_execution_resources(
        ExecutionOptions.from_config(conf, **overrides), config=conf)
    assert effective.cpus == 6
    assert facts["setting_sources"]["resources.cpus"] == ("cli" if cli else "yaml")


def test_worker_requests_cannot_silently_increase_the_default(allocation, document):
    document["products"] = {"track": True}
    document["resources"] = {"compute_workers": 2}
    conf = SimulationConfig(**to_runtime(document))
    with pytest.raises(ValueError, match="exceeds CPU budget"):
        resolve_execution_resources(ExecutionOptions.from_config(conf), config=conf)
    effective, _ = resolve_execution_resources(
        ExecutionOptions.from_config(conf, cpus=2), config=conf)
    assert effective.cpus == effective.dask_workers == 2
    assert effective.max_workers == 1


def test_validation_cached_run_and_provenance_use_the_same_default(allocation, document, tmp_path):
    scene().to_netcdf(tmp_path / "input.nc", engine="h5netcdf")
    document["sources"] = {"a": document["sources"]["a"]}
    document["products"]["track"] = True
    document["resources"]["synchronous_export"] = True
    conf = SimulationConfig(**to_runtime(document))
    report = collect_preflight(conf)
    assert not report.errors
    assert report.facts["execution_resources"]["cpu_budget"] == 2
    assert report.facts["configuration"]["resources"]["cpus"] == 2
    assert report.facts["setting_sources"]["resources.cpus"] == "automatic"
    result = execute_simulation(conf)
    assert result.ok
    assert conf.simulation_parameter["validation_cache"]["status"] == "reused"
    provenance = yaml.safe_load((conf.output_dir / "run-provenance.yaml").read_text())
    assert provenance["runtime"]["execution_resources"]["cpu_budget"] == 2
    assert provenance["setting_sources"]["resources.cpus"] == "automatic"
    resolved = yaml.safe_load((conf.output_dir / "resolved-config.yaml").read_text())
    assert resolved["resources"]["cpus"] == 2
    product = next(item for item in result.products if item["role"] == "model_grid")
    with xr.open_dataset(product["path"], engine="h5netcdf") as output:
        np.testing.assert_array_equal(output.q, scene().q)
        assert output.q.attrs == scene().q.attrs
