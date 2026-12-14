# Detailed Validation Progress Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Explain every active validation phase with compact detail and honest step/overall ETAs.

**Architecture:** Add scalar, context-local observations around existing work,
leaving legacy observers and scientific calls intact. The report collector owns
timing/history and sends bounded snapshots through the existing helper channel;
Validate renders four lines, while Inspect retains its current behavior.

**Tech Stack:** Python 3.13, standard-library contextvars/JSON, existing Textual,
pytest and Sphinx.

**Spec:** `docs/superpowers/specs/2026-12-14-validation-progress-design.md`

## Global Constraints

- Preserve the unpushed output-local cache commits and remote development work.
- Use Python 3.13 in `frameit_env`.
- Retain the four-argument preflight observer interface.
- No extra scientific reads, methods, options, dependencies or product-schema changes.
- Keep both ETA labels visible; unknown or stale work must not become a false forecast.
- Run the full test suite with at least a one-hour timeout; commit and push `develop`.

## Review Focus

- A first-time or changed request must not reuse unrelated timing.
- A long native read must expire estimates without pretending the job is healthy.
- Cancellation, failed checks and malformed/symlinked history must preserve safety.
- Metadata-only, tracker-only, transformed, coupled and optional-reader paths must report their actual work.
- Long source/field/file labels and narrow terminals must not overflow or affect Inspect.

## Task 1: Passive observations, timing and transport

**Files:** create `src/frameit/utils/validation_progress.py` and
`src/frameit/testing/numerical/test_validation_progress.py`; modify
`src/frameit/report_check.py` and `test_report_process.py`.

**Interfaces:** `validation_observer(callback)` installs a context-local scalar
observer. `validation_progress(stage, source=None, completed=None, total=None,
*, unit="", detail="", task="")`, `validation_detail(detail)` and
`validation_items(stage, items, *, source=None, unit, task="", label=str)`
report existing boundaries without materializing lazy inputs.
`ValidationTracker` observes these events using an injected clock, produces
scalar display snapshots, and loads/saves bounded matching timing history.
`validation_history(conf, ticket)` connects the existing safe cache path and
freshness fingerprint to that active tracker only.

- [x] Add failing tests for counted ETA, boundary resets, first-run estimating,
  complete overall forecasts, mismatches, stalled work, malformed/oversized
  history, cancellation and nonfatal read/write failures.
- [x] Run the new tests and confirm missing interfaces fail.
- [x] Implement the observation helpers/tracker and opt-in detailed collection
  in `collect_projection`/`ReportProcess`; preserve default legacy transport.
- [x] Run the new tests and IPC regressions; confirm unchanged projected reports.

## Task 2: Cover validation work and render compact feedback

**Files:** modify `core/preflight.py`, `core/coupled.py`,
`core/catalogue_diagnostics.py`, `core/preflight_cache.py`,
`processing/requests.py`, `tracking/tracker_core.py`,
`tracking/surface_pressure_inputs.py`, `tracking/pressure_centroid_inputs.py`,
`report_tui.py`, `validate_tui.py` and focused tests.

