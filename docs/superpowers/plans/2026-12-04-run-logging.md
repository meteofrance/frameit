# Run Logging Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Deliver the approved inline execution report, automatic batch logs and
complete per-attempt journal for `frameit run`.

**Architecture:** Keep the existing owning execution, publication callbacks and
scalar reporter lifetime. Extend its observations and add a CLI-owned journal
and Rich renderer; worker observations are bounded scalar messages, never
another scientific execution path.

**Tech Stack:** Python 3.13, standard logging/threading/multiprocessing,
Rich (already installed with Textual), Dask local scheduler callbacks.

**Spec:** `docs/superpowers/specs/2026-12-04-run-logging-design.md`

## Global Constraints

- Work in the existing `develop` checkout; commit locally, never push.
- Use `conda run --no-capture-output -n frameit_env`; Python 3.13.
- No changes to the scientific methods, data contract, resource budgets,
  publication/ownership, cancellation, or `run-status.yaml` liveness semantics.
- Terminal colors: teal `#00978F`, amber `#FFBF00`, existing green and red.
- No extra scientific reads/graph enumeration for progress, no unmeasured ETA,
  no new computation pool or monitoring service.
- Full suite timeout at least 3,600,000 ms.

## Review Focus

- Invalid YAML or locked/unsafe output path: full temporary journal, no
  unintended run ownership or output writes (Task 1).
- Quiet opaque work and a stale or reset Dask batch: no fabricated progress
  or countdown, bounded notices (Tasks 2–3).
- Spawned writer failure or parent callback interruption: actual retained
  product counts and primary exception survive worker draining (Task 3).
- Short/narrow, redirected, log-level-filtered or color-disabled terminal:
  readable output, no ANSI in files/redirected streams, no orphan renderer (Tasks 1–2).
- No-export or incomplete/failed finalization: no false completed phase or
  product, no new checkpoints from reporting (Tasks 2–4).

---

### Task 1: Owned journal and CLI lifecycle

**Files:** `src/frameit/utils/logging.py`, new `src/frameit/utils/run_logging.py`,
`src/frameit/cli.py`, `src/frameit/core/execution.py`, `pyproject.toml`,
`src/frameit/testing/numerical/test_run_logging.py`.

**Interfaces:** `RunJournal(level, *, plain, interactive)` scoped context,
`set_level(level)`, `attach_output(output_dir, simu_name)`, `path`,
`report_failure(exc, message=None)`. `execute_simulation(..., journal=None)`
owns a journal if the caller did not supply one. `_load_config(..., journal=None)`
uses the supplied scope for `run` only.

- [x] Write failing journal/CLI tests: `test_complete_journal_transfers_early_records`,
  `test_early_failure_reports_existing_temporary_log`,
  `test_journal_refuses_log_directory_symlink`,
  `test_console_deduplicates_warnings_but_journal_keeps_all`,
  `test_run_plain_auto_and_override`. Assert that early records and traceback
  are present in the reopened file, occupied logs and source aliases are
  unchanged, terminal errors have a real path without traceback, and handlers
  are restored.
- [x] Run `pytest -q src/frameit/testing/numerical/test_run_logging.py` and
  observe missing behavior.
- [x] Reuse the existing scoped logger and exclusive file creation; transfer
  early records only after `owned_run` yields. Add `run --plain`, capability
  detection, run-specific console/file formatting and the Rich view shell.
  Keep plain run summary and other command contracts; avoid double-reporting
  run exceptions in `main`. Preserve the direct API cleanup order.
- [x] Run the new tests and `test_logging.py`, `test_v3_cli.py`,
  `test_v3_execution.py` (especially alias/ownership/finalization assertions).

### Task 2: Observed progress, timeline and resources

**Files:** `src/frameit/utils/run_progress.py`, `src/frameit/utils/logging.py`,
`src/frameit/utils/run_logging.py`, `src/frameit/core/execution.py`,
`src/frameit/core/coupled.py`, `src/frameit/tracking/*Tracker.py`,
`src/frameit/testing/numerical/test_run_logging.py`, `test_v3_progress.py`.

**Interfaces:** Enhance `_QuietProgress` (retain its existing `update`,
`reconcile_published`, `start`, `stop`, `finish` and testable clock).
`configure(phases, resources=...)`, `phase(key, operation, source=None)`,
`measure(operation, completed, total, unit, source=None)`,
`metadata_progress(stage, source, checked, total)`, `mark_failure()`,
`snapshot()`. A scoped tracking callback reports only completed measurable
units. The journal's optional Rich view consumes snapshots.

- [x] Add deterministic tests: measured counts give a scoped ETA after two
  completions; changed source/batch resets the estimate; an elapsed heartbeat
  never advances counts or last real activity; stale/unknown/complete work
  has no ETA. Test applicable phases, memory/walltime absence and compact view.
- [x] Run targeted tests, observe the missing methods/behavior.
- [x] Retain the passive owned reporter and 30-second durable notice bound;
  render live snapshots more frequently only in a terminal. Connect
  `bind_sources`' existing metadata callback, real lazy-view boundaries,
  selected tracking loop observations and graph preparation, and cleanup
  phases. Separate coupled centroid preparation from iterative solution.
  Display effective CPU/workers, optional cgroup/parent memory and known
  Slurm end time. Do not use scientific arrays for a progress denominator.
- [x] Run the new tests, `test_v3_progress.py`, tracker and preflight-cache
  regressions. Verify no extra field reads and no heartbeat record updates.

