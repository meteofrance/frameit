# Sampled validation and real workflow timings — 2026-12-16

## Result

`frameit validate CONFIG --sample` performs a metadata-only check of the first
discovered file per source. It explicitly reports partial scope, preserves that
scope in text/JSON/saved terminal reports, and does not create executable
prepared-plan clearance. Ordinary full validation remains the default.

Execution retains complete per-file time/message discovery and all existing
eligibility checks before scientific payload processing. No streaming output
writer or unverified file-layout assumption is introduced. Sampling can move
checks into `run`, not remove them.

Static horizontal/coordinate output-layout signatures now reuse the same
metadata objects inside one layout build. Keys include the relevant dimension
mapping, and all reuse ends with the call. Canonical hashes, output names,
moving-grid trajectories and scientific methods are unchanged.

## Measurement boundary

Baseline is local commit `80bf656`; candidate is this implementation. Each
validation and run is an actual CLI command in a fresh Linux process using the
same Python 3.13 `frameit_env`. Times include interpreter startup/imports, text
reporting, complete validation/sample discovery, prepared-plan I/O, processing,
publication and cleanup. Full validation and its following run share only their
own output-local plan; sample workflows start with no complete plan.

Resources: one CPU, synchronous compute/export, one native thread. Each workflow
uses a fresh output directory with overwrite disabled. Inputs remain read-only;
device/inode/size/mtime/ctime were checked unchanged, without claiming content
checksums. Filesystem caches were not flushed. Baseline/full/sample ran in that
order: these are single warm-local observations, not statistically qualified
speedups or shared-filesystem throughput.

## Supplied GRIB

`grid.arome-forecast.indienxl0025+0012:00.grib`, 416,057,156 bytes, 574 messages,
1395 × 899 grid. The request keeps the original six quantities: `u10`, `v10`,
`prmsl`, and all `heightAboveGround` levels of `ciwc`, `clwc`, `crwc`;
native/Earth transforms, pressure-wind tracking and a 500 × 500 km crop.
Diagnostics and polar processing are off.

| Workflow | Validate | Run | Combined | Complete plan reused |
| --- | ---: | ---: | ---: | --- |
| Baseline full | 24.383 s | 3.710 s | 28.093 s | yes |
| Candidate full | 11.941 s | 3.882 s | 15.823 s | yes |
| Candidate sample | 8.623 s | 12.067 s | 20.691 s | no |

There is only one input file, so sampling cannot reduce its file count. The
layout-signature reuse improves even full validation; sample validation is still
partial because it does not bind/check the complete processing plan.

## Supplied multi-file NetCDF

All five `1BT01.1.MXX30.00[1-5]dg.nc` files from the approved BATSIRAI-10mins
directory, 55,165,233,888 bytes total (51.38 GiB). Each file has one timestamp,
602 × 962 horizontal points and 87 stored vertical labels. The bounded benchmark
requests only native `MSLP` (producer units hPa), a fixed centre at
18.48651012957362° S / 55.01422440445546° E and a 300 × 300 km crop. It produces
five 101 × 101 samples; it does not read all 51 GiB of scientific variables.

| Workflow | Validate | Run | Combined | Complete plan reused |
| --- | ---: | ---: | ---: | --- |
| Baseline full | 8.084 s | 3.216 s | 11.299 s | yes |
| Candidate full | 7.593 s | 3.286 s | 10.879 s | yes |
| Candidate sample | 2.411 s | 9.278 s | 11.689 s | no |

The sample inspects one dataset while retaining the discovered five-file
inventory. It gives earlier feedback, but complete inventory/binding still
occurs before execution. Full validation followed by cached execution was
slightly faster overall in this workload.

## Output and safety verification

An independent xarray/h5netcdf process, without importing FrameIt, reopened the
products and trajectory records and compared every decoded variable and its
attributes across all three workflows. The comparisons covered 74 GRIB and 48
NetCDF variable comparisons. Values, missingness, coordinates, dimension labels
and variable metadata matched. Per-attempt/global provenance attributes and
serialized file bytes are not claimed identical, nor is general scientific
validity inferred from agreement.

