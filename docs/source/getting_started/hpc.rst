HPC and Slurm
==============

FrameIt runs one configuration in one Slurm task on one node. Independent cases
can use separate jobs or arrays. Tracking methods can depend on preceding centres
and neighbouring times; arbitrary time splitting is not equivalent. The runner
does not distribute a simulation over MPI ranks or multiple nodes.

Get account, partition/QoS, module setup and scratch-storage rules from your HPC
documentation. Adapt the example CPU, memory and time requests after a pilot run.

Prepare the environment before submitting jobs
------------------------------------------------------------

Use the site-approved environment mechanism. Where conda/mamba is permitted,
from the checkout:

.. code-block:: bash

   conda env create -f environment.yaml --solver libmamba
   conda activate frameit_env
   python -m pip check
   python -m frameit --help

This is the same environment as :doc:`installation`, including FrameIt's
editable installation and the GRIB/FA/polar/Zarr dependencies. Keep a consistent
native-library stack and make the checkout accessible on compute nodes.

Create an activation script using the site's actual module or conda paths.
For a conda installation its content resembles:

.. code-block:: bash

   source /path/to/conda/etc/profile.d/conda.sh
   conda activate frameit_env

Save that script, then set the following in the submission shell before using
any of the examples. Replace the paths with actual absolute paths and
``ACCOUNT`` and ``PARTITION`` in the submission commands with your site's
values. The scheduler log directory must exist before ``sbatch``.

.. code-block:: bash

   export REPO="/path/to/frameit"
   export RESULTS="/path/to/work/frameit-results"
   export FRAMEIT_ENV_SCRIPT="/path/to/activate-frameit.sh"
   mkdir -p "$RESULTS"
   source "$FRAMEIT_ENV_SCRIPT"

The launchers also source ``FRAMEIT_ENV_SCRIPT`` in their noninteractive
shells.

1. Run the compact batch qualification
------------------------------------------------------------

Run the synthetic regression tests before a real pilot. This qualification
requires one task with at least two CPUs. These are example requests; use
site-approved values.

.. code-block:: bash

   sbatch --wait --account=ACCOUNT --partition=PARTITION \
     --cpus-per-task=2 --mem=4G --time=00:10:00 \
     --output="$RESULTS/qualification-%j.out" \
     "$REPO/example/slurm/qualify.sbatch" "$REPO" "$RESULTS"

The script prints a unique ``qualification-JOBID-*`` directory and preserves
pytest's exit status. It retains:

* ``result.json``: overall exit code and scope;
* ``junit.xml``: individual test results;
* ``runtime.json`` and ``packages.json``: versions and selected Slurm allocation
  metadata, without dumping the environment;
* ``pytest/``: compact fixtures, products and run records.

Tests check synthetic wind values, exports, concurrent attempts, overwrite
protection and cancellation. Products are reopened independently. The tests use
compact generated NetCDF inputs.

Acceptance: successful ``sbatch --wait``, ``result.json`` with ``exit_code: 0``,
and no failed JUnit tests. These are operational/numerical regression checks,
not scientific validation of arbitrary model outputs.

2. Prepare a small representative configuration
------------------------------------------------------------

Choose a short, chronologically ordered real case with the intended input
format, tracker, variables and polar setting. Declare the expected time labels
and counts per source, including any prescribed-track intersection. Keep
scientific settings identical between reference and batch runs.

Choose the output format and verification route before editing the
configuration:

* **Compact NetCDF pilot:** use ``output.format: netcdf`` (the default). The
  supplied ``example/slurm/check_run.py`` reopens and fully reads NetCDF
  products only. Choose a case small enough for those reads. Use the same
  writer engine as your intended NetCDF runs.
* **Zarr pilot:** use ``output.format: zarr`` with compatible Zarr v3 readers.
  Omit the NetCDF-only ``output.writer.engine`` and ``output.writer.unlimited_time``
  settings. Keep the intended chunk and shard settings for this pilot.
  The supplied checker does not support Zarr; use the ordinary xarray reader
  route in step 3, including for any separately requested NetCDF track.

Merge the following resource settings into your configuration, along with the
chosen output format. Keep each mapping in one block. These are the settings
for the one-CPU pilot shown below:

.. code-block:: yaml

   resources:
     cpus: 1
     scheduler: threads
     compute_workers: 1
     native_threads: 1
     export_workers: 1
     synchronous_export: false
   output:
     overwrite: false

