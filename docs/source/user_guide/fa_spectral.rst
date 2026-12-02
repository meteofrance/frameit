Spectral FA support and limitations
===================================

**FrameIt cannot execute spectral FA fields in this version.** It can retain selected
encoding/header facts, but it does not decode, export raw coefficients, transform,
extract or polar-sample a spectral physical field. There is no spectral YAML
activation key. Installing ecTrans or EPyGrAM does not establish a qualified
coefficient/producer contract.

Obtain a corresponding gridpoint input with the required quantity, native level,
time and sampling from the producer, then use :ref:`fa-inspect-first` or
:ref:`fa-cube-associations`. If no suitable gridpoint input is available,
this operation remains unsupported.

Coefficients are not gridpoint values
-------------------------------------

Spectral flags such as 103/18 identify representation/encoding, not decoded
coefficients. Indexed/compressed word counts and ``nx*ny`` do not establish
coefficient dimensions. A plausible grid-shaped array does not verify a transform.

Selected spectral records fail before physical decoding. A grid-like transferred
shape/dtype cannot bypass a spectral, unknown or blocked descriptor.
A transform installation does not resolve separate native -91 header/encoding
failures; those need their own upstream explanation and trusted decode.

Run ``frameit inspect frameit.yaml --json`` for a supported source inventory.
In the record's ``native_descriptor`` under
``data.plan.sources.<id>.record_inventory``, read ``native.spectral_contract``
and ``eligibility.decode``. The descriptor preserves exact ``KTYPTR``/``KTRONC``
words, with unresolved coefficient count/order/space/
normalization/transform truncation and explicit blocked status. FANION
``truncation`` can mean *under-truncation*, not a complete transform truncation.
The regional inspector retains only its admitted active rectangular header
prefixes; it does not claim complete Gaussian/reduced/spectral active-array
retention, including ``KNOZPA``. Those layouts require authoritative active counts
before interpretation, not a rectangular reshape.

.. _requirements-for-each-encoding-and-producer-release:

Missing qualification evidence
-------------------------------

Spectral execution remains blocked because each encoding and producer release
would need all of this evidence:

#. A readable native coefficient decode with authoritative dimensions, scaling,
   missing-value semantics and native build/release identity. Flags alone do not
   qualify it; no compressed-length or grid-size allocation fallback is allowed.
#. A documented FA header/active-array-to-transform contract: coefficient order,
   Fourier versus Legendre space, full/under-truncation, normalization, original
   grid, Earth model and CI/C/extension zones.
#. Independently trusted coefficient and transformed native-grid fields, matched
   by quantity/level/time/mask, with justified packing/transform tolerances,
   appropriate fixture permissions and human scientific review.
#. Compatible maintained wrapper/native versions and bounded/measured coefficient,
   workspace, mask, full-grid and transfer resources. Failure, missing dependency,
   crash and unchanged gridpoint contracts need verification before admission.

Additional vector/physical-coordinate operations require their own field sampling,
full/interface coefficients, units/reference pressure and basis/staggering evidence.
No pressure/height, gradient, vector conversion or diagnostic becomes mandatory
because coefficients or dependencies exist.

Separate library evaluation: scope and equations
------------------------------------------------

The limited **ecTrans / ectrans4py 1.6.0 regional scalar double-Fourier evaluation**
uses prescribed analytical coefficients, not FA files. It checks a numerical
library convention, **not spectral field extraction or a stable diagnostic**. The
`versioned wrapper source <https://github.com/ecmwf-ifs/ectrans/blob/1.6.0/src/ectrans4py/__init__.py>`_
and `publisher metadata <https://pypi.org/pypi/ectrans4py/1.6.0/json>`_ define the
evaluated software/API contract. Other native releases, including
`ecTrans 2.0.0 <https://github.com/ecmwf-ifs/ectrans/releases/tag/2.0.0>`_, have
distinct schedules/APIs and are not interchangeable qualifications.

Its complete 12x12, 18x12 and 12x12 grids use 1000-m spacing and truncations
(3,3), (5,3), (2,2). Native inquiry gives 44/64/24 real coefficients for
144/216/144 gridpoints. The library reorders coefficients (``LREORDER=True``);
derivatives are disabled (``LGRADIENT=False``). This does not interpret unknown
FA truncation/header words or qualify extension zones/Earth models.

Independent closed-form truth uses :math:`X=2\pi m i/n_x` and
:math:`Y=2\pi n j/n_y`. For the evaluated four-real coefficient blocks and
positive m,n the scalar basis is:

.. math::

   4(A\cos X\cos Y - B\cos X\sin Y
     - C\sin X\cos Y + D\sin X\sin Y).

Pure-X modes are :math:`2(A\cos X-C\sin X)`; pure-Y modes are
:math:`2(A\cos Y-B\sin Y)`. The zero-wavenumber constant is A.
Zero, constant 1.25, unit-amplitude cosine/sine signs, all four mixed slots and
each axis's truncation edge are compared directly to these equations, not to a
forward-transform/round-trip oracle. The specified bound is ``rtol=0, atol=5e-13``:
float64 roundoff allowance for at most five waves and 216 points. It is not an
accuracy claim for packed fields, all truncations, another version or production
resources. Global Gaussian/Legendre, gradient, vector and physical-coordinate
operations are outside this evaluation.

The evaluation requires ctypesForFortran 1.3.0 with the pinned wrapper.
Gridpoint FA workers do not run ecTrans. Analytical agreement does not resolve
release-matched producer conventions or replace scientific review.

Metadata and output boundary
----------------------------

Inspection retains available spectral facts in record metadata, not physical
output variables. The library evaluation exports neither coefficients nor physical fields.
There is no spectral-to-grid fallback. Native coefficient/scaling/mask definitions,
trusted transformed fields and production-resource evidence remain unresolved;
use admitted gridpoint records under :doc:`fa_inputs`.
