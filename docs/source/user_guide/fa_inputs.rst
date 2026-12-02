Native FA and coupled sources
========================================

Check :ref:`current-operation-matrix` for the supported layouts and operations.
Both FA profiles use ``model: arome`` and ``format: fa``:

* ``profile: arome_history``: supported instantaneous atmospheric gridpoint
  records, including :ref:`explicit native cubes <fa-cube-associations>`.
* ``profile: surfex_history``: supported dense AROME-47/SURFEX-8.1 histories
  with instantaneous fields.

The EPyGrAM 2.1.0 reader is included in the reference environment; see
:doc:`fa_environment` for setup or worker failures.

.. _fa-inspect-first:

Inspect first
-------------

Start with one file. Save this inspection-only request as ``frameit.yaml``
and replace the input path:

.. code-block:: yaml

   schema_version: 3
   sources:
     atmosphere:
       model: arome
       format: fa
       profile: arome_history
       files: ./data/history.fa

For a surface file, use ``profile: surfex_history`` and its actual path.
The source name is your choice; ``variables`` can remain absent until you
have identified the fields.

.. code-block:: bash

   frameit inspect frameit.yaml --json

Read each native record's ``native_descriptor`` under
``data.plan.sources.<id>.fields`` and ``record_inventory``. Check
``native_id``, representation, sampling and ``eligibility.decode``. Use
:ref:`fa-descriptor-lookup` to interpret the evidence. Without ``--json``,
the terminal explorer reads one sample per source.

Inspection can report records with blocked physical decoding. Unsupported
source layouts, such as an unmatched SURFEX release or nonzero ``SFX.PACK``,
can stop public inspection with :ref:`E1205 <e1205>`. Selected native errors
such as -91 still block physical decoding.

Complete the request using producer evidence:

* Select individual horizontal records with ``variables.2d``, or define
  :ref:`native_cubes <fa-cube-associations>` for atmospheric levels.
* Supply the required :ref:`field declarations <fa-field-declarations>`:
  stored decoded units, continuous/categorical kind and instantaneous
  temporal meaning. Inspection does not establish these from record names.
* Check :ref:`fa-grid-zones` for retained domain and Earth radius. See
  :ref:`fa-scaling` for the checks applied when physical values are decoded.

Set ``format: fa`` inside each FA source, including a single-source request.
Do not put atmospheric and SURFEX companion files into an undifferentiated FA
inventory: they are complementary streams, not duplicate observations.

.. _fa-named-source-request:

Named-source configuration
--------------------------

This complete request copies mean sea-level pressure and one declared SURFEX
quantity on their native grids. Save your adapted request as ``frameit.yaml``.
For a single input stream, retain only its source block and the fields and
declarations you verified. Paths and field meanings below are illustrative.
The radius below repeats the documented default for supported tangent Lambert
FA. Declare a different radius only from producer evidence:

