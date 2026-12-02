.. _scientific-qualification:

Analytical checks for polar sampling and wind preparation
=========================================================

Run and retain the evidence
----------------------------

Use these optional checks to measure bilinear sampling errors against prescribed
analytical fields. They sample WGS84 storm-centred points, not a stereographic
projection. Prepared winds use east/north components and terminal-forward bearings;
tangential wind is positive clockwise. Passing checks do not establish validity
for every real dataset.

For the complete numerical experiment, run:

.. code-block:: bash

   python -m frameit.testing.polar_qualification --output ./runs/polar-qualification

For one small analytical example instead, run:

.. code-block:: bash

   python -m frameit.testing.polar_qualification --example --output ./runs/analytical-vortex

Each output directory must be fresh or empty. The small example exports
``analytical-vortex.nc`` and ``example.json`` with errors, radial profiles,
harmonic amplitudes and peak directions.
If the command reports a failure, see :ref:`e1903`.

The complete experiment writes:

* ``summary.json``: compact fixture parameters, finest errors, convergence orders,
  target-grid radius of maximum wind (RMW) comparisons and failed acceptance checks;
* ``qualification.json``: source/target sampling parameters, common valid-point
  counts, physical and normalized errors, radial profiles, complex coefficients,
  phase comparisons, centre offsets, software provenance and resource observations;
* ``analytical-vortex.nc`` and ``moving-masked-vortex.nc``: independently checked
  reloads, including dynamic masks and clipped-domain quality flags.

The reports contain measured errors and acceptance results for the recorded
environment. The criteria below define the numerical experiment, not claimed
accuracy for producer files.

Analytical definitions
----------------------

Source and exact target values are evaluated directly, independently of FrameIt's
interpolation/component-rotation functions. Geodesic cases use WGS84 distance
and terminal bearing through pyproj; separate geometry checks use published
Karney coordinates.

Geodesic kinematic vortex
~~~~~~~~~~~~~~~~~~~~~~~~~

The geodesic kinematic vortex uses
:math:`f(r)=(r/R)\exp[(1-(r/R)^2)/2]`, :math:`v_t=V_0 f` and
:math:`v_r=-U_0 f`, with :math:`R=40` km and :math:`|V_0|=50` m/s.
Northern-hemisphere cyclonic fixtures use negative :math:`V_0`; southern ones
use positive :math:`V_0`. Inflow cases use :math:`U_0=5` m/s. These are prescribed
kinematic profiles, not a claim about ellipsoidal Gaussian vorticity.

Planar Gaussian-vorticity reference
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The planar Gaussian-vorticity reference derives
:math:`V_\gamma=Ab^2[1-\exp(-(r/b)^2)]/(2r)` from Zhao et al. (2019), Eq. (2),
using :math:`A=1.5\times10^{-3}` s\ :sup:`-1`, :math:`b=45` km, stable ``expm1``
and the regular origin limit. Its RMW is :math:`1.1209064228 b`; centre offsets
are fractions of that derived RMW. Planar fixtures use an azimuthal-equidistant
x/y chart and prescribe its Cartesian velocity values as local east/north
components. Their exact target values include the resulting curved-Earth basis change.
They do not assert the same vorticity identity on an ellipsoid.

Asymmetric streamfunction and scalar harmonics
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The asymmetric streamfunction adapts Zhao et al., Eq. (4), with mathematical
angle counterclockwise from east, :math:`u=-\partial_y\psi` and
:math:`v=\partial_x\psi`. With :math:`\gamma` the mathematical angle, the
prescribed streamfunction is

.. math::

   \begin{aligned}
   \psi(r,\gamma)&=g(r)\cos[m(\gamma-\gamma_0)],\\
   g(r)&=A_\psi\exp[-(r-R)^2/(2\sigma^2)]\,S(s),\\
   s&=\min(1,\max(0,(r-5\,\mathrm{km})/(10\,\mathrm{km}))),\\
   S(s)&=s^3(10-15s+6s^2).
   \end{aligned}

Use :math:`A_\psi=80000\,\mathrm{m^2\,s^{-1}}`, :math:`R=40` km,
:math:`\sigma=15` km, :math:`m=2` and :math:`\gamma_0=0.4` radians.
The quintic switch has continuous first and second derivatives, makes the
disturbance zero inside 5 km and retains the published radial Gaussian
outside 15 km. The velocity reference includes the derivative of the switch.
Refinement metrics use an annulus from 20 km. Streamfunction displacement
fractions refer to the envelope radius :math:`R`, not an axisymmetric RMW.

Scalar references include a constant, the periodic geographic field
:math:`q=2+\cos^2\phi\sin(2\lambda)` for geographic angles in radians, and
modes 1--3 with fields

.. math::

   q_m(r,\theta)=A_m(r)\cos[m(\theta-\theta_0)],\qquad
   A_m(r)=(r/R)^m\exp[(1-(r/R)^2)/2].

Here :math:`R=40` km, :math:`\theta` is the launch azimuth clockwise from
north. At the true centre the positive-mode coefficient is
:math:`c_m=A_m(r)\exp(-im\theta_0)/2`, with :math:`\theta_0=0.37` radians.

