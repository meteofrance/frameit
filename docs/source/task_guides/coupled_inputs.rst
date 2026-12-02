Process coupled sources
=======================

Extract atmosphere and ocean fields without forcing them onto one grid or
clock. Start in ``tutorial-data/`` (:doc:`generate_fixtures`). This example
uses the two inputs ``coupled-atmosphere.nc`` and ``coupled-ocean.nc``.

Select independent sources
--------------------------

Save :download:`coupled-inputs.yaml <../../../example/tutorials/coupled-inputs.yaml>`
in this directory:

.. literalinclude:: ../../../example/tutorials/coupled-inputs.yaml
   :language: yaml

Both sources have 00:00, 01:00 and 02:00 samples, on separate grids. The atmosphere
contains temperature and Earth-relative winds at 10 m; the ocean contains a
prescribed surface cold trail. These are analytical signals, not a coupled simulation.
The existing height label is selected with ``values`` and ``units``; the ocean
request selects its own surface rho index.

.. _choose-the-reference-and-time-policy:

Choose a centre and time policy
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

A fixed centre covers each source's actual times. A supplied or calculated
track instead needs centres at every required time under the default exact
association. See :doc:`moving_region` and :doc:`../concepts/time_support`.

Run
----

.. code-block:: bash

   frameit validate coupled-inputs.yaml --cli

Confirm the planned native-grid products for both sources. Run using either
interface:

.. container:: frameit-tabs

   .. container:: frameit-tab

      .. rubric:: CLI

      .. code-block:: bash

         frameit run coupled-inputs.yaml

   .. container:: frameit-tab

      .. rubric:: Python API

      .. code-block:: python

         from frameit.core.execution import execute_simulation
         from frameit.core.settings_class import SimulationConfig

         config = SimulationConfig.from_yaml_with_model_preset("coupled-inputs.yaml")
         result = execute_simulation(config)
         assert result.ok
         print(result.products)

View the output
----------------

Check ``results/coupled-inputs/run-status.yaml`` for ``state: completed``.
The inventory lists separate atmosphere and ocean NetCDF files. Reopen both:

.. code-block:: python

   from pathlib import Path
   import xarray as xr

   products = Path("results/coupled-inputs/products")
   with xr.open_dataset(products / "coupled-inputs.atmosphere.model_grid.nc") as air, \
        xr.open_dataset(products / "coupled-inputs.ocean.model_grid.nc") as ocean:
       print(air.time.values, ocean.time.values)
       print(dict(air.sizes), dict(ocean.sizes))
       print(air.height.values, ocean.s_rho.values)
       print(air["height.temperature"].attrs["units"], ocean.temp.attrs["units"])
       print(air["height.temperature"].isel(time=0, y=9, x=9).values)
       print(ocean.temp.isel(time=0, y_rho=5, x_rho=5).values)

Both products retain 00:00, 01:00 and 02:00 on 1 January 2000. The air product
has a 19×19 crop and the 10 m layer; the ocean product has an 11×11 rho crop
and the single surface-labelled sample (``s_rho = 0``).
Temperature is in kelvin in both cases. At the initial centre,
the air temperature is approximately 301.9201 K and SST is 298 K.
The two grids remain independent.

.. rubric:: Optional plot

Download :download:`plot_coupled_inputs.py <../../../example/plots/plot_coupled_inputs.py>`
to ``tutorial-data/`` (:ref:`plotting requirements <tutorial-plotting-requirements>`)
and run:

.. code-block:: bash

   python plot_coupled_inputs.py \
     results/coupled-inputs/products/coupled-inputs.atmosphere.model_grid.nc \
     results/coupled-inputs/products/coupled-inputs.ocean.model_grid.nc coupled-inputs.svg

.. figure:: ../_static/figures/tutorial-coupled-inputs.svg
   :target: ../_static/figures/tutorial-coupled-inputs.svg
   :width: 920px
   :alt: Six panels at 00:00, 01:00 and 02:00 in one fixed longitude-latitude box. Top row: near-surface air temperature and eastward-moving 10 metre wind pattern. Bottom row: SST with a persistent prescribed cold trail.

   Columns show the three input times. Top: 10 m air temperature (K) with wind
   vectors (m s-1). Bottom: SST (K). Every panel uses the same fixed geographical
   bounds, with one colour scale per row. Winds remain Earth-relative.

The plot uses the central latitude for map aspect ratio. See
:doc:`../reference/analytical_inputs` for the prescribed warm/cold signals and
:doc:`../user_guide/ocean_netcdf` for real ocean grids, masks and depth conventions.

Adapt to real inputs
---------------------

Replace both adapters, paths, quantities and vertical selections. Inspect each
stream independently and declare the required time association explicitly.
For different temporal supports, see :doc:`coupled_clocks`.

Plotting script
---------------

.. literalinclude:: ../../../example/plots/plot_coupled_inputs.py
   :language: python
