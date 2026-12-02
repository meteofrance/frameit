Adaptive pressure centroid
==========================

Select ``region.tracker.method: pressure_centroid`` to calculate a continuous
centre from the pressure deficit at 2,000 m. FrameIt implements the adaptive
centroid of `Nguyen, Molinari and Thomas (2014)
<https://doi.org/10.1175/MWR-D-14-00044.1>`_ with the numerical choices and
motion solver specified below. It is an independent implementation, not a
bitwise reproduction of the authors' analysis code.

Use this method with at least two strictly increasing associated centre times,
valid support for the full 500-km environmental-pressure ring and the winds
needed to determine the integration radius. The extraction box does not limit
tracking reads. For coupled runs, two atmospheric input times alone are
insufficient if the selected association retains fewer than two.

Choose `AROME pressure-level inputs`_ or `Meso-NH native-level inputs`_.
The Meso-NH extension has synthetic numerical checks; full-domain real-MNH
and mountainous-mask qualification remain open. See `Configuration defaults`_
and `Method`_ for the settings and equations.

.. figure:: ../_static/figures/pressure-centroid-method.svg
   :target: ../_static/figures/pressure-centroid-method.svg
   :width: 540px
   :alt: Schematic showing environmental pressure sampled on a 500-km ring, pressure-deficit weighting inside a smaller region, and an updated centre with adaptive integration radius.

   Method schematic, not a computed cyclone result. Pressure sampled at
   2,000 m on the full 500-km ring defines the environmental reference. The
   wind structure determines the adaptive integration radius, twice R80.

.. _inputs-and-supported-grids:

AROME pressure-level inputs
---------------------------

Use AROME NetCDF or GRIB with a stationary, uniformly spaced
latitude/longitude grid. Descending axes and longitude wrapping are supported.
Provide these fields, whether or not they are selected for export:

* MSLP ``prmsl`` and 10-m winds ``u10`` and ``v10`` for the initial search.
* ``u``, ``v`` and geopotential ``z`` on matching available ``isobaric`` levels.
  At least two distinct pressure levels are required.

Winds must have eastward/northward components with no storm velocity subtracted
from the supplied winds, and are normalized to metres per second. See
:ref:`wind-component-directions` for the convention. Pressure inputs normalize
to Pa; exported ``environment_hpa`` uses hPa.

Geopotential divided by :math:`g_0=9.80665\,\mathrm{m\,s^{-2}}` gives
geopotential height. U and V are interpolated linearly in geopotential height to
2,000 m; pressure is interpolated logarithmically. There is no vertical
extrapolation. An exact endpoint uses its value without requiring a finite
zero-weight neighbour.

Meso-NH native-level inputs
--------------------------------------------------

``model: mesonh`` supports NetCDF native-level inputs on a stationary regional
structured grid, including projected grids with two-dimensional geographic
coordinates. The grid-spacing support limits still apply; see
:doc:`/user_guide/configuration_file`. Native ``ni``, ``nj`` and ``level``
coordinates and at least two increasing times are required. Representative real
DIAG files, projections and mountainous masks still need qualification.

The tracker needs these quantities even when they are not exported:

* Absolute model-level pressure: ``PABST`` preferred, otherwise ``PRES``.
  Declared pressure units are required and values are normalized to Pa.
* Model-level physical altitude: ``ALT`` in metres or another supported length
  unit. The adapter interprets native-level MNH ``ALT`` as positive-up altitude
  above mean sea level; contradictory AGL metadata is rejected.
* Horizontal winds: the complete ``UT_ZM``/``VT_ZM`` pair is preferred;
  otherwise the complete native ``UT``/``VT`` pair is used.
* Surface ``MSLP``, ``UM10`` and ``VM10``.

As a second explicit height representation, the adapter accepts the MNH
``level`` coordinate when it declares ``computed_standard_name: altitude``,
``formula_terms: s: level height: ZTOP orog: ZS`` (the referenced field names
may differ), and this exact ``formula_definition``:

.. code-block:: text

   z(n,k,j,i)=s(k)*(height-orog(j,i))/height+orog(j,i)

This evaluates ``z = s*(ZTOP-ZS)/ZTOP + ZS`` using declared length units.
Numeric ``level`` labels alone do not establish physical altitude. Other
coordinate formulas, including SLEVE, require explicit mass-level ``ALT``.
Valid mass-level ``ALT`` takes precedence over the formula. An ``ALT`` field
on the ``level_w`` interfaces is not a mass-level input; if supplied alone,
the tracker requires the complete declared ``level`` formula instead. It
never substitutes or interpolates interface altitude onto the mass grid.
FrameIt can :ref:`recover ZTOP <mesonh-ztop>` from suitable inputs before
binding this formula. This does not recover missing model-level pressure.

