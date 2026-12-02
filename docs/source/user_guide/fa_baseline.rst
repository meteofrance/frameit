FA compatibility and limitations
================================

Check the supported operations and their prerequisites below. Then use
:ref:`fa-inspect-first` to inspect your source, or :doc:`fa_environment` for
setup. The reader is EPyGrAM 2.1.0 in isolated workers. A successful metadata
inspection still leaves physical decoding and scaling checks to execution.

.. _current-operation-matrix:

Supported and blocked operations
---------------------------------

**Inspection only — header/index and encoding facts**
   Read-only metadata includes names/lengths, clocks, source/directory facts and
   selected encoding flags or native errors for a supported source inventory.
   Unsupported SURFEX releases and packed layouts fail public inspection
   (:ref:`E1205 <e1205>`). An LFI index or suffix alone does not identify
   a supported FA producer, quantity or release.

**Supported with checks — regional instantaneous atmospheric gridpoint records**
   Selected 2-D decode, labelled datasets and native model-grid extraction/export
   require ``profile: arome_history``, qualified modern regular-lon/lat or spherical
   tangent-Lambert geometry, and explicit source units/kind/instantaneous meaning.
   Selected native errors and unresolved scaling fail by default.
   See :ref:`fa-field-declarations` and :ref:`fa-scaling`.

**Supported with checks — dense AROME-produced SURFEX histories**
   Selected horizontal real ``X1`` records include categorical codes and
   individually named layer/patch records. They require evidenced AROME-47 /
   SURFEX-8.1 tags, complete consistent FBUF, ``SFX.PACK=0``, storage-sized DIM1
   and DIM2=-1, and matching CI/state clocks. ``PACK=0`` is a layout fact, not FA
   codec packing 0 or verified scaling. See :ref:`fa-structural-metadata`
   for the directory fields.

**Supported with checks — explicit native atmospheric cubes**
   Selected gridpoint records retain original full/interface labels and sparse
   native axes. Exact record associations and centre sampling are declared;
   native A/B/PREFER and the library vertical grid are checked. Pressure/height
   and full-level coefficients are not inferred. See :ref:`fa-cube-associations`.

**Supported with method checks — collocated physical wind pairs**
   Native declarations preserve component sampling/basis. A transform, magnitude
   or polar operation must be selected explicitly and supported. Paired operations
   require matching :ref:`component directions <wind-component-directions>`
   (eastward/northward or grid-aligned), physical-velocity scaling and companions.
   Unresolved staggering/map scaling and additional producer vector conventions
   remain unsupported. See :doc:`fa_atmosphere` for the declarations and
   numerical limits and :ref:`config-transforms` for supported transform and
   derived-method settings. Radial/tangential wind methods do not support FA.

**Supported with checks — coupled atmospheric GRIB/NetCDF plus surface FA, or FA/FA**
   Sources retain independent grids/products and selected clocks. Centre-dependent
   operations use exact coverage by default or an explicit common-time subset.
   Each source must satisfy its own adapter contract. There are no common native
   indices, nearest-time substitution or automatic quantity equivalence.
   See :doc:`fa_surface` for the centre, time and optional polar target choices.

**Reader metadata only — small typed structural records**
   Internal access to ASCII/integer/0-or-1 logical/real/date structures and
   directory facts requires observed release/type/length checks. These are not
   offered as physical fields in public inspection. See
   :ref:`fa-structural-metadata`.

**Unsupported physical execution — spectral records, including 103/18 encodings**
   Only encoding/header facts are available. Physical decoding, raw coefficient
   export, transformed datasets, extraction and polar products are blocked.
   Qualified coefficient/scaling/header-to-transform contracts and trusted
   native-grid references are missing. A library-only Fourier evaluation does
   not supply them. See :doc:`fa_spectral`.

