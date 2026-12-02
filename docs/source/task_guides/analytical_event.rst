.. _process-a-small-prescribed-event:

Combine source selections and shared polar sampling
===================================================

Use a prescribed moving centre, independent atmosphere/ocean time and level
selections, and opt-in shared polar sampling. Start in ``tutorial-data/``
(:doc:`generate_fixtures`) with the translating inputs in ``data/``.
The prescribed analytical event is instructional, not a dynamical simulation.

Select the event
----------------

Save :download:`analytic-moving.yaml <../../../example/tutorials/analytic-moving.yaml>`
in this directory:

.. literalinclude:: ../../../example/tutorials/analytic-moving.yaml
   :language: yaml

Atmospheric times 1 and 2 retain the 1000 m temperature layer. Ocean times 0
and 2 retain their own three rho indices. Exact association uses supplied
centres at those actual times, without time interpolation.
No crop width is requested: each model-grid product retains its full
native grid. The supplied track sets the moving polar sampling centres.

Only the selected polar product calculates ``speed``. Shared polar coordinates
use the coarser prepared spacing; source clocks, masks and quantities stay separate.
No centre-motion velocity is subtracted.

Run
----

.. code-block:: bash

   frameit validate analytic-moving.yaml --cli

Confirm the independent time and level selections, both source products on
native and polar grids, and the public track. Run using either interface:

.. container:: frameit-tabs

   .. container:: frameit-tab

      .. rubric:: CLI

      .. code-block:: bash

         frameit run analytic-moving.yaml

   .. container:: frameit-tab

      .. rubric:: Python API

      .. code-block:: python

         from frameit.core.execution import execute_simulation
         from frameit.core.settings_class import SimulationConfig

         config = SimulationConfig.from_yaml_with_model_preset("analytic-moving.yaml")
         result = execute_simulation(config)
         assert result.ok
         print(result.products)

View the output
----------------

Check ``results/analytic-moving/run-status.yaml`` for ``state: completed``.
The inventory lists two model-grid products, two polar products and a track.
Reopen the model-grid products:

.. code-block:: python

   from pathlib import Path
   import numpy as np
   import xarray as xr

   products = Path("results/analytic-moving/products")
   with xr.open_dataset(products / "analytic-moving.atmosphere.model_grid.nc") as air, \
        xr.open_dataset(products / "analytic-moving.ocean.model_grid.nc") as ocean:
       print(air.time.values, ocean.time.values)
       print(air.height.values, air.interface_height.values, ocean.s_rho.values)
       np.testing.assert_allclose(air["height.temperature"], 294.0, rtol=0, atol=1e-12)
       assert "speed" not in air
       print(ocean.temp.attrs["units"])

The atmosphere retains 01:00 and 02:00, the 1000 m temperature layer
(294 K), and the two interface heights 500 and 2000 m. The ocean retains
00:00 and 02:00 and rho labels ``[0, -0.25, -0.75]`` (heights 0, −10 and
−30 m in this fixture), with temperature in K.

Check the two polar products and the trajectory in the same Python session:

.. code-block:: python

   with xr.open_dataset(products / "analytic-moving.atmosphere.polar.nc") as air, \
        xr.open_dataset(products / "analytic-moving.ocean.polar.nc") as ocean:
       np.testing.assert_array_equal(air.radius, ocean.radius)
       np.testing.assert_array_equal(air.azimuth, ocean.azimuth)
       print(air.time.values, ocean.time.values)
       print(air.radius.values[[0, -1]], air.sizes["azimuth"])
       print(air.speed.attrs["units"])
   with xr.open_dataset(products / "analytic-moving.track.nc") as track:
       print(track.time.values)

Expect shared radius and azimuth coordinates (0 to 20 km and 16 azimuths),
but the same independent clocks as the model-grid products. Wind speed
in m/s appears only in the atmospheric polar product. The exported track
retains all three prescribed times, 00:00, 01:00 and 02:00.

.. rubric:: Optional plot

Download :download:`plot_analytical_event.py <../../../example/plots/plot_analytical_event.py>`
to ``tutorial-data/`` (:ref:`plotting requirements <tutorial-plotting-requirements>`)
and run:

.. code-block:: bash

   python plot_analytical_event.py results/analytic-moving/products/analytic-moving.atmosphere.polar.nc analytical-event.svg

.. figure:: ../_static/figures/tutorial-analytical-event.svg
   :target: ../_static/figures/tutorial-analytical-event.svg
   :width: 480px
   :alt: Circular polar wind-speed plot at 01:00, with clockwise azimuth from north, radius in kilometres and speed in metres per second.

   First retained atmospheric time, 01:00. Speed is calculated from the sampled
   Earth-relative components, without subtracting the centre's motion.

For a worked check of missing wind and a valid category zero, see
:ref:`polar-coverage-check`.

Adapt to real inputs
---------------------

Replace paths, quantities, levels and the track; verify coverage of all required
centre times. Keep diagnostics opt-in and retain the effective configuration
and provenance with the outputs.

Plotting script
---------------

.. literalinclude:: ../../../example/plots/plot_analytical_event.py
   :language: python
