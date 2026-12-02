Start and environment
=====================

The command does not start
--------------------------

If the shell says ``frameit: command not found``, first activate the
environment used for your installation. For the reference install:

.. code-block:: bash

   conda activate frameit_env
   command -v frameit
   frameit --help
   frameit info

``command -v`` should find FrameIt. Check the Python and FrameIt locations
in ``frameit info``. An editable install still needs its checkout.

If the shell cannot find ``conda`` or FrameIt is missing from the environment,
follow :doc:`../getting_started/installation`. If the command works outside
a cluster job, check its environment activation and working directory.
See :doc:`../getting_started/hpc`.

.. _e0001:

E0001: Command or option not accepted
---------------------------------------

FrameIt could not read the command. It prints usage before the error.
Run ``frameit --help`` to see the commands. If you know the command, run
its help instead, for example ``frameit validate --help``. Use one of
``--overwrite`` and ``--no-overwrite``, not both. Try the corrected
command. It should get past the usage message.

.. _e0999:

E0999: FrameIt could not name the cause
-----------------------------------------

Read the full error, including any traceback. Keep the first message
that names a file, setting, or failed operation. If the run produced
files, run ``frameit status ./results`` with the actual run directory.
Read ``run-status.yaml`` before using any product. A file alone does not
mean a run finished.

If you report the error, give the command, the code, the output of
``frameit info --short``, and the relevant error lines. Remove private
paths and secrets. Do not attach a whole input archive.

.. _e1001:

E1001: Required Python package did not load
--------------------------------------------

Read the package name in the error. If you use the reference install,
run ``conda activate frameit_env``. Run ``python --version``,
``python -m pip check`` and
``python -c "import sys; print(sys.executable)"`` in that shell. Follow
:doc:`../getting_started/installation` if the environment is missing or
points to the wrong checkout.

Run ``frameit --help`` and ``frameit info`` again. An optional reader
listed as missing is not an error unless your request needs it.

.. _e1002:

E1002: The selected GRIB reader did not load
-----------------------------------------------------------

The request uses GRIB. Run ``frameit info`` in the same environment
and check the ecCodes entry. Follow :doc:`../user_guide/fa_environment`
for the GRIB extra and native library. Run
``frameit inspect frameit.yaml --cli`` again. It should list the fields
in the GRIB files.

.. _e1003:

E1003: The FA decoder did not return a usable response
-----------------------------------------------------------

Read the decoder exit and error text. Check the Python path in
``sources.<id>.reader.python_executable`` for the named source:
that Python needs FrameIt and the FA libraries. If you did not set it,
check the Python that runs FrameIt. Run ``python -m pip check`` using
that interpreter (replace ``python`` with its path if needed), and follow
:doc:`../user_guide/fa_environment`.
Save ``probe.yaml`` beside your original request with one FA file
selected for that source, and retry
``frameit inspect probe.yaml --cli`` before the whole request.

.. _e1004:

E1004: The polar sampling libraries are not available
-----------------------------------------------------------

Polar sampling needs xESMF and a matching ESMF/ESMPy install. Check the
selected environment in ``frameit info``. Follow
:doc:`../user_guide/fa_environment` for the native library as well as
the Python package. Run ``frameit validate frameit.yaml --cli`` again,
then try a small polar request in a fresh output directory. If you only
need model-grid data, select ``products.model_grid`` and omit ``products.polar``.

.. _e1005:

E1005: The Zarr writer needs a supported version
-----------------------------------------------------------

Check the xarray and Zarr versions in the Python that runs FrameIt:
``python -c 'import xarray, zarr; print(xarray.__version__, zarr.__version__)'``.
The writer needs xarray 2026.9.0 or later and Zarr 3.4.2 through 3.x.
Follow :ref:`sharded-zarr-output` to set up the writer, or use
``output.format: netcdf`` if that format meets your needs. Run
``frameit validate frameit.yaml --cli`` on a small request, then
``frameit run frameit.yaml --output-directory ./retry`` with an unused
directory. Run ``frameit status ./retry`` and open the published product
with a suitable reader.

.. _e1006:

E1006: The selected NetCDF engine is not available
-----------------------------------------------------------

Read the engine name in the error. Check ``sources.<id>.reader.engine``
for input, or ``output.writer.engine`` for output. In the same Python
environment, try importing that engine: ``python -c 'import h5netcdf'``
or ``python -c 'import netCDF4'`` (``python -c 'import scipy'`` for
the SciPy input engine). Follow :doc:`../user_guide/fa_environment`
rather than replacing the native HDF5 library on its own. Run
``frameit validate frameit.yaml --cli`` with the required engine available.

.. _w1001:

W1001: The old FA backend name is no longer needed
-----------------------------------------------------------

An older caller passed ``native`` to the FA reader. FrameIt used
EPyGrAM. Use ``epygram`` in that caller and keep the FA extra in the
helper's environment. This warning does not say that decoding failed.
