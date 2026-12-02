Multi-field vortex tracking
============================================================

Select ``region.tracker.method: multifield_vortex`` to follow one seeded
lower-tropospheric mass and circulation disturbance. It is an **experimental
native-grid adaptation** of the ``ALL_NO_THICK`` configuration described by
`Marchok (2021), Important Factors in the Tracking of Tropical Cyclones in
Operational Models <https://doi.org/10.1175/JAMC-D-20-0175.1>`_.

Use AROME NetCDF/GRIB or Meso-NH NetCDF. Supply a seed position and initial
eastward/northward motion, surface winds/pressure and the required pressure-level
fields. The input domain must cover the 1000-km steering influence disk at
each nonterminal position, with sufficient finite field support. Extraction
width does not change this input requirement.

The nine centre estimates use MSLP, relative vorticity and wind circulation
from 10-m, 850-hPa and 700-hPa winds, and geopotential height at 850 and
700 hPa. Winds at 500 hPa additionally support the next-position guess.
The method does not identify genesis or classify tropical stages. Landfall
does not itself terminate tracking; the structure, support and continuity
criteria do. Marchok reports that 700-hPa contributions help when terrain
interferes with lower layers. FrameIt's real-landfall qualification remains
open.

See `Configuration`_ for the required seed and `Inputs and explicit conventions`_
for fields and coverage.

.. figure:: ../_static/figures/multifield-method.svg
   :target: ../_static/figures/multifield-method.svg
   :width: 540px
   :alt: Schematic of pressure, vorticity, height and circulation estimates feeding a combined centre, followed by quality and continuity checks that accept a fix or stop the track.

   Method schematic, not a computed result. The nine estimates are screened
   before combination, and a rejected attempt terminates tracking without
   publishing a guessed centre.

Inputs and explicit conventions
------------------------------------------------------------

AROME requires ``prmsl``, ``u10``, ``v10``, ``u``/``v`` at 850, 700 and
500 hPa, and geopotential ``z`` at 850 and 700 hPa. Pressure groups use
``isobaric``. Geopotential converts to geopotential height with
``g0 = 9.80665 m s-2``; GRIB ``msl`` is available through canonical ``prmsl``.
Every required variable/level/time combination must exist; a union of levels
across variables is insufficient.

Meso-NH requires native-level absolute pressure (``PABST`` or ``PRES``),
physical altitude (``ALT`` or the explicitly supported formula described in
:doc:`pressure_centroid`), horizontal winds, ``MSLP`` and ``UM10``/``VM10``.
One explicitly declared ``UT``/``VT`` or ``UT_ZM``/``VT_ZM`` pair selects the
native winds. Field/physical-level discovery follows :doc:`pressure_centroid`;
missing inputs report this method's preparation requirements, not a 2-km recipe.

MNH native pressure must bracket the required pressure surfaces in each usable
column. Wind and geometric altitude are interpolated linearly in log-pressure
between adjacent physical levels. Pressure must be positive and strictly
monotone in finite columns. Missing pressure coordinates invalidate the column;
missing bracket values remain missing. There is no below-ground or vertical
extrapolation. A pressure surface outside the available vertical range at every
column is an input error, not track loss.

MNH geometric altitude is not relabelled as geopotential height. Declare the
model's constant gravity via ``mnh_gravity_m_s2``; the adapter explicitly uses
``H = z_geometric * g_model / g0``. This is only applicable to an appropriate
constant-gravity model convention. The value in the example must be checked for
the simulation. Other conventions require a qualified adapter extension.
Existing MNH backup fields may supply all necessary information without
``LTPZH``; a file lacking absolute pressure cannot run this configuration.

Declare wind frames and any rotation with source ``wind_pairs``. Collocation and
rotation precede pressure-level interpolation; physical east/north components
in m/s are required. No frame is inferred from a filename. Preparation normalizes
method inputs per file; a native multi-file source still requires consistent
stored scientific definitions and units. Relative vorticity is derived from
the prepared winds, not substituted with MNH ``POVOT``.

Only stationary regional structured grids, excluding poles and spanning less
than 180 degrees longitude, are supported. Existing extraction/grid-spacing
limits apply. Single-cycle GRIB files containing several forecast steps are
aligned on valid time; a two-dimensional cycle/lead-time axis requires an
explicit single-cycle selection.

Configuration
-------------

