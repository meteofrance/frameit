How to add a new tracker
========================

Start by documenting the method's equations, required physical fields, grid,
units, time support, parameters and failure conditions. Stable support requires
an established peer-reviewed method with documented community use and
independent verification. Keep experimental methods labeled until their
applicability and remaining validation gaps have been reviewed.

To add a calculated tracker, implement its class and registration, bind its
inputs against selected metadata, expose the public settings, regenerate the
editor schema and test the complete request. ``UtrackTracker`` is an optional
adapter with an AROME v3 binding; see :doc:`../tracker/utrack`.

Overview of the tracker system
-------------------------------

All trackers inherit from the abstract base class ``TcTracker`` defined in
``src/frameit/tracking/tracker_core.py``. A tracker must:

- be decorated with ``@register_tracker`` so the factory can discover it;
- declare a factory ``name`` and map the public ``region.tracker.method`` to it
  through the configuration layer (internal Python ``tracking_method``);
- declare a ``logical_fields`` tuple listing the aliased physical fields it consumes;
- override ``from_config(cls, conf: SimulationConfig)`` when it needs settings
  beyond the field aliases handled by the base class;
- implement ``_track_method(self, ds: xr.Dataset) -> xr.Dataset`` to perform the actual tracking.

Step 1 — Create the tracker file
---------------------------------

Create a new file in ``src/frameit/tracking/``. The convention is ``<MethodName>_Tracker.py``.

Skeleton for a method requiring two surface wind components. Implement the
actual detector before making this method available in YAML:

.. code-block:: python

    import xarray as xr
    from .tracker_core import TcTracker, register_tracker


    @register_tracker
    class MyTracker(TcTracker):
        name = "my_tracker"
        logical_fields = ("u10m", "v10m")

        def _track_method(self, ds: xr.Dataset) -> xr.Dataset:
            u10 = self._field(ds, "u10m")
            v10 = self._field(ds, "v10m")
            raise NotImplementedError("Implement and verify the centre detector")

Output contract
^^^^^^^^^^^^^^^

``_track_method`` must return an ``xr.Dataset`` with at least two variables:

- ``cx`` — the **native column/x index** of the detected centre, dtype ``int``.
- ``cy`` — the **native row/y index** of the detected centre, dtype ``int``.

Both must share the selected ``time`` coordinate aligned with ``ds["time"]``.
Trackers may additionally return continuous ``lon(time)`` and ``lat(time)``
and method-specific diagnostics. Geographic centres are preserved by kinematic
post-processing; integer indices remain the Cartesian extraction anchors.
If detection fails, raise an explicit error rather than inventing a centre.
An incomplete trajectory is accepted only under an explicitly implemented,
documented and tested policy; currently ``region.tracker.on_incomplete: keep_prefix``
is available only for ``multifield_vortex``.

Optional dependencies
^^^^^^^^^^^^^^^^^^^^^

Load optional dependencies only when the tracker is selected. If one is missing,
raise an ``ImportError`` that names the dependency and how to install it.

Step 2 — Register the tracker
------------------------------

Open ``src/frameit/tracking/__init__.py`` and add an import for your new class.
The ``@register_tracker`` decorator runs at import time and registers the
class's ``name`` in ``TRACKER_REGISTRY``::

    from .MyTracker_Tracker import MyTracker

Registration enables the internal factory; v3 also requires the binding
and configuration changes below.

Step 3 — Declare the required variables
----------------------------------------

For v3 requests, extend ``resolve_tracker_support`` in
``src/frameit/tracking/tracker_core.py`` (or a method-specific resolver it calls).
Resolve required fields and level selectors against the selected file, record,
clock and grid metadata. Check physical units, sampling and basis evidence,
and populate ``tracking_var_aliases`` from the bound fields.
``bind_source`` in ``src/frameit/core/preflight.py`` uses the resolver's
``tracker_support.inputs`` to bind required inputs. The runtime factory checks
the resolved ``tracker_support.method`` before constructing the tracker.
Keep scientific value checks at execution.

For the preset-based Python reader, also declare the required variables in
the target model's preset. For AROME, add a block under
``requested_variables_by_method`` in ``src/frameit/presets/AROME/vars_trackers.yaml``
using the class's internal ``name``.

Example for the surface-wind skeleton:

.. code-block:: yaml

    requested_variables_by_method:
      my_tracker:
        surface:
          variables: [u10, v10]

For pressure-level inputs, declare the appropriate vertical group and level
selection strategy. The preset alone does not establish that those records
are available or supported by the v3 method.

Variable aliases
^^^^^^^^^^^^^^^^

