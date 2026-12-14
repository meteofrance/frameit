Output files
============

Check the recorded run status, then open its listed products with an ordinary
reader. NetCDF is the default, readable with xarray/netCDF4, NCO or CDO.
``output.format: zarr`` selects sharded Zarr v3 stores requiring compatible
xarray/Zarr readers, not NCO/CDO.

.. _output-status-and-readers:

Completion, provenance and ordinary readers
-------------------------------------------

After a normal process exit, pass the run directory (``output.directory``)
to ``frameit status``. For the scalar example, use:

.. code-block:: bash

   frameit status ./results

Check the recorded ``state``. ``completed`` means requested execution finished.
An accepted shortened track is ``incomplete``; the default
``region.tracker.on_incomplete: error`` rejects it before
export. A failed/missing final status or abnormal process exit is not success,
even if a product exists. ``status`` returns 0 for recorded ``completed`` or
accepted ``incomplete``, 1 for running/failed/interrupted or unreadable records,
and 2 for syntax errors. It checks recorded state, not payload validity or liveness.

Open only the published entries under ``products`` in ``run-status.yaml``.
Their paths are relative to the run directory; ``planned_products`` describes
intent. If the expected product is absent, see
`No product at the path you expected <../troubleshooting/outputs.html#no-product-at-the-path-you-expected>`_.

.. _output-reader-examples:

Read NetCDF or Zarr
~~~~~~~~~~~~~~~~~~~

For the :ref:`full-domain scalar request <config-minimal-example>`, use xarray:

.. code-block:: python

   import xarray as xr

   with xr.open_dataset("results/products/scalar.atmosphere.model_grid.nc",
                        engine="netcdf4") as ds:
       print(ds.sizes)
       print(ds.coords)
       print(ds["instructional_scalar"].attrs)
       print(ds["instructional_scalar"].dtype, ds["instructional_scalar"].encoding)

If the request selected ``output.format: zarr``, open the store instead:

.. code-block:: python

   import xarray as xr

   with xr.open_zarr("results/products/scalar.atmosphere.model_grid.zarr",
                     consolidated=False) as ds:
       print(ds.sizes, ds.coords)
       print(ds["instructional_scalar"].attrs)

Use the listed paths and selected fields for your own request. A Zarr store
requires a compatible reader; see :ref:`sharded-zarr-output`.

Each source/product has its own dataset. Independent grids, quantities, units,
missing values and clocks remain distinct. Check each variable's coordinates,
units, basis, missing-value metadata and actual storage dtype before using it.
xarray normally decodes CF time and missing values; a valid zero remains data.
Scripts need compatible definitions, dimensions and reader support as well as
the file format. A completed run is not scientific validation.

.. _output-run-records:

Run records
~~~~~~~~~~~

Keep these four records with the data:

* ``run-request.yaml`` captures parsed authored values, operational overrides,
  execution options, available code identity and path bases before processing.
  It is a metadata envelope, not a runnable configuration. YAML paths retain their
  configuration base; CLI path overrides retain their launch base. Moving or editing
  the original YAML does not change the snapshot. Comments, formatting and source
  content checksums are not captured; runtime-only callers are identified.
* ``resolved-config.yaml`` records effective controls, not completion.
* ``run-provenance.yaml`` records scientific/execution facts as they become known,
  including versions and code revision/dirty state when available. Unknown facts
  remain explicit.
* ``run-status.yaml`` (record version 1) inventories complete publications:
  relative paths, byte sizes, tracking completeness, execution limits, backend
  versions and selected Slurm metadata. ``planned_products`` is intent;
  ``products`` lists observed complete publications; ``pending`` lists unresolved
  processing, publication or cleanup.

New v3 attempts share a ``run_attempt_id`` across their records and published
products. ``run_context`` identifies the authored and effective scientific
request. Provenance freezes the selected source files, clocks and effective
metadata. Product metadata fingerprints detect ordinary file or header changes;
they do not certify unchecked data values.

When centres exist, the run saves ``records/trajectory.nc`` even with
``--no-export``. It records the actual centre coordinates and times,
distinguishes fixed, prescribed and calculated centres, and stores tracking
status. The checksum and path are in ``run-status.yaml`` under ``records``,
not ``products``. This internal record does not enable the optional public
``products.track`` export. A full-domain run with no centres has no trajectory.

``frameit run-diag`` writes an independent attempt with its own status,
inventory and provenance. See :doc:`../diagnostics/index`; the canonical
diagnostic NetCDF carries reasons that the RSMC CSV cannot represent.

When comparing run records, compare the parsed YAML values. Quoting and
Unicode escapes can differ depending on the installed YAML emitter.

New failure records include an ``error.code`` beside the error type and
message. Older records may not have a code. Look up a code in
:doc:`../troubleshooting/codes`. The code explains the failure; it does not
change which products were published.

