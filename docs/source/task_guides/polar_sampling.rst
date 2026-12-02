Sample a polar grid
===================

Sample an eastward wind component around a fixed centre. Start in
``tutorial-data/`` (:doc:`generate_fixtures`). The stationary atmosphere is
in ``stationary/atmosphere.nc``. Polar processing is selected explicitly.

Select the polar product
------------------------

Save :download:`polar-sampling.yaml <../../../example/tutorials/polar-sampling.yaml>`
in this directory:

.. literalinclude:: ../../../example/tutorials/polar-sampling.yaml
   :language: yaml

Omitting ``radial_step_km`` derives a supported step from the prepared input
coordinates. An explicit smaller-than-supported step fails with the calculated
minimum. The bound depends on the selected grid, not a model's nominal resolution.

Continuous fields use bilinear point sampling by default, without an
area-conservation guarantee. The default strict missing-data policy leaves
insufficiently supported points missing. The field stays eastward wind:
polar sample locations do not make it radial wind or subtract centre motion.

Run
----

.. code-block:: bash

   frameit validate polar-sampling.yaml --cli

Confirm the native and polar products are planned. Run using either interface:

.. container:: frameit-tabs

   .. container:: frameit-tab

      .. rubric:: CLI

      .. code-block:: bash

         frameit run polar-sampling.yaml

   .. container:: frameit-tab

      .. rubric:: Python API

      .. code-block:: python

         from frameit.core.execution import execute_simulation
         from frameit.core.settings_class import SimulationConfig

         config = SimulationConfig.from_yaml_with_model_preset("polar-sampling.yaml")
         result = execute_simulation(config)
         assert result.ok
         print(result.products)

View the output
----------------

Check ``results/polar-sampling/run-status.yaml`` for ``state: completed``.
The inventory lists native-grid and polar products. Reopen the polar file
and examine the coordinates and quality variables:

.. code-block:: python

   import xarray as xr

   path = "results/polar-sampling/products/polar-sampling.atmosphere.polar.nc"
   with xr.open_dataset(path) as ds:
       print(dict(ds.sizes))
       print(ds.radius.values[[0, -1]], ds.radius.attrs["units"])
       print(ds.sizes["azimuth"], ds.azimuth.attrs["units"])
       print(ds.u.attrs["units"])
       print(ds.u_valid.min().item(), ds.u_support_fraction.min().item())
       print(ds.u_interpolation_status.max().item(), ds.u_full_ring_valid.min().item())

Expect three times, radii from 0 to 20 km, and 16 azimuth samples in radians,
clockwise from north. ``u`` remains eastward wind in m/s.
This finite fixture has validity and support fraction 1, interpolation status 0
and full-ring validity 1 throughout the sampled area.
Use these quality fields before interpreting ring statistics; see
:doc:`../concepts/missingness_and_status`.

.. rubric:: Optional plot

Download :download:`plot_polar_sampling.py <../../../example/plots/plot_polar_sampling.py>`
to ``tutorial-data/`` (:ref:`plotting requirements <tutorial-plotting-requirements>`)
and run:

.. code-block:: bash

   python plot_polar_sampling.py results/polar-sampling/products/polar-sampling.atmosphere.polar.nc polar-sampling.svg

.. figure:: ../_static/figures/tutorial-polar-sampling.svg
   :target: ../_static/figures/tutorial-polar-sampling.svg
   :width: 480px
   :alt: Circular polar plot of the eastward wind component, with north at the top, clockwise azimuth and radius in kilometres.

   First output time. The circular display retains the eastward component;
   it does not turn it into radial wind.

.. _polar-coverage-check:

Check coverage before using a ring
----------------------------------

Optional exercise: save
:download:`analytic-missing.yaml <../../../example/tutorials/analytic-missing.yaml>`
in ``tutorial-data/``. It uses a fixture with a missing wind sample. The
strict policy leaves a target missing when a required source value is missing.
The ``surface_type`` category uses nearest-neighbour sampling.

.. code-block:: bash

   frameit validate analytic-missing.yaml --cli
   frameit run analytic-missing.yaml

Check ``strict-results/run-status.yaml`` for ``state: completed``.
Download :download:`check_polar_coverage.py <../../../example/tutorials/check_polar_coverage.py>`
to ``tutorial-data/`` and run:

.. code-block:: bash

   python check_polar_coverage.py

The script finds a point on mapped geometry where ``u`` is missing.
Status ``2`` means that a contributing source value is missing. The
valid-weight fraction is below 1; it is not a fraction of physical area.
``u_full_ring_valid`` is false for this ring, so do not use it for a
full-ring statistic. A valid ``surface_type`` value of ``0`` means water.
It is not a missing value. Do not fill the wind gap with zero.

Adapt to real inputs
---------------------

Replace the input and centre; choose radius and azimuth count for the intended
analysis. Use input evidence for the wind basis. Select nearest interpolation
for category codes that do not have categorical metadata.
See :doc:`../user_guide/configuration_file` for field options and
:doc:`../reference/polar` for methods, budgets and limitations.
For two sources on a shared polar target, see :doc:`analytical_event`.

Example scripts
---------------

.. rubric:: Plotting script

.. literalinclude:: ../../../example/plots/plot_polar_sampling.py
   :language: python

.. rubric:: Coverage check

.. literalinclude:: ../../../example/tutorials/check_polar_coverage.py
   :language: python
