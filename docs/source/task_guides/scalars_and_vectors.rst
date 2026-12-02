Choose scalar and vector representations
========================================

Copy native components or explicitly request a derived wind speed.
Start in ``tutorial-data/`` (:doc:`generate_fixtures`). The first exercise uses
collocated winds from ``stationary/atmosphere.nc``. For the independent
exercises, see :ref:`the W remap <prepare-interface-input>` or
`the staggered-wind comparison <#compare-two-wind-representations>`__.

.. _declare-atmospheric-wind-pairs:

Declare the components
----------------------

Save :download:`scalars-and-vectors.yaml <../../../example/tutorials/scalars-and-vectors.yaml>`
in this directory:

.. literalinclude:: ../../../example/tutorials/scalars-and-vectors.yaml
   :language: yaml

The fixture's U/V components are collocated and Earth-relative.
``basis: earth`` declares their east/north directions; it does not rotate values.
The selected ``speed`` result is their magnitude in m s-1.
Copying native components alone needs no wind pair and does not calculate speed.

Sampling locations, basis rotation and subtraction of centre motion are separate
operations. See :ref:`wind-grid-contract` for native/mass locations and
:doc:`../reference/polar` for explicitly requested polar wind methods.

Run
----

.. code-block:: bash

   frameit validate scalars-and-vectors.yaml --cli

Confirm that the native-grid product includes ``u``, ``v`` and the derived
``speed``. Run using either interface:

.. container:: frameit-tabs

   .. container:: frameit-tab

      .. rubric:: CLI

      .. code-block:: bash

         frameit run scalars-and-vectors.yaml

   .. container:: frameit-tab

      .. rubric:: Python API

      .. code-block:: python

         from frameit.core.execution import execute_simulation
         from frameit.core.settings_class import SimulationConfig

         config = SimulationConfig.from_yaml_with_model_preset("scalars-and-vectors.yaml")
         result = execute_simulation(config)
         assert result.ok
         print(result.products)

View the output
----------------

Check ``results/scalars-and-vectors/run-status.yaml`` for ``state: completed``.
Reopen the model-grid product and compare the requested speed with the stored
components:

.. code-block:: python

   import numpy as np
   import xarray as xr

   path = "results/scalars-and-vectors/products/scalars-and-vectors.atmosphere.model_grid.nc"
   with xr.open_dataset(path) as ds:
       np.testing.assert_allclose(ds.speed, np.hypot(ds.u, ds.v), rtol=0, atol=1e-12)
       print(ds.u.attrs["standard_name"], ds.v.attrs["standard_name"])
       print(ds.speed.attrs["units"])

The magnitude check should pass within the float64 absolute tolerance shown.
The two components retain ``eastward_wind`` and ``northward_wind`` identities;
speed has units ``m s-1``.

The current derived-speed export can retain the input component's
``standard_name``. Identify ``speed`` by the requested alias and
``derivation: magnitude_of_collocated_components``; the inherited
``eastward_wind`` label does not describe the magnitude.

.. rubric:: Optional plot

Download :download:`plot_scalars_and_vectors.py <../../../example/plots/plot_scalars_and_vectors.py>`
to ``tutorial-data/`` (:ref:`plotting requirements <tutorial-plotting-requirements>`)
and run:

.. code-block:: bash

   python plot_scalars_and_vectors.py results/scalars-and-vectors/products/scalars-and-vectors.atmosphere.model_grid.nc scalars-and-vectors.svg

.. figure:: ../_static/figures/tutorial-scalars-and-vectors.svg
   :target: ../_static/figures/tutorial-scalars-and-vectors.svg
   :width: 480px
   :alt: Wind-speed magnitude calculated from the generated stationary analytical vector field, in metres per second.

   Requested speed. The exported U/V components retain their Earth-relative basis.

.. _prepare-interface-input:

Remap W from interfaces to mass levels
--------------------------------------

Optional exercise: use ``interfaces.nc`` and save
:download:`analytic-interfaces.yaml <../../../example/tutorials/analytic-interfaces.yaml>`
in ``tutorial-data/``. The request keeps native W in the model-grid product
and explicitly selects mass-point sampling for W in the polar product.

.. code-block:: bash

   frameit validate analytic-interfaces.yaml --cli
   frameit run analytic-interfaces.yaml

