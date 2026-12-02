Output files, run status and retries
========================================

No product at the path you expected
------------------------------------------------

After the run exits, note its exit status and run ``frameit status ./results``
with the actual directory from ``output.directory`` or the run's
``--output-directory`` override. Read ``state``, ``pending`` and
``products`` in ``run-status.yaml`` before opening files.
The status command returns zero for both ``completed`` and an accepted
``incomplete`` track. Failed, interrupted or missing final status does
not establish a complete run, even when earlier products were published.
A saved ``running`` state does not establish that the process is alive.
If the status file is missing or unreadable, see :ref:`e1807`.

Use ``products`` to locate published products. ``planned_products`` is
intent, not a list of files that were written. Check the product
selection in ``resolved-config.yaml`` and ``effective_execution_options``
in ``run-status.yaml``: ``--no-export``, ``--no-export-polar`` and
``--no-export-cartesian`` can suppress publication. A retry can leave
old unlisted files. Do not use a file just because its name matches.

Use a NetCDF reader for ``.nc`` and a Zarr v3 reader for ``.zarr``.
A Zarr store is a directory; keep its contents together.
See :doc:`../user_guide/output_files` for reader examples.

.. _e1801:

E1801: The run directory is locked
----------------------------------------------------------------------

Another attempt owns the directory, or it left a lock after stopping.
Use a fresh directory for the retry, such as
``frameit run frameit.yaml --output-directory ./retry``. Run
``frameit status ./retry`` to check that attempt. Do not remove
``.frameit-run.lock`` while its owner might still be running.
Any status in the locked directory describes the saved attempt,
not the command that could not acquire the lock.

.. _e1802:

E1802: FrameIt refused to replace an existing file
----------------------------------------------------------------------

Read the named path. FrameIt defaults to no overwrite and refuses to
replace files it does not recognize as its own. Use a fresh output
directory, for example ``frameit run frameit.yaml --output-directory ./retry``.
Do not delete the old products just to make a retry work. Check the
new attempt with ``frameit status ./retry``.

.. _e1803:

E1803: The output destination is not writable
----------------------------------------------------------------------

Check ``output.directory`` or the CLI output override and its nearest
existing parent. Make sure the account running FrameIt can create
files there and that the mount is not read-only. Select a writable,
fresh directory, for example by checking
``frameit validate frameit.yaml --output-directory ./retry --cli``
before retrying with the same override.

.. _e1804:

E1804: An output would replace an input
----------------------------------------------------------------------

Read the path in the error. The output cannot replace an input file
or a directory that contains input data. Set ``output.directory``
or ``--output-directory`` to a separate directory. Keep the input
unchanged. Run ``frameit validate frameit.yaml --output-directory ./retry --cli``
with the new path before retrying with the same override.

.. _e1805:

E1805: The output path or storage layout is not valid
----------------------------------------------------------------------

Read the named setting, dimension or product path. Check
``output.writer.chunks`` and, for Zarr, ``output.writer.shards``
against the planned product dimensions. Each Zarr shard must contain
whole chunks. Use a normal output directory, not a link that redirects
a product. Run ``frameit validate frameit.yaml --json`` and check
``data.plan.layouts.writer``.
See :doc:`../task_guides/storage_and_resources`.

.. _e1806:

E1806: A product could not be written
----------------------------------------------------------------------

Read the product and original writer error. Check ``output.format``,
``output.writer.engine`` for NetCDF, the output filesystem and any
worker error in the run's ``logs/``. Earlier products can be complete.
Run ``frameit status ./results`` with the actual directory, if its
status file exists, to see which products were published. Fix the
named cause and try a small selection in a fresh directory.
Do not use a partial file as a product.

.. _e1807:

E1807: There is no usable run status file
----------------------------------------------------------------------

Run ``frameit status ./results`` with the actual run directory,
not the YAML request, product file or ``logs`` directory. Look for its original
``run-status.yaml``. If it is missing or not readable, use the command
exit and the log to find where execution stopped. Do not create a
status file to mark a run complete.

.. _e1808:

E1808: Run records or cleanup did not finish
----------------------------------------------------------------------

Read the failed record or cleanup step in the error. The run is not
complete even if some files were published. Keep the log and the last
record. If another error stopped the run first, start with that code.
A failed final write can leave the last saved state at ``running``.
If available, check ``state`` and ``pending`` in ``run-status.yaml``
with ``frameit status ./results`` using the actual run directory.
Check output access and make sure the old process has stopped before
starting a new attempt in a fresh directory.

.. _e1809:

E1809: The status changed while FrameIt read it
----------------------------------------------------------------------

Run ``frameit status ./results`` again with the actual run directory.
If a writer is still active, wait for it to finish before using the
record to check completion. FrameIt does not combine different
snapshots of the run.

.. _e1810:

E1810: The output filesystem reported a space or quota limit
----------------------------------------------------------------------

Run ``df -h ./results`` and ``df -i ./results`` on the actual output
directory or its nearest existing parent to check free space and free
file entries. Check your quota too: free
space on the filesystem does not show your own limit.
Use a fresh directory with enough space. A failed write does not
make a partial product safe to use.

.. _w1801:

W1801: Optional provenance could not be used for this status
----------------------------------------------------------------------

FrameIt could read ``run-status.yaml`` but not matching
``run-provenance.yaml``. Use the status for the saved inventory.
If the run is active, repeat ``frameit status ./results`` with the
actual run directory after it finishes. Do not use provenance from
an older attempt to explain these products.