For tracked runs, keep ``region.tracker.on_incomplete: error``.

Spawned exports require Python API callers to protect their entry point with
``if __name__ == "__main__":``. Scripts without that guard can select
``resources.synchronous_export: true``. The ordinary FrameIt CLI already has the
required entry-point guard. Resource scopes are process-wide; run concurrent
independent cases in separate processes.

Run planning after environment activation, in an allocation appropriate to the
input size. Set ``CASE`` to the absolute path of your prepared YAML:

.. code-block:: bash

   CASE="/absolute/path/case.yaml"
   python -m frameit validate "$CASE" --schema-only --cli
   python -m frameit validate "$CASE" --cli

Proceed when validation passes and the plan matches your request. Use the
:ref:`estimated RAM allocation <estimate-run-ram>` as an initial ``sbatch --mem``
request, with the same worker counts and output settings. Fit ``resources.cpus``
and all workers within ``--cpus-per-task``. Measure memory, disk use and runtime
in the pilot. The modeled peak and median are not scheduler-accounted measurements.

When ``resources.cpus`` is omitted, FrameIt budgets one CPU per enabled
model-grid/polar export and one for an enabled track, capped by the task's
available CPUs. It does not automatically use the entire allocation for a
small output plan. Set an explicit budget if additional compute/native threads
need it; see :ref:`config-resources`.

Full validation saves a prepared plan in the user cache. A later run can reuse
it only with matching request, file, code and reader-environment fingerprints.
Node-local caches, different filesystem identities, environments or output
overrides can cause a normal fresh preparation. CPU allocation and worker limits
are checked again in the job; cached host limits are never applied.
See :ref:`validation-reuse`.

3. Submit and independently check the real pilot
------------------------------------------------------------

With the environment and paths from setup, submit the validated case. The
flags below override the launcher's default CPU, RAM and time requests.
The ``8G`` and ``00:30:00`` values are examples; replace them with requests
appropriate to the pilot plan and site limits.

.. code-block:: bash

   mkdir -p "$RESULTS/attempts"
   sbatch --wait --account=ACCOUNT --partition=PARTITION \
     --cpus-per-task=1 --mem=8G --time=00:30:00 \
     --output="$RESULTS/pilot-%j.out" \
     "$REPO/example/slurm/frameit.sbatch" "$CASE" "$RESULTS/attempts"

The log prints a unique attempt root. Products/manifests are under ``run/``;
native backends also get a private ``work/`` directory. The launcher explicitly
requires no-overwrite and complete-tracking policies. Each retry/requeue creates
a fresh attempt. The output override is launch-directory-relative; original
YAML paths remain YAML-relative. YAML does not expand ``$SLURM_JOB_ID``.

Check the saved result after ``sbatch --wait`` returns successfully. Set
``ATTEMPT`` to the exact directory printed after ``FrameIt attempt:`` in
the pilot log:

.. code-block:: bash

   ATTEMPT="/path/to/printed/attempt"
   frameit status "$ATTEMPT/run"

Require ``state: completed``, ``tracking_complete: true`` and no remaining run
lock. Check the product inventory, then follow the route for your output format.

Compact NetCDF pilot
~~~~~~~~~~~~~~~~~~~~

Run the independent checker in an allocation with enough memory for the
compact outputs. The example below expects two matching timestamps; replace
``2`` with the known count for your case.

.. code-block:: bash

   python "$REPO/example/slurm/check_run.py" "$ATTEMPT/run" \
     --expected-times 2 --report "$ATTEMPT/check-run.json"

The checker returns zero and reports ``"ok": true`` when its checks pass.
The report is specific to this attempt and must not already exist. Use a
fresh report name, such as ``check-run-2.json``, when repeating the check.

The checker imports xarray/NetCDF, not FrameIt. It checks compact NetCDF cases
against each source's recorded clock and product dimensions/units.
It requires a completed manifest, full tracking, no lock, matching file sizes
and readable values. Product identity uses role and source; centre times follow
recorded associations. When a trajectory is exported, products carrying centres
must link to its corresponding samples. It reports dimensions, units, versions
and timing. NaNs are retained; evaluate the declared coverage and missing-data
policy separately.
An exported trajectory is optional. ``--expected-times`` checks its count when
present; otherwise it checks each field product's count. Omit this single count
for independently timed sources with different counts; recorded source clocks
are still checked.

