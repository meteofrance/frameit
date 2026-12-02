Best-track comparison method
============================

``diagnostics.best_track`` v1 is experimental. It calculates model estimates
of maximum 10-m wind, minimum mean sea-level pressure (MSLP), radius of
maximum wind (RMW), quadrant wind radii and optional gust at saved centres
for comparison with the Météo-France RSMC La Réunion archive.
It is not an official best track and does not estimate cyclone class,
position uncertainty or Dvorak T/CI.

Use a completed parent with saved centres, including
``records/trajectory.nc`` for current runs. See
:doc:`index` for parent and input admission, and
:doc:`../task_guides/best_track_comparison` for the YAML fragment and commands.
All setting paths below are relative to ``diagnostics.best_track``.

Physical and temporal inputs
----------------------------

Select one atmospheric source with ``input.source`` and a supported
``input.kind``. Under ``fields``, bind ``sea_level_pressure`` and either
``wind.speed`` or a collocated ``wind.u``/``wind.v`` pair describing
10 m Earth-relative wind.
For NetCDF mean sea-level pressure, the diagnostic accepts
``air_pressure_at_mean_sea_level`` and its `CF standard-name alias`_,
``air_pressure_at_sea_level``.

A name like ``U10`` is not height evidence. Use producer standard names,
units, an above-ground height coordinate or verified height attribute, and
physical/basis metadata. ``level`` selects an exact physical value with
units; ``group`` is for original selectors only. No storm motion is subtracted.
Missing evidence leaves the affected metric unavailable; conflicting
evidence, such as an explicitly different height, fails admission.
Matching dimensions and coordinates do not override explicit staggered
point locations. Select fields that are already verified as collocated.

Each field sample must match the saved centre time exactly. The native and
forecast-reference calendars must support the admitted Gregorian clock.
A crop's ``center_time`` does not replace its field clock. Independent field
grids remain distinct; unresolved member or cycle choices are refused.

Choose the wind statistic
~~~~~~~~~~~~~~~~~~~~~~~~~

``wind_time_policy: require_10min`` (default) requires a scalar mean over
600-second recorded bounds or explicitly compatible component-mean evidence.
The magnitude of mean components is not a mean of scalar speed. Cadence or
a CF sampling interval does not prove mean duration. A compound or
climatological aggregation is not treated as one 600-second mean. A stored
scalar identified as the magnitude of mean components follows the component rule.

Choose ``wind_time_policy: native_proxy`` to retain an evidenced native
statistic with known time support when it does not qualify as a 10-minute
wind. It is published in companion proxy variables, not in the qualified RSMC
columns. Unverified physical or temporal definitions remain unavailable.

Optional ``fields.gust`` requires evidence of 10 m height, a 3-second operator
and a compatible reference interval. Unresolved equivalence leaves it missing;
there is no gust factor.

NetCDF admission can read CF ``height`` above ground or the producer's
``height_above_ground_m``. It checks a compatible component-mean convention
only when producer metadata includes
``sustained_wind_convention: magnitude_of_mean_components_compatible_10min``.
Likewise, gust qualification needs ``gust_duration_seconds: 3``, recorded
maximum support and an explicit producer relationship to the pinned profile
in ``gust_reference_profile``. These are evidence from the producer, not
labels to add to force an otherwise unsupported comparison.

Choose how to handle unavailable quantities
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

``on_unavailable: report`` (default) retains the saved times and reports
unavailable quantities with quality flags and any restricted estimates or
bounds. Choose ``on_unavailable: error`` to reject an unavailable requested
metric at any saved time (:ref:`e2004`). A known native proxy remains a proxy;
neither policy establishes agency equivalence.

Finite-disc estimators
----------------------

Specify positive distances in kilometres for ``search.pressure_radius_km``,
``search.maximum_wind_radius_km`` and ``search.wind_radii_radius_km``, in
nondecreasing order. Choose domains that cover the metrics you intend to
compare; the radii in the task guide are examples.

Distance and spatial support
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Distances and initial bearings use the source's sphere or ellipsoid. If an
original NetCDF source selected as ``model: mesonh`` does not declare its Earth
model, the diagnostic uses the standard Meso-NH sphere (radius **6,371,229 m**,
zero flattening), defined by `INI_CST`_ and used in the `Meso-NH projection`_.
Explicit geometry takes precedence. An unresolved grid-mapping link or
conflicting Earth-model declarations are errors, not reasons to use the
default. The default does not apply to model-grid products, GRIB or other
models. The diagnostic check and ``diagnostics-provenance.yaml`` record the
axes and their origin. Model–observation track separation still uses WGS84.

The ``structured_center_perimeter_v1`` support test uses the outer native
sample centres, a local centre-based azimuthal-equidistant projection, and
a 1 m containment guard. Geodesic short-edge bounds and native adjacency
must support the disc. Finite data in a window do not prove the disc fits it.

Samples outside the producer's inclusive ``valid_range`` or
``valid_min``/``valid_max`` count as missing support, not physical zeros.
Packed validity limits without an admitted interpretation are refused,
including limits recorded as inherited from packed original fields in
new model-grid products.

Maximum wind and minimum central pressure
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Maximum wind is the largest admitted speed within
``search.maximum_wind_radius_km`` of the centre. For a collocated component
pair, speed is :math:`\sqrt{u^2+v^2}`. Central pressure is the lowest admitted
MSLP within ``search.pressure_radius_km``. Gust, if selected and qualified,
uses the maximum-wind search radius.

An extremum at its search rim or a stronger wind outside the core but within
the wind-radii disc cannot provide a resolved strict comparison. Incomplete
support can leave a wind lower bound or pressure upper bound. The saved
centre never moves to the extremum.