When centre association is used, status ``time_alignment`` mirrors the provenance
record, including excluded times. Unmapped GRIB headers remain inspectable under
``sources.<id>.unmapped_grib_records`` in provenance, with native attributes and
record locators; they are not given invented physical-field aliases.
When a catalogue supplies missing metadata, ``sources.<id>.metadata_catalogue``
records the applied values, native identity, supporting record IDs, catalogue
version and content SHA-256. Each provider in ``records`` identifies its input
with a zero-based ``file_index`` into ``binding.<id>.files`` and records the
exact identity and catalogue IDs that supported that input.

Status ``layouts`` records reader/product chunks, dimensions and uncompressed
array sizes; published descriptors record reopened storage layouts. Estimates
exclude unresolved decoder/backend/workspace allocations and are not memory
limits. Paths and sizes are not checksums. ``updated_at`` is a checkpoint, not
a heartbeat. After a forced kill, status can remain ``running`` or miss a
publication not yet reported by an exporter.

Complete NetCDF/YAML files are published atomically through same-directory
temporary files. An interruption can leave earlier complete products and hidden
``*.partial`` files. Atomicity is per file, not an all-products transaction or
fsync durability guarantee. Do not remove locks, partials or backups merely
because they look old. See :doc:`/getting_started/hpc` for ownership and retries.

GRIB indexes stay in ``cache/``, with names distinguishing paths/index keys,
never beside inputs. Meso-NH processing caches stay in memory.

Full validation saves prepared plans in ``preflight/`` under the configured
destination, creating those directories as needed before the first run.
This does not create scientific products or indicate that execution has started.
See :ref:`validation-reuse` for reuse checks and persistence failures.

.. figure:: ../_static/figures/status-provenance.svg
   :target: ../_static/figures/status-provenance.svg
   :width: 540px
   :alt: Schematic distinguishing completed, incomplete and failed or missing final status. Effective settings, provenance and the product inventory explain separate products; file presence alone does not prove a successful run.

   Schematic. Final status describes execution; provenance describes how the
   data were produced. Neither replaces scientific inspection of the result.

Check the instructional scalar
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Use the generation command and full-domain YAML in :ref:`config-minimal-example`
for this numerical check. It expects two times on the original 17-by-17
instructional grid, rather than the 5-by-5 crop in :doc:`../getting_started/first_run`.
Open the result without importing FrameIt:

.. code-block:: python

   import numpy as np
   import xarray as xr

   with xr.open_dataset("results/products/scalar.atmosphere.model_grid.nc",
                        engine="netcdf4") as ds:
       q = ds["instructional_scalar"]
       assert q.shape == (2, 17, 17)
       assert q.dims == ("time", "y", "x")
       np.testing.assert_array_equal(ds.y, np.arange(17))
       np.testing.assert_array_equal(ds.x, np.arange(17))
       assert q.attrs["units"] == "1"
       assert q.values[0, 8, 8] == 0
       assert np.isnan(q.values[:, 7, 9]).all()
       print(ds.time.values, ds.latitude.attrs, ds.longitude.attrs)

Use :doc:`../concepts/missingness_and_status` to distinguish missing support from
zero, and :doc:`../concepts/time_support` when labels and averaging intervals differ.

Naming convention
-----------------

Product filenames use ``run.name`` as a prefix, called ``SIMU`` (or ``<run>``)
below. Source names are the keys under ``sources``; they do not identify a model
or physical type.

Field datasets use one file per source and requested product:

* ``SIMU.<source>.model_grid.nc``
* ``SIMU.<source>.polar.nc``

Zarr field datasets use the same names with ``.zarr``. An explicitly requested
trajectory uses ``SIMU.track.nc``, independently of the field format. A centre
provider alone does not request trajectory export.

.. figure:: ../_static/figures/processing-products.svg
   :target: ../_static/figures/processing-products.svg
   :width: 480px
   :alt: Schematic of inspected inputs, declared selections and checks leading to chosen processing, separate scientific products and completion/provenance records.

   Schematic of a regional scalar request with track export. Full-domain
   model-grid copying does not require a centre or track.

Native extraction preserves values, scientific definitions, units, masks,
sampling and basis; multi-file copies require consistent stored definitions
and units. Distinct native grids retain separate coordinates within a dataset.
Ambiguous combinations fail rather than aligning or interpolating silently.
An unused wind declaration does not rotate or relabel fields. A single
component needs no unselected companion. Explicit transforms make only their
declared sampling, basis or unit changes; vertical-coordinate conversion
changes labels/metadata, not field values. Unresolved operations fail.

The run layout under ``output.directory`` is::

    <output_dir>/
        cache/       # GRIB index files, when needed
        preflight/   # Prepared plans and optional terminal-validation timing profiles
        products/    # Requested source/product .nc files or .zarr stores
        records/trajectory.nc  # Exact centres, present when the run has centres
        logs/        # Simulation logs
        run-request.yaml      # Captured authored request, overrides and path bases
        resolved-config.yaml  # Effective schema-version-3 configuration
        run-provenance.yaml   # Geometry, inputs, units, and execution settings
        run-status.yaml       # Completion state, runtime/resources, product inventory
        .frameit-run.lock     # Present while an attempt owns this root

