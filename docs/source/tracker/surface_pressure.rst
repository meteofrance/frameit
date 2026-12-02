Surface pressure tracking
=========================

Both methods are experimental, opt-in implementations for AROME and Meso-NH
NetCDF. Choose according to your fields and domain coverage:

* :ref:`mslp_centroid <mslp-centroid>` weights positions by mean sea-level
  pressure (MSLP) deficit and uses collocated Earth-relative 10-m winds.
  It requires the full 500-km environmental-pressure ring and wind sampling
  out to 250 km to determine the integration radius.
* :ref:`mvc <minimum-pressure-variance-centre-mvc>` (minimum pressure variance
  centre) uses MSLP alone. It searches near the pressure minimum, initially
  within 15 km, and minimizes the azimuthal pressure variance in rings out to
  the selected radius (90 km by default).

Both start from the lowest finite MSLP at each time. They do not link competing
minima between times. Stored MSLP can be sensitive to the producer's reduction
to sea level over terrain.

Inputs and coverage
-------------------

* MSLP in pressure units: ``prmsl`` for AROME or ``MSLP`` for Meso-NH.
  Valid pressure cells must contain positive absolute pressure, and a constant
  field cannot identify a storm centre. Linked vertical metadata must agree
  with the mean sea-level definition.
* For ``mslp_centroid``, collocated Earth-relative winds at 10 m above ground
  (``u10``/``v10`` or ``UM10``/``VM10``) in velocity units. Wind metadata
  must identify eastward and northward components, or you must declare the
  actual basis with ``sources.<source>.wind_pairs``. Prepare grid-relative
  winds into Earth-relative components before tracking. FrameIt's documented
  Meso-NH missing-projection metadata exception (:ref:`wind-grid-contract`)
  is checked against the files that own the components, and any such use is
  recorded in the track metadata and run provenance.
* A stationary regional structured grid with geographic coordinates, spanning
  less than 180° longitude and excluding the poles. Both trackers use WGS84
  distances and bilinear interpolation within native cells in unwrapped
  longitude/latitude. Declared nonphysical halo cells are excluded. The
  existing grid-spacing limits apply: at most 10% difference between nominal
  x and y spacings and at most 20% within-axis spacing variation.
* One or more strictly increasing times. At each time the first guess is the
  lowest finite MSLP on the physical source grid. Use a domain where that
  minimum belongs to the intended storm; these methods do not link competing
  minima between times. ``region.width_km`` controls extraction and does not
  restrict the tracking search or extend input coverage.

Both methods require instantaneous fields. In the absence of temporal metadata,
the selected model's canonical pressure and 10-m wind fields are treated as
instantaneous. Explicit temporal means, accumulated fields and nonzero-duration
time bounds are rejected; MVC does not calculate a centre of an interval-mean
pressure field. Pressure and wind samples outside declared CF validity bounds
are treated as missing. Ambiguous packed validity limits are rejected.

.. _mslp-centroid:

MSLP centroid
-------------

Select ``region.tracker.method: mslp_centroid`` for the pressure weighting
of `Ashcroft et al. (2021), §2.3 <https://doi.org/10.1002/qj.4171>`_, who use
this method to track Haiyan and Hagupit. At each iteration, take the arithmetic
mean :math:`P_{500}` on a 500-km ring sampled every 2°. From the same guess,
calculate the azimuthal mean cyclonic tangential wind every 2.5 km from
2.5 to 250 km, sampling every 5° and using the local geodesic bearing at
each sample. :math:`R_{80}` is the innermost rising crossing of 80% of the
positive wind maximum: search in increasing radial order from below to at or
above the threshold before the peak, and interpolate linearly between rings.

Ashcroft et al. do not specify a wind height. FrameIt uses Earth-relative
10-m winds without subtracting translation. This also differs from the
2-km storm-relative winds used in :doc:`pressure_centroid`.

For each native grid point within :math:`2R_{80}`, set :math:`w_i=P_{500}-P_i`.
Update longitude and latitude with the same formula:

.. math::

   (\hat\lambda,\hat\phi) =
   \frac{\sum_i w_i(\lambda_i,\phi_i)}{\sum_i w_i}.

Longitude is unwrapped about the current guess. The weights are signed, with
equal contribution per native point apart from the pressure deficit; they have
no cell-area factor. Stop when the Euclidean change in longitude and latitude
is at most 0.01° (40 iterations maximum).