Targeted regressions check that a corrupt later NetCDF/GRIB/FA file is not opened
by the sample; an ordinary run still rejects invalid later files before product
publication. NetCDF payload guards and native FA operation guards ensure sample
checks do not evaluate scientific fields. Existing complete plans are neither
replaced nor consumed by sampling. Saved/live terminal reports cannot advertise
the sample as a confirmed processing plan.

Raw configs, logs and benchmark JSON remain in the owned session scratch
directories. Reproduce each workflow with identical requests and separate fresh
output directories:

```bash
# Complete-plan workflow
conda run -n frameit_env frameit validate full.yaml --cli
conda run -n frameit_env frameit run full.yaml --plain

# Quick partial check, then ordinary execution preparation
conda run -n frameit_env frameit validate sample.yaml --sample --cli
conda run -n frameit_env frameit run sample.yaml --plain
```

The full test suite is deferred by maintainer request. Canonical documentation
is under `sampled-validation` in the configuration reference.

## Targeted verification

The broad focused run passed 685 cases, deselecting the five-case interruption
test below:

```bash
conda run -n frameit_env env OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m pytest -q \
  src/frameit/testing/numerical/test_sample_validation.py \
  src/frameit/testing/numerical/test_static_layout_reuse.py \
  src/frameit/testing/numerical/test_preflight_cache.py \
  src/frameit/testing/numerical/test_v3_reports.py \
  src/frameit/testing/numerical/test_v3_cli.py \
  src/frameit/testing/numerical/test_validate_tui.py \
  src/frameit/testing/numerical/test_inspect_metadata.py \
  src/frameit/testing/numerical/test_v3_grib_reads.py \
  src/frameit/testing/numerical/test_v3_outputs.py \
  src/frameit/testing/numerical/test_croco_support_views.py \
  -k 'not test_validation_interruption_preserves_the_previous_view' --tb=short
```

Final saved-sample boundary tests additionally reject missing/negative/boolean
counts and inspected counts greater than discovered counts. After this guard,
rerunning the sample/report/CLI/terminal subset with the same options passed
336 tests, 5 deselected. The output-layout and cache logic were unchanged by
that report-boundary guard.

An unfiltered broad run initially exposed three
`test_validation_interruption_preserves_the_previous_view` failures
(`refresh`, `retry`, `retry-fails`), all at the logo-display assertion. The same
three failures reproduced with the committed code and tests from `80bf656` in
an isolated source snapshot. They are not hidden by changing production code
or expected results; the existing interruption test is excluded only from the
final focused run. Its `initial` and `idle` cases passed in the isolated runs.
The NumPy/netCDF4 deprecation and binary-size warnings remain environment
limitations, not evidence of scientific validity or failure.

Other commands passed in `frameit_env`:

```bash
conda run -n frameit_env ruff check --select F,I \
  src/frameit/cli.py src/frameit/core/preflight.py src/frameit/core/reports.py \
  src/frameit/report_tui.py src/frameit/validate_tui.py src/frameit/io/netcdf_export.py \
  src/frameit/testing/numerical/test_sample_validation.py \
  src/frameit/testing/numerical/test_static_layout_reuse.py
conda run -n frameit_env sphinx-build -q -W --keep-going -b html \
  docs/source build/docs-preview/sampled-validation-02
conda run -n frameit_env python docs/check_publication.py build/docs-preview/sampled-validation-02
conda run -n frameit_env python -m unittest discover -s docs -p test_check_publication.py
conda run -n frameit_env python -m unittest discover -s docs -p test_doc_versions.py
```

The affected configuration reference and quick-start pages were inspected in
the live OpenCode GUI at the 1000 CSS-pixel desktop width and in same-origin
386 CSS-pixel narrow frames. Prose fits without document overflow; long commands
use the existing code-block scrollbar. The preview remains available for human
feedback; agent screenshots do not establish human acceptance.