Each attempt creates a new text log under ``logs/``. The full path appears in
the execution report and on errors. An occupied name gets a numeric suffix;
existing files and file aliases are never opened for appending. Early
configuration and preparation records start in a private temporary journal;
they are transferred to the run log only after input/output safety checks
and exclusive ownership, before writing the new attempt's records. If
execution fails before that transfer, use the
temporary log path reported by FrameIt. Keep the log with the run records
when sharing debugging information.

The log retains FrameIt records and routed Python warnings admitted by the
configured level, including from spawned export processes. It includes
exception tracebacks and repeated admitted warnings. The terminal and batch
output show concise errors and the log path. The final execution report
includes observed publication sizes; saved status remains the authoritative
record of completion and products. See :ref:`run-progress-display`.
Other library messages written directly to stderr can also appear in the
scheduler log. A native crash or forced termination may interrupt delivery
of recent records; retain the scheduler log for these failures.

Product and run-record destinations cannot replace an inventoried source file.
A directory product cannot contain declared input paths, including aliases and
excluded files: replacing the store would remove those paths.

Coupled and native FA products
------------------------------

Independent extraction neither intersects source clocks nor creates a shared
mesh. Operations needing shared centres use the
:ref:`centre association policy <choose-a-coupled-policy>`.
With ``products.polar.shared_grid: true``, source-qualified products use common
radius/azimuth controls and verified geography at their associated centres.
Native source clocks need not match. Masks, variable meanings and vertical axes
remain independent. See :ref:`fa-common-polar-target` for the target settings.

FA variables additionally carry the JSON ``fa_field_descriptor`` input snapshot
and ``fa_field_descriptor_scope``. Use ``json.loads`` from Python's standard
library to read it. It describes a representative input record rather than the
combined or cropped output. Per-file descriptors and post-decode scaling/mask
facts are retained in run provenance and decoder logs; see
:ref:`fa-recorded-provenance`.
Spectral FA coefficients cannot be exported as gridpoint values; see
:doc:`fa_spectral`.
Explicit native atmospheric cubes use separate ``level``/``level_w`` axes,
original record IDs and source-native indices, plus pressure-valued/normalized
interface coefficients and the source reference pressure. Native indices are
not pressure or height coordinates; the complete coefficient axis survives
sparse data selection without re-expanding unselected levels. See
:doc:`fa_atmosphere`.

Decoder observations record helper/backend versions, native masks and full-native
nonfinite counts after normalization. A pre-crop count is not the output mask.
Support labels, undefined/IEEE NaN samples, extension zones and valid zeroes
remain distinct; missing values are never filled with zero.
``sources.<id>.fa_decoder.payload_reads`` identifies actual read calls by
source basename and native field. Decoder JSONL logs retain individual
requests and scaling observations. The input inventory and ``fa_inputs``
can include lazy native views later excluded by centre association; their
presence does not establish a payload read.

Projected FA lookup records native indices, selected-grid latitude/longitude and
source-CRS snapping offsets in each source's per-grid region provenance.
The reusable track's ``latitude``/``longitude`` remain continuous centres;
see :ref:`fa-grid-evidence` for the lookup evidence.
FA admits instantaneous physical fields only; no interval conversion is
inferred. Source valid times, forecast reference cycles and averaging or
accumulation intervals are distinct. For NEMO ``preceding_hour`` association,
inspect native ``time``, unchanged bounds and the separate ``center_time``
association. Native ocean depth and CROCO sigma retain their own axes and
dependencies; polar sigma samples are not constant-depth sections. See
:doc:`ocean_netcdf` before reconstructing or comparing depth fields.

.. _sharded-zarr-output:

Sharded Zarr v3
---------------

Select ``output.format: zarr`` to write field datasets as local directory stores.
The reference environment already includes the Zarr support. For other
environments, install the optional ``zarr`` extra (Python 3.13,
xarray >= 2026.9.0, Zarr-Python >= 3.4.2 and < 4) as described in
:ref:`fa-other-environments`. NetCDF remains the default.
Requested Zarr field datasets are:
``SIMU.<source>.model_grid.zarr`` and ``SIMU.<source>.polar.zarr``.
A separately requested track remains NetCDF. Only one field format is written.
Choose the format with ``output.format`` before execution. A Python execution
option may change the NetCDF writer engine, but cannot override the declared
field format.

Variables, dimensions, coordinates, physical units, missing samples and
scientific metadata meanings are preserved. Decoded values are written without
additional quantization or source integer repacking. Compression is lossless
gzip at ``output.writer.compression.level`` (default 1; 0 disables it); coordinates are
uncompressed unless ``output.writer.compression.coordinates: true``. There is no
NetCDF-style unlimited dimension, append/resume or remote-store support.

Chunks versus shards
~~~~~~~~~~~~~~~~~~~~

A **chunk** is a small block of array values encoded and compressed independently.
A reader can decompress only the chunks needed for a selection rather than the
whole array. Smaller chunks can reduce unnecessary reading for small selections,
but too many tiny chunks add indexing, compression and scheduling overhead.

