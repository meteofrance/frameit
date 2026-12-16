# Validation Performance Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Remove the measured avoidable validation overhead and benchmark it.

**Architecture:** Keep existing validation boundaries and scientific safeguards.
Use scoped grid reuse, indexed record merges, compact private cache encoding and
bounded progress notifications; keep freshness checks independent.

**Tech Stack:** Python 3.13, NumPy, xarray, ecCodes, pytest, Conda `frameit_env`.

**Spec:** `docs/superpowers/specs/2026-12-16-validation-performance-design.md`.

## Global Constraints

- Preserve scientific/output/configuration contracts and canonical grid IDs.
- No added dependencies, unrequested diagnostics or scientific payload reads.
- Use `frameit_env`; no full suite, production run, push or merge.
- Stage only task files and commit verified changes locally.

## Review Focus

- Same horizontal grid with different vertical groups must remain distinct.
- Rebinding must not reuse metadata from another source or attempt.
- Cache encoding must preserve dtype, calendar, sharing and malformed-input bounds.
- Dependency indexes must not choose one of conflicting providers.
- Progress throttling must preserve completion, stage changes and cancellation.

### Task 1: GRIB inventory reuse

**Files:** `src/frameit/core/preflight.py`,
`src/frameit/testing/numerical/test_v3_grib_reads.py`.

**Interfaces:** Internal GRIB inventory functions may accept a scoped cache;
`inventory_source()` output and grid IDs stay unchanged.

- [x] Add failing real-ecCodes tests counting grid hashes/geography reads for
  repeated messages and files; assert canonical identifiers and distinct groups.
- [x] Run those tests and observe the expected redundant-work failures.
- [x] Reuse metadata inside one source inventory and accumulate levels once.
- [x] Run the GRIB metadata and selected-read tests.

### Task 2: Compact prepared-cache codec

**Files:** `src/frameit/core/preflight_codec.py`,
`src/frameit/testing/numerical/test_preflight_cache.py`.

**Interfaces:** Keep `write_archive(stream, value)` / `read_archive(stream)` and
safe legacy reading; unsupported versions fall back to ordinary preparation.

- [x] Add failing scalar/container-sharing size tests and lossless round trips.
- [x] Observe failures, implement compact typed encoding and scoped references.
- [x] Test malformed references, allocation limits, old archives and cache reuse.

### Task 3: Indexed operation preparation

**Files:** `src/frameit/processing/requests.py` and focused request tests.

**Interfaces:** Keep bound products/dependencies/records unchanged; indexes are
ephemeral implementation details, never serialized executable clearance.

- [x] Add failing operation-count/scaling tests with conflicting-provider checks.
- [x] Observe failures, reuse existing field/time indexes and indexed merges.
- [x] Run connected operation, wind and grouped-request tests.

### Task 4: Reader fingerprint and progress overhead

**Files:** `src/frameit/core/preflight_cache.py`, `src/frameit/report_check.py`,
and their focused tests.

**Interfaces:** Preserve before/after freshness evidence and report snapshots.

- [x] Add failing redundant-resource/progress-volume tests.
- [x] Implement only safe deduplication and bounded detail notifications.
- [x] Run identity, invalidation, report-process and progress tests.

### Task 5: Benchmark, review and commit

**Files:** `docs/development/validation-performance.md`; portable benchmark/test
fixtures only if needed for repeatability.

- [x] Compare the base revision and fixed code in fresh, matched processes.
- [x] Check selected metadata, grid IDs and no scientific payload decoding.
- [x] Run affected tests, lint and diff checks; do not run the full suite.
- [x] Review the combined diff with a fresh reviewer and address material findings.
- [ ] Record benchmark evidence and documentation impact, then commit locally.

## Documentation and handover

Keep the benchmark report outside published user documentation. If user-visible
contracts remain unchanged, record `Docs: no user-facing impact because ...` in
the commits. Report exact targeted commands, commit IDs, measured improvements
and the deferred full suite; do not promise a 9-GiB production speedup.

Verification results and the benchmark are recorded in
`docs/development/validation-performance.md`. The local implementation commit
is the execution closeout; its ID is reported in the session handover.