.. code-block:: yaml

   region:
     tracker:
       method: multifield_vortex
       profile: all_no_thick
       seed:
         latitude: -20.0
         longitude: 60.0
         motion_u_m_s: 0.0
         motion_v_m_s: 0.0

The seed position and initial eastward/northward motion must be explicitly
supplied; the zero motion above is an example, not an estimate from the data.
Omit ``seed.time`` to apply the seed to the first selected timestamp;
a supplied ISO timestamp must match it. Times must be strictly increasing and
valid. A non-equatorial/nonpolar seed fixes the hemisphere convention; crossing
the equator terminates tracking. ``mnh_gravity_m_s2`` is required for MNH and is
unused for AROME. Only ``all_no_thick`` is currently supported.

For Meso-NH, add ``mnh_gravity_m_s2`` directly under ``region.tracker``.
The value ``9.80665`` in the Meso-NH example is an example, not a default;
check the producer's constant-gravity convention.

Omit ``on_incomplete`` or use ``error`` to fail on incomplete tracking.
Choose ``on_incomplete: keep_prefix`` only if the accepted prefix is useful
for your analysis. It records incomplete status and the termination reason;
see `Track loss and outputs`_ and :ref:`w1502`.

``region.tracker.numerics`` controls (defaults):

* ``analysis_step_km: 25``: initial geodesic search spacing.
* ``refinement_km: 2.5``: final search spacing.
* ``max_iterations: 20``: search/refinement budget per parameter.
* ``minimum_support: 0.8``: minimum finite Barnes weight fraction, and finite
  node fraction for the 850-hPa disk-average QC.
* ``minimum_samples: 16``: minimum finite nodes for those calculations.

``region.tracker.quality`` controls (defaults):

* ``minimum_parameters: 2``: minimum number of accepted estimates; the MSLP
  and 850-hPa relative-vorticity centres must also be accepted for the
  structural and separation checks.
* ``pressure_rise_pa: 50``: minimum pressure rise from the composite centre to
  the mean of at least one quadrant of a 333-km ring.
* ``vt850_min_m_s: 1.5``: the mean cyclonic tangential wind at 850 hPa must
  exceed this value. The average uses finite native nodes more than 1 m from
  the centre and within 275 km.
* ``max_separation_km: 425``: maximum MSLP/RV850 centre separation.
* ``max_speed_m_s: 30.866666666666667``: 60-kt translation limit.
* ``speed_check_interval_hours: 6``: minimum elapsed time between evaluated
  translation checks. Higher-frequency fixes do not trigger hourly speed checks.

Adapt seed, motion, source conventions and paths in the repository examples
``example/config_file/conf_multifield_arome.yml`` or
``example/config_file/conf_multifield_mnh.yml``.
Both examples explicitly use ``keep_prefix``; change that choice if a shortened
track is unsuitable. Select ``products.track: true`` to publish centre estimates
and tracking quality information. Run input-aware validation before execution.

Numerical method and domain support
-----------------------------------

Centre estimates and search radii
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

For each time, minimize Barnes-smoothed MSLP and geopotential height, and
maximize hemisphere-signed relative vorticity and circulation. All searches
start with a bounded coarse search around the current guess, followed by
local 3×3 refinement. Flat objectives, unresolved support, a boundary optimum
or exhausted iteration budget reject the estimate.

For pressure, height and relative vorticity, the Barnes-smoothed value of
field :math:`F` at a candidate centre is

.. math::

   B(F)=\frac{\sum_i \exp[-(d_i/r_e)^2]F_i}
              {\sum_i \exp[-(d_i/r_e)^2]}.

The sums use finite native points within the influence radius;
:math:`d_i` is WGS84 distance from the candidate and :math:`r_e` is the
e-folding radius in the same units. No additional area weight is used.
The influence disk must pass the geographic footprint check described below,
and the finite points must satisfy the configured Barnes weight fraction
and minimum count.

Let :math:`s` be the nominal physical spacing in metres divided by
111194.9 m/degree. The default physical radii are:

.. list-table::
   :header-rows: 1

   * - Spacing :math:`s` (degrees)
     - E-folding (km)
     - Influence (km)
     - Search (km)
   * - :math:`s < 0.1`
     - 60
     - 150
     - 150
   * - :math:`0.1 \leq s < 0.4`
     - 75
     - 150
     - 200
   * - :math:`0.4 \leq s < 1.26`
     - 75
     - 150
     - 300
   * - :math:`s \geq 1.26`
     - 150
     - 300
     - 350