Experiment and tolerance policy
-------------------------------

Source grids are refined from nominal 8 to 4 to 2 to 1 km while target radii
(2-km spacing) and 128 endpoint-exclusive angles remain fixed. These experiments
use the low-level numerical interface to compare errors at identical target
points across source resolutions. Public YAML requests retain the
:ref:`minimum radial-spacing check <define-the-polar-grid-geometry>`.
Geographic and
smooth curvilinear cases cover both hemispheres, 60-degree latitude and the
antimeridian. Pointwise RMS/max errors are not area-weighted integrals. Scalars
are normalized by their prescribed amplitude (one); vector errors are normalized
by the maximum prescribed speed on the target grid, including radial leakage
from tangential-only winds.

For each halving of source spacing, the observed convergence order is

.. math::

   p=\frac{\log(E_h/E_{h/2})}{\log 2},

where :math:`E_h` is pointwise RMS error at spacing :math:`h`. The order is
reported only when both errors exceed :math:`10^{-13}` and are available.
Read ``qualification.json`` for the measured errors and orders; the
refinement acceptance thresholds are:

.. list-table::
   :header-rows: 1

   * - Quantity
     - Required result
   * - Constant field
     - Maximum absolute error at most :math:`10^{-12}` at each source spacing.
   * - Designated smooth interior scalar and tangential wind; radial wind
       for inflow cases
     - :math:`p\geq1.7` over the finest two refinement intervals (4 to 2 km,
       and 2 to 1 km).
   * - Wind speed, radial and tangential winds
     - Finest RMS error at most 0.05 m/s.
   * - Smooth scalar
     - Finest RMS error at most :math:`10^{-6}`.
   * - Geodesic vortex RMW
     - Within one 2-km target interval of the exact profile sampled on that
       target grid.

These engineering bounds reflect the 40--45-km vortex and 15-km asymmetric
envelope scales relative to 1-km source spacing; they are not published cyclone
paper acceptance thresholds or universal guarantees for arbitrary model fields.

Centre sweeps hold source fields fixed and sample exact east/north truth about
displacements of 0, 0.05, 0.1 and 0.25 reference radii in several directions.
The analytical reference expresses velocity about each displaced centre:
radial wind can
legitimately emerge from a vortex tangential about its true centre. Fractional-cell
translations quantify grid-alignment error and must improve under refinement.
Angular sweeps hold 1-km source spacing fixed and use 16, 32, 64 and 128 angles.
Complex errors are compared directly; peak direction is checked only above
coefficient floors of 0.1 m/s for winds or :math:`10^{-3}` for scalar harmonics.
Near-zero coefficients do not have meaningful phases, and high unresolved modes
can alias on a coarse grid. A partial-sector mean is not an unbiased full-ring mean.

Accuracy metrics use the required target points defined by the analytical
reference: missing required points invalidate a score instead of lowering
its RMS. Separate clipped-domain and
changing-sector experiments check coverage and eligibility through export.
The report distinguishes actual model-boundary mapping loss from missing-data
support. NetCDF reloads also exercise full-ring means and FFTs.
Cached/uncached and eager/Dask products are compared at tight tolerances. Backend
versions and resource measurements apply to the environment recorded in the report.

Compact analytical inputs do not establish real-model validity or the wide
coverage required by every tracker. In particular, the pressure-centroid method
requires its documented 500-km reference ring.

.. _wind-preparation-method:

Wind preparation method record
------------------------------

**Quantity and status.** Implemented preparation of physical horizontal velocity
components and Meso-NH vertical W for extraction, tracking and polar sampling;
this is not a new stable diagnostic. Location/basis choices and examples are in
:ref:`wind-grid-contract`; declarations are in
:doc:`/user_guide/configuration_file`.

**Inputs and conventions.** An operation needing a pair uses reliable metadata
for U/V identity, units, sample locations and basis. Source ``wind_pairs`` can
declare missing eastward/northward or grid-aligned directions, and a grid-aligned
pair can declare one admitted rotation method. Declarations must not silently
replace conflicting evidence. Native copies retain stored units and samples.
Analysis methods normalize their required velocity inputs to m s-1; model-grid
exports change units only when explicitly requested. Collocation uses labelled,
finite, strictly monotone native coordinates and actual mass targets, before
cropping/subsetting removes neighbours. Linear interpolation between coordinates
:math:`s_0,s_1` uses :math:`q(s)=(1-t)q_0+tq_1`,
:math:`t=(s-s_0)/(s_1-s_0)`. No extrapolation or lone-neighbour substitution is
used. Missing contributing values remain missing; an exact source-node target
does not require the unused neighbour. Meso-NH vertical coordinates are model
coordinates, not assumed constant geometric altitude. W-to-mass target selection
and preservation of other interface fields follow :ref:`wind-grid-contract`.

For angle :math:`a` counterclockwise from east to positive grid x:

.. math::

   u_E = u_g\cos a-v_g\sin a, \qquad
   v_N = u_g\sin a+v_g\cos a.

