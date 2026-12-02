# Surface-pressure cyclone trackers

Add two opt-in trackers to FrameIt's existing atmospheric tracking workflow.
Both must run on the supplied Meso-NH BATSIRAI NetCDF files with their original
surface fields. Existing methods, run defaults, and track coordinates retain
their meanings.

## Approaches

- **Selected: surface methods.** Use stored MSLP in both trackers and
  Earth-relative 10-m winds for R80. Ashcroft et al. (2021), §2.3, does not
  specify a wind height. Yang et al. (2020), §3, evaluates MVC at fixed heights;
  Tsujino et al. (2021), §3a, documents using the same variance criterion on
  sea-level pressure.
- A height-based variant would use Nguyen et al.'s 2-km wind convention and
  require an explicit fixed-height pressure field for MVC. The BATSIRAI
  files do not store native-level pressure. Pressure reconstruction and
  vertical-tilt analysis are outside the selected scope.

## Implementation

- `mslp_centroid`: start at each sample's MSLP minimum, find the inner 80%
  crossing of the azimuthal mean cyclonic tangential wind, and use twice that
  radius in Ashcroft's signed, unweighted grid-point centroid. Recompute
  the 500-km reference ring and radius each iteration. Stop at 0.01 degrees
  or fail explicitly. Winds are not corrected for storm translation.
- `mvc`: start at each sample's MSLP minimum and search nearby native points.
  Minimize the mean of the azimuthal pressure variances on equally spaced
  rings through 90 km by default. Halve the search radius and candidate
  spacing for subgrid refinement. Record the radius and achieved spacing.
- Reuse FrameIt's WGS84 geometry, native-quadrilateral sampling, metadata
  binding, and track export. Require matched surface grids and units, and
  do not extrapolate or evaluate incomplete rings. Preserve continuous
  positions and their native extraction indices. These methods assume the
  selected domain contains the intended dominant pressure minimum.
  Initial integration is limited to regional AROME and Meso-NH NetCDF.
- Expose both methods through `frameit init <model> --tracking`, including
  the existing AROME+NEMO and Meso-NH+CROCO compositions. Reuse the starter
  generator, with model-specific NetCDF pressure-only templates for standalone
  runs. The centroid adds an explicit Earth-relative 10-m wind-pair declaration
  and the 500-km ring requirement; MVC exposes its 90-km outer radius and does
  not need wind metadata. Retain existing coupled output selections.
- Check positions and method diagnostics against analytic cases, exercise
  normal config/run/export entry points, and reopen both real-data tracks
  with an ordinary reader. The two BATSIRAI times check execution and
  plausibility; they are not scientific qualification across storms.
