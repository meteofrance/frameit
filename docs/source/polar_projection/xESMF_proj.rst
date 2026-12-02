.. _polar-projection-with-xesmf-regridding:

Polar point sampling with xESMF
===============================

Request ``products.polar`` to sample selected fields at distances and
directions around a fixed or moving geographical centre. Choose the target
spacing, interpolation and missing-data policy for your analysis.
The public methods evaluate point samples; they do not calculate area averages.
For a worked run, use :doc:`../task_guides/polar_sampling`.

.. _polar-projection-using-xesmf:

Polar target locations
----------------------

Targets use WGS84 forward geodesics from the continuous centre, not its snapped
extraction cell. ``radius`` is in kilometres; ``azimuth`` runs clockwise from
north in radians (0° north, 90° east, 180° south, 270° west).
`xESMF <https://xesmf.readthedocs.io/>`_ evaluates the source fields at these
points (its LocStream representation).

Polar support is resolved independently of model-grid exports; no crop width or
model-grid product is needed. Selected preparation happens before sparse selection
removes neighbours. Levels are selected on each actual representation, without
exporting internal brackets. See :ref:`wind-grid-contract` for collocation,
rotation and W sampling. Model-grid transforms do not control polar preparation,
and field availability does not enable extra diagnostics.

Configuration
-------------

.. _enable-polar-projection:

Request a polar product
~~~~~~~~~~~~~~~~~~~~~~~

This fragment supplements a complete source request and region centre provider
such as :doc:`../task_guides/polar_sampling`:

.. code-block:: yaml

   products:
     polar:
       radius_km: 2

.. _storm-tracking-mode:

Choose the centre provider
~~~~~~~~~~~~~~~~~~~~~~~~~~

Polar output reuses the region's centre provider:

- ``region.center`` supplies a fixed continuous geographical centre.
- ``region.track`` supplies centres from a trajectory.
- ``region.tracker`` computes centres from its required atmospheric inputs.

See :doc:`../reference/tracking` to choose a provider. Moving centres change
the target coordinates at each associated time. A fixed centre alone does
not prove that the source geometry or interpolation weights are invariant.
Select ``products.track: true`` if a separate public trajectory product is
needed in addition to the saved centre record.

.. _define-the-polar-grid-geometry:

Define the polar grid geometry
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The product sets its physical radius and optional sampling. This fragment replaces
the preceding ``products`` mapping, using the instructional guide's centre/input:

.. code-block:: yaml

   products:
     polar:
       radius_km: 2
       radial_step_km: 1.5
       azimuth_count: 8
       processing:
         max_target_points: 2000000

- The last radius is exactly ``radius_km``. Its preceding interval can be shorter
  than ``radial_step_km``; use actual coordinates for derivatives.
- ``azimuth`` contains exactly ``N`` samples at :math:`2\pi j/N`, with
  :math:`j=0,\ldots,N-1`. There is no duplicate endpoint at :math:`2\pi`.
- ``azimuth_count`` is the sole angular control and must be at least 3.
  Omission resolves ``N = max(3, ceil(2*pi*radius_km/dr_km))``, targeting the
  resolved radial spacing at the outer ring. For ``N=8`` the step is 45 degrees.
- Omitted ``radial_step_km`` uses supported native spacing. Finer requested
  spacing fails; ``frameit validate`` reports the supported minimum for the
  selected inputs. Denser points do not add source resolution.
  Spacing uses the larger of the two horizontal-axis median distances, then
  the coarsest participating prepared grid/sample. The finer-spacing comparison
  permits only relative roundoff of :math:`10^{-12}`.
  ``shared_grid: true`` instead uses the coarsest participating native spacing
  when the step is omitted. Masks, vertical axes and time associations stay distinct.
- ``processing.max_target_points`` defaults to 2,000,000. The
  product of time count, radius count and angle count is checked before target
  coordinates are allocated. It bounds geometry points, not the memory of all
  variables and vertical levels. Increase it explicitly for a larger grid;
  the requested resolution is never silently reduced to satisfy the budget.

.. _recommendations-for-robust-usage:

Choose angular resolution for analysis
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