A **shard** packs several chunks into one stored object: one file in these local
stores. This reduces the number of files without making the whole shard the
unit of decompression. Compatible readers can retrieve individual chunks inside
a shard; actual disk I/O and caching depend on the reader. Larger shards reduce
file counts but can increase write memory and the amount of work per task.

Both sizes count **array elements along each named dimension**, not bytes or
numbers of files. For example::

    output:
      format: zarr
      writer:
        chunks: {time: 1, y: 128, x: 128}
        shards: {time: 8, y: 512, x: 512}

On a sufficiently large ``y/x`` grid, each chunk holds one time and 128 by 128
grid points. Each full shard covers
eight times and 512 by 512 points: ``8 * 4 * 4 = 128`` chunks. Boundary shards
can be partially filled; arrays need not be divisible by these sizes. These
settings do **not** change scientific resolution, sampling, precision or values.

Defaults and tuning
~~~~~~~~~~~~~~~~~~~

Both mappings are optional; ``output.format: zarr`` alone works. For each product:

* Time chunks contain one element; a time shard spans eight chunks.
* Each grid's exported horizontal axes use chunk extents of
  ``min(dimension length, 128)``, with four chunks per shard along each axis.
  This includes qualified CROCO support grids and the radius/azimuth axes of
  polar products. Reordering fields does not change which axes are blocked.
* Vertical, forecast-member and interval-endpoint axes use chunk and shard
  extents of one.
* Explicit chunk sizes replace those defaults. Without a shard override,
  the default number of chunks per shard is retained.
* A shard-only override chooses a chunk extent equal to the greatest common
  divisor of the default chunk extent and requested shard extent. Supplying
  both settings avoids surprises and gives direct control.
* All sizes must be positive integers, not YAML booleans. Explicit shard
  extents must be multiples of explicit chunk extents. Configured dimensions
  absent from one product need not apply to it, but an explicit dimension that
  matches no applicable field dataset fails. A separate track does not make a
  field-writer setting valid. Check actual exported dimensions, not input names.
* Scalars such as a CRS variable are not sharded. Empty dimensions fail with
  an actionable error; this writer does not publish empty-axis products.

Storage dimensions must match the exported dataset. The fragment above uses
the atmospheric centre-grid output axes, not native latitude/longitude axes. Inspect
the actual dimensions before setting chunks for another grid. The actual
layout is inspectable in each array's ``zarr.json`` metadata or through
``zarr.open_group(path)[variable].chunks`` and ``.shards``.
The per-grid default changes the storage encoding of new writes, not decoded
values or the product schema. Existing stores remain readable, and explicit
chunk and shard settings still take precedence.

Storage chunks are not the input or polar-processing **Dask chunks**. Before
writing, FrameIt rechunks lazily to shard boundaries so parallel tasks do not
write different chunks into the same shard simultaneously. It does not load
the entire dataset eagerly. Write memory depends on shard size, dtype and
concurrency; explicitly requesting very large shards can still exhaust memory.
Zarr's internal concurrency is capped to one while writing, leaving parallelism
to the configured Dask/export workers. There is no universally optimal layout:
start with defaults and measure representative selections before tuning.

The :doc:`storage/resource guide <../task_guides/storage_and_resources>` includes
a bounded pilot configuration.

Completion and reading
~~~~~~~~~~~~~~~~~~~~~~

FrameIt writes a private sibling temporary directory and publishes it after
the complete store has been written. Under the existing exclusive run-root
lock, a replacement first renames the previous store to a private backup;
caught publication errors restore that backup. Unlike NetCDF file replacement,
replacement of a nonempty directory has a brief visibility gap and is **not an
atomic directory exchange**. A killed process can leave hidden
``.frameit-*.partial`` or ``.frameit-*.backup`` directories. A backup may contain
the previous complete product; do not delete or restore it until the writer
has stopped. Unrelated directories and symlinks are not overwritten as stores.
This is not an fsync durability or all-products transaction guarantee.

``run-status.yaml`` remains the authoritative completion record. Its product
paths refer to store directories and ``size_bytes`` sums all stored files
recursively, not the directory inode size. Paths and sizes are not checksums.
Scientific provenance retains effective settings and the loaded Zarr version.

Stores use v3 dimension metadata and non-consolidated metadata. Readers must
support Zarr v3, its sharding codec and the stored dtypes. The writer dependency
versions above provide a tested reader combination. See :ref:`output-reader-examples`
for opening a store with xarray.

Produced files
--------------

SIMU.track.nc
~~~~~~~~~~~~~

This file contains fixed or moving centres and the selected method's diagnostics:

- Coordinates: ``time``
- Data variables: ``latitude``/``longitude`` and the selected method's diagnostics,
  which can include kinematics such as ``heading_deg``/``speed``.

Native grid indices and FA snapping offsets belong to per-grid region provenance,
not to a universal index system in this geographical trajectory.

For a single-time automatic track, ``latitude`` and ``longitude`` still identify the centre
used by every coupled source. ``heading_deg``, ``dist`` and ``speed`` are NaN:
one position cannot establish motion, and missing motion is not physical zero.

