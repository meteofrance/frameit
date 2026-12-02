Troubleshooting
===============

* **I have a code.** Find it in the :doc:`troubleshooting/codes`.
  Start with the first error that names a cause, not a later message
  that says the run failed.
* **I have no code.** If the command does not start, see
  :doc:`troubleshooting/start`. If the run stopped or went quiet, see
  :doc:`troubleshooting/run`.
* **My output is missing or looks wrong.** Start with
  :doc:`troubleshooting/outputs` and its saved run status. Then check the
  :doc:`fields <troubleshooting/fields>` or :doc:`polar values <troubleshooting/polar>`.

Use the documentation for the version reported by ``frameit info --short``.
Warnings need to be understood before using a result.

.. toctree::
   :maxdepth: 1

   troubleshooting/codes
   troubleshooting/start
   troubleshooting/configuration
   troubleshooting/inputs
   troubleshooting/fields
   troubleshooting/time
   troubleshooting/regions
   troubleshooting/polar
   troubleshooting/diagnostics
   troubleshooting/run
   troubleshooting/outputs

Quick checks
------------

Use your own YAML in place of ``frameit.yaml`` in these commands.

1. Run ``frameit --help`` to check that FrameIt starts. Run
   ``frameit info --short`` to see the version.
2. Run ``frameit validate frameit.yaml --schema-only --cli`` to check
   the YAML without opening data. Correct any errors.
3. Run ``frameit inspect frameit.yaml --cli`` to list the files, fields
   and times, then ``frameit validate frameit.yaml --json`` to check
   the request against those files. Read ``errors``, ``warnings`` and
   ``deferred_checks`` in the report.
4. After the checks, try a small request in a fresh output directory,
   for example with ``frameit run frameit.yaml --output-directory ./retry``.
   After the process exits, run ``frameit status ./retry`` and read the
   recorded state and ``products`` inventory. A completed run is not
   proof that its result is scientifically valid.

Configuration fails before inputs open
--------------------------------------

See :doc:`troubleshooting/configuration` and the
:doc:`YAML key reference <reference/all_keys>` for allowed settings.

A deferred check has not run yet. Fix blocking errors first and see
:ref:`checks-are-deferred` for the next check.

Input or metadata validation fails
----------------------------------

See :doc:`troubleshooting/inputs` for files and readers. If FrameIt
can open the files but cannot use a field, see :doc:`troubleshooting/fields`.

.. _missing-mesonh-wind-projection:

Meso-NH wind projection parameters are missing
------------------------------------------------

See :ref:`e1306` for the missing values. See :ref:`w1301` if FrameIt
used your declared Earth directions without rotation.

No common times or a shortened track
------------------------------------

See :ref:`e1404` when the source or track times do not match. If
tracking stopped early, see :ref:`e1504` for a rejected incomplete track
or :ref:`w1501` for an accepted shorter track.

Missing polar values or unexpected vector components
----------------------------------------------------

See :doc:`troubleshooting/polar` for missing coverage and :doc:`troubleshooting/fields`
for vector directions. Do not replace missing values with zeros.

Memory, export or retry problems
--------------------------------

See :doc:`troubleshooting/run` for memory or CPU problems.
See :doc:`troubleshooting/outputs` before retrying a failed write.

What to share when you ask for help
------------------------------------------

Send the command, the first relevant message and its code, the output of
``frameit info --short`` and ``python --version``, and the exit status
(``echo $?`` immediately after the failed command). Include just the
YAML settings, input headers, and run records needed to explain the problem.
Remove secrets and private paths. Do not share a whole data archive.

If the code is not listed, check that you opened the docs for your
version. Older builds may not print codes. Use the symptom and the
message text to find the closest entry.
