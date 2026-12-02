Extract a fixed geographical region
====================================

Extract the same place at every input time, without interpolating a new grid.
Start in ``tutorial-data/`` (:doc:`generate_fixtures`). This example uses the
dimensionless scalar in ``first-run.nc``.

Select the region
-----------------

Save :download:`fixed-region.yaml <../../../example/tutorials/fixed-region.yaml>`
in this directory:

.. literalinclude:: ../../../example/tutorials/fixed-region.yaml
   :language: yaml

The centre selects a native grid point. Full widths of 4 km produce a 5×5
crop here; rounding means realised extents can differ from requested widths.
Omit ``region`` to retain the full input domain.

Run
----

.. code-block:: bash

   frameit validate fixed-region.yaml --cli

Confirm that validation passes and plans one model-grid product from the two
input times. Then run using either interface:

.. container:: frameit-tabs

   .. container:: frameit-tab

      .. rubric:: CLI

      .. code-block:: bash

         frameit run fixed-region.yaml

   .. container:: frameit-tab

      .. rubric:: Python API

      .. code-block:: python

         from frameit.core.execution import execute_simulation
         from frameit.core.settings_class import SimulationConfig

         config = SimulationConfig.from_yaml_with_model_preset("fixed-region.yaml")
         result = execute_simulation(config)
         assert result.ok
         print(result.products)

View the output
----------------

After a successful run, check ``results/fixed-region/run-status.yaml``.
Expect ``state: completed`` and one model-grid product. No track or polar
product is requested.

Open the listed NetCDF with xarray:

.. code-block:: python

   import xarray as xr

   path = "results/fixed-region/products/fixed-region.atmosphere.model_grid.nc"
   with xr.open_dataset(path) as ds:
       print(dict(ds.sizes), ds.instructional_scalar.attrs["units"])
       print(ds.instructional_scalar.isel(y=2, x=2).values)
       print(ds.instructional_scalar.isel(y=1, x=3).values)

Expect two times with a 5×5 native crop, units ``1``, centre values
``[0, 1000]`` and missing values at the second row, fourth column
at both times. The valid zero is retained.

.. rubric:: Optional plot

Download :download:`plot_fixed_region.py <../../../example/plots/plot_fixed_region.py>`
to ``tutorial-data/`` (:ref:`plotting requirements <tutorial-plotting-requirements>`)
and run:

.. code-block:: bash

   python plot_fixed_region.py results/fixed-region/products/fixed-region.atmosphere.model_grid.nc fixed-region.svg

.. figure:: ../_static/figures/tutorial-fixed-region.svg
   :target: ../_static/figures/tutorial-fixed-region.svg
   :width: 480px
   :alt: Exported 5 by 5 analytical scalar crop, with a valid central zero and one missing sample.

   First output time. Zero stays valid and the missing sample stays missing.

See :doc:`../tracker/fixed_box` for edge handling.

Adapt to real inputs
---------------------

Replace the input path, model and field names. Set the geographical centre and
both full widths in km; keep a fresh output directory.
Use :doc:`moving_region` if the centre follows a known trajectory.

Plotting script
---------------

.. literalinclude:: ../../../example/plots/plot_fixed_region.py
   :language: python
