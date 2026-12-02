Coupled atmosphere and surface sampling
=======================================

Start with the :ref:`named-source request <fa-named-source-request>`. Atmospheric AROME
GRIB/NetCDF or admitted FA and dense AROME-47/SURFEX-8.1 FA can share geographical
centres while retaining separate grids, clocks, masks, quantities and vertical axes.
Each source must meet its own :ref:`adapter limits <current-operation-matrix>`.

Inspect each source and confirm its field units and time meaning. For a supported
tangent-Lambert source with a different Earth radius from the default, use
:ref:`fa-grid-zones`. Choose native extraction or the optional common polar
target below. The :doc:`coupled-input tutorial <../task_guides/coupled_inputs>`
illustrates centre settings with analytical atmosphere/ocean inputs.

Independent native sources and exact times
------------------------------------------

``region.center``, ``region.track`` or ``region.tracker`` supplies continuous
centres. Each source maps them onto its own footprint; equal shapes are not grid
identity. A centre outside a required source fails, with no edge substitution.
Model-grid crops can retain NaN padding beyond the source. Continuous centres,
snapped native points and vector bases remain distinct.

``region.sources_coupling_time_association`` defaults to ``exact``: selected native
source clocks may differ, but each required sample needs a centre. Explicit
``common`` keeps only shared timestamps for the operation needing association.
It records exclusions in ``time_alignment`` and fails if none remain
(:ref:`W1401 <w1401>`, :ref:`E1404 <e1404>`). The narrow
AROME/NEMO NetCDF ``preceding_hour`` method does not admit FA histories.
Conflicting source cycles, ambiguous clocks or inconsistent SURFEX state/header
validity fail rather than being repaired by nearest-time matching. There is no
silent temporal interpolation, missing-to-zero fill or interval conversion.
See :ref:`choose-a-coupled-policy`.

.. _fa-common-polar-target:

Select a common polar target
----------------------------

Starting with the complete ``atmosphere``/``surface`` example, add the
``region`` and ``products`` settings below and replace ``output.directory``.
Adapt the illustrative centre and radius to your inputs.
An explicit ``products`` mapping replaces the default model-grid request;
this example requests only the two polar fields:

.. code-block:: yaml

   region:
     center: {latitude: -20, longitude: 60}
   products:
     polar:
       radius_km: 4
       shared_grid: true
       azimuth_count: 72
       fields:
         atmosphere: [prmsl]
         surface: [SFX.T2M]
   output:
     directory: ./results/coupled-surface-polar

To also retain native model-grid fields, include ``model_grid: true`` in this
same ``products`` mapping. Supply ``region.width_km: {x: ..., y: ...}`` with
both positive widths if those fields should be cropped. Polar-only requests
need no model-grid widths. Use ``region.track.file`` instead of the fixed
centre if you have a trajectory covering the required times.

``shared_grid`` defaults to false, retaining source-specific target resolution.
Only sources requested by the polar product participate. The centre provider
does not have to export fields. With no polar product, target arrays and the
interpolation dependency are not required.

The target uses the region's continuous centres and the product's radius/angular
controls. An explicit radial step cannot be finer than any participating native
grid. Omission resolves the **coarsest participating native spacing** and records
that evidence. Source methods, support thresholds, masks, units, vertical axes
and time associations remain distinct; shared coordinates do not harmonize physics.

Validation checks source meaning/geometry and each source's full-time target budget
before constructing targets or reading payloads. Invalid grids, finer-than-native
requested spacing and budget excess fail.

For a separate budget example, consider a compact 1-km/3-km pair with two
common times, a 4-km outer radius and 9 azimuths. The default shared step is
3 km and radii are 0/3/4 km. That gives ``2 * 3 * 9 = 54`` target points per
source: ``products.polar.processing.max_target_points: 60`` fits, while 53
does not. These counts do not measure full-native decode size, peak memory
or physical-resolution accuracy.

A supplied moving track sets each source's continuous centre at every associated
time; snapped extraction cells do not replace it.

Save the adapted request as ``frameit.yaml``. Validate and check the planned
products, target spacing and association before execution:

.. code-block:: bash

   frameit validate frameit.yaml --cli

Run the request in a fresh output directory and check completion:

.. code-block:: bash

   frameit run frameit.yaml
   frameit status ./results/coupled-surface-polar

Verify coordinates, keep separate products
--------------------------------------------

Target verification checks actual radius/azimuth/geographic coordinates against
the associated continuous centre before publication. Sharing a horizontal target
does not merge or relabel native source clocks. A target signature describes
coordinates and Earth-model assumptions, not source-data identity, physical
equivalence, conservation, equal masks or bitwise field identity.

Effective settings/provenance record axes/counts, source spacing, participants,
requested sampling and target verification. Source IDs
``atmosphere`` and ``surface`` with run name ``coupled-surface`` produce the
following files in the example's run directory:

.. code-block:: text

   products/coupled-surface.atmosphere.polar.nc
   products/coupled-surface.surface.polar.nc