- Choose ``radial_step_km`` comparable to or coarser than the supported
  horizontal spacing of your input fields.
- Check ``max_azimuthal_spacing_m`` and the angular step against the scales
  and azimuthal modes you want to analyse. Fine target spacing does not create
  finer resolved source information. Resolving a band-limited mode
  :math:`m` needs at least :math:`N>2m`; unresolved higher modes can still alias
  into lower ones. Bilinear interpolation is not a specified antialiasing
  filter for coarse angular sampling.

.. _selecting-variables-to-project:
.. _polar-field-options:

Select fields and interpolation
-------------------------------

Without a product ``fields`` map, FrameIt uses source ``variables`` and
``derived`` selections. A ``fields`` map may instead list actual input field
names or defined derived-result aliases for each exact source name.
Directly selected input fields need not be repeated in ``variables``. Keep
required level selectors there, with qualified names for explicit vertical
groups. Unlisted fields/sources are excluded. Unknown references fail, and
required internal inputs need not be exported.

This fragment replaces the region/products blocks of the complete instructional
scalar request, asking for both products:

.. code-block:: yaml

   region:
     center: {latitude: -20, longitude: 60}
     width_km: {x: 4, y: 4}
   products:
     model_grid: true
     polar:
       radius_km: 2
       radial_step_km: 1.5
       azimuth_count: 8
       fields: {atmosphere: [instructional_scalar]}

Omitted ``products`` requests only model-grid output. An explicit empty mapping
is invalid. A centre provider alone requests neither a public track product nor
polar output.
The applicable source or vertical-group selector applies to both products'
actual representations; see :ref:`explicit-vertical-groups`.

Choose the interpolation separately for each field:

* ``bilinear`` is the default for numeric fields unless categorical metadata
  or an explicit choice requires nearest-neighbour sampling. It can smooth
  sharp gradients and does not conserve an area budget.
* ``nearest`` selects one native value (backend ``nearest_s2d``). Known
  categories use it automatically. Select it explicitly for unlabeled
  category codes that must not be blended. ``kind`` is optional.

Set per-field options under ``products.polar.field_options.<source>.<field>``.
For an input with a source named ``atmosphere`` and a category field
``surface_type``, place this fragment inside ``products.polar``:

.. code-block:: yaml

   fields: {atmosphere: [surface_type]}
   field_options:
     atmosphere:
       surface_type: {interpolation: nearest}

The same per-field mapping accepts the documented missing-data and sampling
options. Admitted base output fields also support explicit basis and compatible
unit options. These settings do not themselves request an export.
See the `field options reference
<../user_guide/configuration_file.html#interpolation-and-field-options>`_.
Conservative, patch and experimental vector-transport methods are not
choices in the public YAML interpolation schema.

.. _alignment-native-support-and-missing-data:

Alignment, native support and missing data
------------------------------------------

Each source uses its selected native sample clock and the declared region-centre
association. Different sources need not have identical timelines. Within a
sampling job, component/support fields must agree on their actual sample context.
Missing required centres or incompatible calendars fail under the selected policy,
not through silent nearest-time matching. See :doc:`../concepts/time_support`.

Source longitude/latitude are associated through named dimensions, not array shape.
Regional quadrilateral cells must be finite,
nondegenerate and consistently connected. Antimeridian coordinates are unwrapped
without reordering fields. NaN-padded model-domain edges are trimmed to the valid
rectangular footprint; missing coordinates inside that footprint are rejected,
not filled. Source and target latitude must be geographic latitude.

Model-grid output extent and polar input support are separate. Support is derived
from the polar target and needed native interpolation neighbours, not the exported
crop. The advanced ``products.polar.processing.source_halo_points`` adds native
support; its default is one. Insufficient configured support fails instead of
silently treating available neighbours as missing. At a true source boundary,
outside targets remain unmapped. The requested radius does not promise complete
source coverage; inspect the finite footprint and mapped fraction.

Choose a missing-data policy
~~~~~~~~~~~~~~~~~~~~~~~~~~~~

