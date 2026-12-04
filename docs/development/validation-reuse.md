# Validation reuse: implementation and measurements — 2026-12-04

## Result

Full validation saves an optional private prepared-metadata archive. Execution
restores the existing bound handoff only after checking the effective request,
complete discovery, file/support identities, implementation and reader runtime.
Current resources, dependencies, output permissions and execution safety remain
checked. Missing, stale, malformed, oversized or unrevocable caches fall back to
ordinary preparation.

The archive uses typed JSON and binary NumPy members without pickle. It preserves
CF calendars, dtypes, coordinate arrays, layouts and catalogue evidence. It does
not persist scientific payloads, reader handles, lazy graphs or computed tracks.
Object arrays share the decoded allocation budget and do not expand nested
array members. Current parent wind preparation is not replaced by source-local
cached preparation. Warning replay includes source-binding caveats.

No numerical method, scientific default, dependency, output schema, precision,
mask or reader default changed. Input fingerprints are filesystem metadata,
not content checksums. The canonical user contract is
`docs/source/user_guide/configuration_file.rst`, under `validation-reuse`.

## Bounded workload and environment

Measurements use implementation revision `65e1df6`, on Linux x86-64, Python
3.13.18 in `frameit_env`. Installed versions: NumPy 2.5.4, xarray 2026.9.0,
h5netcdf 1.8.2, h5py 3.16.0, netCDF4 1.7.2, Dask 2026.8.0 and pyproj 3.8.0.
No environment upgrade or source-data download was performed.

- Thirty-two generated NetCDF files, one consecutive hourly time per file,
  starting `2026-01-01T00:00:00`; total input size **4,800,512 bytes**.
- Each file has sixteen `float32` fields on a 32 × 48 grid. `fieldNN` contains
  `hour + NN`, with its first cell missing, and declared units `K`.
- Projected labels are `x = 1000 * arange(48)`, `y = 1000 * arange(32)` in metres.
  Latitude is `-20 + 0.01 * row`; longitude is `60 + 0.01 * column`, in degrees.
  These are instructional scalars/grids, not a meteorological validation case.
- Select native `field00` from the declared AROME NetCDF source, using h5netcdf.
  No region, tracker, polar processing or diagnostics. Export ordinary NetCDF4
  with the existing level-1 compression.
- One configured CPU, synchronous compute and export, one native thread.
  Repeated runs explicitly allow overwrite only within the owned benchmark
  output directory. Generated source files remain read-only.

## Measurement boundary

Three fresh processes per operation; medians below. Timers begin after imports
and configuration loading. Process startup is excluded. End-to-end rows include
execution preparation, selected reads, computation, records, export and cleanup.
The full test suite was not running concurrently with these measurements.

The filesystem cache was warm; no OS cache was flushed. Peak RSS is Linux's
process-lifetime high-water mark, including imports, not a sampled processing
peak or a total across unrelated processes. The open counter wraps
`xarray.open_dataset`; it does not count filesystem stats, cache archive reads,
implementation/resource fingerprint reads or the small format-signature probe.

| Operation | Median time | Observed time range | xarray opens | Median peak RSS |
| --- | ---: | ---: | ---: | ---: |
| Fresh `bind_sources` | 1.354 s | 1.349–1.475 s | 32 | 206.0 MiB |
| Full `collect_preflight` plus cache publication | 1.599 s | 1.588–1.600 s | 32 | 221.8 MiB |
| Freshness check and `restore_validation` | 0.180 s | 0.179–0.186 s | 0 | 116.3 MiB |
| `execute_simulation`, no cache entry | 2.976 s | 2.778–3.209 s | 66 | 249.0 MiB |
| `execute_simulation`, matching entry | 1.896 s | 1.848–1.926 s | 34 | 252.3 MiB |

The saved entry was **2,287,674 bytes**. Prepared-plan reuse was about **7.5×**
faster than fresh binding; the whole run was about **36% shorter** (1.57×).
Full validation also incurs publication work, so the preparation speedup is
not the speedup of an entire validate-then-run workflow. A cached complete run
used about 3.3 MiB more peak RSS here; persistence also increases validation's
memory cost.

## Independent output check and limits

A separate process imported xarray/NumPy, not FrameIt, and reopened the uncached
and cached products. All variables, dimensions, coordinate roles, dtypes,
decoded values (including missing values) and variable attributes matched
exactly. All global attributes matched except per-attempt `history` and
`run_attempt_id`; the attempt IDs were explicitly checked to differ.
`field00` also matched an independent NumPy array of the 32 hourly values and
the declared missing cell.

This establishes decoded numerical/metadata agreement for the stated synthetic
case, not byte-identical NetCDF files, cold-storage performance, real-data
qualification or scientific validity. Real GRIB and FA fixture regressions
exercise reuse and selected reads, but no real-archive speedup is claimed.
Effective GRIB definition/sample inventories and native-runtime identification
can add material freshness-check cost. Different filesystems, reader resources,
node environments or effective requests can deliberately cause a cache miss.

The measurement script and raw JSON stay in the session's owned scratch space,
not the package or published documentation. The workload and timed entry points
above specify the comparison without requiring a private dataset.

## Final software verification

The complete suite on `811dff9` ran in Python 3.13 `frameit_env`, with an isolated
cache and a one-hour timeout:

```bash
conda run --no-capture-output -n frameit_env env XDG_CACHE_HOME=/tmp/opencode/frameit-validation-reuse-suite3-cache python -u -m pytest -q --maxfail=1
```

Result: **3,946 passed, four subtests passed, one skipped**, 11,717 warnings,
in **1,791.75 s**. The only skip requires the separately supplied frozen CI
fixture in `test_grouped_requests.py`; native GRIB and FA cache regressions ran.
Strict Sphinx, publication checks, the 23 publication-checker unit tests,
full lint on new modules/tests and import/undefined-name lint on touched existing
files passed. Four affected live preview pages matched the final strict build.
Desktop and narrow-page inspection was agent review, not human acceptance.

The subprocess CLI regression forbids repeated inventory decoding/binding and
reopens its scalar output without importing FrameIt. Additional wind, coupled,
shared-polar, prescribed-track and calendar cases check ordinary-reader values
against known expectations in-process. The independent paired output comparison
above is the scalar benchmark, not a paired subprocess comparison of every
variant. No broader numerical or scientific qualification is claimed.

The fresh code review's six Important findings were reproduced and fixed:
object-array allocation bounds, effective ecCodes resource identity, matching
cached/current products, revocation on read-only stores, binding-warning replay
and untouched caller state after rejected restoration. Subsequent suite repairs
also preserve caller-owned parent wind settings and use the shared physical
read observer for both native NetCDF readers. No minor finding was deferred.
