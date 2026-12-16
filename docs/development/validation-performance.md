# GRIB validation performance — 2026-12-16

## Contract and scope

These changes remove repeated preparation work. Scientific methods, input
selection, ambiguity checks, units, wind declarations, defaults, canonical grid
identifiers and exported data schemas remain unchanged. Validation still checks
all matched GRIB messages and does not decode scientific field values.

The private prepared archive writes codec version 2 and can still read version 1.
Implementation fingerprints invalidate stale preparation normally; no migration
of scientific products or user configuration is required. Existing cache byte,
member, nesting and integrity limits remain enforced.

## Removed work

- One source inventory shares GRIB geography and canonical grid IDs across
  messages/files with the same encoded grid section and vertical group/units.
  The cache ends with that inventory; no native handles or payloads are retained.
  Per-field available levels are accumulated in one pass.
- Operation planning uses ephemeral sample/provider indexes. Full locator
  comparisons and conflicting-provider failures remain; indexes do not become
  serialized execution clearance.
- Cache encoding stores typed NumPy scalar bytes inline and references repeated
  containers rather than expanding their metadata again. Equal but distinct
  mutable containers remain distinct. Cycles, forward references and excessive
  decoded depth are rejected.
- Resource fingerprints still inspect every file and run independently before
  and after validation. Parent-path resolution is reused only inside a resource
  scan, then checked against the parent's resolution/stat identity again.
  Identical resource roots are scanned once per runtime fingerprint; excluded
  test-data directories are pruned from the implementation walk.
- Bulk implementation/resource detail updates obey the existing time throttle.
  Stage transitions, completion, cancellation and immediate potentially blocked
  input-file/operation details retain their behavior.

## Real-input benchmark

The maintainer selected `grid.arome-forecast.indienxl0025+0012:00.grib`:
416,057,156 encoded bytes, 574 messages, 1395 columns × 899 rows. This is one
local file, not the original approximately 9-GiB shared-filesystem archive.

The request selects `u10`, `v10`, `prmsl` and all available
`heightAboveGround` levels of `ciwc`, `clwc`, `crwc`; native/Earth wind transforms,
pressure-wind tracker metadata and a 500 × 500 km region. Polar processing and
diagnostics are off. Producer metadata in this file declares the wind basis flag
as Earth-relative and sea-level pressure in Pa; no field or quantity is replaced.

Compare baseline `65a3246` and the fixed source in fresh Linux processes using the
same Python 3.13 `frameit_env`, dependency installation, exact input path and request.
No reinstall or environment upgrade is involved. Compute/native threads and CPU
budget are one. The benchmark counts real grid-hash and coordinate-reader calls,
asserts no scientific payload decoding and checks an exact digest of selected
metadata, records, native grids and bound products/dependencies.

Timing includes configuration preparation, complete validation, progress
observation/projection, environment fingerprints and prepared-plan publication.
Interpreter startup, initial imports, input generation and comparison hashing
are excluded. Peak RSS is sampled as the process-lifetime high-water mark at the
end of validation, before comparison hashing, not a summed worker-memory figure.
Progress notifications are counted without rendering a terminal UI or IPC.
Filesystem caches are not flushed. Input size/inode/mtime/ctime are checked
unchanged, not a content-checksum identity claim.

Environment: Python 3.13.18, NumPy 2.5.4, Python/C ecCodes 2.46.0. A paired run
measured **330.516 s → 24.373 s (13.56×)**. After the review's allocation-safety
fix, a fresh candidate confirmation measured **22.392 s (14.76× against the same
baseline)**. This is one baseline sample and two candidate observations, not a
production distribution or a three-run median.

| Observation | Baseline | Final-code confirmation |
| --- | ---: | ---: |
| Full validation | 330.516 s | 22.392 s |
| Canonical grid-ID calculations | 574 | 12 |
| Messages inspected | 574 | 574 |
| Selected records | 39 | 39 |
| Latitude/longitude reads | 1 each | 1 each |
| Progress notifications | 47,388 | 186 |
| Prepared-plan array members | 4,360 | 39 |
| Prepared-plan size | 61.89 MiB | 60.08 MiB |
| Process peak RSS | 448.83 MiB | 446.28 MiB |
| Prepared-plan publication | saved | saved |