### Task 3: Export observations and actual final product report

**Files:** new `src/frameit/utils/export_progress.py`,
`src/frameit/utils/run_progress.py`, `src/frameit/core/runtime.py`,
`src/frameit/core/execution.py`, `src/frameit/io/netcdf_export.py`,
`src/frameit/io/zarr_export.py`, `src/frameit/utils/run_logging.py`,
`src/frameit/cli.py`, `src/frameit/core/reports.py`,
`src/frameit/testing/numerical/test_run_logging.py`, existing export tests.

**Interfaces:** A scoped export observer identifies `(source, product)` and
reports writer start, Dask batch identity/count/total, batch return,
publication/verification boundaries and actual failure. Spawned workers use
the existing pool initializer plus a bounded nonblocking queue; the parent
reporter drains it. `set_products`, `product_event`, `product_published` and
`reconcile_products` consume scalar observations/retained parent descriptors.
The final report uses existing recorded sizes without a second output scan.

- [x] Add tests for actual local Dask task callbacks, multiple/stale batches,
  unknown writer progress, synchronous and spawned export, no-export, retained
  success on callback failure, and failure trace/path. Assert product rows
  never treat queued work or failed publication as completed; warning counts
  and sizes agree with actual records.
- [x] Run the targeted tests and confirm missing behavior.
- [x] Instrument writer boundaries without changing `_write_product`'s
  public-to-worker signature or existing draining logic. Display per-batch
  measured work/ETA and publication states; never extrapolate a whole-run
  percentage. Add final interactive product/timing/warning report and compact
  operational facts to the existing plain stdout summary, including log path.
- [x] Run export, resource, run-state, progress and CLI regression tests;
  verify ordinary-reader values/metadata and source hashes using existing
  fixtures.

### Task 4: Documentation, regression and handover

**Files:** canonical CLI/configuration, HPC, output and troubleshooting RST
pages; this plan and design record.

- [x] Document automatic mode selection, `--plain`, log location and early
  fallback, measured ETA scope/limitations, warning/resource reporting and
  final status. Do not claim unavailable telemetry or validation.
- [x] Run `conda run --no-capture-output -n frameit_env pytest -q` with a
  timeout of at least 3,600,000 ms. Diagnose failures and repeat affected
  checks. Exercise real compact runs in pseudo-terminals and redirected
  output, including narrow sizes and failure before/after ownership.
- [x] Run strict Sphinx build, publication check, inspect affected rendered
  pages in the local GUI preview and keep it available as required by
  `AGENTS.md`. Review the complete diff and observed limitations.
- [x] Commit verified, task-related changes locally on `develop`.

## Implementation and verification record

Implemented in the existing `develop` checkout as requested. The journal
attaches under exclusive ownership **before** writing new run records, so
invalid destinations and log-transfer failures preserve previous records.
Spawned export processes send admitted FrameIt records and Python warnings
through a separate logging queue; their progress observations remain bounded
and lossy. Short terminals use a height-bounded text view. The final plain
report retains its declared plan warnings and actual-product inventory;
runtime warnings appear once and the final warning summary reports counts.
Interactive reports show both plan and runtime warnings live.

An independent review identified nine issues. All were addressed, including
journal transfer/restoration on interruption, escaped filenames, log I/O
failures, worker-log delivery, telemetry teardown, short-terminal clipping,
final-report fallback, planned-but-unpublished products and cleanup context.
The original plain FA default-radius warning regression was also reproduced
and corrected. Existing scientific calculations, output schemas, publication
flags and worker budgets remain unchanged.

Final verification in `frameit_env` (Python 3.13.18):

- `conda run --no-capture-output -n frameit_env pytest -q`: **3984 passed,
  1 skipped, 4 subtests passed** in 1916.58 seconds. The skip requires a
  separately supplied frozen CI fixture; 11749 warnings were reported,
  predominantly dependency deprecations and existing fixture warnings.
- Real compact two-source NetCDF executions in 112×36, 80×24, 52×24 and
  40×8 pseudo-terminals; redirected and forced plain modes, `NO_COLOR`,
  dumb terminal, ERROR filtering, suppressed publication, early
  configuration failure and owned writer failure; spawned Zarr in batch.
  Separate ordinary xarray readers confirmed identical fixture values
  (including missing values), dtype, field metadata and times; recorded
  byte sizes and original source hashes agreed.
- `conda run --no-capture-output -n frameit_env sphinx-build -q -W --keep-going -b html docs/source build/docs-preview/run-logging-03`
  and `conda run --no-capture-output -n frameit_env python docs/check_publication.py build/docs-preview/run-logging-03`:
  passed. The affected rendered articles were inspected in the local GUI
  at desktop and 320 px widths. Documentation publication/version checks
  passed (23 and 14 tests); the reference-site browser check passed on
  the first iteration, and an attempted repeat timed out in an offscreen
  iframe. No reference-site frontend logic changed.
- New and changed code passed the targeted Ruff checks and
  `git diff --check`; `python -m pip check` reported no broken requirements.

No real Slurm allocation or sustained IPC saturation/concurrent external
filesystem mutation was tested. Two compact actual abrupt-worker-exit
probes returned the worker-pool error promptly and retained the completed
first product; forced termination can still lose recent buffered log
records. The synthetic reader checks establish regression behavior, not
scientific qualification for new datasets.
