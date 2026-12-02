# Surface Pressure Trackers Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Run the approved `mslp_centroid` and sea-level `mvc` trackers on the two BATSIRAI files.

**Architecture:** Register two algorithms with one surface-grid input and output path. Bind their exact required fields using existing preflight; reuse the WGS84 native-grid index and bilinear sampler.

**Tech Stack:** Python 3.13, xarray, NumPy, SciPy, pyproj, pytest, Sphinx.

**Spec:** `docs/superpowers/specs/2026-12-01-surface-pressure-trackers-design.md`

## Global Constraints

- Use `frameit_env` and read source files without modification.
- Keep existing methods and output conventions; no new dependency or implicit fallback.
- Use MSLP for both algorithms and Earth-relative 10-m winds for R80.

## Review Focus

- A masked ring must never yield a centroid or a spuriously low variance.
- A longitude seam must not move the average to the opposite side of Earth.
- A translated or off-grid idealized eye must retain its continuous position.
- Pressure-only MVC must work without wind declarations or variables.
- A pressure field with contradictory physical meaning must fail at binding.

### Task 1: Numerical fixes

**Files:** Create `src/frameit/tracking/SurfacePressure_Tracker.py` and `src/frameit/testing/numerical/test_surface_pressure_trackers.py`. Register in `src/frameit/tracking/__init__.py`.

**Interfaces:** `MslpCentroidTracker` and `MinimumPressureVarianceTracker` implement `TcTracker`, with `lon`, `lat`, `cx`, and `cy` on `time`. The numerical functions return a `(lon, lat)` fix and scalar method diagnostics for one timestamp.

- [x] Write `test_mslp_centroid_recovers_wrapped_vortex`, `test_mvc_recovers_off_grid_eye`, and `test_missing_ring_support`. Check the centroid against an analytic R80 and position; check the MVC against the exact minimum of a radial paraboloid and require a lower variance than at the native seed. Missing samples in required rings must fail.
- [x] Run `conda run -n frameit_env python -m pytest -q src/frameit/testing/numerical/test_surface_pressure_trackers.py` and observe the missing trackers.
- [x] Implement both algorithms and per-sample preparation, including declared physical pressure units, native dimensions and stationary geography. Set the centroid limit to 40 iterations and MVC refinement spacing to at most 250 m.
- [x] Run the same tests and verify the analytic tolerances and error cases pass.

### Task 2: Public configuration and selected inputs

**Files:** `src/frameit/core/configuration.py`, `src/frameit/core/settings_class.py`, `src/frameit/core/coupled.py` if needed for wind preparation, `src/frameit/tracking/tracker_core.py`, `src/frameit/presets/{MNH,AROME}/vars_trackers.yaml`, the packaged editor schema, and the surface tracker tests.

**Interfaces:** `region.tracker.method` accepts `mslp_centroid` and `mvc`; `mvc.radius_km` defaults to `90`. `resolve_tracker_support` binds MSLP and adds collocated Earth-relative 10-m U/V only for `mslp_centroid`.

- [x] Write `test_surface_tracker_run` to execute both YAML selections and reopen the track NetCDF. Include a pressure-only MVC source and verify the resolved support input list and output diagnostics. Write `test_invalid_pressure_metadata` to reject a contradictory sea-level pressure label.
- [x] Run these cases and observe that the YAML selections are unavailable.
- [x] Add the schema, support binding, normalization, and presets. Regenerate `src/frameit/schemas/config-v3.schema.json` from `configuration_schema()`.
- [x] Verify the surface tracker tests and the existing pressure-centroid, multi-field, UTrack, and v3 schema checks.

### Task 3: Real-data acceptance and documentation

**Files:** `docs/source/reference/tracking.rst`, a method page under `docs/source/tracker`, and the tracking summary in `README.md`. Keep real-data run artifacts out of version control.

- [x] Run both methods through `python -m frameit validate` and `python -m frameit run` in `frameit_env` on exactly `1BT01.1.MXX30.001dg.nc` and `1BT01.1.MXX30.002dg.nc`.
- [x] Reopen both outputs with xarray in a separate process. Verify the two original times, finite continuous locations, nearest native indices, and method metadata. Report the results without a best-track or scientific qualification claim.
- [x] Document the equations, units, inputs, defaults, applicability, failures, and verification limits. Run strict Sphinx and the publication check in `frameit_env`; inspect affected HTML at desktop and narrow widths in the live preview.
- [x] Review the diff and test results, then commit the feature, focused tests, and documentation together.

## Real-data verification

The original 3-km BATSIRAI Meso-NH inputs contain one time each, on 602 × 962
mass points including the halo. Both runs used one CPU, synchronous execution,
default tracker settings, a 200-km model-grid MSLP crop, and a NetCDF track.

