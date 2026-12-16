# Coordinate serialization reuse — 2026-12-16

## Contract

Full validation retains all existing metadata, per-file and eligibility checks.
The SHA-256 input remains the exact legacy canonical JSON. Instead of serializing
the same coordinate arrays inside each grid/layout signature, opt-in hashing
streams container punctuation/scalars and reuses array JSON fragments.

Reuse is private to one GRIB source inventory or one output-layout build. Strong
array references prevent object-ID reuse; arrays remain unchanged during those
scopes. Object arrays and non-string dictionary keys use the legacy serializer.
Retained JSON is capped at 128 MiB, with eviction/oversized-array fallback.
There is no global cache, new dependency or user setting.

**Docs: no user-facing impact because commands, configuration/defaults, processing
methods, scientific quantities, output schema and installation are unchanged.**
The internal resource trade-off and measurements are recorded here. Existing
implementation fingerprints invalidate old prepared plans normally. No
scientific validity or bitwise output-file identity is claimed.

## Paired real-data measurement

Baseline: `ebf5fef`. Same requests as
[`sampled-validation.md`](sampled-validation.md): the supplied 416-MB GRIB,
and a bounded native MSLP extraction from all five BATSIRAI-10mins NetCDF files.
The 51.38-GiB NetCDF archive is not read in full.

Each phase is an actual CLI command in a fresh Python 3.13 `frameit_env` process,
one CPU/native thread, synchronous computation/export and fresh outputs with
overwrite disabled. Full validation saves its complete plan, which the following
run reuses. The first pair runs baseline then candidate; the second reverses
that order. Filesystem caches were not flushed. No tests/builds ran concurrently
with the timed workflows. Peak resident memory is GNU time `%M`, converted to MiB.

| Dataset / round | Version | Validate | Run | Combined | Validate peak |
| --- | --- | ---: | ---: | ---: | ---: |
| GRIB / 1 | baseline | 12.327 s | 4.380 s | 16.707 s | 445.4 MiB |
| GRIB / 1 | candidate | 5.623 s | 4.093 s | 9.716 s | 432.1 MiB |
| GRIB / 2 | baseline | 11.858 s | 3.078 s | 14.936 s | 444.4 MiB |
| GRIB / 2 | candidate | 5.811 s | 3.719 s | 9.531 s | 432.2 MiB |
| NetCDF / 1 | baseline | 8.114 s | 3.431 s | 11.545 s | 378.5 MiB |
| NetCDF / 1 | candidate | 6.291 s | 3.230 s | 9.520 s | 440.8 MiB |
| NetCDF / 2 | baseline | 6.644 s | 2.689 s | 9.333 s | 379.6 MiB |
| NetCDF / 2 | candidate | 5.529 s | 2.730 s | 8.258 s | 441.6 MiB |

Two-round arithmetic means:

- GRIB validation: **12.092 → 5.717 s (52.7% less time)**; combined:
  **15.821 → 9.624 s (39.2% less)**.
- NetCDF validation: **7.379 → 5.910 s (19.9% less)**; combined:
  **10.439 → 8.889 s (14.8% less)**.

NetCDF retains more coordinate JSON and validation peaks about **62 MiB higher**;
GRIB peaks about **13 MiB lower**. The 128-MiB bound limits retained fragments,
not total process memory or transient JSON serialization allocations.
Cached-run times fluctuate and show no established improvement. Two local pairs
are evidence for these requests, not a statistically qualified speedup or a
prediction for the original approximately 9-GiB archive.

An independent xarray/h5netcdf process, without importing FrameIt, compared all
decoded product/record variables and their attributes across each pair:
37 GRIB and 24 NetCDF variable comparisons per round. Values, missingness,
coordinates, dimensions and variable metadata matched. Global per-attempt
provenance and serialized file bytes are not asserted identical.
Input device/inode/size/mtime/ctime stayed unchanged; no content-checksum claim.

A separate, untimed full validation compared every optimized hash against
`sha256(_metadata_json(value).encode())` on the real requests: **50 GRIB and
43 NetCDF hashes matched exactly**.

## Verification

The new tests failed before implementation (missing opt-in argument and four
layout array serializations instead of two). They now verify exact legacy
digests across non-finite/signed-zero/scalar/empty/non-contiguous/Unicode/date/
object arrays, NumPy scalars, tuple and non-string-key metadata; bounded
eviction; strong references; circular-reference failures; complete layout
equality and fresh later scopes. A real ecCodes fixture checks two vertical
groups share only two array serializations per inventory, without payload reads.

```bash
conda run -n frameit_env env OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m pytest -q \
  src/frameit/testing/numerical/test_metadata_serialization_reuse.py \
  src/frameit/testing/numerical/test_static_layout_reuse.py \
  src/frameit/testing/numerical/test_v3_grib_reads.py \
  src/frameit/testing/numerical/test_inspect_metadata.py \
  src/frameit/testing/numerical/test_preflight_cache.py \
  src/frameit/testing/numerical/test_v3_outputs.py \
  src/frameit/testing/numerical/test_croco_support_views.py \
  src/frameit/testing/numerical/test_sample_validation.py \
  src/frameit/testing/numerical/test_validation_performance.py \
  src/frameit/testing/numerical/test_preflight_codec_performance.py --tb=short
```

Result: **466 passed**, with existing NumPy/netCDF4 binary-size/deprecation
warnings. Import/undefined-name lint also passed. The full suite is deferred by
maintainer request; unrelated baseline terminal-animation failures are recorded
in the preceding sampled-validation report. Review was author-only because
subagents were prohibited. No public page or visual design changed.

Additional checks passed:

```bash
conda run -n frameit_env ruff check --select F,I \
  src/frameit/core/preflight.py src/frameit/io/netcdf_export.py \
  src/frameit/testing/numerical/test_metadata_serialization_reuse.py \
  src/frameit/testing/numerical/test_static_layout_reuse.py \
  src/frameit/testing/numerical/test_v3_grib_reads.py src/frameit/testing/validation_benchmark.py
conda run -n frameit_env sphinx-build -q -W --keep-going -b html \
  docs/source build/docs-preview/coordinate-serialization-01
conda run -n frameit_env python docs/check_publication.py build/docs-preview/coordinate-serialization-01
```

The existing paired benchmark tool also passed a 16 × 16, two-file,
two-timestamp smoke test with `--repeat 1`, comparing baseline and candidate
source snapshots. Its selected metadata digests matched, both scans read all
24 messages and decoded latitude/longitude once, and no scientific payload
was accessed. Those tiny-workload timings are not the real-data speed claims.
