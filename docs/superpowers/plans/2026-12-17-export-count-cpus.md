# Output-count CPU Default Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Default the CPU budget to enabled publications, capped by allocation.
**Architecture:** Reuse the declared publication plan in the shared resource resolver.
**Tech Stack:** Python 3.13 `frameit_env`, pytest, Sphinx.
**Spec:** `docs/superpowers/specs/2026-12-17-export-count-cpus-design.md`.

## Global Constraints

- No full-suite rerun or subagents; commit and push are authorized.
- Preserve explicit CPU overrides, safety checks, scientific values and schemas.
- Count selected logical publications, not internal records or physical shards.

## Review Focus

- Source subsets and disabled publication flags must reduce the count.
- Track-only/disabled-export requests need a minimum budget of one.
- Slurm/affinity limits must cap automatic budgets, not reject large output counts.
- Explicit worker/thread requests cannot silently enlarge the automatic budget.
- Validation cache reuse, effective settings and run provenance must agree.

### Task 1: Resolve and test the default

**Files:** `src/frameit/core/runtime.py`, `core/preflight.py`, `core/execution.py`,
`src/frameit/testing/numerical/test_export_count_cpus.py`.

**Interface:** `resolve_execution_resources(options, *, config=None)`;
configuration-free callers retain existing behavior.

- [x] Add failing product/subset/flag/limit/override/worker tests and a tiny
  validate→cached-run integration check; observe failures in `frameit_env`.
- [x] Reuse `selected_publications` to count the existing v3 plan only for
  omitted CPU budgets; pass config at every config-aware resolver call.
- [x] Run focused resource, preflight-cache, CLI and execution regressions.

### Task 2: Document, verify and publish the commit

**Files:** Canonical resource guidance and relevant HPC guidance.

- [x] Document formula, counts, overrides and advanced-worker migration.
- [x] Run lint, strict Sphinx/publication checks; inspect affected live pages
  at desktop/narrow widths and keep the preview available.
- [x] Self-review, stage only related changes, commit and push current branch;
  verify remote SHA. No full-suite rerun.

## Execution record

The maintainer approved the exact formula and inline implementation. Task 1's
resolved defaults are consumed by task 2's canonical guidance. No shared-interface
conflict; no new user configuration keys or execution-options fields.

The 18 new tests failed before implementation, including an observed eight-CPU
legacy default versus the requested two-export budget. They now pass.
The existing unbound single-export expectation changed from four to one CPU
for both NetCDF and Zarr; explicit YAML/CLI expectations remain unchanged.

Final targeted verification: **424 passed, 71 subtests passed**. Full suite was
not rerun, as requested. Existing NumPy/netCDF4 warnings remain.

```bash
conda run -n frameit_env env OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 \
  python -m pytest -q \
  src/frameit/testing/numerical/test_export_count_cpus.py \
  src/frameit/testing/numerical/test_v3_resources.py \
  src/frameit/testing/numerical/test_hpc_execution.py \
  src/frameit/testing/numerical/test_preflight_cache.py \
  src/frameit/testing/numerical/test_v3_cli.py \
  src/frameit/testing/numerical/test_v3_progress.py \
  src/frameit/testing/numerical/test_sample_validation.py \
  docs/test_check_publication.py docs/test_doc_versions.py --tb=short
conda run -n frameit_env ruff check --select F,I \
  src/frameit/core/runtime.py src/frameit/core/execution.py src/frameit/core/preflight.py \
  src/frameit/testing/numerical/test_export_count_cpus.py \
  src/frameit/testing/numerical/test_v3_resources.py
conda run -n frameit_env sphinx-build -q -W --keep-going -b html \
  docs/source build/docs-preview/export-count-cpus-01
conda run -n frameit_env python docs/check_publication.py build/docs-preview/export-count-cpus-01
```

All passed. Canonical configuration/HPC guidance was inspected in live GUI
previews at desktop and 386 CSS-pixel narrow widths, with no document overflow.
The preview remains available; this is agent review, not human acceptance.
Author self-review only; no subagents. No remaining code findings.

Compatibility: automatic budgets can be lower; advanced explicit worker/thread
settings may require an explicit CPU budget. This is documented. Scientific
methods, variables and output schemas are unchanged. Templates contain no
CPU-default comments requiring changes; existing explicit examples retain
their budgets. Owned preview processes/URLs remain in session handover only.
