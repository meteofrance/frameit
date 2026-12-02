Compare a model track with RSMC La Réunion
==========================================

The **experimental** ``best_track`` diagnostic computes model-derived storm
metrics in the RSMC La Réunion format from saved centres. Add a local RSMC
archive to compare eligible model estimates with observations. It does not
produce an official best track. This guide uses your own completed run.

Check the parent run and field evidence
---------------------------------------

From the directory containing your original request, locate its output
directory (``./results`` in this example):

.. code-block:: bash

   frameit status ./results

Require ``state: completed`` and ``pending: []`` in ``run-status.yaml``.
The parent must have saved centres, whether fixed, prescribed or calculated.
Use the trajectory listed under ``records`` (normally
``records/trajectory.nc``); it is independent of the optional public track
export. Keep ``run-request.yaml``, ``resolved-config.yaml`` and
``run-provenance.yaml`` with the products. See :doc:`../diagnostics/index`
for older parents and admission rules.

Choose the input representation and verify the field definitions:

* ``model_grid`` reads the recorded native-grid NetCDF or Zarr product.
  It needs the requested fields and sufficient spatial search support.
* ``original`` reads the selected original NetCDF or admitted GRIB records
  from the parent inventory. It cannot change the selected times, cycle or
  ensemble member. Polar products and original FA are not admitted.
* Use evidenced mean sea-level pressure and 10 m Earth-relative wind speed
  or a collocated component pair at the saved centre times. A field name
  alone does not establish height, basis or physical meaning.
* ``require_10min`` needs a 600-second scalar mean or explicitly compatible
  component-mean evidence. Sampling cadence alone is insufficient.
  ``native_proxy`` retains a known native statistic separately from strict
  RSMC estimates.

See the :doc:`method record <../diagnostics/best_track>` for the exact
physical, temporal, spatial-support and comparison requirements.

Configure the diagnostic
------------------------

Add or update ``diagnostics`` in the original authored YAML
(``frameit.yaml`` here). Keep the parent's scientific request unchanged.
Replace the source and field names with the evidenced names from your
inputs. The radii are examples, not recommendations for every storm.

.. code-block:: yaml

   diagnostics:
     best_track:
       agency_template: RSMC
       input: {kind: model_grid, source: atmosphere}
       fields:
         wind: {speed: WSPD10}
         sea_level_pressure: MSLP
         cell_area: CELL_AREA
       search:
         pressure_radius_km: 100
         maximum_wind_radius_km: 250
         wind_radii_radius_km: 600
       rmw:
         method: annular_mean_speed
         radius_km: 150
         bin_width_km: 5
       wind_time_policy: require_10min
       on_unavailable: report

If the crop lacks the required fields or search support, select
``input: {kind: original, source: atmosphere}`` and the actual admitted
original fields. If height is a native axis, a selector can be
``{field: u, group: height, level: {value: 10, units: m}}``.
Use a verified ``speed`` field or exactly two ``u``/``v`` selectors.
``group`` applies to original selectors only. Radius of maximum wind (RMW)
needs a physical cell-area field or verified cell-measure metadata.

With ``on_unavailable: report``, missing evidence or insufficient support
can produce unavailable quantities with quality flags. Conflicting evidence
can fail admission.

.. rubric:: Optional observation reference

To compare with observations, add the local archive and its exact storm
identifier under ``diagnostics.best_track`` before running:

.. code-block:: yaml

   reference:
      file: ./reference/rsmc.csv
      idswi: 03SWI2024

Replace both values with your archive path and identifier. Relative paths
are based on the YAML file's directory. Without ``reference``, the diagnostic
produces model-only estimates.

Check and run
-------------

If the parent was relocated or its output directory was overridden, add
``--run-directory /path/to/actual/parent`` to both commands below.

.. code-block:: bash

   frameit run-diag frameit.yaml --check --json

Check ``"status": "ok"``, an empty ``errors`` list and the selected parent and
input facts under ``data.plan``. The check does not create a diagnostic
attempt or check all field values, masks and search-disc coverage.
Resolve admission errors before proceeding.

.. code-block:: bash

   frameit run-diag frameit.yaml

Check the diagnostic results
----------------------------

The run report prints the new attempt directory beneath the parent's
``diagnostics/`` directory. Open its ``diagnostics-status.yaml`` and
require ``state: completed``. Use its product inventory and
``diagnostics-provenance.yaml`` for the actual fields and scientific checks.

Open the canonical NetCDF with an ordinary reader. Replace the paths below
with the reported attempt directory and the saved trajectory path from the
parent inventory:

.. code-block:: python

   from pathlib import Path
   import numpy as np
   import xarray as xr

   attempt = Path("results/diagnostics/ATTEMPT_ID")
   parent_track = Path("results/records/trajectory.nc")
   with xr.open_dataset(attempt / "best_track/model_best_track.nc") as ds, \
        xr.open_dataset(parent_track) as track:
       np.testing.assert_array_equal(ds.time, track.time)
       print(ds.time.values)
       for name in ("maximum_wind", "central_pressure", "wind_radius"):
           print(name, ds[name].dims, ds[name].attrs["units"])
       print(ds.maximum_wind.values, ds.central_pressure.values)
       print(ds.maximum_wind_reasons.attrs["flag_meanings"])
       print(ds.maximum_wind_reasons.values)

Expect all saved centre times. Maximum wind is in m/s, central pressure in
Pa and wind radii in metres on ``time, threshold, quadrant``. Values depend
on your physical inputs; read the quality flags, bounds and native-proxy
variables before interpreting an unavailable or restricted estimate.

* ``best_track/rsmc_comparison.csv`` is the model-only projection. It keeps
  29 columns at exact 00, 06, 12 and 18 UTC times; missing entries are blank.
* With a reference, ``best_track/comparison.csv`` also lists matched and
  unmatched times and eligible model-minus-observation differences.

Track separation uses WGS84. A prescribed track is not treated as an
independent position forecast. Successful execution is not evidence of
observational equivalence or forecast skill. See :doc:`../diagnostics/best_track`
for the estimator definitions, quality interpretation and qualification gaps.