Circulation uses a separate fixed 250-km search radius. Effective radii are
recorded by preflight and in the track metadata.

Relative vorticity and circulation
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Relative vorticity uses second-order computational-index derivatives and the
geographic Jacobian to calculate the normal curl on the WGS84 ellipsoid:

.. math::

   \zeta=\frac{M\,\partial_\lambda v-
                 \partial_\phi(N\cos\phi\,u)}
                {MN\cos\phi}.

Here :math:`u,v` are physical east/north winds in m/s, :math:`\lambda,\phi`
are longitude and latitude in radians, and :math:`M,N` are the ellipsoidal
meridional and prime-vertical radii in metres. The search maximizes
:math:`\zeta` in the Northern Hemisphere and :math:`-\zeta` in the Southern
Hemisphere fixed by the seed. Masks propagate and the outermost nodes are
excluded. Metrics are evaluated on the reference ellipsoid, an approximation
to the elevated pressure surface.

For circulation, use seven radii (35, 65, …, 215 km) and 24 launch bearings
every 15°, starting at 7.5°. Maximize

.. math::

   C=\sum_{k=1}^{7}\sum_{j=1}^{24}
       V_{\theta,\mathrm{cyc}}(r_k,\theta_j)\frac{2\pi r_k}{24},

with radius :math:`r_k` in metres and cyclonic tangential wind
:math:`V_{\theta,\mathrm{cyc}}` in m/s. Use the local terminal-forward WGS84
bearing and hemisphere-aware sign. Sampling uses the native quadrilateral
bilinear sampler. Every circulation sample must be finite; incomplete rings
are rejected rather than renormalized.

Reject and combine estimates
~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Reject candidate centres farther from the current guess than the distance
limit. Use 300 km initially; later use 3.75 times the mean of the previous
three (or fewer available) radial-error standard deviations, clipped to
225–485 km. Candidate distances from the guess within 485 km contribute to
the history. Standard deviations use the sample convention; use 0.1 km when
fewer than two candidate distances are available for the history.

Unwrap accepted longitudes about the guess and calculate a first arithmetic
mean position. Refine that mean using weights

.. math::

   w_i=\exp\!\left[-\frac{d_i}{3\max(\sigma_d,5\,\mathrm{km})}\right],

where :math:`d_i` is the geodesic distance from the first mean and
:math:`\sigma_d` is the sample standard deviation of those distances
(use 5 km for a single accepted estimate).
Normalize the weights and average the accepted
longitude/latitude positions. The reported spread is the mean distance
of accepted estimates from the combined centre, not calibrated confidence.

Predict the next position and check coverage
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The motion vector is the displacement between the last two accepted centres
divided by their elapsed time, expressed in east/north components; first use
the declared seed motion. Average it with the Barnes-smoothed steering vector
and advance along the WGS84 geodesic over the next time interval. Steering
uses 850/700/500-hPa weights 0.25/0.50/0.25, a 500-km e-folding radius and a
**1000-km influence radius**. All steering layers are required. A valid
next-position estimate is required to accept a nonterminal requested time;
missing steering support can reject the initial attempt even if individual
centre estimates were obtainable.

The input domain must cover these stencils at the candidate/accepted positions;
the extraction box does not limit tracking input. Geographic disk support is
checked with 48 circumference samples; finite-data support is checked separately.
Preflight reports whether the seed has the full steering footprint. Field masks
and support at later positions are checked during execution. Raw 3-D fields are
evaluated one timestamp at a time; cached geometry and a short history are reused.

Track loss and outputs
----------------------

Malformed/missing required inputs fail explicitly. Dynamic QC or sampling loss
at the initial time also fails because no accepted track exists. Subsequently,
``region.tracker.on_incomplete: error`` raises; ``keep_prefix`` exports the accepted prefix and records
why/when tracking terminated. No positions are filled, extrapolated into output,
or labelled as detected after termination. Tracking may follow a weakening
remnant while its criteria remain satisfied; this is not tropical classification.

In the public track, ``longitude``, ``latitude``, nearest native ``cx``/``cy``
and kinematics use ``time`` for accepted centres. ``attempt_time`` lists the
attempted times, including the final rejected attempt if a prefix was kept;
``parameter`` names the nine estimates. Use:

* ``parameter_lon``, ``parameter_lat``, ``parameter_status`` and
  ``parameter_weight`` on ``(attempt_time, parameter)`` for individual estimates.
