"""Bound operation preparation must not repeatedly traverse earlier samples."""

from copy import deepcopy

import numpy as np
import pytest

from frameit.core.preflight import inventory_source
from frameit.processing import requests
from frameit.testing.numerical.test_v3_operations import configuration, scene


class CountedInventory(list):
    def __init__(self, records):
        super().__init__(records)
        self.visits = 0

    def __iter__(self):
        for record in super().__iter__():
            self.visits += 1
            yield record


def operation_inputs(tmp_path, samples):
    times = (np.datetime64("2024-01-01T00", "ns")
             + np.arange(samples) * np.timedelta64(1, "h"))
    dataset = scene().isel(time=np.zeros(samples, dtype=int)).assign_coords(time=times)
    dataset.to_netcdf(tmp_path / "input.nc")
    conf = configuration(tmp_path, {
        "variables": {"3d": ["U", "V"], "levels": {"indices": [2, 0]}},
        "transforms": [{"fields": ["U", "V"], "units": "m s-1"}],
        "derived": {"speed": {"method": "wind_speed", "inputs": {"u": "U", "v": "V"}}},
    })
    conf.name_lon_dim, conf.name_lat_dim, conf.name_vertical_dim = "ni", "nj", "level"
    source = inventory_source(conf, "atmosphere")
    source["name"] = "atmosphere"
    return source, conf.source_requests["atmosphere"], conf


def assert_selected_records(binding, samples):
    products = binding["products"]["model_grid"]
    assert list(products) == ["U", "V", "speed"]
    assert list(binding["dependencies"]) == ["U", "V"]
    for product in products.values():
        assert len(product["records"]) == samples
        assert all(record["vertical"]["values"] == [30., 10.]
                   for record in product["records"])
    for dependency in binding["dependencies"].values():
        assert len(dependency["records"]) == samples
        assert all(record["source_positions"] == [0, 2]
                   for record in dependency["records"])
    assert [record["name"] for record in binding["records"]] == (
        ["U"] * samples + ["V"] * samples)
    assert not any("index" in key for key in binding)


@pytest.mark.parametrize("samples", [8, 16])
def test_operation_preparation_traverses_inventory_a_bounded_number_of_times(tmp_path, samples):
    source, request, conf = operation_inputs(tmp_path, samples)
    inventory = source["record_inventory"] = CountedInventory(source["record_inventory"])

    binding = requests.bind_source_operations(source, request, conf)

    assert_selected_records(binding, samples)
    assert inventory.visits <= 2 * len(inventory)


@pytest.mark.parametrize("samples", [8, 16])
def test_operation_preparation_sample_comparisons_scale_linearly(tmp_path, monkeypatch, samples):
    source, request, conf = operation_inputs(tmp_path, samples)
    sample_context = requests._sample_context
    comparisons = 0

    def counted_context(record):
        nonlocal comparisons
        comparisons += 1
        return sample_context(record)

    monkeypatch.setattr(requests, "_sample_context", counted_context)
    binding = requests.bind_source_operations(source, request, conf)

    assert_selected_records(binding, samples)
    assert comparisons <= 16 * len(source["record_inventory"])


@pytest.mark.parametrize("problem, message", [
    ("identity", "missing or ambiguous"),
    ("provider", "competing physical-field providers"),
    ("missing", "missing input support"),
])
def test_operation_indexes_do_not_choose_conflicting_or_missing_support(tmp_path, problem, message):
    source, request, conf = operation_inputs(tmp_path, 2)
    pool = source["record_inventory"]
    first = next(record for record in pool if record["name"] == "U")
    if problem == "missing":
        pool[:] = [record for record in pool
                   if not (record["name"] == "V" and record["time"] == first["time"])]
    else:
        duplicate = deepcopy(first)
        if problem == "identity":
            duplicate["field_id"] = "conflicting_U"
            source["fields"]["conflicting_U"] = deepcopy(source["fields"][first["field_id"]])
        else:
            duplicate["locator"]["variable"] = "another_U_provider"
        pool.append(duplicate)

    with pytest.raises(ValueError, match=message):
        requests.bind_source_operations(source, request, conf)


def test_operation_indexes_keep_cycles_and_ensemble_members_separate(tmp_path):
    source, request, conf = operation_inputs(tmp_path, 2)
    pool = source["record_inventory"]
    originals = deepcopy(pool)
    pool.clear()
    cycles = (np.datetime64("2023-12-31T12", "ns"), np.datetime64("2024-01-01T00", "ns"))
    for cycle in cycles:
        for member in (0, 1):
            for record in deepcopy(originals):
                record["cycle"] = cycle
                record["native_axes"] = {"number": member}
                pool.append(record)
    for grid in source["native_grids"].values():
        for providers in grid["coordinate_providers"].values():
            for provider in providers:
                provider["samples"] = [{**sample, "cycle": cycle}
                                       for sample in provider["samples"] for cycle in cycles]

    binding = requests.bind_source_operations(source, request, conf)

    assert_selected_records(binding, 8)
    contexts = [(record["time"], record["cycle"], record["native_axes"]["number"])
                for record in binding["products"]["model_grid"]["speed"]["records"]]
    assert len(set(contexts)) == 8
    assert contexts == sorted(contexts, key=lambda value: str((value[0], value[1],
                                                            (("number", value[2]),))))
