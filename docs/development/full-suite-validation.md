# Full-suite verification — 2026-12-16

The maintainer authorized the full suite, failure fixes, a local commit and
push of `fix/grib-validation-performance`. This supersedes the earlier
full-suite deferral in the performance records.

## Result

**4,141 passed, 4 subtests passed, no failures or skips**, in 1665.55 seconds
(27m 45s), using Conda `frameit_env`, Python 3.13.18. No test exclusions or
diagnostic plugins were used in the final run.

```bash
conda run --no-capture-output -n frameit_env env \
  FRAMEIT_CI_DATA_ROOT="$APPROVED_CI_FIXTURE" \
  NO_COLOR=1 FORCE_COLOR=0 \
  OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 \
  python -m pytest -q \
  --basetemp="$CHECK_DIR/final-fixtures" \
  --junitxml="$CHECK_DIR/final.xml"
```

`CHECK_DIR` is a new owned scratch directory. The background shell allowed
two hours before timeout, exceeding the required one-hour minimum.
`APPROVED_CI_FIXTURE` is a read-only scratch extraction from the already-local,
data-only Git commit `24b63e5683133ddbb349c7c492fa4b517ccbc42a`.
All nine data checksums in its `SHA256SUMS` were verified. No data downloads,
source-data modification, new dependency or environment upgrade was needed.

The first full run had 4,138 passes, two failures and one skip. Both failures
were sparse tracker read-spy assertions; the skip required the separate frozen
fixture, which is covered in the successful final run.

## Fixes

- Observe HDF5 `_getitem`, the physical-read boundary already used elsewhere in
  the suite, for the affected tracker sparse-read spy and scoped no-payload
  guard. Selected fields/timestamps, forbidden payload reads during invalid
  binding, native export after guard teardown, output values and metadata
  assertions remain unchanged.
- The order diagnostic caught an obsolete `metadata_only` special-method guard
  executing after its monkeypatch context exited. The exact upstream mechanism
  retaining that `__getitem__` method was not conclusively established; this is
  not evidence of a FrameIt scientific calculation defect.
- Declare graphical terminal capabilities in animation/interruption tests rather
  than depend on inherited `NO_COLOR`/`TERM`. Tests of disabled/reduced rendering
  retain their explicit settings and assertions. Application behavior is unchanged.
- Disable ANSI color in a captured child pytest summary before matching its
  pass/skip counts.

Targeted read/guard/frozen tests passed seven cases; color-sensitive cases passed
22 cases under inherited `NO_COLOR=1` and `FORCE_COLOR=1`. The additional
publication/version checker tests outside default test paths passed **37 tests
and 71 subtests**:

```bash
conda run -n frameit_env python -m pytest -q \
  docs/test_check_publication.py docs/test_doc_versions.py --tb=short
conda run -n frameit_env ruff check --select F,I \
  src/frameit/testing/numerical/test_documentation_example.py \
  src/frameit/testing/numerical/test_report_motion.py \
  src/frameit/testing/numerical/test_v3_operations.py \
  src/frameit/testing/numerical/test_v3_regions.py \
  src/frameit/testing/numerical/test_validate_tui.py
git diff --check
```

All commands passed. The full suite still reports existing NumPy/netCDF4
deprecation/binary-size warnings and scientific-fixture warning cases; warnings
were not suppressed or promoted into proof of scientific validity.

**Docs: no user-facing impact because only test instrumentation and test
environment setup changed.** Commands, configuration/defaults, scientific
processing, output schemas, installation and documented runtime limitations are
unchanged. No public page or visual design changed. Review was author-only;
the maintainer prohibited subagents.