**Interfaces:** consume Task 1's optional helpers; legacy `progress(stage,
source, checked, total)` stays unchanged. Detailed report messages add one
optional scalar snapshot. Only `ValidationApp` opts into four-line rendering.

- [x] Add failing integration tests for phase coverage, per-time wind progress,
  tracker samples, cache stages, no extra payload reads and cancellation.
- [x] Add a gated fake-clock UI test asserting both ETAs, actual counts,
  last-progress age, stale text, revalidation reset and bounded narrow layout.
- [x] Instrument the existing loops/call boundaries, including preparation
  before and after the scan, and the final cache/report work.
- [x] Render current detail, step/overall estimates and activity age in at most
  four lines; reuse the current bar and retain Inspect's old display.
- [x] Run targeted progress/cache/report/Inspect tests and fix regressions.

## Task 3: Documentation, combined full-suite verification and publication

**Files:** update `docs/source/user_guide/configuration_file.rst` and relevant
troubleshooting guidance; record verification in this plan or development notes.

- [x] Document counters, both ETA scopes, timing-history location/matching,
  first-run/stale behavior and cancellation limits.
- [x] Build strict HTML in a new preview iteration, run publication/checker
  tests, and inspect affected pages plus a real terminal capture in the live GUI
  at desktop and narrow widths. Retain the loopback preview for feedback.
- [x] Run `conda run --no-capture-output -n frameit_env env PYTHONPATH="$PWD/src"
  python -m pytest -q` with at least 3,600,000 ms; use the approved frozen
  fixture when available. Diagnose/fix failures and rerun the full suite.
- [x] Review the complete diff, scientific-read contract and git status;
  commit the verified implementation/docs.

Integration handover: fast-forward clean local `develop` to the verified result
and push only `develop` without force. Report the resulting commit and confirmed
remote state in the session handover.

## Execution record

- The maintainer explicitly approved implementation, fixes, full verification,
  commits and push; execution continues inline without another routine approval.
- Started from local `develop` at `0f272ae`; preserved its two unpushed cache
  commits and merged remote starter fix `1a5e40c` as `e60f224`.
- Baseline: 113 cache/report/UI tests and 89 template tests passed. Strict
  Sphinx/publication checks passed; merged documentation was inspected in the
  live GUI at desktop/320px widths. Full-suite verification remains pending.
- Task 1: observer/timing/IPC RED→GREEN; 23 tests passed and strict touched-file
  Ruff passed. Internal channel committed as `8f0fcb9`.
- Task 2: 262 focused cache, report, Inspect, wind-grid/operation and surface
  tracker tests passed (946 existing dependency deprecation warnings).
  Additional RED→GREEN checks cover expired overall predictions, multiline and
  duplicate detail, and nonblocking rejection of a FIFO timing file. The latest
  progress/UI subset passed 20 tests.
- Strict Sphinx and publication checks passed for preview iteration
  `validation-progress-02`; publication checker tests passed 23 and documentation
  navigation tests passed 14. Three affected pages were checked at desktop and
  320px widths; actual Textual captures at 96×28 and 52×16 were shown in the live
  GUI. Capture timings are illustrative, not a production performance claim.
- The existing nine-file reduced CI fixture was verified against its checksums;
  full-suite execution will use it explicitly. No production archive was read.
- Scientific calculations, field/level choices and product/report schemas are
  unchanged. A timing sidecar is optional local display metadata only.
- First complete run: 4,011 passed, four subtests passed and eight failed in
  2,037.05 s. Seven failures were old documentation/HPC assertions that full
  validation could not create the destination; those now require only the
  approved `preflight/` directory and a saved plan, while keeping schema-only
  creation forbidden. The eighth was the old Validate counter wording; Inspect
  retains that expectation.
- The fresh review found one Important issue: throttling could suppress the
  next filename immediately before a blocked read. A gated isolated-reader test
  reproduced it RED→GREEN. Changed detail is now an immediate boundary;
  count-only updates remain throttled, and queued detailed UI messages coalesce
  only within the same active worker. Legacy/Inspect messages do not coalesce.
- The review fix and all eight failing cases passed in a 126-test focused run.
  The maintainer requested stopping the preview server; it was stopped and will
  not be restarted.

## Final verification

- Runtime/test revision: `e8ac6a5`. Full suite in Python 3.13.18, `frameit_env`,
  with the verified nine-file frozen CI fixture, an isolated user cache, one
  native/BLAS thread and a 7,200,000 ms timeout:
  `python -m pytest -q --tb=short` → **4,021 passed, four subtests passed,
  11,750 warnings in 2,053.09 s (34 min 13 s)**. No tests failed.
- The remaining warnings include existing NumPy/netCDF4/xarray compatibility
  and deprecation messages and deliberately malformed-fixture warnings. They
  were not suppressed or treated as scientific validation.
- The single fresh whole-change review found no Critical or Minor issues.
  Its Important filename-publication issue was reproduced RED→GREEN and fixed
  in `e8ac6a5`; the full rerun above includes that fix.
- Strict Sphinx HTML, publication-boundary checks and touched-file Ruff F/I
  checks passed. The affected HTML in `validation-progress-04` was byte-identical
  to the live-inspected `validation-progress-02` pages.
- Local and remote `develop` are ancestors of the verified result; the primary
  checkout was clean before integration. Cache commits `cd7cc0c`/`0f272ae` and
  remote starter fix `1a5e40c` remain in the combined history.
- Final record-only changes do not change runtime code, tests, configuration,
  scientific outputs, dependencies or published pages.

## Review rulings and remaining limits

- Production ETA accuracy was not measured against the large archive because
  no production read was authorized. Matched history remains an estimate and
  may be inaccurate when storage performance changes.
- Native-reader cancellation latency retains the existing contract: a read may
  finish before cancellation takes effect, so Ctrl+C can still wait.
- This work checks numerical/read-contract regressions, not independent
  scientific qualification of unchanged methods. Researchers still need to
  judge their scientific applicability.
- No review minors were deferred.
