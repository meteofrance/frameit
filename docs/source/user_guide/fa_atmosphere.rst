Native atmospheric levels and cubes
===================================

Select instantaneous horizontal gridpoint (H2D) records and associate them
explicitly to form a native atmospheric cube. FrameIt keeps their original
full/interface indices, without diagnosing pressure or height.

Native cubes require source ``format: fa`` and ``profile: arome_history``, with
qualified modern regular-lon/lat or spherical tangent-Lambert geometry.
Individually selected dense SURFEX records use ``surfex_history`` and its separate
source/layout checks. See :doc:`fa_inputs`, :doc:`fa_geometry` and :doc:`fa_baseline`.

See :doc:`fa_environment` for the FA dependencies and worker runtime.

.. _fa-cube-associations:

Inspect and declare exact associations
--------------------------------------

Start with the :ref:`inspection-only request <fa-inspect-first>`, without
declaring the cube or its record list yet. Inspect the full inventory:

.. code-block:: bash

   frameit inspect frameit.yaml --json

In ``data.plan.sources.<id>.record_inventory``, inspect each record's
``native_descriptor``. Check ``native.representation`` and
``eligibility.decode``; ``sampling.epygram.levels`` records the library's
observed level labels when available. Inspection reads metadata, not physical
payloads. Selected spectral records and native -91/-93/-94 errors block
physical decoding. Resolve the field's units, sampling and vertical location
from producer evidence before choosing the exact records.

The complete request below is an association example, **not** a release-qualified
field catalogue. A literal ID such as ``S001TEMPERATURE`` can be spectral in a real
stream. Inspect actual encodings and confirm units, sampling, coefficients and
wind basis before selecting records.

This request keeps selected native records without tracking or transforms.
The radius repeats the supported tangent-Lambert default; see
:ref:`fa-grid-zones` for the producer's actual Earth model. Save your adapted
request as ``frameit.yaml``:

.. code-block:: yaml

   schema_version: 3
   run:
     name: native-temperature
   sources:
     atmosphere:
       model: arome
       format: fa
       profile: arome_history
       files: ./data/atmosphere/*.fa
       variables:
         3d: [temperature]
         levels: {indices: [2, 0]}
       native_cubes:
         temperature:
           records: [S001TEMPERATURE, S002TEMPERATURE, S003TEMPERATURE]
           vertical_position: mass
           sampling: center
       field_metadata:
         temperature:
           units: K
           kind: continuous
           temporal_kind: instantaneous
       fa:
         earth_radius_m: 6371229
   output:
     directory: ./results/native-temperature

Source ``native_cubes`` maps each logical variable to:

* a nonempty exact ``records`` list in increasing native label order,
  without wildcards or ambiguous/repeated ownership;
* ``vertical_position: mass|interface`` and ``sampling: center``;
* source ``field_metadata`` units/kind/instantaneous meaning for the logical variable;
* for paired wind operations, the basis and physical-velocity scaling described below.

The library's selected fixed-surface type must be native hybrid type 119, with
one finite integral label per record within the declared full/interface bounds.
Declared labels must be unique and increasing; they are not silently sorted.
Variables in one vertical group must have the same sampling labels. Only requested
logical variables and actual operation dependencies need preparation. A pair
declaration alone does not request an extra exported component. Every record in a
selected cube's declared list gets metadata/encoding validation, while lazy data
reads are limited to requested levels/times. Keep unsupported/unwanted records
out of that declaration instead of expecting sparse selection to hide them.

Check the completed association and field declarations before execution:

.. code-block:: bash

   frameit validate frameit.yaml --cli

If the required metadata checks pass, run the selected request and check
completion:

.. code-block:: bash

   frameit run frameit.yaml
   frameit status ./results/native-temperature

Native labels and sparse selection
----------------------------------

List logical cubes under source ``variables.3d``. One ``variables.levels`` selector
applies independently to their native mass/full or interface axes.
The admitted convention uses one-based labels 1..N and 1..N+1,
respectively. ``<axis>_source_native_index`` preserves the corresponding zero-based
native index. ``levels.indices`` addresses original zero-based native indices,
not positions within a sparse record-association list;
``levels.values`` matches actual native labels exactly, not pressure/height.

In the example, the record list with native labels [1,2,3] is increasing.
The requested indices [2,0] retain labels [3,1] and original indices [2,0].
Sparse/reordered selections keep original identities. A name beginning
S000 is not repaired into index zero when library metadata says otherwise.
If the declared records contain only native labels [1,3], indices [0,2] still
select those labels; index 1 is unavailable, not the second declared record.
Original record IDs remain ``<variable>_native_record`` string coordinates.
Wrong fixed-surface type, unavailable labels, out-of-range positions, incompatible
axes or changed hybrid definitions across files fail before physical output.
Individually named 2-D records use ``variables.2d``.

Hybrid coefficients and reference pressure
------------------------------------------

The native header and checked library vertical grid use:

.. math::

   A_{i,\mathrm{Pa}} = \mathrm{PAHYBR}_i\,\mathrm{PREFER},
   \qquad B_i=\mathrm{PBHYBR}_i.

``PAHYBR`` is dimensionless; ``PREFER`` is the **source reference pressure in Pa**,
not a hard-coded 101325-Pa factor. There are N+1 interface coefficients for N
full levels. Library pressure-valued A and B must agree exactly with the original
normalized A/B/PREFER words and interface labels, once per transaction. Each
selected hybrid field must agree with that resource vertical grid.

For example, PREFER=100000 Pa and normalized A=[0,0.1,0.2,0] give
A=[0,10000,20000,0] Pa. Nonfinite/incomplete arrays, invalid counts, nonpositive
reference pressure, nonfinite A*PREFER or contradictory library coefficients fail.
Full-level coefficient means are not inferred.

Ordinary NetCDF products retain:

* ``fa_hybrid_interface`` labels 1..N+1;
* ``fa_hybrid_interface_source_native_index``: zero-based coefficient storage index;
* ``fa_hybrid_a_normalized`` (1), ``fa_hybrid_a`` (Pa), ``fa_hybrid_b`` (1);
* ``fa_reference_pressure`` (Pa), native data labels/indices and original record IDs.

The complete coefficient axis survives native sparse selection as non-horizontal
metadata; it does not re-expand data onto unselected
levels. Native indices remain dimensionless, without hPa/metre labels or incomplete
CF pressure ``formula_terms``. Mass/interface **field association** is an explicit
user declaration; the library's header-wide ``mass`` default is not independent
per-field evidence. Descriptors retain that distinction and its origin.

Native extraction performs no ln(ps)/ps conversion, MSLP substitution, pressure,
geopotential/geometric-height diagnosis, hydrostatic integration, nonhydrostatic-
departure assumption, vertical averaging or extrapolation. These are different
quantities/operations, and ``levels: {domain: physical}`` remains blocked for FA.

Wind location, basis and selected operations
--------------------------------------------

Cube wind pairs require matching explicit ``vector_basis: earth|grid``,
``component_scaling: physical_velocity`` and centre sampling, consistent with
source ``wind_pairs`` when a paired operation needs them. Here ``earth`` means eastward/northward components and
``grid`` means grid-aligned components along the model's x/y axes; see
:ref:`wind-component-directions`. Unresolved staggering or map-scaled components
fail.
These declarations describe stored components. Native copying of one
component needs no unselected companion. For a supported paired operation,
declare ``wind_pairs`` and select a ``transforms`` entry (for example
``basis: earth``) or ``derived`` result such as ``wind_speed`` explicitly.
See :ref:`config-transforms` for the settings. Unsupported preparation fails;
the experimental radial/tangential methods do not admit FA inputs.
Location/collocation, vector-basis rotation and reference-frame motion are
separate concepts; see :ref:`wind-grid-contract` and
:ref:`wind-preparation-method` for equations and method limits.

``geolocation`` is a finite-neighbour WGS84 direction approximation, not an exact
producer-specific conformal correction. Independently specified spherical Lambert
vectors in both hemispheres check signs/components. The ``5e-4 m/s`` bound applies
to the specified 1-km-spacing, 8-km-wide, 5-m/s fixture and its direction-discretization/
ellipsoid effects, not arbitrary production accuracy. Cube assembly does not
establish support for every transform or polar combination.

FA-driven atmospheric trackers remain unsupported. Cubes alone do not provide
verified MSLP, pressure-level diagnostics or tracker input conventions. For an
atmospheric FA source use a fixed or prescribed centre. A coupled run with a
surface FA source can instead calculate a track from a qualified atmospheric
GRIB/NetCDF source.

Outputs, evidence and failure scope
-----------------------------------

Use :ref:`output-status-and-readers` to open the source-qualified products.
Check the original record IDs, native labels and coefficients above against
the associations and hybrid convention in :ref:`fa-recorded-provenance`.
The decoder logs record actual selected records, masks, scaling and versions.

EPyGrAM remains external software, copyright Météo-France (2014-), under
`CeCILL-C <https://github.com/UMR-CNRM/EPyGrAM/blob/2.1.0/LICENSE.txt>`_. Its
`publisher's 2.1.0 metadata <https://pypi.org/pypi/epygram/2.1.0/json>`_ and
``formats/FA.py`` / ``geometries/VGeometry.py`` describe the version-specific
library interfaces; library defaults/tables are not producer-specific sampling proof.
Real-producer vertical and vector sampling still needs trusted references and
scientific review; see :doc:`fa_baseline` and :doc:`fa_spectral`.