These are physical vector components: no map-factor scaling or storm-motion
subtraction is applied. ``coordinate`` converts the named angle to radians.
``mesonh_projection`` uses
:math:`a=\mathrm{BETA}-\mathrm{RPK}\,\mathrm{wrap}(\lambda-\mathrm{LON0})`
in degrees, wrapping to [-180, 180), then converts to radians. BETA/LON0 are
degree-valued Meso-NH parameters; RPK must be in [-1, 1]. Explicit per-pair YAML
parameters take precedence over source variables, then dataset attributes, with
no inferred values. Effective values and their sources are recorded in wind
provenance and prepared field attributes. Cartesian Meso-NH geometry is excluded.
The :ref:`explicit Earth-basis exception <missing-mesonh-wind-projection>` for
missing Meso-NH projection parameters records a user assumption, not a calculated
rotation or scientific validation of that assumption.
The exception is restricted to NetCDF inputs. Supplied projection parameters
must match the recorded rotation when prepared fields are reused.
``geolocation`` estimates signed native-axis directions from local
WGS84 neighbour bearings, including descending axes. It rejects degenerate,
reflected or nonorthogonal geometry (absolute cosine of axis separation > 0.02)
and sharp neighbour-direction changes (cosine < 0.99). These are implementation
support thresholds, not universal scientific accuracy criteria.

**References and departures.** The `Meso-NH grid documentation
<https://mesonh.readthedocs.io/en/mnh-6-0/documentation/users_guide/grids.html>`_
describes the Arakawa C-grid convention and cites Arakawa and Lamb (1977).
Projection metadata are defined by `NAM_GRID_PRE
<https://mesonh.readthedocs.io/en/mnh-6-0/documentation/users_guide/executables_namelists/namelists/nam_grid_pre.html>`_.
The projection-angle sign follows the EPyGrAM software convention in
`netCDFMNH._read_geometry
<https://github.com/UMR-CNRM/EPyGrAM/blob/master/src/epygram/formats/netCDFMNH.py>`_
and `ProjectedGeometry.compass_grid/reproject_wind_on_lonlat
<https://github.com/UMR-CNRM/EPyGrAM/blob/master/src/epygram/geometries/ProjectedGeometry.py>`_,
without optional map-factor correction. These source conventions and software
references are not evidence of independent scientific sign-off. Geolocation is
a local finite-neighbour approximation, not a conservative transformation.

**Verification and tolerances.** Independent quarter-turn vectors, projected-axis
perturbations and affine fields check rotation signs, coordinate interpolation and
level mappings. Mercator/Lambert/stereographic sign checks use a north-component
absolute tolerance of 2e-7 m/s. A 100-m geolocation example allows 5e-5 m/s for
one-sided boundary direction error; a synthetic 1-km-cell xESMF vector example
allows 2e-4 m/s for spherical-cell curvature. These are bounded numerical
tolerances, not general accuracy estimates.

**Metadata and remaining limits.** Effective configuration/provenance records
selected operations, pair declarations and level choices; field metadata retains source basis,
collocation, rotation method/parameters, units and target location. AROME omega
and geometric vertical velocity remain distinct. Synthetic tests establish the
stated numerical contracts, not all real-model regimes. Real-data qualification
across Meso-NH releases/projections and independent scientific review remain
outstanding; large or strongly curved cells need separate assessment. No stable
diagnostic admission or general conservation claim follows from these checks.

Sampling conventions and units
------------------------------------

The origin can lie between native points. Full rings are uniform and
endpoint-exclusive. Radial/tangential components use the local bearing and are
undefined at zero radius, even when east/north winds and speed are finite.
Speed is the norm of sampled components. See
:doc:`xESMF_proj` for coverage and missing-data policies.

``products.polar.radial_step_km`` and exported ``radius`` use kilometres.
Exported ``azimuth`` uses radians and ``azimuth_degrees`` uses degrees.
``products.polar.azimuth_count: N`` requests uniform ``360/N`` degree spacing.

Compare files only after examining centres, Earth model, requested/effective
angles, masks, collocation and wind reference frames. Different choices describe
different products, even when dimension sizes happen to agree. Exported auxiliary
coordinates, basis/origin attributes and interpolation provenance preserve this
distinction.

Methodological references
-------------------------

* Zhao, Song, Leng and Zhao (2019), *Atmosphere*, 10, 300,
  https://doi.org/10.3390/atmos10060300 (Eqs. 2 and 4; phase-sensitive asymmetries).
* Ryglicki and Hodyss (2016), *JAMC*, 55, 531--559,
  https://doi.org/10.1175/JAMC-D-15-0125.1 (controlled centre-displacement design).
* Karney (2013), *Journal of Geodesy*, 87, 43--55,
  https://doi.org/10.1007/s00190-012-0578-z (geodesic geometry).
* Fischer et al. (2022), *MWR*, 150, 2255--2278,
  https://doi.org/10.1175/MWR-D-21-0223.1 (explicit azimuthal coverage screening).