``strict`` is the default: every contributing source value must be finite.
``renormalize`` enables valid-weight interpolation when its support fraction
reaches ``min_valid_weight_fraction``. All-missing stencils and unmapped points
remain NaN. The threshold applies only to renormalization and must be greater
than zero and no greater than one. Nearest-neighbour sampling does not accept
partial-stencil renormalization.

This example sets product-wide policy and processing options inside an
existing ``products.polar`` mapping. Per-field overrides belong in
``field_options`` as described above:

.. code-block:: yaml

   missing_data_policy: renormalize
   min_valid_weight_fraction: 0.75
   processing:
     weight_zero_tolerance: 1.0e-14
     source_halo_points: 1

For nonnegative interpolation weights, let :math:`M_j` indicate finite source
data (1 if finite, otherwise 0), where :math:`W_{ij}` is the weight of source
point :math:`j` at target :math:`i`, and :math:`s_i=\sum_jW_{ij}`.
Valid-weight support is

.. math::

   c_i = \frac{\sum_j W_{ij}M_j}{s_i}, \qquad
   q_i^{\mathrm{renorm}} =
   \frac{\sum_j W_{ij}M_j q_j^{\mathrm{filled}}}{\sum_j W_{ij}M_j}.

Here :math:`q_j^{\mathrm{filled}}` equals the source value if finite and zero
otherwise. Zero filling occurs only inside the sparse multiply, followed by masking and
normalization; it never turns missing output into physical zero. This avoids
``0 * NaN`` poisoning exact-node samples. Weights at or below the absolute
zero-weight tolerance are removed before weighting and stencil checks; small
row-sum roundoff is normalized.

Speed samples each component with its declared policy, then takes magnitude.
Both must be valid; support is the minimum component fraction. Radial/tangential
methods instead use strict sampling and a joint finite U/V mask: holes in
different contributors both reduce joint support. They reject renormalization.
The low-level vector API uses its own declared joint-mask policy.

Support within ``2 * n * eps64`` of the threshold is accurately re-summed
(``math.fsum``), where ``n`` is the nonzero stencil size. The cutoff remains
``support >= threshold``: this is **not** acceptance slack. Complete stencils
have unit support; a threshold of one requires every contributor. Genuine
below-threshold support is rejected regardless of chunk/accumulation order.

These fractions describe **interpolation-weight support**, not area coverage or
conservation. Negative-weight/high-order methods need a different support
definition. The method is set before sampling: failure of bilinear
interpolation does not trigger a nearest-neighbour fallback.
Nearest sampling is restricted to the ESMF spherical source-cell footprint,
using an additional geometry-only bilinear weight build, not a planar
longitude/latitude polygon test. This adds geometry work, not scalar payload reads.
The sparse linear-map interpretation follows `Ullrich and Taylor (2015)
<https://doi.org/10.1175/MWR-D-14-00343.1>`_, Section 2a.

.. _explicit-polar-wind-methods:

Derived wind components
-----------------------

Select native wind components as fields to keep their stored basis and units
by default.
Use source ``derived`` to request a result with explicit ``u``/``v`` source
references and a user-chosen output alias:

* ``wind_speed``: magnitude of the interpolated, collocated eastward/northward
  components, not an interpolation of native scalar speed.
* ``radial_wind``: component positive **outward** from the centre.
* ``tangential_wind``: component positive **clockwise in both hemispheres**.
  It is not automatically cyclonic.

Derived wind methods load their required components internally and normalize
velocity units to m/s. Selecting U/V alone does not calculate these results;
selecting one result does not export its sibling or internal-only inputs.
See :doc:`../task_guides/scalars_and_vectors` for base-component declarations.

The public radial/tangential binding is **experimental**, polar-only, and
supports atmospheric AROME GRIB/NetCDF or Meso-NH NetCDF, not FA or ocean
currents. With both model-grid and polar products, explicitly filter the
model-grid fields; ``model_grid: true`` would include all declared derived
results, including these polar-only aliases. For example, add these settings
to a complete atmospheric request with an identified wind pair and centre:

.. code-block:: yaml

   sources:
     atmosphere:
       derived:
         vrad:
           method: radial_wind
           inputs: {u: u10, v: v10}
   products:
     model_grid:
       fields: {atmosphere: [u10, v10]}
     polar:
       radius_km: 100  # Example; choose a radius for your data
       fields: {atmosphere: [vrad]}

