Running FrameIt
=============================

The run stopped without a code
------------------------------

Check stderr and the log path printed by FrameIt. An owned attempt's full
log is under the output directory's ``logs/``; an early failure can report
a temporary log instead. The full log includes Python exception tracebacks
when FrameIt could record them.
If ``run-status.yaml`` exists, run ``frameit status ./results`` with
that run's directory. Read the recorded ``state``, ``pending`` and,
if present, ``error.code`` and its message.

A kill, time limit, node loss, or native crash can stop Python before
FrameIt reports a code. The exit number alone does not prove the cause.
On Slurm, get the scheduler's final state and recorded reason with:

.. code-block:: bash

   sacct -j JOBID --format=JobID,State,ExitCode,Elapsed,MaxRSS

Replace ``JOBID`` with your job number. For a reported time limit or
out-of-memory stop, try a smaller selection in a fresh output directory
first. See :doc:`../getting_started/hpc` for a small one-task pilot.
If no job log was created, check that the job's log directory exists
and is writable before submission.

.. _execution-progress:

The job is pending or the run is quiet
--------------------------------------

For a pending Slurm job, run ``squeue -j JOBID`` and read its reason in
the last column. If the run started, check the latest progress line in
stderr or the log path printed by FrameIt (under the run's ``logs/``).
It shows the current operation and last observed activity. An ETA refers
to measurable work such as the current source scan or Dask task batch.
Publication or a native call can remain quiet without an available estimate.
A saved ``running`` state from
``frameit status ./results`` is not proof that the process is alive.
Check the process or scheduler before retrying, and use a fresh output
directory. See :ref:`run-progress-display` for progress meanings and
:doc:`../troubleshooting/outputs` for the recorded
products and completion state.

.. _e0002:

E0002: FrameIt was interrupted
----------------------------------------------------------------------

FrameIt saw a keyboard interrupt or a cancellation signal. Wait for
the process to stop. Run ``frameit status ./results`` with the actual
run directory if ``run-status.yaml`` exists. Earlier complete products
can remain, but they do not make the run complete. Use a fresh directory
to retry, for example ``frameit run frameit.yaml --output-directory ./retry``.
If the process was killed before it could report, see
`The run stopped without a code`_.

.. _e1701:

E1701: The CPU settings do not fit the allocation
----------------------------------------------------------------------

Read the available CPU count and the requested settings in the error.
For Slurm, check ``SLURM_CPUS_PER_TASK``, not the total CPUs on the node.
Check ``resources.cpus``, ``resources.export_workers``,
``resources.compute_workers`` and ``resources.native_threads``.
During export, export workers × compute workers × native threads
must not exceed the CPU budget.
Reduce explicit workers or request a larger allocation. Run
``frameit validate frameit.yaml --json`` with the intended allocation
and CPU settings (including any ``--cpus`` override). Check
``data.plan.execution_resources`` before retrying.
See :doc:`../task_guides/storage_and_resources`.

.. _e1702:

E1702: Python could not allocate enough memory
----------------------------------------------------------------------

Try fewer files, fields, levels, or times in a fresh pilot run. Check
memory for each worker and for the whole job. A small crop or a small
output file does not guarantee low memory use during reading.
Run ``frameit validate frameit.yaml --json`` and read
``data.plan.memory_estimate``, ``data.plan.layouts`` and
``data.plan.execution_resources``. Compare with the recorded memory
use in the job. The estimate is advisory, not a measured memory limit.
See :ref:`estimate-run-ram` before retrying.

.. _e1901:

E1901: FrameIt could not create the test inputs
----------------------------------------------------------------------

Read the path and cause in the error. The tutorial generator needs a
new path. For example, run
``frameit generate-tests-fixtures --output tutorial-data-retry``.
It lists each file it created. Do not replace a research directory
with test inputs.

For fixture preparation, check the source files and track without
writing the fixture:

.. code-block:: bash

   frameit prepare-ci-dataset --source /path/to/source-data --output ./fixture-retry --plan-only

Use the intended source path, an output outside the source tree and,
if required, the original ``--track-file`` argument. A successful plan
does not verify the installed size or file contents.

.. _e1902:

E1902: A test case or its inputs could not be set up
----------------------------------------------------------------------

Check ``--case``, ``--profile`` and ``--data-root`` against the
command and named case in the error. For ``run-all-tests``,
if you set ``FRAMEIT_CI_DATA_ROOT``, point it to the reduced fixture
directory, not your full archive. If a planned file changed, keep the old plan
and check the intended input before making a new plan.

For the reduced CI cases, run
``frameit run-matrix-test --ci --output ./matrix-plan --plan-only``
using an unused directory. For other cases, pass the intended
``--data-root`` in place of ``--ci``. Retain the original case and
profile selections. Read the case status and its reason in
``./matrix-plan/run.json``. A case marked ``PLANNED`` was selected, not run.

.. _e1903:

E1903: A test command reported a failure
----------------------------------------------------------------------

This is a summary. Look in ``run.json`` for a matrix run or
``all-tests.json`` for the combined command. Open the failed case's
log or the named test report. For the standalone polar tools, use
the printed check or traceback and any report in ``--output``.
Follow the first specific code if there is one.

After fixing the cause, retry the smallest affected case in a fresh
directory. For a CI matrix case, for example:
``frameit run-matrix-test --ci --case CASE_ID --output ./matrix-retry``.
Replace ``CASE_ID`` with the failed case and keep its profile and
input selection. Check that the case or test passes. Do not loosen a
numerical check just to make it pass.

.. _w1901:

W1901: Fixture preparation kept its old backup
----------------------------------------------------------------------

``frameit prepare-ci-dataset`` with ``--force`` installed the new fixture but
could not remove the old copy. Check the backup path in ``warnings``
and the new ``manifest_path`` in the JSON report. The backup is not
the new fixture. Keep it until you know it is no longer needed.
