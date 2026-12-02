Prescribed-track method
========================

Set ``region.track.file`` to use an external NetCDF trajectory. FrameIt keeps its
geographical positions and selects native extraction indices on each source grid.
Use :doc:`../task_guides/moving_region` for setup and run checks, including
`writing a track from a table
<../task_guides/moving_region.html#write-a-track-from-a-table>`_.

.. _core-assumptions:

Choose the trajectory and time association
------------------------------------------

Use a trajectory appropriate to the simulation and its time convention.
``region.sources_coupling_time_association`` defaults to ``exact``.
Every selected source sample must have a centre at its timestamp; missing
required centres fail and extra track times do not create samples.
``common`` explicitly retains matching timestamps and reports exclusions.
``preceding_hour`` has additional sampling and interval requirements; see
:doc:`../concepts/time_support`. None interpolates missing positions.

Configuration keys
------------------

Set the file path in a complete source request:

.. code-block:: yaml

   region:
     track:
       file: ./prescribed_track.nc

.. _input-and-output:

Source input and trajectory format
----------------------------------

Input dataset
~~~~~~~~~~~~~

Each source supplies its own decoded sample times and native geography through
its adapter. Source timelines need not be identical. A supplied centre is mapped
independently to each required grid; native indices are not shared between grids.

Prescribed track file
~~~~~~~~~~~~~~~~~~~~~

Coordinates are discovered from unambiguous CF metadata or conventional
``time``, ``latitude``/``lat`` and ``longitude``/``lon`` names with consistent
units and dimensions. All three must identify the same one-dimensional
trajectory; equal lengths alone are insufficient.
Latitude and longitude require explicit consistent angular units: degrees north
and east, generic degrees, or radians. FrameIt converts them to degrees north
and east. Time must be CF-decodable. Missing units, contradictory identification,
incompatible dimensions, duplicate times and nonfinite positions fail.
Export order is chronological.

Reuse a FrameIt track
----------------------

Check the earlier run's status and track quality, then use its geographical
positions, not ``cx/cy``:

.. code-block:: yaml

   region:
     track:
       file: ../previous-run/products/case.track.nc

The new run selects points on its own grids, including another compatible source.

Request ``products.track: true`` to publish a reusable NetCDF trajectory with
the ``time(time)`` coordinate and ``latitude(time)`` and ``longitude(time)``
variables. Time has CF units/calendar; geographical units are
``degrees_north``/``degrees_east``. This is separate from the saved centre
record ``records/trajectory.nc``. See :doc:`../user_guide/output_files`.

Known limitations
------------------

- **Distance metric**: lookup uses squared geographic degrees with longitude
  differences wrapped modulo 360, not geodesic distance. Projected FA uses
  :doc:`source-CRS axes <../user_guide/fa_geometry>`.
- **Missing coordinates**: selected track positions must be finite. Source
  lookup fails if no finite candidate exists.
- **No detection or correction**: the supplied trajectory is trusted; FrameIt
  does not decide whether it follows the intended physical disturbance.
- **Coverage**: required timestamps are not silently omitted. Check explicit
  association exclusions and any permitted incomplete tracker result separately.
- **Native crop**: extraction snaps to native indices and rounded point counts.
  The continuous supplied positions remain the polar origins.
