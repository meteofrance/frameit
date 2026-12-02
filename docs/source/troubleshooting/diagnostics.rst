Post-run diagnostics problems
=============================

.. _e2001:

E2001 — Invalid diagnostic settings
------------------------------------

Check the reported key under ``diagnostics.best_track`` against the
:doc:`worked diagnostic request <../task_guides/best_track_comparison>`.
Use the supported agency, input kind and selectors. A wind selector needs
either ``speed`` or both ``u`` and ``v``. Run
``frameit validate frameit.yaml --schema-only --cli`` again after correcting
the YAML.

.. _e2002-parent-cannot-supply-the-diagnostic:

.. _e2002:

E2002 — The saved extraction cannot supply the diagnostic
---------------------------------------------------------------

Run ``frameit status ./results`` with the directory of the original
extraction (the parent). Its ``run-status.yaml`` must report
``state: completed`` and an empty ``pending`` list. Check the matching
``run-request.yaml`` and ``run-provenance.yaml`` and the trajectory in
``records/trajectory.nc``, listed under ``records`` in the status.
The optional public ``products.track`` export is independent of this
record. A completed full-domain run without centres cannot supply a
trajectory. Older completed parents may use a recorded public NetCDF
track with sufficient matching request and product evidence.

Keep the parent scientific request unchanged. Check the actual parent
and selected diagnostic inputs with
``frameit run-diag frameit.yaml --run-directory ./results --check --json``.
Use its actual directory after relocation or an output override.
See :doc:`../diagnostics/index`. Do not change or recreate saved records
to pass this check.

.. _e2003-diagnostic-input-not-admitted:

.. _e2003:

E2003 — The selected input does not meet the diagnostic requirements
--------------------------------------------------------------------------

Under ``diagnostics.best_track``, check ``input.kind``, ``input.source``
and the exact field selectors under ``fields``. Read the metadata or memory
requirement in the error. The method needs actual cell geography,
physical units and the admitted input representation. See
:doc:`../diagnostics/best_track` for the physical and temporal requirements;
for the buffer limit, check ``diagnostics.best_track.processing.working_memory_mib``.
If a recorded file has changed, use a new completed extraction rather
than editing the saved identity.

Run ``frameit run-diag frameit.yaml --check --json`` again, retaining
any ``--run-directory`` argument. Read the admission facts in ``data.plan``.
The check does not verify every data value, mask or search-disc coverage.

.. _e2004:

E2004 — Requested quantities unavailable
----------------------------------------

``diagnostics.best_track.on_unavailable: error`` requires every requested
metric at every saved time. Check the coverage and temporal reasons
in the error and the diagnostic attempt's ``run-status.yaml`` if present.
Use ``report`` only if partial results with quality flags are useful for
your analysis. It does not make an unavailable metric valid. Run
``frameit run-diag frameit.yaml`` again with the same parent selection,
retaining any ``--run-directory`` argument. Run
``frameit status path/to/attempt`` with the new attempt's directory.
If it lists ``best_track/model_best_track.nc``, read the availability,
support and comparability flags there.
See :doc:`../diagnostics/best_track`.

.. _e2005:

E2005 — Invalid local RSMC reference
------------------------------------

Check ``diagnostics.best_track.reference.file`` and
``diagnostics.best_track.reference.idswi``. Supply the local RSMC La Réunion
observation archive as a semicolon-separated CSV containing the
`29 required RSMC columns <../outputs.html#rsmc-csv>`_, and the exact
storm identifier. For that storm, ``dat`` must be an exact synoptic UTC
timestamp (``YYYY-MM-DD HH:MM:SS`` at 00, 06, 12 or 18 UTC), with no
duplicate times. Unmatched model times are allowed; do not invent
observations or round model times to make a match.

See the reference example in :doc:`../task_guides/best_track_comparison`
and run ``frameit run-diag frameit.yaml --check --json`` again, retaining
any ``--run-directory`` argument.

.. _w2001:

W2001 — Planned crop does not list a selected field
---------------------------------------------------

Check the exact names under ``products.model_grid.fields`` and the diagnostic
field selectors under ``diagnostics.best_track.fields``. Validation will not
add fields to the crop. For an existing run, use ``frameit status ./results``
with its directory and check the recorded model-grid product rather than the
planned field list. Run
``frameit run-diag frameit.yaml --run-directory ./results --check --json``
with that directory to check the selected diagnostic input.

.. _w2002:

W2002 — No exact synoptic samples
---------------------------------

``best_track/rsmc_comparison.csv`` contains only its header because the
model has no exact 00, 06, 12 or 18 UTC sample. Open
``best_track/model_best_track.nc`` in that diagnostic attempt for all saved
times and quality flags. Do not round times to create CSV rows.
