Choose storage and resource limits
==================================

Write the generated scalar to sharded Zarr v3 and bound the small run to one
CPU. Start in ``tutorial-data/`` (:doc:`generate_fixtures`); use the reference
environment's compatible Zarr/xarray versions.

Select storage
---------------

Save :download:`storage-and-resources.yaml <../../../example/tutorials/storage-and-resources.yaml>`
in this directory:

.. literalinclude:: ../../../example/tutorials/storage-and-resources.yaml
   :language: yaml

Stored chunk/shard extents count elements. Shards must be multiples of chunks.
These storage choices do not change values, masks or scientific resolution.
NetCDF is the default if ``format`` is omitted.
Without overrides, Zarr blocks the spatial axes of each exported grid while
keeping other scientific axes, such as depth and ensemble member, separate.
Use the actual exported dimension names when overriding the layout.

Input-reader chunks schedule source reads; product processing chunks schedule
calculations; output chunks/shards encode storage. See
:ref:`sharded-zarr-output` for layouts, reader requirements and replacement limits.
The one-CPU settings here are a bounded tutorial, not a fastest configuration.

.. _estimate-run-ram:

Estimate RAM before a run
--------------------------

Run full validation with the resources and output settings you plan to use:

.. code-block:: bash

   frameit validate storage-and-resources.yaml --cli

Expect validation to pass and plan one model-grid product. Find the RAM
estimate near the end of the report. For the interactive terminal view, use:

.. code-block:: bash

   frameit validate storage-and-resources.yaml

Open **Overview** (press ``1``). Scroll below **Outputs** to **RAM estimate**.
**Recommended allocation is 1.5× the estimated peak RSS, rounded up to a
whole GiB.** Press ``q`` to quit when idle.

.. figure:: ../_static/figures/tutorial-validate-ram.svg
   :target: ../_static/figures/tutorial-validate-ram.svg
   :alt: Validate's selected Overview tab shows RAM estimate below Outputs, with peak RSS, modeled median RSS, and recommended allocation.

   Validate Overview for the instructional fixture. This capture estimates
   a peak RSS of 0.25 GiB and recommends 1 GiB with headroom. The RAM section
   appears after validation has bound the inputs and products.

FrameIt estimates peak RSS from the bound input sizes, processing and output
buffers, and simultaneous local workers.
Writer buffers include the bound ensemble dimensions. Polar interpolation can
combine several reader chunks. If the stencil window is not known at validation,
the estimate budgets the full prepared source plane.
The reported median is the median of modeled typical phase budgets, not a
sample across the runtime of a job. The estimate sums RSS across processes,
which can count shared pages more than once. It is not Slurm's ``MaxRSS``.

``--json`` includes the approximate byte counts and phase breakdown under
``data.plan.memory_estimate``. Schema-only validation and unresolved plans
cannot recommend an allocation. Validation does not run the workload to
measure RAM. Backend caches, compression and realized processing costs vary;
check a representative pilot before sizing a production run.

Run and reopen the Zarr product
-------------------------------

.. code-block:: bash

   frameit run storage-and-resources.yaml

Check ``results/storage-and-resources/run-status.yaml`` for
``state: completed`` and the listed ``.zarr`` product. Reopen it with xarray
and compare it with the original NetCDF:

.. code-block:: python

   import numpy as np
   import xarray as xr

   path = "results/storage-and-resources/products/storage-and-resources.atmosphere.model_grid.zarr"
   with xr.open_zarr(path, consolidated=False) as ds, \
        xr.open_dataset("first-run.nc") as original:
       np.testing.assert_array_equal(ds.instructional_scalar, original.instructional_scalar)
       np.testing.assert_array_equal(ds.time, original.valid_time)
       field = ds.instructional_scalar
       print(field.dims, field.shape, field.attrs["units"])
       print(field.encoding["chunks"], field.encoding["shards"])

Expect the original values and missing samples, with dimensions
``time, y, x``, shape ``(2, 17, 17)`` and units ``1``.
The stored chunks are ``(1, 8, 8)`` and the shards ``(2, 16, 16)``.
The output layout does not change the scientific resolution.

.. rubric:: Optional plot

Download :download:`plot_storage_and_resources.py <../../../example/plots/plot_storage_and_resources.py>`
to ``tutorial-data/`` (:ref:`plotting requirements <tutorial-plotting-requirements>`)
and run:

.. code-block:: bash

   python plot_storage_and_resources.py \
     results/storage-and-resources/products/storage-and-resources.atmosphere.model_grid.zarr \
     storage-and-resources.svg

.. figure:: ../_static/figures/tutorial-storage-and-resources.svg
   :target: ../_static/figures/tutorial-storage-and-resources.svg
   :width: 480px
   :alt: Full native-grid instructional scalar at the first time, with a valid central zero and a missing sample.

   The original 17×17 scalar read from the Zarr product.

Post-run diagnostic buffers
---------------------------

The extraction RAM estimate is not a diagnostic limit. ``run-diag --check``
reports the requested working buffers, selected decode units and unestimated
backend overhead. ``working_memory_mib`` defaults to 256 MiB; it is not a
guaranteed RSS limit. A tile can require a whole GRIB message or a larger
Zarr storage unit. Diagnostic execution is serial. See
:doc:`../diagnostics/index` before choosing the source representation.

Adapt to your data
------------------

Choose the output layout using the exported dimensions and intended reader.
Use validation with your own input and resources, then follow the
:doc:`HPC pilot <../getting_started/hpc>` to check measured resource use.

Plotting script
---------------

.. literalinclude:: ../../../example/plots/plot_storage_and_resources.py
   :language: python
