# Automatic Validation Reuse Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Reuse successful full validation automatically during a later execution without weakening freshness or execution checks.

**Architecture:** Persist the existing prepared `(report, children, plans)` boundary as explicit metadata, with a small lossless archive codec. Full validation remains fresh; execution checks current request, code/runtime and file identities before restoring the handoff, otherwise uses ordinary binding. Current resources and output safety are always checked.

**Tech Stack:** Python 3.13, standard-library JSON/ZIP/hashlib/tempfile, installed NumPy/xarray/cftime, pytest, Sphinx.

**Spec:** `docs/superpowers/specs/2026-12-04-validation-reuse-design.md`

## Global Constraints

- Implement directly on `develop`, as authorized; commit locally and do not push.
- Use Python 3.13 in `frameit_env`; no dependency or scientific/schema/default changes.
- Store private caches under absolute `XDG_CACHE_HOME` or `~/.cache`, in `frameit/preflight/`.
- No scientific payloads, pickle, lazy evaluation, daemon or partial invalidation.
- Use metadata fingerprints, not input-content checksums; document the limitation.
- Unknown, stale, corrupt, unavailable or oversized cache state means ordinary preparation.
- Full suite timeout: at least `3,600,000 ms`.

## Review Focus

- Failed explicit revalidation must not leave a previously usable entry as fresh clearance.
- Different automatic CPU allocations must refresh resource plans, not replay a host's limits.
- Added irrelevant/time-excluded files can create competing providers; fingerprint the complete discovery.
- Unsupported/lazy metadata must disable caching, not trigger scientific reads or fail validation.
- Cross-process restoration must retain calendar, array dtype, layouts and catalogue evidence.

---

### Task 1: Safe lossless metadata archive

**Files:** create `src/frameit/core/preflight_codec.py`; test `src/frameit/testing/numerical/test_preflight_cache.py`.

**Interfaces:**
- `write_archive(stream, value) -> None`
- `read_archive(stream) -> object`
- Both reject unsupported/invalid/oversized values with `ValueError`.

- [x] Write `test_archive_round_trip` covering shared arrays, exact NumPy scalar/datetime dtypes, tuple keys, sets, paths/bytes/dates, masked arrays, CF dates and materialized centre-provider datasets.
- [x] Write `test_archive_rejects_unsafe_or_lazy_values` and corrupt/unknown-tag/size-limit cases; lazy tasks must not execute. Fix bounds at 512 MiB decoded data, 32 MiB JSON, 100,000 archive members and depth 128.
- [x] Run `conda run -n frameit_env python -m pytest -q src/frameit/testing/numerical/test_preflight_cache.py`; confirm missing-interface failures.
- [x] Implement a versioned JSON tree and binary NPY members with explicit allowlisted types, member digests, pickle disabled, bounded reads/allocations, and array-reference reuse.
- [x] Repeat targeted tests and `ruff check` on the changed files; inspect the diff.
- [x] Commit this internal, unused helper/tests with `Docs: no user-facing impact because ...`.

### Task 2: Prepared cache, validation and execution integration

**Files:** create `src/frameit/core/preflight_cache.py`; modify `core/preflight.py`, `core/execution.py`, `core/reports.py`; extend `test_preflight_cache.py`.

**Interfaces:**
- `begin_validation(conf) -> dict | None`: capture pre-binding effective request and cheap fingerprints; revoke the matching previous entry.
- `save_validation(ticket, conf, prepared) -> dict`: encode a successful complete prepared handoff only if fingerprints still match.
- `restore_validation(conf, execution_options=None) -> tuple[object | None, dict]`: return the prepared tuple or a miss with reason, never partly attach invalid state.
- Cache status facts live in `simulation_parameter["validation_cache"]`; portable provenance excludes local artifact paths.

