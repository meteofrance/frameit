FA metadata and provenance
==========================

Use the evidence for the stage you are checking:

* Before selecting fields, run ``frameit inspect frameit.yaml --json`` and
  read ``native_descriptor`` under ``data.plan.sources.<id>.fields`` and
  the individual entries in ``record_inventory``. See :ref:`fa-inspect-first`
  for the inspection-only request.
* After execution, check ``run-provenance.yaml`` under
  ``sources.<id>.fa_decoder.field_observations`` and the decoder JSONL logs
  for actual scaling and mask observations.
* In a product, read the JSON ``fa_field_descriptor`` variable attribute
  together with ``fa_field_descriptor_scope``. It describes a representative
  input record, not the output crop or every time sample.

See :ref:`fa-field-declarations` for the required scientific declarations and
:ref:`current-operation-matrix` for supported operations.

.. _fa-descriptor-lookup:

What a field descriptor means
-----------------------------

Field descriptors (version 1) are portable JSON in inspection, preflight, decode
logs and representative variable attributes. They retain:

* ``native_id``, indexed word count, source/profile and exact producer tags;
* directory type/dimensions/support label and selected encoding flags or native error;
* representation, evidenced storage shape and decoded dtype;
* sampling location/basis and native vertical-header facts, with unresolved values
  left explicit rather than inferred from a name;
* units and their origin, scaling status, declared fallback permission and observations;
* masks/undefined-value observations, separate from physical support and valid zeroes;
* reference/valid/lead clocks separately from field temporal kind/bounds;
* semantic evidence origins and per-operation ``eligibility`` with reasons/conditions.

``float64`` describes the maintained reader's physical-array result, not on-disk
packing precision or output storage precision. Native word count is not a decoded
physical/spectral shape. Unprobed encodings, units, coefficient counts, support
maps, vector bases and field-specific intervals remain unresolved unless supported
by the selected contract.

Read ``eligibility.decode`` for a physical field. ``conditional`` requires
supported geometry, explicit field meaning and decode-time scaling checks.
Polar output also needs an eligible sampling method. ``blocked`` gives the
reason in ``eligibility.reasons``. Available inspection or conditional typed
``metadata_decode`` does not establish physical decoding.
Selected -91/-93/-94 errors still block physical execution.

Public inspection only returns field descriptors for supported source
inventories. It can record blocked or unknown unselected records without
reading their physical payloads. An unsupported SURFEX release or packed layout
instead fails the source inventory (:ref:`E1205 <e1205>`). Structural metadata
access within the reader is described below; its typed records are not offered
as physical fields in the public inventory.

Declarations and exact source assertions
----------------------------------------

Precedence is **native facts, then release-matched documented conventions, then
user completion of unresolved meaning**. A declaration cannot overwrite known
units/time semantics; contradictions fail rather than relabelling/converting.
Repeating a native fact does not replace its native evidence origin.

No release-qualified physical catalogue currently fills missing units, sampling
or intervals. Every selected physical record or logical cube therefore needs
``sources.<id>.field_metadata`` with source ``units``, ``kind`` and
``temporal_kind: instantaneous``. Declarations are user evidence, not independent
scientific validation. There is no filename/record-name inference of quantity or units.

Optional source ``fa.expected_source`` defaults to ``{}`` and accepts exact native
assertions for ``PROGRAM``, ``VERSION``, ``BUG``, ``MASDEV`` and ``BUGFIX``. Missing
or unequal values fail even in metadata inventory. Each named source resolves
independently; assertions are retained in resolved YAML, preflight and provenance.
They neither supply missing producer identity nor override native facts, and are
separate from the supported-layout check.

.. _fa-structural-metadata:

Structural types are not scientific fields
--------------------------------------------

The observed layout identifier ``arome-47-surfex-8.1-observed-v1`` requires
``PROGRAM=AROME, VERSION=8, BUG=1, MASDEV=47, BUGFIX=0`` together. It describes
evidenced structure, not an independently reviewed physical-field catalogue.
SURFEX physical execution also requires complete, consistent source and FBUF
directory records, dense ``PACK=0/X1`` dimensions and matching state/header
clocks. The directory consists of the ``SFX._FBUF_`` entries ``SIZE``, ``NAME``,
``TYPE``, ``MASK``, ``DIM1`` and ``DIM2``. They describe record identities,
native types, support labels and sizes.