Quadrant wind radii
~~~~~~~~~~~~~~~~~~~

Wind radii are the farthest native sample at or above 28, 34, 48 or 64 knots
per compass quadrant within ``search.wind_radii_radius_km``. Bearing starts
from geographic north, increases clockwise, and uses half-open quadrants
NE [0°, 90°), SE [90°, 180°), SW [180°, 270°) and NW [270°, 360°).
The exact centre has no direction. A qualifying rim sample censors the
result. Only full support with no qualifying sample gives a zero.
Disconnected strong winds within the finite disc can contribute.

Radius of maximum wind (RMW)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Set ``rmw.method: annular_mean_speed``, ``rmw.radius_km`` no larger than
the maximum-wind search radius, and ``rmw.bin_width_km`` so that the
RMW radius contains at least three whole bins. ``rmw.azimuth_sectors``
defaults to 12 and must be an integer of at least four.

Calculate the cell-area-weighted mean speed in each radial bin :math:`b`:

.. math::

   \overline V_b=\frac{\sum_{i\in b} A_i V_i}{\sum_{i\in b} A_i}.

An explicit ``fields.cell_area`` or verified CF ``cell_measures`` area
must supply physical cell areas on the wind grid. Whole native cell areas
:math:`A_i` weight the samples whose centres belong to each half-open bin,
including the final outer edge. Require complete disc geometry support.
All required disc samples must have finite admitted speed and positive
finite area, and all bins must have finite means. There is no equal-weight
assumption or partial-disc interpolation.

Return the midpoint of the unique interior peak bin. Every azimuth sector
must contain a sample away from the exact centre in the peak bin and its
two neighbouring bins. The peak tolerance is the larger of ``1e-10 m/s``
and ``1e-12 × max(abs(bin mean))``. Tied highest peaks remain unavailable;
candidate intervals are retained. A smaller secondary peak is flagged.

.. _output-and-method-evidence:

Output files and quality flags
------------------------------

Read the diagnostic attempt's ``diagnostics-status.yaml`` and
``diagnostics-provenance.yaml`` before using its products:

* ``best_track/model_best_track.nc``: canonical float64 SI values at all
  saved times. ``maximum_wind`` and ``gust`` use m/s, ``central_pressure``
  Pa, and ``rmw`` and ``wind_radius`` metres. ``wind_radius`` has dimensions
  ``(time, threshold, quadrant)``.
* ``best_track/rsmc_comparison.csv``: model-only projection into the agency
  column format.
* ``best_track/comparison.csv``: with a selected local ``reference.file``
  and exact ``reference.idswi`` identifier, matched/unmatched times and
  eligible model-minus-observation differences.

Use each metric's ``*_availability``, ``*_support``, ``*_comparability``
and ``*_reasons`` flags. ``*_observed`` records a restricted estimate before
qualification; ``*_bound`` and ``*_bound_kind`` describe a bound.
``*_native_proxy`` is separate from qualified wind estimates. RMW candidate
intervals are stored in ``rmw_peak_candidate_intervals``. These fields and
their flag meanings are described in the `diagnostic output reference
<../outputs.html#best-track>`_.

The RSMC projection has exactly 29 columns at exact 00, 06, 12 and 18 UTC
times, in knots, hPa and nautical miles. Missing entries are blank. Round
nonnegative integers to nearest, with halves upward. Positive radii below
half a nautical mile remain blank with ``below_export_resolution``;
thresholds and differences use unrounded values. The units are 1 nautical
mile = 1852 m, 1 knot = 1852/3600 m/s and 1 hPa = 100 Pa.

Optional model–observation differences require eligible quantities and exact
matched times. Track separation uses WGS84; a prescribed track is not
treated as an independent position forecast.

Method references and numerical checks
--------------------------------------

The `Météo-France archive and technical description`_ support this profile.
The 2026-10-07 description uses inclusive thresholds, unlike the older
dictionary wording. Bousquet et al. (`2020 <https://doi.org/10.1002/asl.950>`__)
demonstrate use of intensity and structure in the SW Indian Ocean.
Knaff et al. (`2016 <https://doi.org/10.1175/MWR-D-15-0267.1>`__) support
quadrant wind extent, not this finite-disc implementation. Gao et al.
(`2021 <https://repository.library.noaa.gov/view/noaa/32299>`__) use
radial-binned azimuthal-mean wind; FrameIt retains Earth-relative winds
and uses native cell-area weighting. That adaptation is not the study's
full method or a reproduction of agency eyewall analysis.

Tests compare discrete extrema and quadrant extents with independent
synthetic calculations, including distance comparisons with a 10⁻⁶ m
absolute tolerance in the discrete vortex case. They exercise a dateline
perimeter, complete and tied annular peaks, boundary peaks and sector
coverage, and compare identical original and cropped samples. These are
numerical and admission checks, not estimates of real-storm accuracy.
Real-producer qualification, complex-grid support and independent scientific
review remain open. Completion is not evidence of observational equivalence
or forecast skill.

.. _Météo-France archive and technical description:
   https://www.data.gouv.fr/datasets/historique-des-cyclones-tropicaux-du-sud-ouest-de-locean-indien
.. _INI_CST:
   https://github.com/filippi/Meso-NH/blob/7cd43af7387df685e3304ac88a999c41b014083a/src/MNH/ini_cst.f90#L99
.. _Meso-NH projection:
   https://github.com/filippi/Meso-NH/blob/7cd43af7387df685e3304ac88a999c41b014083a/src/MNH/mode_gridproj.f90#L461
.. _CF standard-name alias:
   https://cfconventions.org/Data/cf-standard-names/current/build/cf-standard-name-table.html#air_pressure_at_mean_sea_level
