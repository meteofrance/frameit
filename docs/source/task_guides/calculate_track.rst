Calculate and check a cyclone track
===================================

Find a centre at each time and extract pressure around it using the
``pressure_wind`` tracker. Start in ``tutorial-data/`` (:doc:`generate_fixtures`).
The input is a synthetic vortex with three known positions, not a model run.

Choose the tracker
------------------

Save :download:`calculate-track.yaml <../../../example/tutorials/calculate-track.yaml>`
in this directory:

.. literalinclude:: ../../../example/tutorials/calculate-track.yaml
   :language: yaml

The tracker reads mean sea-level pressure (``prmsl``, Pa) and 10 m eastward and
northward winds (``u10`` and ``v10``, m/s). The crop exports only pressure.

The first pressure search starts inside the circle given by ``initial_guess``.
At later times it searches near the previous centre. At each time it refines
the pressure minimum to a nearby wind-speed minimum. The wind search can leave
the initial circle. ``search_width_km`` and ``refine_width_km`` are full search
widths. ``region.width_km`` controls only the output crop.

Check and run
-------------

.. code-block:: bash

   frameit inspect calculate-track.yaml --cli
   frameit validate calculate-track.yaml --cli
   frameit config show calculate-track.yaml --effective

Check the fields, times, and requested products. These checks do not calculate
the centres. Run using either interface:

.. container:: frameit-tabs

   .. container:: frameit-tab

      .. rubric:: CLI

      .. code-block:: bash

         frameit run calculate-track.yaml

   .. container:: frameit-tab

      .. rubric:: Python API

      .. code-block:: python

         from frameit.core.execution import execute_simulation
         from frameit.core.settings_class import SimulationConfig

         config = SimulationConfig.from_yaml_with_model_preset("calculate-track.yaml")
         result = execute_simulation(config)
         assert result.ok
         print(result.products)

Check the track
---------------

Check ``results/calculate-track/run-status.yaml`` for ``state: completed``.
It lists the track and pressure crop. Reopen both listed products:

.. code-block:: python

   from pathlib import Path
   import xarray as xr

   products = Path("results/calculate-track/products")
   with xr.open_dataset(products / "calculate-track.track.nc") as track, \
        xr.open_dataset(products / "calculate-track.atmosphere.model_grid.nc") as ds:
       print(track.time.values, track.latitude.values, track.longitude.values)
       print(track.cy.values, track.cx.values)
       print(ds.prmsl.isel(y=5, x=5).values, ds.prmsl.attrs["units"])

The track has points at 00:00, 01:00 and
02:00 on 1 January 2000. Check for latitude −20° and longitudes 60°, 60.1° and
60.2°. The native grid indices are ``cy = [12, 12, 12]`` and
``cx = [12, 14, 16]``. These are the rows and columns of the same points.
The tracker does not find positions between grid points. Pressure at the
centre cell of the crop is 96000 Pa at all three times.

.. rubric:: Optional plot

Download :download:`plot_calculate_track.py <../../../example/plots/plot_calculate_track.py>`
to ``tutorial-data/`` (:ref:`plotting requirements <tutorial-plotting-requirements>`)
and run:

.. code-block:: bash

   python plot_calculate_track.py \
     results/calculate-track/products/calculate-track.track.nc \
     data/track.nc calculate-track.svg

.. figure:: ../_static/figures/tutorial-calculate-track.svg
   :target: ../_static/figures/tutorial-calculate-track.svg
   :width: 500px
   :alt: Three calculated centres overlap the three known positions at 20 degrees south.

   The crosses are the calculated centres. The circles are the known
   positions. FrameIt did not read the known track to calculate the centres.

Try a seed outside the grid
---------------------------

Optional exercise: copy the request to ``bad-seed.yaml``. In the copy, set the longitude under
``region.tracker.initial_guess`` to ``50`` and ``output.directory`` to
``./results/bad-seed``. Run ``frameit run bad-seed.yaml``. Expect the error
``initial guess search circle contains no finite MSLP`` and ``state: failed``
in ``results/bad-seed/run-status.yaml``. The tracker stops without a track.

Adapt to your data
------------------

Use the source metadata to check the field names, units, and wind directions.
Place the seed near the intended disturbance. Check the first centre and any
large jumps against the source fields. A local search with no valid data can
fall back to searching the full domain, which may find a different disturbance.
See :doc:`../tracker/pressure_wind_tracker` for the search rules. The
:doc:`../tracker/pressure_centroid` method needs other fields and wider valid
coverage; it is not used here.

For a post-run observational comparison, see :doc:`best_track_comparison`
and its separate field and temporal-support requirements.

Plotting script
---------------

.. literalinclude:: ../../../example/plots/plot_calculate_track.py
   :language: python