| Time (2022-02-01 UTC) | MSLP centroid (latitude, longitude) | R80 (km) | MVC (latitude, longitude) | MVC variance (hPa²) | Separation (km) |
| --- | --- | ---: | --- | ---: | ---: |
| 00:10 | -16.345623, 62.155752 | 13.4319 | -16.364429, 62.161896 | 0.226201 | 2.182 |
| 00:20 | -16.346078, 62.125276 | 12.8417 | -16.367818, 62.119406 | 0.147792 | 2.486 |

An independent xarray/SciPy process recovered the MSLP centroid to within
0.1 m and its sampling diagnostics within relative tolerance `1e-6`. It
recomputed MVC ring variance within the same tolerance. At the MSLP minima,
the corresponding variances were 0.546557 and 0.632441 hPa². Independent
bounded continuous minimization of the same quadrature with SciPy's Powell
method placed the MVC centres within 95 m and 32 m of the respective exported
positions, smaller than the 187.5-m final candidate spacing. Both tracks
retained the original times and nearest physical WGS84 native indices; all
exported MSLP crop values and units matched the inputs exactly.

This verifies the numerical implementation and the selected runtime path;
it neither establishes an observed centre nor validates track behaviour
across the storm life cycle.

## Review and final rerun

The independent code review identified gaps in vertical and temporal metadata
binding, declared validity limits, wind-basis verification, isolation of tracker
inputs, native-index reuse and coarse MVC refinement. Regression tests were
run before and after the fixes. The final surface-tracker suite passed 27
cases, including declared 10-m height and failure on constant pressure.

The expanded regression run passed 1,549 tests in 362.48 s, and another
146 assembly, metadata, representation, layout and SURFEX tests passed in
39.94 s. Both used Python 3.13 in `frameit_env`, the existing CI fixture
root and single-threaded numerical libraries. The earlier full-suite run
reached 37% before its 20-minute timeout; no complete full-suite result is
available.

Both original files passed a fresh `frameit validate` and `frameit run` for
each method. The independent check reopened the four NetCDF products with
xarray, used SciPy's `RegularGridInterpolator` on the verified separable
geographic axes, and independently recomputed the centroid and MVC objective.
The centres in the table above were preserved: the centroid differences were
below 0.1 m, MVC objective differences were within relative tolerance `1e-6`,
and independent continuous MVC optimization differed by 94.9 m and 31.2 m.
Both 67 × 67 crops had the same source indices, coordinates, pressure values
and units as their original native selections.

The strict Sphinx build and publication check passed, including all 22
publication-check tests. The changed method and reference pages were inspected
at desktop and 320-pixel widths in the live preview. Ruff reported no new
findings relative to the base revision in the changed Python files.

Verification commands (from the repository root, with `PYTHONPATH="$PWD/src"`
and `FRAMEIT_CI_DATA_ROOT` pointing to the existing CI fixtures):

```bash
conda run --no-capture-output -n frameit_env python -m pytest -q --tb=short \
  src/frameit/testing/numerical/test_surface_pressure_trackers.py
conda run --no-capture-output -n frameit_env python -m pytest -q --tb=short --durations=10 \
  src/frameit/testing/numerical/test_surface_pressure_trackers.py \
  src/frameit/testing/numerical/test_pressure_centroid*.py \
  src/frameit/testing/numerical/test_multifield_vortex.py \
  src/frameit/testing/numerical/test_utrack_v3.py \
  src/frameit/testing/numerical/test_wind*.py \
  src/frameit/testing/numerical/test_configuration*.py \
  src/frameit/testing/numerical/test_v3_{regions,operations,netcdf_reads,execution,outputs,grib_reads,cli,boundary_review,boundary_repairs,catalog_review}.py \
  src/frameit/testing/numerical/test_regional_netcdf_reads.py \
  src/frameit/testing/numerical/test_metadata_catalogue.py \
  src/frameit/testing/numerical/test_request_selection.py \
  src/frameit/testing/numerical/test_geographic_lookup.py \
  src/frameit/testing/numerical/test_fa_mapping.py \
  src/frameit/testing/numerical/test_run_diag_sources.py
conda run --no-capture-output -n frameit_env python -m pytest -q --tb=short --durations=5 \
  src/frameit/testing/numerical/test_netcdf_assembly.py \
  src/frameit/testing/numerical/test_metadata_preservation.py \
  src/frameit/testing/numerical/test_grid_representations.py \
  src/frameit/testing/numerical/test_output_layout.py \
  src/frameit/testing/numerical/test_mnh_surfex_support.py
conda run --no-capture-output -n frameit_env sphinx-build -q -W --keep-going -b html \
  -D release=2.0.0rc4 -D version=2.0.0rc4 -D 'html_title=FrameIt 2.0.0rc4 documentation' \
  docs/source build/docs-preview/surface-trackers-04
conda run --no-capture-output -n frameit_env python docs/check_publication.py build/docs-preview/surface-trackers-04
conda run --no-capture-output -n frameit_env python -m unittest discover -s docs -p test_check_publication.py
```
