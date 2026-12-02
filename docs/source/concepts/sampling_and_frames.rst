Sampling locations, vector basis and frame motion
=================================================

Choose where to sample a field, which directions its components should follow
and whether to subtract the event's motion. Moving a region changes the sample
locations; it does not rotate the components or subtract a velocity.

.. figure:: ../_static/figures/sampling-frames.svg
   :target: ../_static/figures/sampling-frames.svg
   :width: 540px
   :alt: Three independently labelled operations: spatial sampling, vector-basis rotation, and a separate motion subtraction. Native grid points and polar points are different locations.

   Schematic, not to scale. Polar positions follow the centre. FrameIt does not
   subtract the centre's translation from exported winds or ocean currents.

Where are the samples?
----------------------

A Cartesian crop selects existing native points around a grid-aligned centre.
Polar sampling interpolates selected fields at new points, described by distance
and angle around the continuous geographical centre. Moving either selection
changes where data are sampled, not the wind's physical meaning.
See :doc:`../task_guides/polar_sampling` for target spacing and coverage.

.. _wind-component-directions:

Which directions do U and V describe?
-------------------------------------

A vector basis specifies the directions along which components are measured.
It is distinct from the velocity reference frame (for example, relative to the
ground or to a moving storm):

* **Eastward/northward components** (also called **Earth-relative components**):
  U is positive toward geographic east and V toward geographic north at each
  point. Source wind-pair declarations use ``basis: earth``.
* **Grid-aligned components** (also called **grid-relative components**): U and V
  follow the model's local x/y axes, which may not align with east/north.
  Source wind-pair declarations use ``basis: grid``.

Declaring ``basis: earth`` identifies eastward and northward components. It
does not subtract or restore event motion. Rotating a grid-aligned wind pair
expresses the same physical wind using different directions. Preparing
staggered winds can also require interpolating U/V to a common location.
Copying a native component needs neither operation.

Use :doc:`../task_guides/scalars_and_vectors` to declare a pair and select its
representation. See :ref:`wind-grid-contract` for native and mass-point
sampling, and :ref:`wind-preparation-method` for interpolation and rotation
equations.

Is event motion subtracted?
---------------------------

FrameIt does not subtract centre motion from exported winds or currents.
A ground-relative 10 m/s eastward wind remains 10 m/s when sampled in a window
following a storm moving east at 5 m/s. Subtracting storm motion would instead
give a 5 m/s eastward **storm-relative** wind. That subtraction is a separate
downstream scientific choice.

Radial and tangential wind components express the velocity in directions
relative to the centre, without subtracting its motion. See
:ref:`explicit-polar-wind-methods` for their signs and undefined directions
at the origin. Some trackers subtract motion internally, as specified in their
:doc:`method records <../reference/tracking>`.

The :doc:`../diagnostics/best_track` method requires evidence of the physical
wind frame and separates native temporal proxies from agency-qualified values.