**Unsupported — packed SURFEX, support maps, X0/X2 or physical N1/L1/C1 arrays**
   Packed source layouts fail public inspection. Individual unsupported record
   types in an otherwise supported source can have blocked descriptors.
   It needs release-matched type/order/support-map/missing-value definitions and
   independent decoded/scatter-gather references. C1 here is a native character
   type code, not a physical scalar capability.

**Unsupported — inferred soil/snow/layer/patch/tile axes or averages**
   Original dense 2-D record names can be selected; assembled scientific axes and
   weighting are not inferred. They need original indices, bounds, fractions,
   masks and trusted layer/tile data.

**Unsupported — accumulated/averaged/extreme FA fields, rates and static/PREP products**
   Only explicitly instantaneous FA physical records are admitted. Other temporal
   meanings need field-specific support/bounds/resets/signs/units and independent
   multi-time or static references. A header interval marker is insufficient.

**Unsupported — other projections, global/reduced grids, other producers or plain LFI**
   These are unsupported. They need versioned native header/active-array mappings,
   actual Earth models, sampling/zone conventions and independent geographic/
   value references.

Regular lon/lat FA supports the complete ``CI`` grid only. Spherical tangent
Lambert supports selected ``CI`` or ``C`` zones with the documented default
Earth radius or a compatible explicit declaration;
rotated, stretched, academic, secant/ellipsoidal, dateline-crossing and polar
variants are not supported. See :ref:`fa-grid-zones` for exact requirements.

For FA-only regions, use ``region.center`` or ``region.track.file``. Calculated
tracking needs a qualified atmospheric GRIB/NetCDF source in a coupled run;
native cubes do not supply an FA tracker binding. Transforms, diagnostics and polar
sampling require their own selected, supported operation.

Interpret failures without guessing physics
-------------------------------------------

* **Native -91/-93/-94 on a selected physical record:** execution fails rather
  than accepting a library metadata classification. Unselected records can remain
  indexed without payload reads. Index lengths do not establish the cause.
  Ask the producer/upstream for the exact native build,
  header/error specification and a trusted decode or known-good copy. The error
  alone does not establish corruption or harmless metadata. See :ref:`E1205 <e1205>`.
* **Unresolved FMULTM/FMULTE scaling:** encoded packing-120 GRIB2 factors take
  precedence over the native warning; otherwise the default remains failure.
  ``allow_unscaled`` is a justified explicit identity-fallback permission, not a qualification or a
  unit conversion. No warning is not proof of identity scaling; see
  :ref:`fa-scaling` and :ref:`E1206 <e1206>`.
* **Incomplete/contradictory SURFEX directory or clocks:** obtain the required
  source/directory records and consistent state/header validity. Relabelling the
  stream as atmospheric cannot repair the missing evidence.
* **Geometry mismatch:** confirm source Earth model, zones, scanning and encoded
  corners; do not fit a radius or relax the numeric checks to obtain a plausible map.
  See :ref:`fa-grid-zones`.
* **Budget, timeout or transfer failure:** inspect storage size and selected work,
  then change declared budgets deliberately. A crop may require a complete native
  horizontal decode; point limits are not an RSS quota. See
  :ref:`E1007 <e1007>`, :ref:`E1008 <e1008>` and :doc:`fa_environment`.

Scientific evidence still needed
--------------------------------

Real-producer use needs release-matched quantities, units, signs, time support,
scaling, masks, Earth model and vector/vertical sampling. Confirm these with trusted
values/masks, geographic checkpoints, appropriate multi-time/cycle/reset references,
justified tolerances and scientific review.

Compact numerical checks, names, shapes, readable indexes and plausible values
do not establish those producer facts.
``KNIVER`` counts levels, not the producer release. Size/mtime checks establish
freshness, not integrity; package versions do not identify the native Fortran build.
Unexplained native errors and missing scaling/spectral/typed/interval evidence
remain unresolved. See :ref:`fa-recorded-provenance` for the recorded facts.
