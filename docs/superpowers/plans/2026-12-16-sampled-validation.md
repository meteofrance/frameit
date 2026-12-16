# Sampled Validation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add an honest one-file-per-source check and benchmark the complete workflow.

**Architecture:** Reuse sample inspection without granting full execution clearance.
Keep runtime inventory; reuse proven static layout signatures within each build.

**Tech Stack:** Python 3.13 `frameit_env`, ecCodes, xarray, pytest, Sphinx.

**Spec:** `docs/superpowers/specs/2026-12-16-sampled-validation-design.md`.

## Global Constraints

- No full suite, subagents, push, source-data modification or scientific changes.
- Preserve full-validation defaults, all per-file execution guards and output IDs.
- Sample reports cannot create or supply an executable prepared plan.

## Review Focus

- Corrupt or inconsistent later files remain uninspected in samples but fail execution.
- A field absent in the first file is not proof of absence from the batch.
- Sample reports remain explicitly partial after saved-report and UI round trips.
- Equal grid metadata with different output dimensions must not share a wrong signature.
- Moving grids and changed metadata in later calls must retain independent identities.

### Task 1: Sampled validation

**Files:** `core/preflight.py`, `cli.py`, `core/reports.py`, `validate_tui.py`;
new focused sample-validation tests and connected CLI/report tests.

**Interfaces:** Extend existing `sample_only` to command `validate`; expose
`--sample`, and add a non-executable `validation_scope` report fact.

- [x] Add failing tests for one opened file per source, explicit counts/deferred
  scope, no cache clearance, CLI exclusivity and saved/text/UI partial status.
- [x] Reuse sample inventories; preserve inspect and full validation behavior.
- [x] Prove ordinary execution still rejects invalid later files before payload use.

### Task 2: Reuse static output-layout signatures

**Files:** `io/netcdf_export.py` and focused output-layout regression tests.

**Interfaces:** `output_grid_layout(source, regional=False)` stays unchanged.

- [x] Add failing hash-count tests with exact legacy layout comparison.
- [x] Cache shared horizontal/coordinate signatures locally, with dimensions in keys.
- [x] Run output/moving-grid/coupled-layout and native-reader regressions.

### Task 3: Verify, document, benchmark and commit

**Files:** Canonical configuration/quick-start guidance and internal timing record.

- [x] Time full/sample checks and actual runs of the supplied GRIB, using fresh
  output directories and bounded resources; reopen outputs without FrameIt.
- [x] Time a genuine multi-file fixture; do not infer multi-file speed from one file.
- [x] Run targeted tests/lint, strict docs/publication and live desktop/narrow preview.
- [x] Self-review without subagents, commit locally, and report limits and commit ID.

## Execution record

Tasks 1 and 2 verified; task 3 measurements and documentation checks recorded in
`docs/development/sampled-validation.md`. Final author self-review replaces an
independent agent review because the maintainer explicitly prohibited subagents.

Ruling: retain complete run inventory rather than introduce lazy record/writer
architecture — the existing writer requires actual full time/locator coverage;
sampling provides quicker feedback but can increase combined workflow time.

Ruling: leave the baseline terminal-animation failure outside this change —
three interruption cases fail at the same logo-display assertion on untouched
`80bf656`; the final broad run excludes the five-case parameterized test only.
This leaves that pre-existing terminal-refresh limitation unresolved.

Final review found malformed saved sample counts could bypass loading and crash
the Overview. Added failing tests, then validated integer/nonnegative counts and
discovered ≥ inspected, including error reports. Final report/CLI/UI run:
336 passed, 5 deselected. Earlier broad run: 685 passed, 5 deselected.
Full suite remains deferred. No scientific defaults or output schema changed.