Use your actual component names and source. ``vrad`` and ``vtan`` are example
aliases, not reserved names. See the `derived-field configuration
<../user_guide/configuration_file.html#transforms-and-derived-fields>`_.

Radial/tangential inputs cannot be categorical and require compatible velocity
units, time support, levels, basis and rotation metadata. Preparation collocates admitted
native grids, converts to m s-1 and rotates to physical east/north. Both inputs
must then share the same grid, interpolation and sampling settings. A single
paired stencil uses the joint finite U/V mask before the retained dot-product
operation. Only strict missing-data policy is admitted; no fallback or motion
subtraction is applied.
Set the relevant per-field preparation and interpolation options on the two
inputs, not on the result alias.

The radial and tangential components are derived from the **local terminal-forward bearing**
``radial_bearing`` (denoted :math:`\alpha` below), not from the launch
azimuth :math:`\theta`. These angles generally differ on a curved Earth:

.. math::

   v_\mathrm{rad} = u \sin\alpha + v \cos\alpha

   v_\mathrm{tan} = u \cos\alpha - v \sin\alpha

Here :math:`u,v` are the prepared eastward and northward components at the
polar point. At zero radius the direction is undefined: both requested components and
``radial_bearing`` are NaN. Component status is 4, validity and ring eligibility
are zero; joint support and geometric mapping evidence are retained separately.
Scalar values and horizontal speed can remain valid. Missing or misaligned
positive-radius bearing fails rather than using launch angle.

Results record ``wind_reference_frame="earth"``,
``vector_basis="terminal_forward_geodesic"``,
``origin_policy="undefined_at_zero_radius"`` and
``polar_support_definition="joint_finite_component_stencil"``.
They have outward/clockwise long names, not eastward/northward standard names.
``frameit_method_maturity="experimental_public_binding"`` marks the method's
qualification status, not stable scientific approval.

Preparation and the independent vertical W interface/mass choice are
explained in :ref:`wind-grid-contract`.

Wind reference frame
~~~~~~~~~~~~~~~~~~~~

Polar positions are centred on the requested location. Prepared eastward/
northward winds remain **Earth-relative**; native component exports retain their
recorded basis. Neither sampling on a moving grid nor expressing the wind in
radial/tangential directions subtracts storm translation. See
:doc:`../concepts/sampling_and_frames` for the distinction between directions
and velocity relative to the moving event. For pair-specific frame validation and
declared rotation methods, see :doc:`/user_guide/configuration_file`; source
references are in :doc:`/user_guide/input_files`. A declaration must agree with
available GRIB component flags and CF metadata; no silent frame/method fallback
is permitted. See :ref:`wind-preparation-method` for numerical conventions and
qualification limits.

Output structure
----------------

Each requested source/product writes one dataset. Polar products contain:

- Dimensions: ``time``, ``radius``, ``azimuth`` (plus each field's own
  vertical/member dimensions).
- Coordinates:

  - ``radius``: physical radius in kilometres.
  - ``azimuth``: launch azimuth in radians, clockwise from north.
  - ``azimuth_degrees``: launch azimuth in degrees.
  - ``radial_bearing(time, radius, azimuth)``: terminal-forward geodesic
    bearing in radians clockwise from local north, undefined at zero radius.
  - ``longitude`` and ``latitude``: geographical target positions
    (time-dependent for moving centres).
  - ``center_longitude``, ``center_latitude`` and ``center_time``: continuous
    centre positions and associated centre times.
  - ``radial_spacing_km(radius)``: distance to the next radius, NaN at the
    last radius.
  - ``max_azimuthal_spacing_m(time, radius)``: maximum geodesic distance between
    cyclic neighbouring samples. This is a point-to-point distance, not a
    circumference arc length or an estimate of source resolution.

The polar origin uses the continuous geographical centre, not the native
extraction indices. ``time`` retains the selected native sample clock.
Metadata includes:

- Per-field ``polar_interpolation``, coverage policy and threshold for scalar/
  native component fields; JSON ``polar_component_options`` for derived winds.