The calculation fails if any required pressure or wind sample is missing,
fewer than three native points contribute, the net pressure deficit is
nonpositive, or the wind maximum or rising crossing is unresolved. It also
fails if the update leaves its integration disk, reaches or crosses the
equator, or fails to converge.

.. _minimum-pressure-variance-centre-mvc:

Minimum pressure variance centre (MVC)
--------------------------------------

Select ``region.tracker.method: mvc`` to use the search of
`Yang, Wu and Xie (2020), §3 <https://doi.org/10.2151/jmsj.2020-020>`_,
applied to MSLP. Yang et al. evaluated the method on height slices in Wilma;
`Tsujino et al. (2021), §3a <https://doi.org/10.1175/JAS-D-20-0049.1>`_
used an MSLP variance criterion for Lan with different search and sampling radii.

For each candidate, compute the population variance of pressure around each
ring and average those variances:

.. math::

   J=\frac{1}{36}\sum_{k=1}^{36}\frac{1}{72}
      \sum_{j=1}^{72}\left(P(r_k,\theta_j)-\overline{P}(r_k)\right)^2.

Pressure is in Pa. Use 36 evenly spaced nonzero radii through the outer radius
and azimuths every 5°. The default outer radius is Yang et al.'s 90 km.
Set ``region.tracker.radius_km`` to a positive value up to 500 km to assess
sensitivity or match the outer eyewall of another storm.

First compare native points within 15 km of the MSLP minimum. Around the
lowest-variance candidate, halve the search radius and the candidate spacing
from the nominal native spacing. Compare points on the resulting local
east/north lattice inside the search circle, using bilinear samples from the
original field throughout. Repeat until the candidate spacing is at most
250 m. That spacing is a numerical search setting, not a position uncertainty.
Skip a candidate if a required ring cannot be sampled in full. Centre finding fails
if no candidate at a stage has complete finite support, the nominal native
spacing exceeds 15 km, or the native eye search has fewer than two grid points.
A storm whose eye centre lies outside the initial neighbourhood may not be
represented by this local search. The number of candidates scales approximately
as the inverse square of grid spacing; fine-grid searches can be expensive.
For example, 500-m spacing entails on the order of ten million ring targets per
timestamp with these sampling settings.

Run and interpret a track
-------------------------

Generate a starter for the method you selected:

.. code-block:: bash

   frameit init mesonh --tracking mslp_centroid --output mslp-centroid.yaml
   frameit init mesonh --tracking mvc --output mvc.yaml

Use ``arome`` instead of ``mesonh`` for AROME NetCDF. These starters select an
MSLP crop; the centroid includes a wind-pair declaration and MVC exposes
``radius_km: 90``. Set the source paths, verify the declarations and use a
fresh output directory for each method. For a track-only run, replace the
``products`` section with ``products: {track: true}``. To publish a track
alongside the crop, also select ``track: true`` in ``products``.

.. code-block:: bash

   frameit validate mslp-centroid.yaml
   frameit run mslp-centroid.yaml

Run the same commands with ``mvc.yaml`` for MVC.

The public track carries continuous ``longitude`` and ``latitude``, nearest physical
native indices ``cx`` and ``cy``, and ``grid_center_offset_m``. Cartesian
extraction on the matching native horizontal grid reuses these WGS84 nearest
indices; other source grids retain their independent mapping. ``mslp_centroid``
records ``r80_km``, ``radius_km``, ``environment_hpa`` and ``iterations``; pressure
and radius diagnostics describe the final update from its previous guess.
``mvc`` records ``pressure_variance`` in Pa², ``radius_km`` and
``refinement_spacing_m``. Track attributes record source pressure, methods and
sampling; resolved inputs also appear in run provenance. See
:doc:`../user_guide/output_files` for the product and saved centre record.

Numerical checks and scientific limits
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Analytical checks recover the first R80 crossing within 2 km on a 5.5-km
fixture and agree with an independent signed grid-point centroid across the
longitude seam within 1 m. The MVC fixture recovers the off-grid centre of a
radial pressure paraboloid within 350 m. Missing and declared-invalid ring
coverage is tested. These checks do not establish accuracy for weak, asymmetric,
or landfalling storms or the equivalence of MVC centres on MSLP and model height
slices.
