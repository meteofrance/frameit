Pressure-wind tracker
=====================

Select ``region.tracker.method: pressure_wind`` to find an MSLP minimum, then
refine it to a nearby 10-m wind-speed minimum at each selected time.
Use AROME NetCDF/GRIB or Meso-NH NetCDF with prepared Earth-relative winds.
The result is a native grid point at each time, with row and column indices
``cy(time)`` and ``cx(time)``. For a worked example and expected centres, see
:doc:`../task_guides/calculate_track`.

Required input fields
---------------------

The atmospheric source must supply:

- Mean sea-level pressure (MSLP): ``prmsl`` (AROME) or ``MSLP`` (Meso-NH).
- Eastward and northward wind components at 10 m: ``u10``/``v10`` (AROME)
  or ``UM10``/``VM10`` (Meso-NH), on the pressure field's horizontal grid.

These are internal method inputs from the atmospheric source, independent of
its name. They obey source time selection and need not be exported. Native
exports retain their declared field values, units and sampling.
Supply winds with unambiguous eastward/northward metadata or a consistent
source ``wind_pairs`` declaration. The tracker does not rotate grid-relative
surface inputs; export transforms do not prepare them for tracking. See
:ref:`wind-component-directions` for the component convention.

Configuration and usage
-----------------------

Add this fragment to a complete atmospheric source request:

.. code-block:: yaml

   region:
     tracker:
       method: pressure_wind
       search_width_km: 200
       refine_width_km: 100
   products:
     track: true

``products.track: true`` publishes a reusable trajectory. Include any
other desired products in the same mapping. The tracker reads the required
source fields independently of which fields are exported.

Optional initial position
-------------------------

When several disturbances are present, restrict the first MSLP search to
your intended position and radius:

.. code-block:: yaml

   region:
     tracker:
       method: pressure_wind
       initial_guess:
         latitude: -5.8
         longitude: 50.0
         search_radius_km: 100
       search_width_km: 200
       refine_width_km: 100

Adapt these coordinates to the intended disturbance. The seed applies to the
first selected input timestamp; it does not filter input times.
Latitude/longitude are degrees north/east in [-90, 90]/[-180, 180], and the
radius must be finite and positive. The circle uses WGS84 distances, including
grid points at its radius. It searches the available finite MSLP candidates
without requiring complete circular coverage.

No valid pressure candidate in the seeded circle causes an error.
Wind refinement may leave the circle, including a full-domain wind search if
the refinement window is all missing. Omit ``initial_guess`` to use the global
initial MSLP minimum. Later times search around the previous refined centre.

The effective configuration and seeded-track attributes record the position,
radius and search convention. Check the first centre against the intended
disturbance.

.. _window-sizes-and-conversion-from-physical-half-widths:

Window sizes and native point counts
------------------------------------

The tracker uses two configurable square **full widths** in kilometres:

- ``region.tracker.search_width_km = 200``: MSLP search,
- ``region.tracker.refine_width_km = 100``: wind refinement.

Convert full widths to index half-widths using resolved native ``grid_spacing_m``:

.. math::

   \Delta = \frac{\mathrm{grid\_spacing\_m}}{1000},\qquad
   n_{\mathrm{half}}=\max\left(1,\left\lceil\frac{L}{2\Delta}\right\rceil\right),

where :math:`\Delta` and the full width :math:`L` are in kilometres.
At the defaults the physical half-widths are 100 and 50 km. The searches
are squares in native index space, not circular geodesic searches.

Algorithm
---------

Notation
~~~~~~~~

Let:

- ``mslp(t, y, x)`` be the MSLP field at time index ``t``,
- ``u10(t, y, x)``, ``v10(t, y, x)`` be the 10 m wind components,
- ``W(t, y, x)`` be the 10 m wind speed magnitude
  :math:`\sqrt{u_{10}^2+v_{10}^2}` after converting both inputs to m/s,
- ``(cy_t, cx_t)`` be the cyclone center indices at time ``t``,
- ``half_search`` be the half-width of the MSLP search window,
- ``half_refine`` be the half-width of the wind refinement window.

Sequential procedure
~~~~~~~~~~~~~~~~~~~~

Initialization (t = 0)
^^^^^^^^^^^^^^^^^^^^^^

1. Find the global MSLP minimum, or restrict candidates with
   `Optional initial position`_. This gives ``(cy_fg, cx_fg)``.

2. Find the minimum ``W`` within ``half_refine`` grid points of that guess.

   If this window is all missing, search wind speed over the full domain.

3. Store the resulting indices as ``(cy_0, cx_0)``.

Tracking for t >= 1
^^^^^^^^^^^^^^^^^^^

At each later time:

1. Find the MSLP minimum within ``half_search`` grid points of the previous
   centre ``(cy_{t-1}, cx_{t-1})``.

   If this window is all missing, search MSLP over the full domain.
   The minimum gives the pressure guess ``(cy_fg, cx_fg)``.

2. Find the minimum ``W`` within ``half_refine`` grid points of the pressure guess.

   If this window is all missing, search wind speed over the full domain.

3. Store the refined indices as ``(cy_t, cx_t)`` and proceed to the next time step.

Check the resulting track
-------------------------

The exported geographical positions correspond to the detected native indices;
other source grids perform their own lookup. The instructional vortex in
:doc:`../task_guides/calculate_track` has three known centres, with
``cy = [12, 12, 12]`` and ``cx = [12, 14, 16]``. The checks include a seed with
no valid pressure candidate and the full-domain missing-window fallbacks.
These are numerical and search-rule checks, not a real-storm accuracy estimate.
Compare the first centre and large jumps with your actual pressure and wind fields.

Known limitations
------------------

* **Minima are not unique cyclone identifiers:** another low-pressure system or
  weak-wind area can be selected. Disorganised or asymmetric systems need manual
  inspection; the pressure minimum and wind-refined centre need not coincide.
* **Initial selection:** without ``initial_guess``, the first pressure search is
  global. A seed restricts pressure candidates, not the following wind refinement.
* **Search windows:** large movement between input times or poorly chosen window
  widths can lose the intended disturbance. Windows are square native-index
  searches, not exact geodesic disks.
* **Missing-data fallbacks:** an all-missing local window triggers the documented
  full-domain search. This can jump to another disturbance; inspect the trajectory.
* **Grid-point centres:** positions and Cartesian crops are quantized to native
  points. This method does not diagnose a continuous sub-grid centre or provide
  calibrated position uncertainty.