For an optional concurrency regression reference, run the same NetCDF case in
the same allocation/environment with ``--synchronous-export`` and a fresh
``--output-directory``. Add ``--reference /path/to/reference/run`` to the checker.
Use a new report path in the checked attempt. The comparison requires exact
decoded values, coordinates and variable attributes, allowing
global histories/run metadata to differ. This is not bitwise file identity.
Investigate differences across native stacks and justify quantity-specific
tolerances rather than automatically weakening the check.

Zarr pilot
~~~~~~~~~~

Use ordinary xarray to reopen the published products from ``run-status.yaml``.
The following command reads every dataset for a compact pilot, including an
optional NetCDF trajectory. For larger products, use bounded selections
instead of ``ds.load()``.

.. code-block:: bash

   python - "$ATTEMPT/run" <<'PY'
   import sys
   from pathlib import Path

   import xarray as xr
   import yaml

   run = Path(sys.argv[1])
   status = yaml.safe_load((run / "run-status.yaml").read_text())
   assert status["state"] == "completed" and status["tracking_complete"]
   assert not (run / ".frameit-run.lock").exists()
   assert status["products"]
   for product in status["products"]:
       path = run / product["path"]
       with (xr.open_zarr(path, consolidated=False) if path.suffix == ".zarr"
             else xr.open_dataset(path, engine="netcdf4")) as ds:
           ds.load()
           print(path.name, ds)
           print(ds.time.values)
           print({name: field.attrs.get("units") for name, field in ds.data_vars.items()})
   PY

Compare the listed datasets, dimensions, field values, units, missing masks,
time labels and centre associations with the intended request, source data and
run provenance. Save the comparison notes with this attempt. This reader
example checks that the products can be read.
It does not apply the NetCDF checker's clock, linkage or size comparisons.
See :ref:`sharded-zarr-output` for the Zarr reader and storage contract.

Accept the pilot
~~~~~~~~~~~~~~~~

Collect actual job and step accounting using the job ID from submission:

.. code-block:: bash

   sacct -j JOBID --format=JobID,State,ExitCode,Elapsed,AllocCPUS,ReqMem,MaxRSS

Accept the pilot when all of the following hold:

* The scheduler and FrameIt process finished successfully; the saved run
  status is ``completed`` with full tracking.
* The compact NetCDF checker passed, or ordinary readers reopened and checked
  the products for the Zarr pilot.
* The requested time labels, dimensions, units, centre associations and masks
  agree with your declared scientific choices.
* The accounting and disk-use records show suitable memory, time and storage
  headroom.

MaxRSS is accounting-plugin/step dependent and need not sum all worker peaks.
Retain resource records and increase input size gradually before selecting
production requests. Chunking does not bound the whole run: GRIB, tracking
preparation, caches and export have separate costs.

Slurm batch output automatically uses append-only, timestamped logs; no
terminal or additional flag is required. An interactive allocation with a
terminal can use the live display, or pass ``--plain`` to force text.
Follow the scheduler log or the full log path printed by FrameIt with
``tail -f``. Early preparation records are transferred into the attempt's
``run/logs/`` directory when FrameIt safely acquires ownership.

During quiet work, the progress line reports the current operation, observed
counts and age of the last observed activity. A repeated notice does not
establish that a native call is advancing. ETAs apply to measurable work,
such as a source scan or a Dask compute/write batch, and can become unavailable
while a writer is publishing. Memory observations identify their scope
(cgroup or parent peak RSS); when available, the Slurm end timestamp provides
remaining walltime. Do not substitute these observations for the scheduler
accounting above. See :ref:`run-progress-display` and :ref:`execution-progress`.

4. Cancellation, retries and interpreting status
------------------------------------------------------------

``run-status.yaml`` (schema version 1) has states ``running``, ``completed``,
``incomplete``, ``failed`` and ``interrupted``. ``completed`` is written only
after requested exports and input cleanup; its inventory uses relative product
paths and sizes. Check the expected times and permitted masks before using products.
Running checkpoints retain observed complete publications separately from planned
products. ``updated_at`` records a checkpoint, not proof that the process is alive.

Without strict tracking, an accepted shortened trajectory can exit zero but is
marked ``incomplete``. Keep ``region.tracker.on_incomplete: error`` for tracked
batch runs, or require completion through ``--require-complete-tracking``.
The strict policy fails before export. This does not redefine prescribed-track
intersections, NaN padding, or tracker fallbacks; still check expected times
and scientifically permitted coverage.

