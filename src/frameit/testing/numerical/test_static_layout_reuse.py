"""Reuse proven shared metadata, not assumptions about a producer or filename."""

import numpy as np

from frameit.io.netcdf_export import output_grid_layout


def source():
    coordinates = {
        "latitude": {"dimensions": ["y", "x"], "values": np.ones((2, 3)) * -20.,
                     "attributes": {"units": "degrees_north"}, "dtype": "float64"},
        "longitude": {"dimensions": ["y", "x"], "values": np.arange(6.).reshape(2, 3) + 60.,
                      "attributes": {"units": "degrees_east"}, "dtype": "float64"},
    }
    return {
        "model": "arome",
        "native_grids": {
            group: {"dimensions": {"y": 2, "x": 3}, "coordinates": coordinates,
                    "vertical_group": group, "grid_mapping": None}
            for group in ("heightAboveGround", "isobaric")},
        "fields": {
            group: {"name": group, "grid_id": group, "levels": [100, 200]}
            for group in ("heightAboveGround", "isobaric")},
    }


def test_shared_static_layout_facts_are_hashed_once_with_canonical_ids(monkeypatch):
    from frameit.core import preflight

    declaration = source()
    coordinates = declaration["native_grids"]["isobaric"]["coordinates"]
    expected = preflight._metadata_id(
        "", {"dimensions": {"y": "y", "x": "x"}, "geography": coordinates})
    original = preflight._metadata_id
    expensive = []

    def observe(prefix, value, **kwargs):
        if isinstance(value, dict) and (
                "geography" in value or any(
                    value.get("values") is item["values"] for item in coordinates.values())):
            expensive.append(value)
        return original(prefix, value, **kwargs)

    monkeypatch.setattr(preflight, "_metadata_id", observe)
    layout = output_grid_layout(declaration)
    assert {item["horizontal_identity"] for item in layout.values()} == {expected}
    assert layout["isobaric"]["dimensions"] == {"y": "y", "x": "x", "isobaric": "pressure"}
    assert layout["heightAboveGround"]["dimensions"] == {
        "y": "y", "x": "x", "heightAboveGround": "height_above_ground"}
    assert len(expensive) == 3  # horizontal pair, latitude, longitude
    coordinates["latitude"]["values"] = coordinates["latitude"]["values"] + 1.
    changed = output_grid_layout(declaration)
    assert changed["isobaric"]["horizontal_identity"] != expected
    assert len(expensive) == 6