Every selected sample must have a complete input set with consistent field
names, units, wind metadata and native coordinate labels. A missing field
cannot be supplied by a different sample. Candidate precedence is recorded;
the adapter does not mix pressure or wind sources between times.
When the tracker rotates winds using the Meso-NH projection, the resolved
projection inputs must agree across the selected samples, including values
declared as file attributes. Repeated identical scalars remain constants.
Already-prepared Earth-relative winds do not use the raw projection parameters
again.

Native winds are collocated linearly using the actual mass/staggered coordinate
pairs before height interpolation. Horizontal native coordinates normalize to
metres; missing coordinate units use the documented MNH metre input contract
and the affected coordinate names are recorded in track metadata.
Declare each selected model-level and surface pair with source ``wind_pairs``.
The basis must agree with source metadata. Grid-aligned pairs require an
explicit rotation method; see :ref:`wind-grid-contract` and
:ref:`wind-preparation-method` for equations and geometry checks. The tracker
records source frames and rotation. User fields use the same preparation contract.

Declared one-based inclusive ``c_grid_dynamic_range`` excludes nonphysical levels;
no first level is discarded when the file already contains only physical levels.
Pressure and winds are interpolated to **2,000 m altitude above mean sea level**,
using linear wind and log-pressure interpolation. Finite height columns must
be strictly monotone. Missing heights invalidate the column; nonpositive
absolute pressure is an error. Missing brackets remain missing: no vertical
extrapolation or substitution of sea-level pressure is performed. Every
reference-ring and R80 sample must be finite. The integration itself uses finite
native pressure points, with the minimum count and deficit requirement specified
in `Method`_.

MNH geometric altitude and AROME geopotential height are distinct definitions,
recorded in track metadata; numerical equivalence is not assumed.

Preparing Meso-NH diagnostics
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The following settings are documented for `MNH 6.0 NAM_DIAG
<https://mesonh.readthedocs.io/en/mnh-6-0/documentation/users_guide/executables_namelists/namelists/nam_diag_general.html>`_.
Merge the necessary settings into ``&NAM_DIAG`` in ``DIAG1.nam`` and run MNH's
``DIAG`` executable on the appropriate synchronous backups:

.. code-block:: fortran

   &NAM_DIAG
     LTPZH    = .TRUE.,
     LVAR_RS  = .TRUE.,
     LWIND_ZM = .TRUE.,
     LMSLP    = .TRUE.
   /

``LTPZH`` writes ``ALT`` and ``PRES`` among other diagnostics;
``LVAR_RS`` with ``LWIND_ZM`` writes ``UT_ZM`` and ``VT_ZM``;
``LMSLP`` writes ``MSLP``. Pressure-containing ``CISO`` selections such as
``'PR'`` also write ``PABST``; this is optional when ``PRES`` is available.
Keep native levels bracketing 2,000 m and a domain covering the entire 500-km
reference ring around every centre. Cropping the extraction box in FrameIt
does not reduce the tracker's input coverage requirement.

``UM10``/``VM10`` availability depends on the surface setup: the `MNH 6.0 DIAG
defaults <https://mesonh.readthedocs.io/en/mnh-6-0/documentation/users_guide/executables_namelists/namelists/nam_diag_default.html>`_
document them for ``CSURF='EXTE'``. Use the surface-diagnostic instructions for
your MNH/SURFEX version when they are absent. Do not change the simulated surface
physics just to satisfy the tracker. These recipes are version-specific; other
MNH versions need their corresponding documentation.

Missing-input errors list the missing quantities, affected files/times and the
MNH preparation settings above. Generate a request for the regenerated inputs:

.. code-block:: bash

   frameit init mesonh --tracking pressure_centroid --output mnh.yaml

Edit the source paths, wind declarations, requested products and output
directory in ``mnh.yaml`` before checking:

.. code-block:: bash

   frameit validate mnh.yaml
   frameit config show mnh.yaml --effective

The repository example ``example/config_file/conf_pressure_centroid_mnh.yml``
includes a model-grid crop and public track.

Configuration defaults
----------------------

For AROME, generate a starter with:

.. code-block:: bash

   frameit init arome --tracking pressure_centroid --output arome-centroid.yaml

Edit its source format, paths, wind declarations, products and output directory.
The tracking inputs are selected independently of the exported levels.
The following controls apply to both model representations:

.. code-block:: yaml

   region:
     tracker:
       method: pressure_centroid
       convergence: {max_iterations: 15, tolerance_m: 250}
       motion:
         max_iterations: 50
         solver: aitken
         relaxation: 0.25
         tolerance_m: 250
       sampling:
         r80_max_distance_km: 250
         radial_step_km: 2.5
         azimuth_step_deg: 5

``convergence`` controls the adaptive-radius iterations; ``motion`` controls
the coupled solution across all times. ``sampling`` controls the R80 wind
profile, not the 500-km pressure reference ring. Select
``products.track: true`` to publish the reusable track with diagnostics.