SIMU.<source>.model_grid.nc
~~~~~~~~~~~~~~~~~~~~~~~~~~~

These datasets contain requested model-grid fields. Without a region, native
extraction keeps the full domain. It does not create a shared mesh across sources.

Typical structure:

- Dimensions: ``time`` and each field's spatial axes
- Each 3D field keeps its vertical axis, including a length-one selection
- Coordinates describe the actual source sampling locations and vertical labels
- Data variables depend on the YAML request (see :doc:`configuration_file`)

Flat requests retain source field names. Explicitly grouped fields use
``<group>.<field>``, such as ``heightAboveGround.u`` and
``isobaric.u``, even when a product selects only one group. Derived results
retain their declared names. Colliding names fail instead of overwriting another
field. Read dotted names with ``ds["heightAboveGround.u"]``; the binding in run
provenance retains the native field name, identity and selected records.

Read each field's own coordinates; equal names alone do not establish equivalent
sampling or physics.

.. _model-grid-coordinate-names:

Model-grid coordinate names
''''''''''''''''''''''''''''

Horizontal dimension names identify sampling locations. Their dimension-coordinate
values are local zero-based array positions, including in a crop. Original native
coordinates and source indices remain as auxiliaries; the local index is not a
distance, source-file index or wind direction. Coordinate naming alone does not
interpolate a field, rotate a vector or convert units.

**Atmospheric/SURFEX centres**
    Dimensions ``y, x``; geography ``latitude, longitude``.

**Meso-NH U**
    Dimensions ``y, x_u``; geography ``latitude_u, longitude_u``.

**Meso-NH V**
    Dimensions ``y_v, x``; geography ``latitude_v, longitude_v``.

**NEMO T**
    Dimensions ``y_t, x_t``; geography ``latitude_t, longitude_t``.

**CROCO rho**
    Dimensions ``y_rho, x_rho``; geography ``latitude_rho, longitude_rho``.

**CROCO U**
    Dimensions ``y_rho, x_u``; geography ``latitude_u, longitude_u``.

**CROCO V**
    Dimensions ``y_v, x_rho``; geography ``latitude_v, longitude_v``.

Regional native CROCO faces use the qualified rho/sigma names described below.
These names apply to admitted grids; they do not add support for another adapter or
grid. Each field references its own geography. Geographic positions include time
when they move. Distinct grids and vertical axes remain separate in one dataset;
they are not aligned merely because shapes or coordinate values match.

Pressure axes use ``pressure`` with their actual units. Height above ground uses
``height_above_ground``. Meso-NH/FA native labels retain ``level`` and ``level_w``;
NEMO depth axes retain their own ``deptht/depthu/depthv/depthw`` identity, and
CROCO sigma retains ``s_rho/s_w``. Labels, bounds, formula dependencies and
singleton selections remain. Hybrid/sigma/model labels do not become fixed
pressure, height or depth.

If a selected Meso-NH sample lacks the declared model-top operand and no
requested operation uses that incomplete formula, NetCDF and Zarr keep the
native labels and indices without an active altitude conversion. The affected
axis stores the original formula in ``source_formula_terms`` and
``source_formula_definition`` and its computed name in
``source_computed_standard_name``. An altitude ``standard_name`` from that axis
is retained as ``source_standard_name``. The run provenance records the
warning; a separately selected ``ALT`` stays on its input grid.
This also applies to the destination ``level`` axis when remapping interface
fields to mass levels. A supported, complete destination formula retains its
operands with the product.

In AROME NetCDF converted from GRIB, a linked scalar ``heightAboveGround``
keeps its supplied height and units. A linked ``meanSea`` label with units
``1`` remains dimensionless; it is not a height in metres. A decoded
``forecast_period`` coordinate retains its lead duration, distinct from the
sample time and forecast reference time. A scalar lead without its own bounds
from a single-record file is stored along the assembled sample axis.
Vertical native-index auxiliaries retain original zero-based source positions,
not renumbered selection positions. Transforms preserve an existing index
coordinate's metadata; generated NEMO/CROCO indices use the same description as
native extraction.
NetCDF may omit a bounds variable's redundant units attribute; those bounds use
the units of the coordinate declaring them.

When distinct axes would collide, qualification uses inventoried grid identity,
resolved before field filtering. Adding, reordering or filtering fields must not
rename an existing field's axes. Inspect original-coordinate identity/provenance
before adapting a downstream script; a matching file format alone does not make
its expected schema or physical definitions compatible.

For an unqualified horizontal axis, original labels use
``<native-dimension>_source_coordinate`` and source-file positions use
``<native-dimension>_source_native_index``. For example, ``ni_source_coordinate``
retains the native labels and units behind exported ``x``. If the source has no
explicit dimension-coordinate, only the index auxiliary is supplied; no physical
coordinate is invented.

Distinct colliding axes use deterministic inventory-derived suffixes. Their
original auxiliaries use the qualified exported axis as prefix. Bounds,
coefficients and mapping variables are also qualified when necessary, and field
references use the stored names. Read JSON ``frameit_output_coordinates_json``
for original dimension/geography identities and auxiliary names.
Formula and cell-measure term labels retain their defined meanings; only the
referenced variable names change.

Moving-grid identity follows the complete inventoried coordinate trajectory,
not just the horizontal shape. Independent trajectories can share a snapshot.
Coordinate provenance includes ``native_grid_id`` for each exported coordinate
set, including separate output views of a shared native snapshot.

.. _croco-owned-support:

Regional CROCO support views
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

A cropped native U or V field can require rho-grid sigma support larger than its
own field window. These are different views, not arrays to align or trim to the
same shape. They remain in the same source/product dataset with separate names:

* U's inherited rho axis is ``y_rho_<owner>``; V's is ``x_rho_<owner>``.
  The native face axes retain ``x_u`` and ``y_v`` unless another inventoried grid
  already requires qualification.
* Each face's sigma coordinate and full formula support use
  ``<base>_support_<owner>``, for example ``s_rho_support_<owner>``,
  ``h_support_<owner>`` and ``zeta_support_<owner>``. Rho support axes are
  ``y_rho_support_<owner>`` and ``x_rho_support_<owner>``.
* Each view retains its source-coordinate and zero-based source-index auxiliaries.
  Declared crop-edge padding has missing support and missing source indices,
  not repeated edge samples. Valid physical zeroes remain zeroes.

These names apply only when both crop widths are positive. A centre without
``width_km`` retains full-domain names. Distinct inventoried sigma definitions
retain their existing vertical-identity qualifier before ``_support_<owner>``.
Bounds and nested ancillary arrays follow their owning support view.

``<owner>`` is the full inventoried horizontal-view identity, including the
coordinate trajectory when applicable. Names do not depend on the selected field
order, aliases or product filtering. The dataset's
``frameit_output_coordinates_json`` attribute records the owning view, native
identities, stored support names, dimension mappings and sigma formula links.
Some inventoried views may not be exported; follow names actually present in the
dataset. An explicitly requested ``zeta`` remains a data variable on its rho view;
the face-specific copies are support coordinates. Formula support retains its
own declared metadata, including when the field is requested separately.

The sigma labels stay dimensionless. Their formula references retain the original
rho-grid bathymetry and surface elevation; they do not supply physical depths at
U/V face locations or imply a face-depth interpolation. Support arrays can remain
much larger than the field crop and can add storage. Uncropped naming, canonical
rho-grid axes, rho/Earth target axes and polar naming are unchanged.

Use the qualified names/formula links in downstream scripts. Processing and
writer chunk/shard keys must use actual exported dimensions, including support-only
axes; unknown dimension keys fail.

.. _wind-grid-contract:

Wind locations, reference frames and output choices
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Use ``transforms`` to change model-grid sampling, basis or units explicitly.
Native copying preserves all three. Numerical conventions and qualification
limits are in :ref:`wind-preparation-method`.

**Location is not direction.** On a Meso-NH C grid, U and V are sampled on
different horizontal faces; scalars occupy mass points. **Grid-aligned components**
(grid-relative) follow the model's x/y axes. **Eastward/northward components**
(Earth-relative) have U positive toward geographic east and V toward geographic
north.
Collocation changes sampling locations; rotation changes the vector basis.
Neither operation subtracts storm motion: exported velocities remain relative
to the ground, not the moving storm. See :ref:`wind-component-directions`.

.. figure:: ../_static/wind_horizontal_c_grid.svg
   :target: ../_static/wind_horizontal_c_grid.svg
   :alt: Horizontal C-grid cell: U at left and right faces, V at bottom and top faces, and a mass point at the centre. U values 10 and 20 give 15 at the midpoint.
   :width: 100%

   Original schematic. Symbols mark sample locations, not flow arrows.
   For a midpoint, U at the two faces (10 and 20 m s-1) gives mass-point
   U = 15 m s-1. V is collocated along its own staggered axis.

Use source ``transforms`` for requested model-grid changes. Sampling, basis and
unit changes are separate choices; see :doc:`configuration_file`.

* ``sampling: native`` preserves source sampling locations. Basis and units stay
  unchanged unless separately transformed. U/V keep their own coordinates;
  geographic vector analysis may need collocation and rotation.
* ``sampling: mass`` puts supported components at mass points. This requires
  interpolation and its neighbours; these are not native samples.
* ``basis: earth`` rotates supported pairs to eastward/northward components.
  It needs reliable pair and rotation metadata. Collocation is a separate operation.

Both cropped and full-domain products use the
:ref:`public coordinate names <model-grid-coordinate-names>`, with source labels,
indices and face geography as auxiliaries. A crop selects each native grid
independently; it does not promise N+1 faces for N exported mass points.

Tracking and polar processing prepare their own required analysis representations.
A model-grid transform does not request the same transform for another product
or change unrelated native fields.

Explicit results carry ``frameit_method``, ``frameit_preparation``,
``frameit_sampling``, ``frameit_basis``, ``frameit_selection_grid`` and
``frameit_shared_levels``. These describe the requested operation and selection;
``native`` means preserve that aspect, not an inferred geographic direction.
Read actual component metadata and coordinates alongside them. Per-source
provenance records method, inputs, preparation, time/cycle, units and shared levels.
For coordinate rotations, each operation also records the actual angle's name,
dimensions, values and attributes under ``rotation_coordinate``. A changing
exported angle follows ``time``; it does not define a different sampling grid.

Copying a component does not resolve contradictory basis metadata. An operation
needing a vector basis must check its declarations and input evidence, including
any admitted :ref:`Meso-NH missing-projection exception <missing-mesonh-wind-projection>`.
Record an applied exception as a user assumption, not evidence that grid and
Earth directions coincide. Native copying alone does not apply that analysis
interpretation or change source flags.

An explicitly requested derived speed uses collocated mass-point components,
:math:`\sqrt{u_m^2+v_m^2}`, even beside native Cartesian U/V. Taking ``hypot`` of
U and V face arrays combines different locations and is not a point wind speed.
Current model-grid speed output can retain an inherited component
``standard_name`` such as ``eastward_wind``. Identify the requested speed
alias by ``frameit_method: wind_speed`` and
``derivation: magnitude_of_collocated_components``; its ``long_name`` is
``horizontal wind speed`` and its units are m s-1. Do not select speed
solely by the inherited component standard name.

Polar base components default to native sampling and basis. Explicit per-field
``sampling`` and ``basis`` options request admitted collocation/rotation; another
product's transforms do not apply. Derived polar wind speed and radial/tangential
components require their own collocated Earth-relative inputs on
``(radius, azimuth)``. Speed uses the sampled components, not an interpolated
native scalar speed. A speed-only request loads its declared pair internally
without exporting internal-only components. Native W interfaces remain native
unless their own field option requests supported mass sampling.

Vertical W and level selection
''''''''''''''''''''''''''''''

.. figure:: ../_static/wind_vertical_w.svg
   :target: ../_static/wind_vertical_w.svg
   :alt: Vertical column with W equal to 0 metres per second at the lower interface coordinate 0 metres and 2 at the upper interface coordinate 10 metres. Linear interpolation gives W equal to 1 at mass coordinate 5 metres.
   :width: 100%

   Original one-column example: lower W = 0 m s-1 at coordinate 0 m,
   upper W = 2 m s-1 at 10 m, giving mass W = 1 m s-1 at 5 m.
   These are illustrative model-coordinate values, not a constant-altitude grid.

Interpolate using actual native coordinate positions, before sparse selection
removes neighbours. Coordinates and compatible auxiliaries must describe the
new sampling locations too: changing only the W dimension label is insufficient.
Terrain-following mass/interface coordinates do not imply fixed geometric
altitudes; this operation is not interpolation onto constant-altitude surfaces.
W and its internal mass-point carrier are handled field by field. Choosing mass
W moves W to the mass-level group, removes its internal carrier from exports,
and does not move or discard other interface variables or their coordinates.

The source's single ``variables.levels`` selector applies on each requested
representation. After a grid-changing transform, select on its destination
grid; required native neighbours remain internal support, not extra exports.
Omission keeps all available levels. See :doc:`../task_guides/field_selection`
for index, value, physical-domain and unit rules.

AROME ``w`` is pressure vertical velocity :math:`\omega=Dp/Dt` in Pa s-1;
``wz`` is geometric vertical velocity in m s-1. They remain distinct quantities.
There is no implicit hydrostatic conversion or substitution between them, and
the Meso-NH W staggering choices do not turn omega into geometric velocity.
See :doc:`input_files` for authoritative model/GRIB definitions and
:doc:`configuration_file` for explicit pair and rotation declarations.

.. _simu-polar-group-nc:

<run>.<source>.polar.nc
~~~~~~~~~~~~~~~~~~~~~~~

One dataset contains the requested source's polar point samples, for example
``products/polar-scalar.atmosphere.polar.nc``. The product's radius and native
support are independent of any model-grid crop; polar-only requests need no width.
Different source grids, clocks, masks and vertical axes remain distinct.

- Dimensions include ``time``, ``radius`` and ``azimuth``, plus each field's own
  retained vertical/member dimensions.
- ``radius`` is in kilometres. ``azimuth`` is in radians clockwise from north;
  ``azimuth_degrees`` gives the degree helper. Full rings omit the duplicate endpoint.
- ``latitude(time, radius, azimuth)`` and ``longitude`` describe target positions.
  ``center_latitude``, ``center_longitude`` and ``center_time`` record their
  associated centre. ``time`` retains the native source sample clock.
- ``radial_bearing`` is the local terminal-forward geodesic bearing, not a
  requested radial/tangential diagnostic. Offset/spacing coordinates describe
  target geometry, not a new source grid or area cell.

Horizontally sampled auxiliary coordinates carry their target time; a moving
target can sample different values from static native support. Untouched
leading/scalar metadata does not acquire a time axis merely for assembly.

Each requested field has quality arrays named ``<field>_geometry_mapped``,
``<field>_support_fraction``, ``<field>_interpolation_status``, ``<field>_valid``,
``<field>_ring_coverage`` and ``<field>_full_ring_valid``.
Quality arrays have ``frameit_role="interpolation_quality"``; support is a
weight fraction, not area coverage. Global ``geometry_mapped`` is the intersection
of selected field geometries, not a common source mask. Inspect the per-field
flags beside the actual values; zero is not missing.

Native component sampling does not request speed or radial/tangential winds.
Requested speed is magnitude after component sampling. Its JSON
``polar_component_options`` records actual input methods/policies; support is
the minimum component support and validity requires both sampled components.
Other sampled fields record their own interpolation, policy and threshold.

Explicit ``radial_wind`` and ``tangential_wind`` results use the selected aliases;
neither the sibling component nor internal U/V is implicitly exported.
Their ``polar_component_options`` records matching strict input settings and
``polar_support_definition="joint_finite_component_stencil"`` identifies joint
finite U/V support, unlike speed's minimum separate support.
The experimental binding is marked
``frameit_method_maturity="experimental_public_binding"``.
Values are in m s-1, Earth-relative, with
``vector_basis="terminal_forward_geodesic"``: radial is outward and tangential
clockwise in both hemispheres. At zero radius they are NaN/status 4; geometry and
support evidence remain separate from undefined direction.
See `Coverage and validity outputs <../polar_projection/xESMF_proj.html#coverage-and-validity-outputs>`_
for flag meanings and coverage, and :doc:`../polar_projection/xESMF_proj` for
spacing, numerical-API naming and origin conventions.

.. _polar-numeric-types:

Polar numeric types
''''''''''''''''''''

Bilinear sampling evaluates prepared integer values as float64, even when
``kind`` is absent. This preserves fractional results without changing
model-grid values. Floating inputs keep their prepared evaluation dtype.
Nearest sampling retains label values rather than averaging them, although its
stored output can use a floating dtype to represent missing data.

The JSON field attribute ``polar_numeric_types`` and each input's provenance
record give the prepared dtype, evaluation dtype and conversion. Prepared means
after decoding and selected preparation, not necessarily the encoded storage
type. A floating output dtype alone does not prove correct evaluation.
Ordinary floating-point roundoff still applies. Float64 cannot exactly represent
every integer beyond :math:`2^{53}`. Polar sampling rejects NetCDF fields with
64-bit integer storage or decoded values; use model-grid output to keep them.

Metadata and attributes
-----------------------

Global attributes identify the product and its origin:

- ``Conventions`` (currently ``CF-1.8``)
- ``title``, ``summary``, ``institution``, ``source``
- ``simulation_id`` (from ``run.name``)
- ``frameit_version`` (from the installed FrameIt package)

Additional export-specific attributes:

- ``product_type``: ``model_grid``, ``polar`` or ``track``
- ``source_id``: the source name for native field datasets
- ``track_filename``: an associated published track, when one exists

Optional ``metadata.extra`` annotations are stored separately under
``frameit_user_metadata_json``. They cannot replace generated scientific
provenance. A conflicting generated JSON attribute name fails rather than
silently hiding either value.

A ``history`` attribute is appended at write time and includes a UTC timestamp and the exporting module.

Attribute sanitization
~~~~~~~~~~~~~~~~~~~~~~

NetCDF backends do not accept complex Python objects as attributes. During export:

- Python dictionaries, lists, or tuples found in ``ds.attrs`` are converted to JSON strings and stored under
  a ``*_json`` attribute name.
- Boolean attributes are converted to integer flags (0 or 1), because the netCDF4 backend does not support
  boolean attributes.

Compression and performance
---------------------------

Set ``output.writer.compression: {level: 2, coordinates: false}`` to choose
compression. The default is level 1 on data variables, with coordinates uncompressed.
NetCDF uses DEFLATE with shuffle; higher levels generally trade more CPU for
smaller files. Writing also computes lazy arrays, so export time includes that work.

NetCDF storage chunks are backend-selected unless ``output.writer.chunks``
sets element counts on exported dimensions. See `Sharded Zarr v3`_ for Zarr layouts.
Compression is lossless. The NetCDF writer adds no quantization or requested
reduced-precision encoding; inspect each variable's actual dtype/encoding with
the reader rather than assuming every prepared quantity has the source dtype.
Source packing and storage-layout encodings are not reapplied to decoded values
or coordinates. Required time/calendar and missing-value declarations retain
their meaning.
A non-``None`` ``_FillValue`` on a decoded floating array is written as NaN.
The source's packed fill code must not mask a valid decoded zero. Explicit
no-fill declarations and integer/time handling are unchanged.

Export selection
-----------------

Omit ``products`` for model-grid output only. List ``model_grid``, ``polar`` or
``track`` to request them explicitly. CLI ``--no-export``,
``--no-export-cartesian`` and ``--no-export-polar`` suppress the corresponding
product files, not the selected processing or run records.
Each field product can narrow the declared fields by source. Omit products you
do not need. An explicit empty mapping is invalid. See :doc:`configuration_file`
for product and method settings.
