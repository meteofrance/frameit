Select fields and vertical levels
=================================

Select existing input levels, independently on pressure and height axes.
Start in ``tutorial-data/`` (:doc:`generate_fixtures`). This example uses
``pressure.nc``.

Select fields
--------------

Save :download:`field-selection.yaml <../../../example/tutorials/field-selection.yaml>`
in this directory:

Inspect the available input fields and levels:

.. code-block:: bash

   frameit inspect field-selection.yaml --cli

The inventory includes ``prmsl``, ``temperature`` on ``isobaric``
(85000, 70000 and 50000 Pa) and ``height_temperature`` on ``height``
(10, 1000 and 3000 m).

The saved request uses these selections:

.. literalinclude:: ../../../example/tutorials/field-selection.yaml
   :language: yaml

A 2D field has no selectable vertical axis. Put fields with a vertical axis
under ``3d``. The pressure request selects existing 850 and 700 hPa labels, in
that order; the input coordinates are in Pa. This is selection, not interpolation.

If you choose fields directly in ``products.model_grid.fields`` or
``products.polar.fields``, do not repeat them in a source list. Keep any level
selectors in ``variables`` and qualify names for groups with selected levels.

.. _choose-one-level-strategy-per-group:

Choose a level strategy
-----------------------

* **All input levels:** omit ``levels``, including any input boundary levels.
* **Physical domain:** ``levels: {domain: physical}`` excludes model boundary
  or halo levels outside the producer-declared physical range. It does not
  select “positive heights”. Without evidence of that range, the request fails.
* **Input positions:** ``levels: {indices: [5, 0]}`` keeps original positions
  5 then 0, counting from zero.
* **Existing labels:** ``levels: {values: [850, 700], units: hPa}``.
  An interval such as ``{values: {min: 700, max: 850}, units: hPa}`` keeps
  available labels inside those bounds.

With a flat ``3d`` list, put the shared selector in ``variables.levels``.

.. _explicit-vertical-groups:

Select groups independently
---------------------------

Use the group identifiers reported by inspection; pressure groups are
``isobaric``, with units supplied separately. Each group's ``names`` and
``levels`` select its own fields and axis. Omit local ``levels`` to keep that
group's complete input axis.

Use qualified names such as ``isobaric.temperature`` in product filters and
other field references. The exported variable has that same name:
``ds["isobaric.temperature"]``.

See :doc:`../reference/vertical_levels` for units, matching roundoff,
selection grids and derived-field restrictions.

Run
----

.. code-block:: bash

   frameit validate field-selection.yaml --cli

Check that validation passes with the intended separate vertical groups.
Then run using either interface:

.. container:: frameit-tabs

   .. container:: frameit-tab

      .. rubric:: CLI

      .. code-block:: bash

         frameit run field-selection.yaml

   .. container:: frameit-tab

      .. rubric:: Python API

      .. code-block:: python

         from frameit.core.execution import execute_simulation
         from frameit.core.settings_class import SimulationConfig

         config = SimulationConfig.from_yaml_with_model_preset("field-selection.yaml")
         result = execute_simulation(config)
         assert result.ok
         print(result.products)

View the output
----------------

Check ``results/field-selection/run-status.yaml`` for ``state: completed``.
Open its listed model-grid product:

.. code-block:: python

   import xarray as xr

   path = "results/field-selection/products/field-selection.atmosphere.model_grid.nc"
   with xr.open_dataset(path) as ds:
       for name in ("pressure", "height"):
           print(name, ds[name].values, ds[name].attrs["units"])
       print(ds["isobaric.temperature"].isel(time=0, y=12, x=12).values)
       print(ds["height.height_temperature"].isel(time=0, y=12, x=12).values)

Expect pressure labels ``[850, 700]`` hPa in that order and height labels
``[10, 3000]`` m. At the first time and centre of the input grid, the
temperatures are respectively ``[287, 284]`` K and ``[299.94, 282]`` K.
The pressure-coordinate conversion changes labels and units, not the
temperature values.

.. rubric:: Optional plot

Download :download:`plot_field_selection.py <../../../example/plots/plot_field_selection.py>`
to ``tutorial-data/`` (:ref:`plotting requirements <tutorial-plotting-requirements>`)
and run:

.. code-block:: bash

   python plot_field_selection.py results/field-selection/products/field-selection.atmosphere.model_grid.nc field-selection.svg

.. figure:: ../_static/figures/tutorial-field-selection.svg
   :target: ../_static/figures/tutorial-field-selection.svg
   :width: 480px
   :alt: Exported analytical temperature at the selected 850 hPa input level.

   First time at 850 hPa. The output also retains 700 hPa and the two selected
   height positions; the pressure coordinate uses hPa.

Adapt to real inputs
---------------------

Replace the file, field/group names and selectors using the input metadata.
Confirm coordinate units and which boundary levels, if any, are nonphysical.
For an additional horizontal crop, see :doc:`fixed_region`.

Plotting script
---------------

.. literalinclude:: ../../../example/plots/plot_field_selection.py
   :language: python