- Actual preparation, selected source/centre times and native support in provenance.
- ``n_theta``, ``theta_closed=False``, ``theta_topology="uniform_periodic"``,
  requested/effective sampling settings and ``radial_spacing_uniform``.

Units and valid vertical auxiliaries/bounds survive source selection and export.
Horizontally varying scientific coordinates are sampled rather than copied
from the original grid. Source grid mappings, horizontal bounds/cell measures
and obsolete encodings are removed from point values. Source CRS information
is recorded as provenance. Output attributes distinguish the WGS84 target
geodesics from ESMF's spherical interpolation geometry and record target
ellipsoid parameters.

Integer continuous bilinear inputs use floating evaluation to retain fractions;
native exports are unchanged. See :ref:`polar-numeric-types` for dtype provenance
and floating-point limits, and :ref:`simu-polar-group-nc` for the file contract.

.. _coverage-and-validity-outputs:

Coverage and validity outputs
-----------------------------

Read these additional data variables with the physical field. They carry
``frameit_role="interpolation_quality"``:

- ``<field>_geometry_mapped(time, radius, azimuth)``: this field's geometric
  mapping indicator.
- ``geometry_mapped``: intersection of all selected field geometry indicators,
  not a shared source mask or proof of valid contributors.
- ``<field>_support_fraction``: valid-weight support, including the field's
  time and vertical dimensions.
- ``<field>_interpolation_status`` and ``<field>_valid``: validity reason and
  valid-value indicator on the same dimensions as the physical field.
- ``<field>_ring_coverage``: fraction of valid launch-angle samples at each
  time, level and radius.
- ``<field>_full_ring_valid``: complete-ring mean/Fourier eligibility.

Status values are encoded with CF ``flag_values`` and ``flag_meanings``:

.. list-table:: Interpolation status
   :header-rows: 1

   * - Value
     - Meaning
   * - 0
     - Valid value
   * - 1
     - Unmapped geometry
   * - 2
     - Missing contributing source data
   * - 3
     - Insufficient valid-weight support for renormalization
   * - 4
     - Undefined radial/tangential component at zero radius

Status 4 marks requested radial/tangential results at the origin; scalar speed
can remain valid at zero radius. Per-field geometry flags remain available
when invalidity causes overlap. Speed requires both sampled components;
internal component fields and their quality arrays are not exported unless
requested separately.

Use :ref:`polar-coverage-check` for a worked example of missing support and
valid category zeroes.

Azimuthal analysis
------------------

Check ``<field>_full_ring_valid`` before calculating a complete-ring mean
or Fourier coefficient. The public angular axis contains each direction
once, with no duplicate endpoint. FrameIt's helpers validate uniform,
endpoint-exclusive rings, preserve named vertical/time dimensions and
invalidate rings containing missing or infinite field values:

.. code-block:: python

   from frameit.processing.polar import azimuthal_mean, periodic_fourier_coefficients

   field = polar_dataset["instructional_scalar"]
   radial_profile = azimuthal_mean(field, theta_dim="azimuth")
   coefficients = periodic_fourier_coefficients(field, theta_dim="azimuth")
   wave_one = coefficients.sel(azimuthal_wavenumber=1)

For an explicitly permitted valid-sector mean, request a lower coverage
threshold and retain its coverage/eligibility outputs:

.. code-block:: python

   from frameit.processing.polar import coverage_aware_azimuthal_mean

   partial = coverage_aware_azimuthal_mean(
       field, theta_dim="azimuth", minimum_coverage=0.75)
   profile = partial["azimuthal_mean"]
   coverage = partial["ring_coverage"]

The default threshold is 1.0 (complete rings). Partial means do not reconstruct
unobserved sectors and can be biased relative to full-ring means. A retained
positive half of a cosine ring, for example, averages near :math:`2/\pi`, not
zero. Ordinary Fourier analysis still requires complete rings.
`Fischer et al. (2022) <https://doi.org/10.1175/MWR-D-21-0223.1>`_, Section 3b,
provides an example of explicit coverage screening; its study-specific
50-percent criterion is not adopted as a universal threshold here.