Each requested source/product has one dataset; read each field's own dimensions
and coordinates. Unsupported combinations of native grids still fail.
Any additionally requested model-grid products retain their own native or
transformed representations.

Numeric polar fields default to bilinear point interpolation,
without an area-budget conservation guarantee or automatic experimental-method
switch. Proven categorical fields select nearest-neighbour; the public override
is ``interpolation: nearest``, not the backend name ``nearest_s2d``.
The FA input declaration still requires ``kind``; polar does not require it for
the GRIB fields. Source support labels, masks, IEEE NaNs,
extension zones and valid zeroes must not be equated or silently filled.
See :ref:`output-status-and-readers` for ordinary readers and completion checks.

Quantities, units and temporal meaning
--------------------------------------

Check quantity, units and time support before comparing sources. These examples
explain distinctions, not an automatic preset or a release-qualified catalogue.
Native names and library tables alone do not establish physical meaning.

.. list-table:: Atmospheric/surface field distinctions
   :header-rows: 1
   :widths: 29 30 41

   * - Quantity / example identity
     - Units and support to verify
     - Interpretation rule
   * - MSLP: GRIB ``prmsl`` / ``meanSea``
     - Pa, instantaneous valid time.
     - MSLP is not surface pressure; do not substitute one for the other.
   * - Near-surface winds: GRIB ``10u``/``10v`` at 10 m
     - m s-1; component-direction metadata.
     - Preserve/check eastward/northward component directions, sampling and pairing,
       not short names alone.
   * - Pressure-level ``u``, ``v``, ``t``, ``r``, ``z``
     - U/V: m s-1; temperature: K; RH: %; geopotential: m2 s-2.
       Verify pressure labels and instantaneous support.
     - Pressure labels use their actual coordinate units; RH is not specific
       humidity and geopotential is not geometric height.
   * - GRIB ``2t``/``2r`` at 2 m
     - K / %, instantaneous.
     - Near-surface temperature/RH metadata does not supply a missing SFX unit definition.
   * - ``SFX.SST``, ``SFX.T2M``, ``SFX.HU2M``, ``SFX.TSRAD``
     - Producer-defined units, support and encoding.
     - Declare verified physical meaning. A humidity name does not establish
       specific-humidity identity; SEA/FULL labels do not establish masks or units.
       Check packing-120 scaling separately; see :ref:`fa-scaling`.
   * - Native layer/patch states ``SFX.TG1P1`` / ``SFX.WG1P1``
     - Individual dense records, native support labels and encoding.
     - Keep the exact native IDs. No depth, patch/tile axis, fraction or average
       follows from the names or support label.
   * - ``slhf``, ``sshf``, ``ssrd``, ``strd``
     - For accumulated energy: J m-2, source interval/reset and sign.
     - Energy is not instantaneous W m-2 flux. Preserve source sign/bounds;
       no automatic rate, deaccumulation or sign reversal.
   * - GRIB ``tirf`` (time integral of rain flux)
     - kg m-2, accumulation interval and reset convention.
     - Rain amount is not a rate; interval/reset evidence is required for conversions.
   * - Turbulent stresses ``iews`` / ``inss``
     - N m-2; verify time support and signs.
     - If instantaneous labels conflict with accumulated temporal metadata,
       resolve the contradiction with the producer; do not guess.

Dense SURFEX scope and remaining limits
---------------------------------------

The supported dense branch uses complete AROME-47/SURFEX-8.1 source/directory facts,
``SFX.PACK=0``, ``X1``, ``DIM1=storage X*Y`` and ``DIM2=-1``. IMAX/JMAX and DIM_FULL
describe CI, which need not equal complete storage. Layout PACK and native FA
codec packing are distinct. Dense directories do not establish native scaling.
Categorical codes keep their declared units/kind and float64 decoded representation;
missing values and real zeroes remain distinct.

No sparse support map is guessed. Individually selected layer/patch records remain
2-D; no soil-depth, layer/tile or atmospheric axis is inferred. X0/X2 and physical
N1/L1/C1 arrays remain blocked: C1 is a native character-array type. Incomplete
NAME/TYPE/MASK/SIZE/dimension/source records are reported as missing; any
surviving ``SFX.*`` namespace requires the source and directory checks.
Public inspection rejects unsupported releases and packed layouts
(:ref:`E1205 <e1205>`). For other blocked records in a supported inventory,
check ``eligibility``; see :ref:`fa-descriptor-lookup` and
:ref:`fa-structural-metadata`.

Shared coordinates are checked exactly; compact constant-scalar checks use an
absolute ``1e-9`` interpolation bound. These numerical checks do not validate real
producer fields.

Packed layouts require release-specific maps/order/coverage and trusted
scatter-gather references; scientific layer/tile axes require original indices,
bounds/fractions/masks. See :doc:`fa_baseline` for the remaining evidence and
:doc:`ocean_netcdf` for the separate NEMO/CROCO grid and quantity conventions.
