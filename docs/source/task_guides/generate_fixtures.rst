Generate the tutorial fixtures
==============================

Generate the inputs once for the worked extraction tutorials. Activate the
:doc:`reference environment <../getting_started/installation>` with
``conda activate frameit_env`` first. You need no existing GRIB, NetCDF or
simulation data.

The analytical fields are instructional. They do not represent a balanced
atmosphere/ocean state or qualify an actual model producer. For a post-run
:doc:`best_track_comparison` or a :doc:`HPC pilot <../getting_started/hpc>`,
follow those guides' own input requirements.

Generate all inputs
--------------------

From a working directory of your choice, generate a new ``tutorial-data``
directory. If you already generated it successfully, skip generation and enter
that directory. The generator refuses existing directories; use a fresh
directory after an unsuccessful generation.

.. container:: frameit-tabs

   .. container:: frameit-tab

      .. rubric:: CLI

      .. code-block:: bash

         frameit generate-tests-fixtures --output tutorial-data

   .. container:: frameit-tab

      .. rubric:: Python API

      .. code-block:: python

         from pathlib import Path
         from frameit.testing.documentation_example import create_task_fixtures

         paths = create_task_fixtures(Path("tutorial-data"))
         print(paths)

After generation, enter the directory in your shell:

.. code-block:: bash

   cd tutorial-data

The generator reports the paths of twenty-two small NetCDF files:

* ``first-run.nc``: dimensionless scalar, with a valid zero and a missing sample;
* ``stationary/``: analytical atmosphere, ocean and stationary track;
* ``data/``: the same formulas with a translating prescribed centre;
* ``calculated-track/atmosphere.nc``: pressure and 10 m winds from the translating vortex;
* ``forecast-archive/``: three pressure files from two forecast starts;
* ``missing-data/``: explicit missing samples and categorical labels;
* ``pressure.nc``: temperatures on pressure and height axes;
* ``interfaces.nc``: native interface W and mass-level coordinates;
* ``coupled-atmosphere.nc`` and ``coupled-ocean.nc``: three prescribed storm/cold-trail snapshots;
* ``coupled-clocks/``: snapshots, hourly ocean means, and a track with centres on the hour;
* ``staggered-winds/mesonh.nc``: winds on separate x and y faces, with a known rotation angle.

Check that ``first-run.nc`` and the listed directories exist. Reopen the
first-run input with xarray:

.. code-block:: python

   import xarray as xr

   with xr.open_dataset("first-run.nc") as ds:
       print(dict(ds.sizes), ds.instructional_scalar.attrs["units"])
       print(ds.instructional_scalar.isel(latitude=8, longitude=8).values)

Expect two ``valid_time`` samples on a 17×17 grid, units ``1`` and centre
values ``[0, 1000]``.
See :doc:`../reference/analytical_inputs` for formulas, units and masks.

**Next:** `choose a task <../guides.html>`__. Save its YAML and any downloaded
scripts inside ``tutorial-data/``. Each example has its own output directory.
When repeating one, use a fresh ``output.directory`` and update the product
paths in the checks and plots. Use fresh figure filenames too.

.. _tutorial-plotting-requirements:

View a generated dataset
------------------------

This plot is optional. The plotting examples need **Matplotlib** in the Python
environment used to run them. Install it separately; it is not included in
FrameIt's core dependencies or the declared reference environment. Extraction
and the ordinary-reader checks do not require Matplotlib.

To plot in the reference environment, install the optional plotting package:

.. code-block:: bash

   conda install -n frameit_env matplotlib

Download :download:`plot_generate_fixtures.py <../../../example/plots/plot_generate_fixtures.py>`
to ``tutorial-data/`` and run:

.. code-block:: bash

   python plot_generate_fixtures.py stationary/atmosphere.nc fixtures.svg

.. figure:: ../_static/figures/tutorial-generate-fixtures.svg
   :target: ../_static/figures/tutorial-generate-fixtures.svg
   :width: 480px
   :alt: Generated analytical pressure depression centred at 20 degrees south and 60 degrees east, in pascals.

   Stationary instructional pressure depression centred at 20°S, 60°E,
   before any extraction.

.. rubric:: Plotting script

.. literalinclude:: ../../../example/plots/plot_generate_fixtures.py
   :language: python