The mean is an average over **launch angle**. On an ellipsoid it is not exactly
a circumference-weighted mean, and it is not an area-weighted annulus mean.
Fourier coefficients use the clockwise-from-north convention:

.. math::

   c_m = \frac{1}{N}\sum_{j=0}^{N-1}q(\theta_j)e^{-im\theta_j}.

For :math:`A\cos[m(\theta-\theta_0)]`, a positive non-Nyquist coefficient is
:math:`c_m=(A/2)e^{-im\theta_0}`. Its cosine amplitude is :math:`2|c_m|` and
its peak direction is :math:`-\arg(c_m)/m` modulo :math:`2\pi/m`. DC and the
even-grid Nyquist coefficient are not doubled; vanishing coefficients have no
meaningful phase. Both positive and negative integer modes are returned.
Dask fields require a single angular chunk (``field.chunk({"azimuth": -1})``)
for Fourier analysis. Irregular directions supplied to ``PolarLonLatGrid``
are labelled ``directional_samples`` and rejected by these ordinary ring
diagnostics. Missing sectors are not zero-filled or silently partially averaged.

Numerical verification
----------------------

Independent numerical checks cover cardinal signs, joint masks, endpoint bearings
in both hemispheres/across the dateline, fixed/moving centres, unit/rotation
preparation and ordinary NetCDF/Zarr reopening. Cardinal dot products use a
binary64 absolute tolerance of 1e-12 m/s; compact synthetic readbacks use
2e-10 m/s. Neither is a real-producer accuracy estimate.

Geometry checks include Karney's published example and source-refined analytical
vortex sampling. The geometry follows `Karney (2013)
<https://doi.org/10.1007/s00190-012-0578-z>`_; the emphasis on radial-wind
contamination and centre sensitivity follows `Ryglicki and Hodyss (2016)
<https://doi.org/10.1175/JAMC-D-15-0125.1>`_ and `Zhao et al. (2019)
<https://doi.org/10.3390/atmos10060300>`_. See :doc:`scientific_qualification`
for the analytical definitions, experimental parameters and acceptance thresholds.

The references above and :ref:`wind-preparation-method` describe the retained
geometry/preparation conventions. Publication and community-use evidence for
stable promotion of this public binding remain unresolved; passing numerical
tests is not scientific sign-off or validation for every dataset or regime.

.. _known-limitations-and-caveats:

Known limitations
-----------------

Interpolation and physical interpretation
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

- Bilinear interpolation can smooth sharp gradients and does not conserve
  an area budget.
- Targets outside supported source geometry are NaN (unmapped points).
- Close to the centre, azimuthal samples may be much denser than the effective
  source spacing.

Grid geometry constraints
~~~~~~~~~~~~~~~~~~~~~~~~~

- ``products.polar.radius_km`` sets the target extent independently of a model-grid
  crop. Actual source coverage and interpolation support still limit valid values.
- WGS84 geodesics define geographic sample locations; the polar product is not
  a conformal map projection.

Performance
-----------

Start with default chunks/cache limits; tune only after measuring a representative
selection. Weight plans can be shared only for identical source/target geometry,
ordering, method, Earth model, numerical options and backend versions.
A fixed centre or equal array shape is insufficient.

Plans retain read-only geometry/weights, not field arrays or finite-data masks.
Each application recomputes field-specific support. An optional static binary
mask in the Python plan API excludes whole stencils and belongs to the geometry
signature.

.. code-block:: yaml

   processing:
     plan_cache: {entries: 8, max_bytes: 134217728}
     chunks: {radius: 32, azimuth: -1, time: 1}
     profile: false

This fragment belongs inside ``products.polar``. The default cache holds at most
eight plans and an estimated 128 MiB of
geometry/weight arrays. Oversized plans are applied without retention. Setting
either limit to zero disables plan retention and provides an
uncached baseline. Normalized source coordinates have a separate cache of
eight entries/8 MiB. Keep source files and lazy geometry unchanged throughout
execution.

These limits bound cache-owned arrays, not total process memory: field outputs,
native backend allocations and pending Dask graphs can retain additional
references. Eviction never invalidates a previously returned lazy result.
There is no automatic disk-weight persistence or shape-derived filename reuse.

