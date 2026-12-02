Input formats
=============

Choose the model and format for your files:

* **AROME:** NetCDF or GRIB; native FA only for the profiles in :doc:`fa`.
* **Meso-NH:** NetCDF, including explicit
  :ref:`interpretation of embedded SURFEX SEA fields <ocean-surfex-sea>`.
* **NEMO and CROCO:** supported regional NetCDF layouts; see the
  :doc:`ocean grid and quantity requirements <../user_guide/ocean_netcdf>`.

Use :doc:`../user_guide/input_files` to choose files and times, inspect their
metadata, and check :ref:`wind component directions <wind-metadata>`.
Each adapter has specific grid, quantity and sampling limits.

.. toctree::
   :maxdepth: 1

   ../user_guide/input_files
   ../user_guide/ocean_netcdf
   fa