* ``quality_status``, ``accepted_parameter_count``, ``parameter_spread_km``
  and ``exclusion_limit_km`` to inspect the combined centre.
* ``guess_lon``, ``guess_lat``, ``steering_u``, ``steering_v``,
  ``pressure_rise_333km_pa``, ``vt850_mean``, ``mslp_rv850_separation_km``
  and ``checked_translation_speed`` to inspect prediction and quality checks.

Integer flags have ``flag_values``/``flag_meanings``. A missing
``checked_translation_speed`` means the check was not evaluated, for example
at the first centre, before the minimum elapsed interval or after rejection
by an earlier quality check. A missing steering value at the final requested
time means no next-position estimate was needed.

Track attributes record maturity, reference revision, seed, controls, effective
radii and ``tracking_complete`` (0/1). Termination attributes and
``tracking_requested_time_count`` distinguish a shortened prefix from full
requested-time coverage. Run provenance retains resolved input requirements and
tracking summary. The Python execution result additionally exposes
``tracking_complete`` and ``tracking_termination_reason``; ``ok`` still describes
processing/export success under the selected policy. Operations needing centres
use only accepted centre times. Independent uncropped native extraction can
retain its full selected source clock; the run remains incomplete.
See :doc:`../user_guide/output_files` for status and publication records.

Method record and qualification gaps
------------------------------------

* **Quantity/maturity:** combined lower-tropospheric centre, experimental native
  implementation; synthetic verification, no independent scientific sign-off.
* **Primary reference/community use:** Marchok (2021), cited above, evaluates
  GFS/HWRF forecasts from the 2015-2017 Atlantic/eastern Pacific seasons and
  identifies ``ALL_NO_THICK`` as used in NWS operations in 2021.
* **Source inspected:** `NOAA-EMC/TC_tracker v1.3.0
  <https://github.com/NOAA-EMC/TC_tracker/tree/2aadeb97bef5bc1885631ff83ebb305ddcaca9eb>`_,
  ``gettrk_main_gfs.f`` (``find_maxmin``, ``get_wind_circulation``, ``fixcenter``)
  and ``gettrk_modules.f`` (radii, regional limits, steering weights). The source
  uses three prior standard deviations and a distance-weighted refinement of
  the mean, details more specific than the paper's description of a mean fix.
* **Inputs/equations/metadata:** specified above and recorded in effective YAML,
  track metadata and run provenance. No Fortran/NOAA backend is required at runtime.
* **Departures:** native quadrilateral/WGS84 geometry, ellipsoidal derivatives,
  log-pressure MNH preparation, a fixed physical initial search spacing,
  stricter complete circulation rings, explicit finite-support thresholds,
  mandatory MSLP/RV850 fixes, and a conservative quadrant-ring pressure QC.
  Initial-motion and steering advection is one-step geodesic vector averaging.
  These choices are inspectable adaptations, not a bitwise NOAA reproduction.
* **Independent verification:** analytic exponential pressure columns/affine
  fields (absolute height tolerance 1e-11 m in compact profiles); analytic
  ellipsoidal curl including warped grids; direct Gaussian-sum comparison
  (relative tolerance 1e-14); exact tangential-ring samples (relative tolerance
  1e-12); wrapping/outlier and cadence checks; translating vortices in both
  hemispheres on both model representations (15-km bound on approximately
  30-km synthetic grids); end-to-end MNH NetCDF and AROME GRIB, termination,
  per-variable/time inventory checks, and an independent-process NetCDF reader.
* **Unresolved qualification:** unrounded NOAA-executable comparison, representative
  real MNH/AROME landfall cases, mountainous mask sensitivity, resolution and
  basin sensitivity, and reviewed tolerances for native/reference comparisons.
  Synthetic agreement does not establish accuracy for those real cases.

Known limitations
------------------

* **Experimental:** independent NOAA-executable and representative real/landfall
  comparisons remain outstanding; dispersion is not calibrated confidence.
* **One seeded disturbance:** no genesis detection or tropical-stage classification.
  Equator crossing terminates tracking.
* **Wide complete support:** required levels, circulation rings and the 1000-km
  steering footprint can reject an otherwise plausible centre.
* **Incomplete tracks:** ``keep_prefix`` accepts only the recorded valid prefix;
  missing positions are not interpolated or extrapolated.
* **Regional assumptions:** stationary nonpolar grids span less than 180 degrees
  longitude; MNH gravity/height conventions and masks must match the source.
  Resolution, basin and terrain sensitivities remain unresolved.
