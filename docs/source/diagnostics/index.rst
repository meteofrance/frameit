Post-run diagnostics
====================

``frameit run-diag`` analyses a completed extraction using the centres saved
by that run. The only built-in method is the experimental :doc:`best_track`,
which calculates model estimates for comparison with RSMC La Réunion.
For the scientific settings and a worked request, see
:doc:`../task_guides/best_track_comparison`.

Check the parent run
--------------------

Require ``state: completed`` and ``pending: []`` in the parent's
``run-status.yaml``. A run that used centres saves ``records/trajectory.nc``
and lists it under ``records``, independently of whether ``products.track``
was requested. The separate public track product is not required to run
diagnostics. A full-domain run without centres cannot supply this record.

Keep the parent's scientific request, saved trajectory, status and provenance
with the products. An older parent may use its recorded public track if its
saved scientific request and product evidence are sufficient. A legacy
header fingerprint cannot prove those bytes were the ones originally published.

Choose the diagnostic input
---------------------------

Set ``diagnostics.best_track.input.kind`` and ``input.source`` to the
representation and named atmospheric source that can supply the required fields.

* ``model_grid`` reads the recorded NetCDF or sharded Zarr v3 native-grid
  product, even if raw files are gone. It does not consult the metadata
  catalogue. Polar products are not inputs to this method.
* ``original`` reads selected NetCDF or supported spherical regular-grid GRIB
  files of the named atmospheric source. It can use extra fields in those
  files but does not expand file patterns, add another ensemble member, or
  change the cycle or time window. The GRIB path admits a narrow set of 10 m
  wind and mean sea-level pressure parameters and budgets complete message
  decodes. Original FA and native staggered-wind preparation are not
  admitted. See ``frameit capabilities --json``.

The method's default ``diagnostics.best_track.processing.working_memory_mib``
is 256 MiB for working buffers, rather than a process RSS limit. The
``processing.max_open_files`` limit defaults to four; the current reader
uses at most one input file at a time. See the `diagnostic configuration
<../user_guide/configuration_file.html#post-run-diagnostics>`_ and the
:doc:`best_track` method for field definitions and eligibility.

Check and execute
-----------------

Add the ``diagnostics`` block to the original YAML, keeping the parent's
scientific request unchanged. Omit the block or set ``diagnostics: {}``
to request no diagnostic work.

.. code-block:: bash

   frameit run-diag frameit.yaml --check --json

The check verifies the actual parent and selected inputs without creating a
diagnostic attempt. Read ``data.plan`` and resolve admission errors; the
check does not evaluate all values, masks or search-disc coverage.

.. code-block:: bash

   frameit run-diag frameit.yaml

If the parent was relocated or used an output override, add
``--run-directory`` with the actual parent directory to both commands.
Relative paths in a symlinked request are based on the YAML file it points to.
Diagnostic execution does not rerun tracking or modify parent records/products.

Check the diagnostic results
----------------------------

Each execution creates a separate attempt under the parent's ``diagnostics/``
directory. Use ``frameit status <attempt-directory>`` and its
``diagnostics-status.yaml`` to check the attempt. A diagnostic attempt is
complete when its completed status lists the published files. A failure or
interruption after the completed receipt is published does not invalidate
that publication. Check its inventory before retrying; do not remove a
lock unless its owner is confirmed to have stopped.

Read ``diagnostics-provenance.yaml`` and the
:ref:`canonical diagnostic outputs <output-and-method-evidence>` for the
scientific quality flags. For execution errors, see
:doc:`../troubleshooting/codes`.

.. toctree::
   :maxdepth: 1
   :hidden:

   best_track