Native structural types include ASCII character ``C0``, integer ``N0``/directory
``N1`` words, 0/1 logical ``L0``, real ``X0`` and the mixed date/IEEE-seconds
``T0`` state record. These are actual native type codes. Large integer words are
retained exactly; non-0/1 logical encodings fail. Nonfinite real metadata uses
JSON tags such as ``{"nonfinite": "nan"}`` or ``inf``/``-inf``, not physical
zeroes or invalid JSON numbers. Unsupported types, lengths, contradictory
directories or unmatched releases fail before selected typed reads.

Required inventory/source/directory/clock reads do not decode horizontal physical
arrays. The reader's internal selected typed reads are bounded to 4096 words; required
structural columns/header reads are bounded to 100000 words, and the inventory
to 100000 records. These internal limits do not relax source ``reader.max_points``.
No arbitrary typed physical arrays, character-array products, packed support maps
or plain-LFI adapter follow from structural readability.

The producer-authored ``SFXFLDDESC_MOD`` (Philippe Marguinaud, Météo-France),
`49T1 table hosted by UMR-CNRM
<https://github.com/UMR-CNRM/EPyGrAM/blob/develop/src/epygram/data/sfxflddesc_mod.F90-49T1>`_,
is a different release from MASDEV=47. It is not applied as a matched physical
catalogue. Library tables/defaults cannot fill release-matched byte, field,
scaling or sampling evidence gaps.

Vertical facts versus explicit cube associations
------------------------------------------------

``sampling.native_vertical_header`` retains ``KNIVER``, ``PREFER``, ``PAHYBR``
and ``PBHYBR``, including on surface records sharing that header. Without an
explicit association, ``sampling.vertical_interpretation`` remains unqualified:
the header alone does not define each record's full/interface location, units,
physical coordinate or vector basis, and creates no inferred vertical/layer axis.

For selected atmospheric cubes, native labels and interface A/B/reference pressure
are checked against the library; ``sampling.native_cube`` records the explicit
user association and its evidence origin. A header-wide library ``mass`` default
is not independent per-field sampling proof. Original records/indices survive
selection; see :doc:`fa_atmosphere`. No pressure/height or full-level mean is
diagnosed by retaining coefficients.

.. _fa-scaling:

Scaling and masks after decoding
--------------------------------

For gridpoint packing **120**, scaling evidence comes from encoded FA factors in
the embedded GRIB2 centre-85 local-section-1 message. EPyGrAM is the sole physical
decoder; the worker's bundled ecCodes C library inspects the encoded metadata.
This adds a selected-record read bounded to ``2 * max_points + 4096`` words,
not a full-archive scan.

Check ``scaling.status`` and ``scaling.fallback`` in the
:ref:`recorded decoder observations <fa-recorded-provenance>`. For unresolved
scaling, see :ref:`E1206 <e1206>`.

``scaling.status: encoded`` records the native mantissa/exponent, their
``divisor = FMULTM * 10**FMULTE`` and effective ``multiplier = 1 / divisor`` with
zero offset and ``fallback: null``. **The native decoder has already applied this
factor; do not apply it again to outputs.** Byte offsets and values must agree
with actual encoded sign-magnitude integers: transient/default keys are not
accepted as encoded evidence. Zero, underflowing or nonfinite factors fail even
with ``allow_unscaled: true``. Units/time/support still need their declarations.

The warning ``has no encoded FMULTM and FMULTE`` can occur despite encoded factors:
the published CNRM implementation emits it for unknown parameter 255 separately
from reading them. Observed factors take precedence; the warning stays logged.
If factors cannot be observed, the warning fails execution by default
(``scaling.status: missing``). Only with producer evidence for this record,
an explicit ``sources.<id>.field_metadata.<field>.allow_unscaled: true``
permits the unverified ``scaling.fallback: identity_explicit_opt_in``.
Permission is distinct from a fallback actually used and does not establish
physical scaling.
Other encodings retain ``not_exposed`` when no warning is emitted: absence of a
warning is not proof of identity scaling.

Codec evidence and verification scope:

