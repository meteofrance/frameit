Tracking methods
================

Choose :doc:`../tracker/fixed_box` for a stationary region or
:doc:`../tracker/prescribed_track` to use known positions. For calculated
atmospheric centres, compare :doc:`../tracker/pressure_wind_tracker` and
:doc:`../tracker/pressure_centroid`. Experimental options include
:doc:`../tracker/surface_pressure` and :doc:`../tracker/multifield_vortex`.

Each method lists its required inputs and limits. The beta
:doc:`../tracker/utrack` tracker requires compatible AROME inputs and a trusted
checkpoint.
For a worked calculation, see :doc:`../task_guides/calculate_track`.
To use positions you already have, see :doc:`../task_guides/moving_region`.

.. toctree::
   :maxdepth: 1

   ../tracker/fixed_box
   ../tracker/prescribed_track
   ../tracker/pressure_wind_tracker
   ../tracker/pressure_centroid
   ../tracker/surface_pressure
   ../tracker/multifield_vortex
   ../tracker/utrack
