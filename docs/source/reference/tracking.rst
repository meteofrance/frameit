Tracking methods
================

Choose a centre provider from the positions and atmospheric fields you have.
Use the `tracking methods explorer <../methods.html>`_ to filter by model,
file format and variable type. Select or deselect one or more slices per
wheel; matches must satisfy every wheel with a selection. Each method document
specifies its complete input requirements, equations and limits.

.. list-table::
   :header-rows: 1
   :widths: 32 44 24

   * - Centre provider
     - Choose when
     - Result
   * - :doc:`Fixed box <../tracker/fixed_box>`
     - You know a stationary geographical location.
     - Fixed position
   * - :doc:`Prescribed track <../tracker/prescribed_track>`
     - You have geographical positions and the required centre times.
     - Supplied trajectory
   * - :doc:`pressure_wind <../tracker/pressure_wind_tracker>`
     - You have mean sea-level pressure (MSLP) and Earth-relative 10-m winds.
     - Native grid point
   * - :doc:`pressure_centroid <../tracker/pressure_centroid>`
     - You have surface fields and vertical pressure/wind/height support
       at 2 km, at least two associated times and the full 500-km reference ring.
     - Continuous position
   * - :ref:`mslp_centroid <mslp-centroid>` (experimental)
     - You have MSLP and 10-m winds, including the required 500-km pressure
       ring and wind samples.
     - Continuous position
   * - :ref:`mvc <minimum-pressure-variance-centre-mvc>` (experimental)
     - You have MSLP alone and complete sampling rings around the candidate eye.
     - Continuous position
   * - :doc:`multifield_vortex <../tracker/multifield_vortex>` (experimental)
     - You have a seed position and motion, surface and pressure-level fields,
       and the required 1000-km steering footprint.
     - Combined continuous position
   * - :doc:`utrack <../tracker/utrack>` (beta)
     - You have eligible AROME fields and a separately supplied trusted checkpoint.
     - Native grid point from detection

The calculated methods have different input and scientific requirements.
Implemented execution paths do not establish validity for every storm or
model configuration. For a worked pressure-wind run, see
:doc:`../task_guides/calculate_track`. For supplied positions, see
:doc:`../task_guides/moving_region`.

.. toctree::
   :maxdepth: 1
   :hidden:

   ../tracker/fixed_box
   ../tracker/prescribed_track
   ../tracker/pressure_wind_tracker
   ../tracker/pressure_centroid
   ../tracker/surface_pressure
   ../tracker/multifield_vortex
   ../tracker/utrack