- [x] Write failing tests `test_validate_then_run_skips_binding`, `test_validation_is_always_fresh`, `test_nonfull_or_failed_validation_never_publishes`, `test_cache_invalidation` and `test_cache_failure_falls_back`. Isolate `XDG_CACHE_HOME` in fixtures.
- [x] Add failing tests for complete inventory changes, changed track, replacement/alias targets, code/package/runtime changes, old cache revocation after failed validation, changed inputs during preparation, unavailable storage and untouched configurations on failed restoration.
- [x] Add failing tests for current resource/output/dependency checks, warnings/evidence restoration, CF calendars, and concurrent atomic replacement.
- [x] Run the targeted tests and record their expected failures.
- [x] Implement request and package digests, versioned runtime/reader/environment identity, existing discovery plus auxiliary-file fingerprints, private atomic replacement and the explicit prepared-state whitelist. Recreate children with `_source_child()` and restore no live objects.
- [x] Integrate saving into successful full `collect_preflight()` only. Keep fresh validation and revoke earlier same-request clearance before it starts. Integration occurs before terminal worker report projection.
- [x] Integrate restore before execution's existing `bind_sources()` call. Recompute `describe_v3_resources()`, dependencies and output writability; leave executable products, input/output overlap, locks and publication paths in place. Record cache provenance and surface concise status through existing report/log paths.
- [x] Add cross-process CLI tests: validate, then run with binding/inventory decoder paths guarded against calls. Compare ordinary-reader-reopened products against uncached execution for scalar/wind/coupled/polar/track/calendar cases. Use existing GRIB/FA fixtures where runtimes are available. See the verification-scope ruling below.
- [x] Run targeted cache tests and existing v3 reports/execution, catalogue, resource and native-input regressions.

### Task 3: User documentation, measurements and completion

**Files:** update `README.md`, `docs/source/getting_started/quick_start.rst`, `docs/source/getting_started/first_run.rst`, `docs/source/getting_started/hpc.rst` as needed; add measurements to `docs/development/validation-reuse.md`.

**Interfaces:** unchanged CLI syntax; documented cache location, full-validation refresh, safe fallback and filesystem-fingerprint limits.

- [x] Explain which work is reused and which checks remain; do not imply scientific validity, content identity, zero header I/O or universal speedup.
- [x] Measure a bounded synthetic workload: uncached preparation/run, full validation plus cache writing, cached preparation/run; record cache size, wall time, memory/open counters and warm-filesystem limitations.
- [x] Run `conda run -n frameit_env python -m pytest -q` with timeout at least `3600000`; report exact observed results and unavailable native checks.
- [x] Run relevant `ruff check`, `git diff --check`, strict Sphinx and `python docs/check_publication.py` in `frameit_env`.
- [x] Start an owned loopback HTML server through the shell tool in background mode. Load browser skill; inspect affected live GUI pages at desktop and narrow widths. Retain tab, URL, server process and restart command for feedback.
- [x] Request a fresh review under `requesting-code-review`; verify findings before making any fixes.
- [x] Review the final diff/status, commit only task-related files on `develop`, and report local commit IDs, commands/results and fingerprint limitations. Do not push.

## Self-review

The three tasks cover the approved storage, freshness, restoration, reporting,
compatibility and verification contracts. The five review-focus conditions have
explicit tests in Tasks 1/2. All cache interfaces are defined above; no new
scientific choice or public setting is introduced.

Execution: native in this session, directly on `develop`, under the user's
explicit implementation authorization.

## Completion record — 2026-12-04

The final complete suite on `811dff9` passed: **3,946 passed, four subtests
passed, one skipped**, 11,717 warnings, in 1,791.75 seconds. The skip requires
the separately supplied frozen CI fixture; native GRIB/FA cache checks ran.
The run used unbuffered Python, an isolated `XDG_CACHE_HOME`, `--maxfail=1`
and a 3,600,000-ms timeout. No failure stopped collection or execution.
Strict Sphinx, publication checks, 23 publication-checker tests and scoped
lint passed. The four live preview pages match the final strict build exactly.

One fresh review identified six Important findings. Each was reproduced and
fixed before the final green suite; no minor finding was deferred.
Measurements and the verification scope are recorded in
`docs/development/validation-reuse.md`.

### Execution rulings and remaining limits

- Work directly on `develop`, as explicitly authorized; no isolated feature
  worktree and no push.
- Ship canonical user documentation with the integration commit rather than
  defer it to Task 3; this satisfies the per-commit documentation requirement.
- Reuse existing report projection without editing `core/reports.py`. The
  non-full and failed-validation cases use separate tests rather than one
  combined test name.
- Cross-process CLI reuse and a FrameIt-free reader cover the scalar handoff.
  Wind, coupled/shared-polar, track and calendar variants check reopened values
  against known expectations in-process; the bounded benchmark separately
  compares cached and uncached values and metadata in an independent process.
  These are not paired, cross-process metadata comparisons for every variant.
- Scientific-method qualification remains outside this unchanged-method
  software task; existing scientific validation debt is not resolved.
- Measure only the bounded synthetic warm-filesystem workload, after the suite
  stopped; real-archive performance remains unmeasured.
- Observe selected native reads at the shared physical backend boundary for
  both admitted NetCDF readers, preserving field/time/level/value assertions.
- Use the already completed full-suite result for final bookkeeping rather than
  rerun the same frozen runtime/tests solely to generate a ledger entry.