The selected-metadata digest is identical in the baseline, paired candidate and
final confirmation. No meaningful real-case memory saving is claimed. Large
coordinate arrays still dominate this file's prepared-plan size.

Raw paired results and final confirmation remain in the owned session scratch
directory, not the repository; the script and workload above reproduce the check.
An intermediate standalone worker used a different symlink spelling of the
input, changing locator paths in the metadata digest. Worker paths are now
canonicalized; that alias-mismatched sample is excluded.

## Secondary scaling check

The constant-field 16 × 16, 68-time, one-file fixture contains 816 messages and
146,064 encoded bytes. Three fresh processes per variant, alternating order:

| Observation | Baseline | Fixed |
| --- | ---: | ---: |
| Median complete validation | 8.154 s | 5.502 s |
| Observed time range | 7.808–8.302 s | 5.431–5.740 s |
| Median process peak RSS | 479.10 MiB | 333.61 MiB |
| Grid-ID calculations | 816 | 2 |
| Prepared-plan publication | unavailable: manifest limit | saved, all three |

The fixed cache has a 10.47-MiB manifest and 1,647 array members. All six
selected-metadata digests agree, with no scientific payload decoding. This case
establishes removal of the earlier cache-publication failure, not a real-archive
throughput or memory claim.

## Verification

Failing-first operation-count/size tests cover grid reuse, changed grids,
ephemeral record indexes, compact scalars/containers, resource resolution and
progress volume. The fresh review found implicit array construction from shared
lists could bypass allocation accounting. Three small-budget masked-data,
masked-mask and xarray reconstructions reproduced that failure, then passed after
requiring already-budgeted array inputs.

The final targeted run in `frameit_env` passed **793 tests**, with **one skip**
requiring the separately supplied frozen CI fixture and 801 existing dependency/
deliberately-invalid-fixture warnings. It used:

```bash
conda run -n frameit_env env OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
  python -m pytest -q \
  src/frameit/testing/numerical/test_inspect_metadata.py \
  src/frameit/testing/numerical/test_v3_grib_reads.py \
  src/frameit/testing/numerical/test_preflight_cache.py \
  src/frameit/testing/numerical/test_preflight_codec_performance.py \
  src/frameit/testing/numerical/test_request_preparation_performance.py \
  src/frameit/testing/numerical/test_validation_performance.py \
  src/frameit/testing/numerical/test_validation_progress.py \
  src/frameit/testing/numerical/test_report_process.py \
  src/frameit/testing/numerical/test_v3_operations.py \
  src/frameit/testing/numerical/test_wind_reference.py \
  src/frameit/testing/numerical/test_wind_preflight.py \
  src/frameit/testing/numerical/test_wind_collocation.py \
  src/frameit/testing/numerical/test_grouped_requests.py \
  src/frameit/testing/numerical/test_request_selection.py \
  src/frameit/testing/numerical/test_v3_fa_reads.py --tb=short
```

Import/undefined-name lint passed on all touched Python files; full lint passed
on all new Python files. Strict Sphinx and `docs/check_publication.py` passed.
No published page or visual layout changed; no affected rendered page needs a
GUI preview. The full suite was not run, as explicitly requested.

## Reproduce

Use the benchmark script from the fixed checkout with an existing baseline
source-only snapshot; do not reinstall either variant:

```bash
conda run --no-capture-output -n frameit_env \
  python src/frameit/testing/validation_benchmark.py \
  --baseline /path/to/baseline/src --candidate "$PWD/src" \
  --input-file /path/to/grid.arome-forecast.indienxl0025+0012:00.grib \
  --output /tmp/opencode/frameit-validation-comparison --repeat 1
```

The output directory must be new. Only benchmark outputs are written; the
supplied GRIB stays read-only. `benchmark.json` retains samples, environment
versions, archive sizes, counters and the metadata-agreement check.

Without `--input-file`, the script generates a bounded constant-field fixture.
For the former cache-size failure use `--size 16 --times 68 --files 1`.
Such fixtures test preparation scaling, not storage throughput or meteorological
validity.

## Remaining limits

The original 9-GiB archive, its filesystem, cold-cache throughput and swapping
were not benchmarked. Encoded-message scanning and several per-grid output-layout
hashes remain. No production speedup or scientific validity is inferred merely
from a faster validation. The full test suite is explicitly deferred by the
maintainer; targeted checks are recorded below.