If testing cancellation, submit a separate, disposable attempt. From another
terminal, cancel that running job using its actual job ID (``scancel JOBID``)
and inspect its attempt directory after it stops.
Ordinary SIGTERM permits an ``interrupted`` record and exit 143 when Python
cleanup finishes within the scheduler grace period. Forced kills, native crashes
or node loss can leave ``running``, a lock and hidden ``*.partial`` files.
Neither case is complete. Cleanup is best-effort, especially while waiting for
export workers or native calls.

NetCDF/YAML publication uses same-directory temporary files and POSIX atomic
rename/hard-link operations. These require filesystem support, are not a
power-loss durability guarantee, and do not form a multi-product transaction.
New files honor the job's umask; overwrites retain the previous file permissions.
Earlier complete products may remain after a later export fails. Filenames or
provenance alone do not establish completion.
See :ref:`sharded-zarr-output` for Zarr store publication and replacement.

After correcting the failure, resubmit the case. The launcher creates a new
attempt; use the newly printed path for subsequent checks.
Never automatically steal ``.frameit-run.lock``;
confirm its owner has stopped before manual removal. ``overwrite: true`` keeps
its existing sequential-rerun meaning and may leave older unlisted products;
use the current manifest inventory.

For a configured post-run diagnostic, check the completed parent using its
actual (overridden) run directory before submitting the diagnostic:

.. code-block:: bash

   frameit run-diag "$CASE" --run-directory "$ATTEMPT/run" --check --json

It uses one CPU with synchronous computation and does not need an export
worker pool. Schedule the child after its parent; they use the same exclusion lock.

Repeat complete cases
---------------------

After pilot acceptance, keep one complete YAML per independent scientific
case, including its tracking timeline. Use the environment and absolute
paths defined in setup. The serial loop and Slurm array are alternative
ways to run those cases.

Local serial loop
~~~~~~~~~~~~~~~~~

Create the output parent and run in a local allocation or machine with
sufficient resources:

.. code-block:: bash

   mkdir -p "$RESULTS/attempts"
   bash "$REPO/example/repeat_cases.sh" "$RESULTS/attempts" \
     "/absolute/path/case-a.yaml" "/absolute/path/case-b.yaml"

Each attempt has a unique directory, private ``work/``, ``run/`` records when
execution reaches that stage, and an ``exit-code`` receipt. The loop continues
after an ordinary failed case and returns nonzero if any case failed. Retrying a
YAML creates another attempt and preserves earlier outputs. Interrupted runs
stop the loop rather than starting the next case.

Slurm array
~~~~~~~~~~~

For the equivalent Slurm array, create a new ``cases.txt`` with one absolute
YAML path per line. Paths may contain spaces; filenames containing newlines
are not supported. Create the attempts parent even if you did not run the serial
loop. This two-case example caps concurrent tasks at two; set CPU, memory
and time per case from your accepted pilot and site limits:

.. code-block:: bash

   mkdir -p "$RESULTS/attempts"
   printf '%s\n' "/absolute/path/case-a.yaml" "/absolute/path/case-b.yaml" > cases.txt
   sbatch --wait --array=0-1%2 --account=ACCOUNT --partition=PARTITION \
     --cpus-per-task=1 --mem=8G --time=00:30:00 \
     --output="$RESULTS/array-%A_%a.out" \
     "$REPO/example/slurm/array.sbatch" "$PWD/cases.txt" "$RESULTS/attempts" \
     "$REPO/example/slurm/frameit.sbatch"

The explicit final argument identifies the launcher even when Slurm runs a
spool copy of the array script. The array delegates each complete case to it and inherits its
allocation-aware resource handling, fresh-attempt naming and no-overwrite
policy. Collect every array element's exit status, not only the submission
command's status. Check each attempt's completion and products before using
them. Local launcher tests exercise the shell/process boundary;
actual scheduling, accounting and filesystem behavior require a site pilot.

Keep the run records
------------------------------------------------------------

Keep job accounting, checker reports or recorded reader checks, and all four
:doc:`run records <../user_guide/output_files>` with the products, along with
``records/trajectory.nc`` when centres exist. ``run-request.yaml`` retains the
authored request, overrides and original path bases even if the original YAML
is edited or moved. For a failed run, include scheduler and FrameIt error logs
when asking for help.