Dask field data remain lazy. Backend output blocks default to at most 32
radial rings with the complete angular axis, avoiding tiny LocStream chunks
inferred from the source's horizontal layout. ``products.polar.processing.chunks`` can
override ``radius``, ``azimuth`` and relevant leading dimensions such as ``time``,
``level`` or ``height_above_ground``. Use inventory-qualified names when axes
collide; see :ref:`model-grid-coordinate-names`. Sizes are positive integers or
-1 for a whole axis. A key must match a requested product, not every source.
Unknown dimensions fail clearly. NumPy inputs stay eager.
An explicit angular split still needs consolidation before ordinary Fourier
analysis. Output chunking changes storage/computation layout, not the operator.
These blocks bound interpolation output work as well as final Dask chunks.
Each task uses one cropped horizontal source plane per leading-dimension chunk,
not all times/levels. Unselected target chunks are not multiplied.

The projection report includes cache builds, hits, evictions, retained-array
estimates and geometry signatures. In YAML runs,
``products.polar.processing.profile: true`` also records cache-operation timings,
unique Dask task count and the process-lifetime RSS high-water mark. With false,
optional measurements are unmeasured, not zero; cache activity counters remain.
Reused caches distinguish timed calls from earlier unmeasured calls.

Timings cover eager work or Dask graph construction, not later lazy
materialization or export. Graph inspection does not compute physical fields.
RSS includes previous imports/loading, not an incremental interpolation-only
memory measure. Direct low-level cache calls retain timing by default.

Advanced Python API
~~~~~~~~~~~~~~~~~~~

The low-level numerical APIs use ``rr``, ``theta`` and ``theta_deg``.
Public product dimensions and chunk keys are ``radius`` and ``azimuth``.

``finalize_polar_output(dataset)`` verifies a closed file's duplicate column
before removing it. An inconsistent endpoint raises an error. A nonuniform
angular grid remains directional sampling after endpoint removal and needs
resampling before ordinary Fourier analysis. The helper uses its retained
``theta`` naming; it is not needed to open a public endpoint-exclusive product.

For callers reusing a cache across repeated invocations:

.. code-block:: python

   from frameit.processing.polar import PolarRegridPlanCache
   from frameit.processing.polar.polar_proj import polar_project

   cache = PolarRegridPlanCache(maxsize=8, max_bytes=128 * 1024**2)
   output, report = polar_project(source_groups, conf=conf, track=track, plan_cache=cache)

Reproducible computation benchmark
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Run cached and uncached workflows in fresh workers:

.. code-block:: bash

   python -m frameit.testing.polar_benchmark --output ./runs/polar-benchmark --repeats 2

Use a fresh/empty output directory. ``--data-root`` selects model inputs;
repeat ``--case`` to restrict workloads. The report separates input loading,
computation, weight building/application and export. Fresh workers isolate RSS
high-water marks; ``benchmark.json`` records versions, parameters and comparison
with uncached physical/quality outputs. Results apply to the measured workload,
not a universal speedup.
If the benchmark stops with an error, see :doc:`../troubleshooting`.

Software dependencies
---------------------

Polar sampling requires **xESMF** and its backend dependencies (ESMF/esmpy).
Use the :doc:`reference environment <../getting_started/installation>`.

Troubleshooting
---------------

- **No output produced**

  - Check that ``products.polar`` requests the intended declared fields/sources.
  - Inspect the product filter, centre coverage and run's actual publication status.

- **Many NaNs on the polar grid**

  - Inspect geometry mapping, contributing-data support and the field's status flags.
  - Check the requested radius against the actual source coverage and required halo.
    Enlarging only a model-grid export does not change polar support.
  - See :ref:`coverage-and-validity-outputs` for the flag definitions.

- **The requested target spacing or count fails validation**

  - Use :ref:`e1601` for unsupported spacing and :ref:`e1604` for the target
    point budget.

- **ImportError for xESMF**

  - Confirm xESMF and its backend are installed in the active environment used to run FrameIt.


For a runnable analytical example and standalone output plot, see
:doc:`../task_guides/polar_sampling`.