Use the same validation and effective-configuration checks shown for Meso-NH.
The repository example ``example/config_file/conf_pressure_centroid.yml``
also requests polar output; select only the products needed for your analysis.

Method
------

Initial positions
~~~~~~~~~~~~~~~~~

Find the global MSLP minimum at the first time. At later times, search around
the previous surface wind-refined position. The MSLP search and wind-minimum
refinement use fixed physical half-widths of 100 and 50 km respectively,
rounded up to native index half-widths using the resolved grid spacing.
At each time, the initial centroid position is the minimum pressure at
2,000 m in a 100-km index half-width around the MSLP minimum. A search window
without a finite candidate fails.

Pressure reference and centroid displacement
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

At each candidate centre, bilinearly sample pressure at 2,000 m on a
500-km WGS84 ring at 180 bearings, 2° apart. Their arithmetic mean is
:math:`P_{500}`. A nonfinite ring sample invalidates this evaluation.
For finite native pressure points :math:`i` within the current integration
radius, use

.. math::

   w_i=A_i\max(P_{500}-p_i,0).

Here :math:`p_i` is pressure at 2,000 m in Pa. The weight factor :math:`A_i`
is :math:`\cos\phi_i` on the regular AROME grid, where :math:`\phi_i`
is latitude. For Meso-NH it is nodal area: each native quadrilateral assigns
one quarter of its WGS84 polygon area to each mass-point vertex. This is
nodal quadrature and does not imply conservative regridding.

Let :math:`d_i` be WGS84 distance in metres from the current centre to point
:math:`i`, and :math:`\alpha_i` its initial bearing clockwise from north.
The weighted eastward and northward displacement is

.. math::

   (\Delta E,\Delta N)=
   \frac{\sum_i w_i d_i(\sin\alpha_i,\cos\alpha_i)}{\sum_i w_i}.

Update the centre along the WGS84 geodesic in this displacement direction.
There must be at least 16 finite native pressure points and a positive total
pressure deficit. Nonfinite interior pressure points are omitted from this
sum. This finite-subset integration is distinct from the complete pressure-ring
and R80 sample requirements. The sensitivity of centres to masks and terrain
remains unqualified on representative real inputs.

Each centroid calculation allows 40 steps, accepts a displacement below
100 m and rejects a step exceeding 200 km. First converge this calculation
with a fixed 100-km integration radius.

Meso-NH horizontal sampling inverts the bilinear mapping within native
quadrilaterals in unwrapped geographic coordinates. Cell connectivity is
retained and extrapolation is disabled. Cell edges are represented as straight
segments in those coordinates, an approximation to the native map projection.
Folded, concave or degenerate cells are rejected. Regional grids must span less
than 180° longitude and exclude the poles. Integration and centre updates use
WGS84 geodesics.

Adaptive radius and storm motion
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

At the updated centre, calculate the azimuthal mean cyclonic tangential wind
at 2,000 m using the local terminal-forward geodesic bearing. Subtract the
estimated storm translation from the sampled east/north winds for this
calculation. Cyclonic tangential wind is positive clockwise south of the
equator and counterclockwise north of it.

Use the radial and angular settings given above (default radii 2.5 to
250 km at 2.5-km spacing, bearings every 5°). All R80 wind samples must be
finite. Find the first rising crossing of 80% of the positive azimuthal-mean
wind maximum, before its peak, and interpolate linearly between the bracketing
rings. This radius is :math:`R_{80}`. Repeat the pressure-centroid calculation
with integration radius :math:`2R_{80}` and update R80 until the adaptive
centre displacement meets ``convergence.tolerance_m`` within its iteration
limit.

Motion is the WGS84 displacement between neighbouring times divided by their
elapsed time (central differences, one-sided at endpoints), expressed in
east/north components. The outer solver updates the centres and motion
estimates across the entire time sequence. Convergence uses the maximum
full, unrelaxed geodesic displacement between the current centres and their
calculated targets, not the smaller relaxed step.

``fixed`` selects fixed geodesic relaxation. ``aitken`` starts with a full
update, clamps estimated relaxation to 0.15–1.5, guards residual growth,
temporarily falls back to fixed relaxation when stalled, and backtracks up
to three times after invalid accelerated evaluations.

Missing reference-ring or R80 samples, unresolved R80 crossings, insufficient
finite integration cells, absent pressure deficits and nonconvergence raise
explicit errors. There is no local-reference or fixed-radius fallback.
Internal motion subtraction here does not alter exported winds.

Outputs
-------

