Missing values and run status
=============================

Check whether the run published the product you requested, then examine its
field-specific masks and quality flags. A physical zero, a missing value and
an incomplete run describe different conditions.

.. _run-completion-is-a-separate-check:

Check the run status
--------------------

Read ``run-status.yaml`` after a normal process exit, or use
``frameit status <output.directory>``. ``completed`` records a finished
requested execution. An accepted shortened track is ``incomplete``; the default
``region.tracker.on_incomplete: error`` rejects that prefix before export.
A missing final status or ``failed`` state does not establish completion.
The ``status`` command can return success for an accepted incomplete run:
check the recorded state explicitly.

Use ``products`` for the inventory of published files, ``planned_products`` for
the original plan and ``pending`` for unresolved steps or cleanup. An input-close
failure marks the run failed with cleanup pending; complete earlier products can
also survive an interruption. Check the captured request, effective configuration
and provenance before reusing those products. A last-recorded ``running`` state
does not establish that a process is still alive.

Use a fresh output directory for a retry. Never remove a lock while its writer
is alive. See :doc:`../user_guide/output_files`, :doc:`../getting_started/hpc`
and :doc:`../troubleshooting`.

Read missing data and interpolation flags
-----------------------------------------

.. figure:: ../_static/figures/missing-zero.svg
   :target: ../_static/figures/missing-zero.svg
   :width: 540px
   :alt: A valid zero retains its value, a missing source sample remains NaN, and an unmapped target has no source support. None is substituted for another.

   Schematic. Source masks, field-local missingness and interpolation quality
   are separate from the numerical value.

The :doc:`instructional first run <../getting_started/first_run>` contains a valid
zero and a missing sample. Check both after export. Native ocean fields retain
field-specific fill-value masks; those are not inferred wet fractions. The opt-in
Meso-NH SEA interpretation has its own documented sentinel/support rules, not a
dataset-wide replacement of 999. See :doc:`../user_guide/ocean_netcdf`.

Polar outputs distinguish unmapped geometry, missing contributors, insufficient
valid-weight support and undefined centre directions. Read each field's
``<field>_interpolation_status``, ``<field>_valid`` and
``<field>_support_fraction`` with its values. Interpolation-weight support is
not an area fraction. Complete-ring diagnostics require valid samples at
every direction. See :ref:`coverage-and-validity-outputs` for flag values and
:ref:`polar-coverage-check` for a worked example.

Check diagnostic availability and comparability
-----------------------------------------------

For :doc:`../diagnostics/best_track`, check each metric's availability,
spatial support and comparability separately. A zero wind radius requires
complete support and no exceedance. A blank comparison cell can indicate
missing support, an unqualified temporal statistic or a value below export
resolution. Read the canonical `model_best_track.nc output
<../outputs.html#best-track>`_ for values, bounds and quality flags.