Check ``interface-results/run-status.yaml`` for ``state: completed`` and
reopen the two products:

.. code-block:: python

   from pathlib import Path
   import numpy as np
   import xarray as xr

   products = Path("interface-results/products")
   with xr.open_dataset(products / "analytic-interfaces.atmosphere.model_grid.nc") as native, \
        xr.open_dataset(products / "analytic-interfaces.atmosphere.polar.nc") as polar:
       print(native.level_w.values, polar.level.values)
       np.testing.assert_allclose(native.WT, 0.5, rtol=0, atol=1e-12)
       np.testing.assert_allclose(polar.WT, 1.0, rtol=0, atol=1e-12)
       print(native.WT.attrs["units"], polar.WT.attrs["units"])

Native index 1 gives W=0.5 m/s at 500 m; the selected polar mass index 1
gives W=1 m/s at 1000 m. Both retain units of m/s. Equal index numbers do
not mean equal locations.
See :doc:`../reference/vertical_levels` for selection on destination grids.

Compare two wind representations
--------------------------------

Optional exercise: use ``staggered-winds/mesonh.nc``. The input
``standard_name`` labels ``x_wind`` and ``y_wind`` tell you that ``UT`` and
``VT`` point along the grid axes. ``UT`` is stored on x faces and ``VT`` on
y faces. The two components are not at the same points.

First, save
:download:`staggered-winds-native.yaml <../../../example/tutorials/staggered-winds-native.yaml>`.
It copies the two components at their original locations.

.. literalinclude:: ../../../example/tutorials/staggered-winds-native.yaml
   :language: yaml

Next, save
:download:`staggered-winds-earth.yaml <../../../example/tutorials/staggered-winds-earth.yaml>`.
It keeps the same crop and level but requests two changes:

* ``sampling: mass`` places both components at the cell centres.
* ``basis: earth`` expresses the vector as eastward and northward components.
  The rotation uses ``angle`` in the input file. Here it is a quarter-turn.

.. literalinclude:: ../../../example/tutorials/staggered-winds-earth.yaml
   :language: yaml

.. code-block:: bash

   frameit inspect staggered-winds-earth.yaml --cli
   frameit validate staggered-winds-native.yaml --cli
   frameit validate staggered-winds-earth.yaml --cli
   frameit run staggered-winds-native.yaml
   frameit run staggered-winds-earth.yaml

Check ``results/staggered-winds-native/run-status.yaml`` and
``results/staggered-winds-earth/run-status.yaml`` for ``state: completed``.
Download :download:`check_staggered_winds.py <../../../example/tutorials/check_staggered_winds.py>`
to ``tutorial-data/`` and run:

.. code-block:: bash

   python check_staggered_winds.py

In the native file, ``x_u`` and ``y_v`` are index axes. The script reads
the face locations in metres from ``ni_u_source_coordinate`` and
``nj_v_source_coordinate``. Both print −1500, −500 and +500 m. In the
second file both winds use ``y, x``, with mass points at −1000, 0 and +1000 m.
The native components have standard names ``x_wind`` and ``y_wind``; the
prepared components have ``eastward_wind`` and ``northward_wind``.

The x faces at −500 and +500 m carry ``UT`` values 9.5 and 10.5 m/s. At
the centre between them, the grid components are (10, 0) m/s. The script
shows (0, 10) m/s eastward and northward at that point after rotation.
At the next x point it shows (0, 11) m/s.

The quarter-turn is set by this fixture, not a Meso-NH default. The
transforms change sample locations and component directions. They do not
subtract storm motion.

Adapt to real inputs
---------------------

Replace names and verify units, staggering and vector basis from producer
metadata. Grid-relative winds need evidenced rotation; changing a label to
``earth`` is not a conversion. A W remap retains its physical quantity and units.
See :ref:`E1306 <e1306>` if your Meso-NH rotation needs projection values.
See :doc:`polar_sampling` for explicit polar sampling.

Example scripts
---------------

.. rubric:: Plotting script

.. literalinclude:: ../../../example/plots/plot_scalars_and_vectors.py
   :language: python

.. rubric:: Staggered-wind check

.. literalinclude:: ../../../example/tutorials/check_staggered_winds.py
   :language: python