When requested, the public track NetCDF preserves continuous ``longitude`` and
``latitude``. Integer ``cx`` and ``cy`` identify the nearest WGS84 native grid
point for Cartesian extraction on the tracking grid;
``grid_center_offset_m`` records the resulting offset. Kinematics and polar
origins use continuous centres. Diagnostics include ``r80_km``, ``radius_km``,
``environment_hpa``, ``iterations``, ``motion_residual_m``,
``motion_outer_iterations``, ``translation_u`` and ``translation_v``. Solver
translation uses central differences; the generic exported ``speed`` uses
forward differences. Global attributes record the implementation and settings.
MNH attributes record pressure/height/wind sources, height reference, vector frames
and rotation, quadrilateral interpolation and nodal area weighting under method
``frameit_mnh_native_v1``. Resolved inputs also appear in ``run-provenance.yaml``.
The separate ``records/trajectory.nc`` saves the centres used for extraction.
See :doc:`../user_guide/output_files`.

Troubleshooting reference-ring coverage
----------------------------------------

If the reference-ring check fails, inspect the reported candidate centre and
invalid sample count. The full ring needs finite pressure and horizontal stencils
at 2,000 m geopotential height (AROME) or altitude ASL (MNH). A partial ring is
not averaged.

Check the intended disturbance, input boundary, vertical brackets and masks.
Supply wider valid inputs or choose a suitable alternative tracker.
Increasing ``region.width_km`` changes only the output box; it cannot repair input
coverage. The reference radius is fixed by the method. A single snapshot cannot
support the motion-coupled track.

Dedicated verification
----------------------

The shared numerical kernel and AROME input path have synthetic verification
cases for linear wind and log-pressure interpolation, missing vertical brackets,
longitude wrapping and ring coverage. The cases in ``test_pressure_centroid.py``
also check:

* R80 of a prescribed translating vortex in both hemispheres: 23.6 km within
  0.2 km.
* Recovery of a prescribed symmetric pressure centre from an offset initial
  guess: less than 100 m geodesic error.
* Rejection when the full unrelaxed motion residual remains above its tolerance,
  including when the relaxed step is small.
* Continuous centres, native indices, solver residuals, unit conversion and a
  NetCDF readback.

These are test cases for the stated implementation. They do not estimate
real-storm accuracy. Scientific comparisons need full-domain inputs covering
the 500-km ring; a small cropped example is insufficient.

MNH method record and qualification status
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

* **Quantity/maturity:** implemented MNH input/grid extension to the existing
  adaptive pressure centroid; independently checked on synthetic fields.
  Full-domain real-MNH qualification and independent scientific review remain
  outstanding. Passing the tests is not a claim of validity for all MNH cases.
* **Scientific reference:** Nguyen, Molinari and Thomas (2014), cited above.
  The MNH extension adds no new stable-method or community-adoption claim.
* **Inputs/conventions:** the quantities, units, mass-grid preparation, height
  reference and candidate precedence are specified above. At least two times
  support the existing storm-motion-coupled solve.
* **Numerical departures:** native absolute-pressure columns and geometric
  altitude replace isobaric/geopotential inputs; geographic quadrilateral
  interpolation and WGS84 nodal areas replace the latitude–longitude sampler
  and latitude-only weights. Solver constants and convergence controls are
  unchanged. Geometry is reused and only 2-D prepared fields are retained across
  times; 3-D inputs are evaluated one timestamp at a time. No ESMF backend is
  required for this tracker.
* **Independent cases/tolerances:** exponential pressure columns and affine
  winds verify exact log/linear interpolation (pressure relative tolerance
  1e-14); analytic bilinear fields verify inverse cell mapping; summed geodesic
  polygon areas verify nodal weights; a stationary and translating analytic
  vortex on a 10-km projected grid must recover centres within 1 km (one tenth
  of the source spacing) and meet the existing 250-m solver residual. These
  synthetic bounds are not operational accuracy estimates.
* **Failure/applicability:** missing inputs, incompatible layouts/units,
  unresolved physical heights, invalid vector frames, unsupported geometry,
  missing required sampling support and nonconvergence fail explicitly.
  No pressure, height, time or reference-radius fallback is introduced.
* **Provenance/review gaps:** source choices and transformations are recorded
  as described above. Real DIAG layouts, mountainous masks, projection
  sensitivity and full-domain scientific comparisons require further
  representative-data qualification; no human scientific sign-off is implied.

Known limitations
------------------

* Complete finite reference-ring and R80 support is required. Integration uses
  the finite native pressure subset with at least 16 points and positive total
  deficit. No partial-ring, local-pressure, fixed-radius, vertical-extrapolation
  or MSLP fallback is used.
* At least two increasing times are needed. Unresolved R80, insufficient deficits
  and nonconvergence fail explicitly.
* Continuous centres define polar origins; native Cartesian crops remain grid-aligned.
* Real-data sensitivity to terrain and masks remains unresolved, including
  full-domain real-MNH accuracy and independent scientific review.
