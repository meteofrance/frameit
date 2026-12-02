Installation of FrameIt
=======================

These instructions target **Linux with Python 3.13**. You need Git and Conda
or mamba.

Create the environment
----------------------

Get the code, then create and activate the environment:

.. code-block:: bash

   git clone https://github.com/meteofrance/frameit
   cd frameit
   conda env create -f environment.yaml --solver libmamba
   conda activate frameit_env

``environment.yaml`` installs **FrameIt and its dependencies**, including the
FA, GRIB, NetCDF, Zarr and polar stack. The terminal view for
``frameit validate`` is included.

FrameIt is installed in **editable mode**. Keep the checkout: this environment
uses its code, so edits to the checkout affect what runs.

Check the installation
-----------------------

.. code-block:: bash

   python -m pip check
   frameit --help
   frameit info

Installation is ready when ``pip check`` reports no broken requirements,
``frameit --help`` lists the commands and ``frameit info`` reports Python
3.13 and the intended FrameIt checkout. If a check fails, see
:doc:`../troubleshooting/start`.

Continue with :doc:`first_run` for a generated example, or :doc:`quick_start`
if you already know your data. Activate ``frameit_env`` in each new terminal.

If you manage your own Python environment or need native-library troubleshooting,
see :doc:`../user_guide/fa_environment`. For cluster use, see :doc:`hpc`.

Refresh editable metadata after a Git update
--------------------------------------------

For an editable install, ``frameit info --short`` and new run provenance
report the version declared by the imported checkout. ``python -m pip show
frameit`` reports the version recorded when pip installed it, which can still
be older after ``git pull``.

To update the pip record, activate the environment for that checkout and run:

.. code-block:: bash

   frameit refresh-install
   python -m pip show frameit

The refresh checks that pip selects the imported checkout in the active
interpreter's environment before reinstalling. It uses the build tools
already in that environment, leaves dependencies alone, and verifies the
result with a fresh ``pip show``. A wheel install uses the version recorded in
its package metadata; upgrade it through the usual pip installation path.
