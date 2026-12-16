# Coordinate Serialization Reuse Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Reduce coordinate JSON overhead without changing metadata identifiers.
**Architecture:** Opt-in streamed canonical hashing and bounded per-call array fragments.
**Tech Stack:** Python 3.13 `frameit_env`, NumPy, hashlib, pytest.
**Spec:** `docs/superpowers/specs/2026-12-16-coordinate-serialization-reuse.md`.

## Global Constraints

- No full suite, subagents, push, source-data writes or scientific/schema changes.
- Preserve exact legacy JSON SHA-256 IDs and all runtime checks.
- Cache only unchanged metadata arrays during an owned inventory/layout scope.

## Review Focus

- Non-contiguous/empty/datetime/object arrays retain legacy serialization.
- Distinct arrays with equal shape/content cannot alias accidentally.
- Changed arrays in a later call cannot consume old serialized values.
- Eviction and oversized arrays affect speed, not identifiers.
- Circular metadata must still fail, not hang or silently truncate.

### Task 1: Canonical hashing and scoped reuse

**Files:** `src/frameit/core/preflight.py`, `src/frameit/io/netcdf_export.py`,
`src/frameit/testing/numerical/test_metadata_serialization_reuse.py`, connected
identity test/benchmark observers.

**Interfaces:** `_metadata_id(prefix, value, *, array_cache=None)` retains its
legacy path by default; opt-in callers pass a fresh dict, never persisted.

- [x] Write failing canonical-digest, serialization-count, bounded-cache and
  independent-scope tests; run in `frameit_env` and observe missing-cache failures.
- [x] Implement canonical streamed hashing and bounded strong-reference fragments.
- [x] Pass the cache only through GRIB grid identities and output-layout hashing;
  update identity observers to forward keyword arguments.
- [x] Run targeted native adapters, cache, layout, moving-grid and output tests.

### Task 2: Measure, document and commit

**Files:** Internal performance record and this execution record.

- [x] Compare baseline `ebf5fef` and candidate on unchanged real requests, fresh
  outputs/processes, bounded CPU, alternating order and independent output reads.
- [x] Record validation/run/total times, resource implications and limitations.
- [x] Review exact diff and targeted results, assess documentation impact,
  commit locally and report commit ID. No user commands or semantics change.

## Execution record

The maintainer approved the proposed JSON-reuse design and inline execution.
Task 1 produces unchanged IDs consumed by task 2's output comparisons.
Author self-review replaces independent agent review by explicit instruction.
Task 1 complete: 466 focused tests passed. Canonical and layout-count tests were
observed failing before implementation. Connected benchmark/test observers
forward the new private keyword argument. No persistent cache format changes.
Task 2 measurements: two paired rounds with reversed order, no concurrent tests;
50 GRIB and 43 NetCDF real hashes also verified against the legacy serializer.
Review: checked cache lifetime/eviction, aliasing, canonical formatting, mutable
coordinates between calls and circular failures; no outstanding code findings.
The approved 128-MiB temporary bound costs about 62 MiB of peak RSS in the NetCDF
case; record that trade-off rather than claiming lower memory universally.
Details and exact verification command:
`docs/development/coordinate-serialization-performance.md`.
Lint, strict Sphinx/publication boundary and the existing paired benchmark
tool's compact smoke case passed. Public pages/visuals are unchanged.
