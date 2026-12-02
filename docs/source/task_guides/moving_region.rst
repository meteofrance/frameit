Follow a moving region
======================

Use a supplied geographical track to extract a native-grid window at each time.
Start in ``tutorial-data/`` (:doc:`generate_fixtures`). The translating inputs
and track are in ``data/``.

Select a trajectory
--------------------

Save :download:`moving-region.yaml <../../../example/tutorials/moving-region.yaml>`
in this directory:

.. literalinclude:: ../../../example/tutorials/moving-region.yaml
   :language: yaml

The generated track moves east by 0.1° each hour. Each position selects a
grid-aligned crop; fields are not interpolated onto the continuous centre.
``track: true`` also exports that trajectory for other tools.

Read the supplied positions:

.. code-block:: python

   import xarray as xr

   with xr.open_dataset("data/track.nc") as track:
       print(track.time.values, track.latitude.values, track.longitude.values)

Expect 00:00, 01:00 and 02:00 on 1 January 2000, all at 20°S, with
longitudes 60°, 60.1° and 60.2°E.

The default exact time association requires a centre at each selected input
time. It does not interpolate missing centres. See
:doc:`../tracker/prescribed_track` for the trajectory file contract and
:doc:`../concepts/time_support` for other association policies.

.. _check-and-run:

Run
----

.. code-block:: bash

   frameit inspect moving-region.yaml --cli
   frameit validate moving-region.yaml --cli

Check that the input times have centres and that the plan includes the
native-grid pressure and public track products. Run using either interface:

.. container:: frameit-tabs

   .. container:: frameit-tab

      .. rubric:: CLI

      .. code-block:: bash

         frameit run moving-region.yaml

   .. container:: frameit-tab

      .. rubric:: Python API

      .. code-block:: python

         from frameit.core.execution import execute_simulation
         from frameit.core.settings_class import SimulationConfig

         config = SimulationConfig.from_yaml_with_model_preset("moving-region.yaml")
         result = execute_simulation(config)
         assert result.ok
         print(result.products)

View the output
----------------

Check ``results/moving-region/run-status.yaml`` for ``state: completed``.
The inventory lists a model-grid pressure file and a track file. Check
that the field product uses the supplied centres:

.. code-block:: python

   from pathlib import Path
   import numpy as np
   import xarray as xr

   products = Path("results/moving-region/products")
   with xr.open_dataset(products / "moving-region.track.nc") as track, \
        xr.open_dataset(products / "moving-region.atmosphere.model_grid.nc") as ds:
       np.testing.assert_array_equal(ds.center_time, track.time)
       np.testing.assert_array_equal(ds.center_latitude, track.latitude)
       np.testing.assert_array_equal(ds.center_longitude, track.longitude)
       print(track.time.values, track.latitude.values, track.longitude.values)
       print(dict(ds.sizes), ds.pressure.attrs["units"])
       print(ds.pressure.isel(y=6, x=6).values)

The track retains the three supplied positions. The field product has
three 13×13 crops, with 96000 Pa at the centre cell at each time.

.. rubric:: Optional plot

Download :download:`plot_moving_region.py <../../../example/plots/plot_moving_region.py>`
to ``tutorial-data/`` (:ref:`plotting requirements <tutorial-plotting-requirements>`)
and run:

.. code-block:: bash

   python plot_moving_region.py results/moving-region/products/moving-region.track.nc moving-region.svg

.. figure:: ../_static/figures/tutorial-moving-region.svg
   :target: ../_static/figures/tutorial-moving-region.svg
   :width: 480px
   :alt: Three exported prescribed positions at longitudes 60, 60.1 and 60.2 degrees east on latitude 20 degrees south.

   Exported geographical positions, not native ``cx/cy`` indices.

Write a track from a table
--------------------------

Optional exercise: if your known positions are in a table, write them to a NetCDF file first.
FrameIt needs one latitude and longitude for each time. This script uses
the same three positions as the tutorial. It writes two new files and does
not change ``data/track.nc``. Existing track files are refused.

Download :download:`write_table_track.py <../../../example/tutorials/write_table_track.py>`
to ``tutorial-data/`` and run:

.. code-block:: bash

   python write_table_track.py

Copy ``moving-region.yaml`` to ``table-region.yaml``. In the copy, set:

* ``run.name`` to ``table-region``;
* ``region.track.file`` to ``./table-track.nc``;
* ``output.directory`` to ``./results/table-region``.

.. code-block:: bash

   frameit validate table-region.yaml --cli
   frameit run table-region.yaml

Check ``results/table-region/run-status.yaml`` for ``state: completed``.
The exported track has the same three times and positions as the first run.

To reproduce a missing-centre error, copy that request to ``gap-region.yaml``.
Set ``region.track.file`` to ``./table-track-gap.nc`` and
``output.directory`` to ``./results/gap-region``. Run
``frameit validate gap-region.yaml --cli``. It reports :ref:`E1404 <e1404>` because
the new track has no position at 01:00.

Adapt to real inputs
---------------------

Replace the fields, trajectory and full crop widths. Check that the track
times use the same convention as your data. Use geographical positions, not
grid indices from another run. FrameIt does not fill gaps in the track.
If you do not have a trajectory, see :doc:`calculate_track`.

Example scripts
---------------

.. rubric:: Plotting script

.. literalinclude:: ../../../example/plots/plot_moving_region.py
   :language: python

.. rubric:: Table-to-track script

.. literalinclude:: ../../../example/tutorials/write_table_track.py
   :language: python
