# Output-local Validation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Save and reuse validation plans under the configured output directory.

**Architecture:** Keep the existing archive, request key and validation lifecycle.
Change the shared path resolver used by saving and restoration; do not consult
the old home-cache store.

**Tech Stack:** Python 3.13, pathlib, existing NumPy archive codec, pytest, Sphinx.

**Spec:** `docs/superpowers/specs/2026-12-14-output-local-validation-design.md`

## Global Constraints

- Work and commit locally on `develop`; do not push.
- Both commands use `<output.directory>/preflight/<request-key>.npz`.
- Existing home-cache entries are neither read nor removed.
- Preserve scientific/output semantics, freshness, revocation and atomic writes.
- Use `frameit_env`; do not run the full test suite.

## Review Focus

- Relative YAML destinations must resolve against the YAML directory.
- A changed or blocked `XDG_CACHE_HOME` must not affect plan save/reuse.
- An occupied or read-only local plan directory must fail safely and nonfatally.
- A symlinked destination or `preflight/` must not redirect deletion/publication.
- Validation-only files must not block first execution or weaken overwrite checks.

## Task 1: Relocate the prepared-plan handoff

**Files:**
- Modify: `src/frameit/core/preflight_cache.py`
- Test: `src/frameit/testing/numerical/test_preflight_cache.py`
- Adjust validation side-effect assertions in `test_validate_memory.py`,
  `test_v3_reports.py`, `test_v3_cli.py`, `test_validate_tui.py`,
  `test_validate_catalogue.py`, `test_fa_pipeline.py`, `test_fa_cubes.py`,
  `test_utrack_v3.py`, `test_v3_boundary_review.py`, `test_multifield_vortex.py`,
  `test_pressure_centroid_mnh.py`, `test_v3_polar.py` and
  `test_configuration_v2_1.py` in that directory.

**Interfaces:** `_cache_path(conf, key)` consumes `SimulationConfig.output_dir`
and the existing request digest; returns the output-local archive `Path` or
rejects an unsafe directory. `begin_validation`, `save_validation` and
`restore_validation` retain their public signatures and report fields.

- [ ] Add failing tests for output-local save/reuse, relative YAML paths,
  legacy-home-store exclusion and symlink protection. Assert that successful
  validation creates only `preflight/`, not products or run records.
- [ ] Update existing blocked-store, schema-only and changed-input checks to
  exercise the local destination, then run `test_preflight_cache.py` and confirm
  the new location assertions fail against the old implementation.
- [ ] Change the shared resolver and its two callers; reject symlinked plan
  directories. Keep the existing publication/freshness machinery.
- [ ] Replace only obsolete “no output directory” assertions after successful
  full validation with “no scientific products” assertions.
- [ ] Run the focused cache, validation/report/UI and affected FA tests in
  `frameit_env`, including cross-process reuse and independent output reopening.

## Task 2: Document, verify and commit the storage change

**Files:** `README.md`, `docs/source/user_guide/configuration_file.rst`,
`docs/source/user_guide/output_files.rst`.

**Interfaces:** Document the existing CLI/report contract and the new artifact
location; no new configuration key or migration command.

- [ ] Document destination creation, the exact path, unchanged freshness checks,
  and ignored/untouched home-cache entries; add `preflight/` to the output tree.
- [ ] Run a strict Sphinx HTML build and `docs/check_publication.py` in
  `frameit_env`; inspect affected pages in the live GUI at desktop/narrow widths.
- [ ] Review the complete diff and `git diff --check`; record focused verification
  results and the deferred full suite, then commit only task-related files on
  `develop`.

## Final review follow-up

The fresh review identified that configuration loading resolves pre-existing
destination symlinks before the plan-directory guard sees them. Inspect the
selected authored/default destination or CLI override using the existing request
context and its path bases, without changing general configuration resolution.
Add validation/restoration regressions with the link present before YAML loading;
verify external plans remain unchanged. Observe RED → GREEN, rerun the focused
checks and strict documentation build/publication check, inspect the updated
configuration page, and commit the focused fix on `develop`. The full suite
remains deferred.