* `CNRM FADGRA source, lines 172--181 and 234--236
  <https://www.umr-cnrm.fr/surfex/data/BROWSER/doc_surf81/fadgra_8F90_source.html>`_
  reads the divisor and divides unpacked values; the corresponding
  `FACGRM writer, lines 242--244 and 701--711
  <https://www.umr-cnrm.fr/surfex/data/BROWSER/doc_surf81/facgrm_8F90_source.html>`_
  multiplies before packing. These published XRD44 sources explain the convention,
  not the exact build identity of every producer or installed wheel.
* `ecCodes 2.44.0 local.85.1 definition
  <https://github.com/ecmwf/eccodes/blob/2.44.0/definitions/grib2/local.85.1.def>`_
  defines the two eight-octet signed factors with identity defaults. This adapter
  accepts observed encoded values, not those defaults by assumption.
* Independent encoded-factor checks compare known scalars divided by the factor,
  within one 24-bit packing step rescaled by that divisor, including missing
  samples and valid zeroes. This verifies the codec convention, not physical
  validity for every producer.

SURFEX ``SFX.PACK=0`` describes the dense support layout, not the scaling of each
FA record. A dense ``X1`` field can still have native packing 120 and trigger
this guard. Metadata inspection/preflight does not decode its physical payload,
so successful inspection does not establish that extraction/export will pass.

``mask.undefined`` identifies the EPyGrAM returned mask and normalized NaN
sentinel; its field object does not expose the original native flag/sentinel.
An IEEE NaN need not have a returned mask bit. ``mask.nonfinite_count`` counts
full-native nonfinite values after normalization, **before cropping**. It is not
the output mask, a support map or an archive-wide statistic. FULL/SEA/NATURE
labels, actual missing samples, extension zones and valid physical zeroes remain
distinct. Unsupported support-map reconstruction is not replaced by guessed zeros.

Helpers retain their own definition/sample policy and exclude inherited parent
GRIB overrides only in the child. Custom FA definition-table loading is not an
adapter option. To investigate scaling uncertainty, obtain the native
decoder/producer revision, matched definitions and trusted values/masks.

.. _fa-recorded-provenance:

Read the recorded provenance
----------------------------

The inspection and validation inventory's native grid entries retain the
library geometry under ``fa_header.epygram``; see :ref:`fa-grid-evidence`
for axes, CRS, native zones and Earth-model evidence. A horizontal grid
identity does not identify the vertical grid, quantity or source contents.
In ``run-provenance.yaml``, the ``sources.<id>.fa_inputs`` entries retain
native record descriptors, source assertions, reference/valid times,
zone and Earth-radius decisions, and decoder-log paths.

Within ``sources.<id>.fa_decoder.backend_versions``, ``FA_backend`` identifies
the actual ``epygram`` backend and ``FA_backend_requested`` retains the
request. Parent GRIB and worker-native versions are separate observations.

The ``logs/fa-decoder-*.jsonl`` files retain individual requests and post-read
mask/scaling facts. Within ``sources.<id>.fa_decoder`` in ``run-provenance.yaml``,
``field_observations`` summarizes the last descriptor per source basename/record;
``payload_reads`` records the actual library/accessor/resource class/read-only
mode after a selected payload call. A successful accessor call
is not scaling approval: the scaling guard can fail afterward. Summaries are not
content hashes or combined multi-time/mask statistics.

NetCDF variables carry JSON ``fa_field_descriptor`` and an explicit
``fa_field_descriptor_scope``: a **representative input-record snapshot**, not
the crop's dimensions, a post-read descriptor or a combined multi-time history.
Unread undefined observations remain ``not_read`` there. Per-file clocks,
encoding and actual decode facts belong to provenance/logs. For an exported FA
variable, ordinary Python readers can inspect it without FrameIt:

.. code-block:: python

   import json
   import xarray as xr

   with xr.open_dataset("results/coupled-surface/products/coupled-surface.surface.model_grid.nc",
                        engine="netcdf4") as ds:
       descriptor = json.loads(ds["SFX.T2M"].attrs["fa_field_descriptor"])
       print(descriptor["units"], descriptor["scaling"], descriptor["sampling"])
       print(ds["SFX.T2M"].attrs["fa_field_descriptor_scope"])

This path is from the :ref:`named-source FA example <fa-named-source-request>`;
adapt it and the field to your product inventory. Source size/mtime checks
establish freshness, not checksum/corruption verification. Check final status
and incomplete steps as described in :ref:`output-status-and-readers`.
See :doc:`fa_baseline` for the real-producer evidence still needed.