.. code-block:: yaml

   schema_version: 3
   run:
     name: coupled-surface
   sources:
     atmosphere:
       model: arome
       format: grib
       files: ./data/atmosphere/*.grib
       variables:
         2d: [prmsl]
     surface:
       model: arome
       format: fa
       profile: surfex_history
       files: ./data/historic.surfex*.fa
       variables:
         2d: [SFX.T2M]
       field_metadata:
         SFX.T2M:
           units: K
           kind: continuous
           temporal_kind: instantaneous
       fa:
         subdomain: CI
         earth_radius_m: 6371229
   output:
     directory: ./results/coupled-surface

Keep files, selections, declarations and ``reader`` settings inside their source.
``profile`` and ``native_cubes`` sit beside ``model``/``format``; FA-only options
sit under ``fa``. Both profiles use ``model: arome``. Profile and native evidence
distinguish atmosphere from surface; other producers remain unsupported.

Omitted ``region`` and ``products`` copy full native model-grid fields without
tracking or polar processing. To crop, supply a centre provider and both
positive full widths under ``region``. For example, adapt these values to
your domain:

.. code-block:: yaml

   region:
     center: {latitude: -20, longitude: 60}
     width_km: {x: 40, y: 40}

Alternatively, use ``region.track.file`` instead of ``center``. Calculated
tracking needs a qualified atmospheric GRIB/NetCDF source. FA-driven tracking
is unsupported. See :ref:`config-regions` for region settings and
:ref:`fa-common-polar-target` to add a shared polar product.

After completing the source declarations and choosing any region and products,
check the request against the input metadata:

.. code-block:: bash

   frameit validate frameit.yaml --cli

Resolve errors and review warnings and deferred checks before execution:

.. code-block:: bash

   frameit run frameit.yaml
   frameit status ./results/coupled-surface

Replace the status path if you chose a different ``output.directory``.
Check :ref:`output-status-and-readers` before opening the data.

.. _time-choice-common-or-strict:

Source times and centre coverage
--------------------------------

Each source keeps its own selected clock. Independent extraction does not
require an intersection or an atmospheric reference source.
``region.sources_coupling_time_association`` governs operations needing centres:
the default ``exact`` requires a centre at each selected source sample, while
``common`` keeps only shared timestamps for that operation, reports excluded
records and fails if none remain. Check ``time_alignment`` in status or
provenance (:ref:`W1401 <w1401>`, :ref:`E1404 <e1404>`). Extra track times do
not create source samples.

``preceding_hour`` is restricted to the
:ref:`AROME/NEMO NetCDF contract <ocean-preceding-hour>`, not FA.
No policy interpolates centres, fills fields, deaccumulates energy or changes
interval meaning. Invalid/ambiguous clocks fail. Association exclusions and
tracker incompleteness are separate facts in provenance/status.

Grids, centres and products
---------------------------

Fixed positions, a supplied trajectory or a calculated atmospheric track provide
geographical centres. Each required source maps them onto its own static regional
grid using the documented geometric lookup.
Atmospheric ``cx``/``cy`` indices are never reused on another grid. A centre
outside a required secondary footprint fails: no edge-point substitution or
spatial time skipping. Boxes partly outside a grid keep existing NaN padding.

For the unmodified example above, the run root contains these source-qualified
native products:

.. code-block:: text

   results/coupled-surface/products/coupled-surface.atmosphere.model_grid.nc
   results/coupled-surface/products/coupled-surface.surface.model_grid.nc

No trajectory is requested by this example. Select ``products.track`` explicitly
when using a centre provider and needing its reusable NetCDF trajectory.
Inspect each product's coordinates and provenance. FA fields retain source
indices and masks; rotation, speed and polar sampling need explicit supported
operations. See :ref:`fa-scaling` for the distinction between physical support
labels, undefined samples, extension zones and valid zeroes.

.. _fa-field-declarations:

FA definitions, domain and limits
----------------------------------------

Use ``variables.2d`` for individual records, including layer/patch/tile names.
They remain separate 2-D records, not inferred vertical axes or averages.
``surfex_history`` requires dense ``SFX.PACK=0`` horizontal ``X1`` entries matching
the full storage grid; support labels do not determine physical meaning.

The SURFEX profile requires the native source tags
``PROGRAM=AROME, VERSION=8, BUG=1, MASDEV=47, BUGFIX=0``, a complete FBUF
directory (see :ref:`fa-structural-metadata`), matching CI dimensions and a
matching DTCUR/header state clock. Public inspection rejects unmatched
releases and nonzero PACK layouts; backend header access does not establish
their eligibility. See :ref:`E1205 <e1205>`.

Optionally assert exact ``PROGRAM``, ``VERSION``, ``BUG``, ``MASDEV`` and ``BUGFIX``
under ``fa.expected_source`` (default ``{}``). Missing/unequal native values fail
even at inventory. Assertions neither supply producer identity nor override facts.
Precedence is native facts, release-matched conventions, then user completion of
unresolved meaning. There is no automatic name-based physical catalogue.

For atmospheric cubes, declare exact records, mass/full or interface labels and
centre sampling under ``native_cubes``. Original IDs/indices and distinct native
A/B/reference-pressure metadata survive selection; no pressure, height or full-level
mean is inferred. See :doc:`fa_atmosphere` for the association and wind requirements.

Each selected physical record or logical cube needs source ``field_metadata``:

* ``units``: actual decoded source units, not a requested conversion;
* ``kind``: ``continuous`` or ``categorical``;
* ``temporal_kind: instantaneous``: the only supported temporal meaning;
* optional descriptive ``long_name`` and correct ``standard_name``;
* optional ``allow_unscaled: true``: explicit permission for an unverified identity
  fallback when a native scaling warning cannot be resolved. Default
  false: uncertainty discovered during decoding fails the operation.

Packing-120 GRIB2 records use observed centre-85 local-section-1 scaling
factors. Check the :ref:`decode-time scaling states <fa-scaling>` if the reader
reports an unknown-parameter or missing-factor warning.

Accumulated/averaged fields, spectral transforms, packed support-map reconstruction,
unqualified physical typed arrays and inferred layer/tile axes are unsupported.
File-level time markers do not establish field intervals. Selected -91/-93/-94
errors need producer/upstream evidence, not relabelling or another transform library.
See :doc:`fa_baseline` for all excluded layouts and operations.

Use the :ref:`supported grid and zone settings <fa-grid-zones>` for modern
regular lon/lat or spherical tangent Lambert, the default radius and header checks.

Installation and native isolation
----------------------------------------

FA reads run in isolated processes using the active Python by default. Set
``sources.<id>.reader.python_executable`` only to select another coherent
runtime containing FrameIt and the FA stack. See :doc:`fa_environment` for
installation, the child-only definition-table policy and troubleshooting.
NetCDF/GRIB processing does not require the FA package.

Source ``reader.max_points`` defaults to 20,000,000 stored points and
``reader.timeout_seconds`` to 120 seconds per transaction. Raise budgets explicitly after
inspection. Decoding can require a full horizontal record even for a tiny crop,
plus coordinate/temporary arrays. Laziness avoids unselected records/times but
does not provide NetCDF-style subrecord I/O.
Malformed/partial transfers fail with source/field context. Point budgets are not
RSS quotas: library workspaces, coordinates and transfer copies add memory.
Preflight does not measure decode throughput or peak RSS.

Provenance and failure
----------------------

Read ``run-provenance.yaml`` and ``logs/fa-decoder-*.jsonl`` for per-file
descriptors, geometry, declarations and actual decode observations. See
:ref:`fa-recorded-provenance` for the exact fields, representative snapshots
and requested versus actual backend versions.

A required decode/export failure prevents completed status. Publication is per
product, not a multi-product transaction or fsync guarantee; see :doc:`output_files`.

.. _fa-geometry-method:

Geometry method and verification record
---------------------------------------

**Status:** implemented for the limited headers above; no independent scientific
sign-off is claimed for arbitrary real producers or field meanings.

**Basis:** standard spherical Lambert conformal conic equations in John P. Snyder
(1987), *Map projections: A working manual*, USGS Professional Paper 1395,
`doi:10.3133/pp1395 <https://doi.org/10.3133/pp1395>`_. The authoritative USGS
record describes established Lambert conformal mapping use. Header interpretation
also uses the native ``wfacies`` API and observed modern conventions; binary I/O
is not presented as a peer-reviewed scientific diagnostic.

**Inputs/conventions:** modern ``PSINLA`` radians, positive projected spacing in
metres, one-based inclusive ``KNLOPA`` CI bounds, the resolved spherical radius
from :doc:`fa_geometry`, and the CI-centre geographical anchor.
Only active header entries define geometry; unused work
buffers can contain NaNs/unrelated tails. Tangent-cone magnitude must match its
reference latitude. Regular lon/lat uses native centre and angular increments.

**Equations/numerics:** pyproj constructs the corresponding CF/PROJ CRS. With
tangent latitude :math:`\phi_0`, :math:`n=\sin\phi_0`,
:math:`F=\cos\phi_0\tan(\pi/4+\phi_0/2)^n/n`, and
:math:`\rho=RF/\tan(\pi/4+\phi/2)^n`; inverse equations retain the signed southern
cone. Native offsets locate the CI centre; C selection changes slices, not the
anchor. Geometry construction never interpolates physical fields.
The maintained EPyGrAM path uses library header interpretation and CRS;
the adapter translates its CI-centred axes to the CF origin and expands the
library-derived axes/CRS in the parent. Original encoded corners remain an
independent consistency check; no raw-header geometry reconstruction runs there.

**Independent checks:** asymmetric geometry is checked against separately
evaluated spherical equations (absolute tolerance :math:`2\times10^{-11}` degrees).
Reconstructed CI corners must match encoded
corners within :math:`2\times10^{-5}` degrees, allowing rounded header angles;
this threshold does not permit fitting another CRS. Agreement with encoded
corners is not independent proof of the producer's Earth model.

**Sampling/exclusions:** source-CRS/native-axis point selection applies on the
admitted FA Lambert branch, after checking every geographic sample against its
axes/CRS. Other inputs, including regular lon/lat FA, retain squared-degree
selection. Both conventions handle equivalent longitudes and neither claims a
geodesic-distance minimum. Requested centres, selected points and projected
snapping offsets are distinguished; see
:doc:`FA geometry and centres <fa_geometry>`. Grids, zones, masks, units and
intervals remain distinct.

**Scope/gaps:** real-producer field definitions and scaling still need
release-matched documentation and trusted values/masks/coordinates. See
:doc:`fa_baseline` for remaining qualification evidence.
