FA environment and troubleshooting
===================================

The :doc:`reference environment <../getting_started/installation>` includes the
FA, GRIB, NetCDF, polar and Zarr stack. To check it, run:

.. code-block:: bash

   conda activate frameit_env
   frameit info
   python -m pip check

Check the reported FrameIt checkout and Python. Then use the
:ref:`one-file FA inspection request <fa-inspect-first>` to check reader
startup. It reads metadata without decoding physical field values.

For a failed command or native-library error, see `Troubleshoot failures`_ below.

.. _fa-other-environments:

Other Python environments
--------------------------

If you manage your own Python 3.13 environment, establish a compatible native
library stack before installing the package extras. See
`Native libraries and process isolation`_ for the reference versions.
Install core NetCDF support from the checkout with:

.. code-block:: bash

   python -m pip install .

Add the extras you need:

* ``.[grib]`` for cfgrib/ecCodes input;
* ``.[fa]`` for the EPyGrAM reader;
* ``.[polar]`` for xESMF/Shapely. A compatible native ESMF/ESMPy installation is
  also required; the pip extra does not supply it;
* ``.[zarr]`` for sharded Zarr v3 output;
* ``.[test]`` for pytest.

For FA, install its extra in the Python environment used by the worker:

.. code-block:: bash

   python -m pip install '.[fa]'
   python -m pip check

For GRIB or Zarr support in an independently managed environment, use
``python -m pip install '.[grib]'`` or ``python -m pip install '.[zarr]'``
respectively. See :ref:`sharded-zarr-output` for the Zarr requirements.

Native libraries and process isolation
--------------------------------------

In the reference environment, Conda owns the shared NetCDF/HDF5/ecCodes/ESMF
stack. The declared Python
``netCDF4==1.7.2`` and ``python-eccodes=2.44.0`` packages satisfy the corresponding
EPyGrAM requirements without pip replacing them with wheel-bundled I/O libraries.
The Python ecCodes binding version is distinct from the native library version.
``environment.yaml`` also selects ESMPy 8.9.1 and xESMF 0.9.2.

The ``fa`` extra installs unmodified EPyGrAM 2.1.0 with ctypesForFortran 1.3.0;
the FA worker also checks falfilfa4py 1.2.1, ecTrans 1.6.0 and netCDF4 1.7.2.
Keep the upstream
requirements intact rather than patching installed tables or package metadata.

Each FA transaction runs in a fresh FA-only process using the active interpreter
(``sys.executable``) by default. GRIB/NetCDF/ESMF processing remains in the
consuming process. Gridpoint FA workers do not import Python GRIB/ecCodes or run
ecTrans transforms. Spectral FA execution is unsupported; see :doc:`fa_spectral`.

Workers use one native thread and one serialized request per consuming process,
with bounded time and selected full-native-record allocations. They exclude
inherited ecCodes definition/sample overrides only in the child, use private
FA-only library configuration and leave parent GRIB settings unchanged. Custom
FA definition-table loading is not an adapter option. See :doc:`fa_inputs` for
read-only source handling, point budgets and unsupported operations.

Optional interpreter override
------------------------------

Use source ``reader.python_executable`` only when deliberately selecting another
coherent runtime containing FrameIt and the complete maintained FA stack. For
example, this fragment supplements the complete FA request in :doc:`fa_inputs`:

.. code-block:: yaml

   sources:
     surface:
       reader:
         python_executable: ../fa-runtime/bin/python

The path is relative to the YAML file and is made absolute without dereferencing
virtual-environment Python symlinks. Each FA source may choose its own runtime.
Resolved YAML preserves the selection. A missing interpreter or worker
failure is reported; there is no automatic retry in another environment.
``frameit inspect frameit.yaml`` uses the same source runtime declaration.
Check both Python and packages with that interpreter. For example, from the
YAML directory in this example:

.. code-block:: bash

   ../fa-runtime/bin/python -c "import sys; print(sys.executable)"
   ../fa-runtime/bin/python -m pip check

Troubleshoot failures
---------------------

* **Missing dependency, incompatible version or cannot launch worker
  (:ref:`E1003 <e1003>`):** check
  which Python is active with ``python -c "import sys; print(sys.executable)"``
  and run ``python -m pip check`` there. Check any explicit interpreter override
  with the commands above. The selected runtime must contain FrameIt and the
  FA extra. Retry inspection using one input file.
* **Timeout or point-budget failure (:ref:`E1007 <e1007>`,
  :ref:`E1008 <e1008>`):** inspect the source dimensions and selected
  fields first. Even a small crop can require decoding a complete native record.
  Consider ``sources.<id>.reader.timeout_seconds`` or ``reader.max_points``
  for that source only after checking the cost and memory allocation.
  A point budget is not an operating-system memory quota. Retry a small request.
* **FMULTM/FMULTE warning:** this native unknown-parameter warning can coexist
  with encoded factors. Check ``scaling.status`` in the
  :ref:`recorded decoder observations <fa-recorded-provenance>`: observed
  packing-120 GRIB2 factors are accepted without fallback. Unresolved scaling
  fails by default (:ref:`E1206 <e1206>`). See :ref:`fa-scaling` before
  considering any explicitly justified fallback.
* **Native abort or failure during shutdown:** require a normal outer-process
  exit as well as completed products/status. A preceding success message is not
  sufficient. Check the active Python and native package versions. Include them,
  the exit code and the native error logs when reporting the failure.
  Use a fresh process with a coherent stack; preloaded conflicting native
  libraries cannot safely be unloaded to repair the process.
* **Unsupported source/record/geometry (:ref:`E1205 <e1205>`):** check the
  reported source profile, record encoding or grid against
  :ref:`current-operation-matrix`. Obtain supported inputs rather than changing
  labels or bypassing the checks.

Run provenance records parent and worker versions, interpreter/backend selection
and per-source observations. Use :doc:`fa_baseline` for supported source layouts
and remaining scientific limits.