For the preset-based reader, map logical names to native names in
``src/frameit/presets/AROME/model_name_map.yaml`` under
``tracking_var_aliases``. These two aliases already exist for AROME:

.. code-block:: yaml

    tracking_var_aliases:
      u10m: u10
      v10m: v10

The base class resolves unmapped logical names to themselves. For v3, the
resolver must establish the actual mapping and required physical support.

Step 4 — Expose configuration parameters
-----------------------------------------

In ``src/frameit/core/configuration.py``, add the public selector and defaults
to ``TRACKER_DEFAULTS`` and extend the method-specific key and value checks
in ``_region``. Keep ``configuration_schema()`` in agreement with those
requirements. Map the public settings to the internal tracker fields in
``_runtime_from_resolved``, used by ``to_runtime``. Update
``TrackingMethod`` and ``SimulationConfig`` in
``src/frameit/core/settings_class.py`` and the method's support, dependencies
and maturity in ``capabilities()``.

For example, a method that needs a local checkpoint can declare a required
``region.tracker.weights_file``, resolve its path relative to the YAML, and map
it to an internal ``my_tracker_weights_file`` field. Pass that field through
``from_config`` to the class constructor after validating it. Do not load
the checkpoint or optional libraries when another method is selected.

Step 5 — Regenerate the schema and test the request
-------------------------------------------------------------

From the repository root using the reference environment, regenerate the
packaged editor schema from its authoritative generator:

.. code-block:: bash

   conda activate frameit_env
   python - <<'PY'
   import json
   from pathlib import Path
   from frameit.core.configuration import configuration_schema

   path = Path("src/frameit/schemas/config-v3.schema.json")
   path.write_text(
       json.dumps(configuration_schema(), indent=2, ensure_ascii=False, allow_nan=False) + "\n",
       encoding="utf-8",
   )
   PY

Run the existing configuration and schema-parity tests:

.. code-block:: bash

   python -m pytest -q src/frameit/testing/numerical/test_configuration_v3.py \
     src/frameit/testing/numerical/test_v3_cli.py::test_editor_schema_is_generated_from_shared_structural_definitions
   frameit capabilities --json

Check the method's support and limits under ``data.plan.capabilities.tracking``.

Add method-specific independent checks with compact synthetic inputs: known
centre positions, native row/column indices, exact times, missing/ambiguous
fields, unsupported grids, units, masks and detection failure. For examples,
see the existing ``src/frameit/testing/numerical/test_surface_pressure_trackers.py``,
which tests the resolver, numerical results and reopening output files:

.. code-block:: bash

   python -m pytest -q src/frameit/testing/numerical/test_surface_pressure_trackers.py

With a small test request in ``frameit.yaml`` selecting the new method, run:

.. code-block:: bash

   frameit validate frameit.yaml --schema-only --cli
   frameit validate frameit.yaml --json
   frameit run frameit.yaml --output-directory ./tracker-test
   frameit status ./tracker-test

Use an unused output directory. Confirm the tracker is supported by the
selected input plan, then check the recorded state and the saved
``records/trajectory.nc`` with an ordinary NetCDF reader. Compare its
coordinates and timestamps with the independent expected result, including
any explicitly supported incomplete-track policy. A passing synthetic test
does not qualify the method for every producer or scientific regime.

Update the method documentation, inputs and limitations; see
:doc:`../contributing/documentation`.

Summary of files to modify
----------------------------

.. list-table::
   :header-rows: 1
   :widths: 45 55

   * - File
     - Change
   * - ``src/frameit/tracking/<Name>_Tracker.py``
     - Create — implement ``TcTracker`` subclass.
   * - ``src/frameit/tracking/__init__.py``
     - Add import of your new class.
   * - ``src/frameit/presets/<MODEL>/vars_trackers.yaml``
     - Add variable declarations under ``requested_variables_by_method``.
   * - ``src/frameit/presets/<MODEL>/model_name_map.yaml``
     - Add any variable aliases your tracker needs.
   * - ``src/frameit/core/settings_class.py``
     - Add configuration fields for tracker-specific parameters.
   * - ``src/frameit/core/configuration.py``
     - Add public keys, validation, runtime translation and capability facts.
   * - ``src/frameit/tracking/tracker_core.py`` and ``src/frameit/core/preflight.py``
     - Resolve and bind required v3 inputs; check the exact selected support.
   * - ``src/frameit/schemas/config-v3.schema.json``
     - Regenerate from ``configuration_schema()``.
   * - ``src/frameit/testing/numerical/``
     - Test configuration, binding, numerical results and output metadata.
