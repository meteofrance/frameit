# Run logging and progress redesign

## Intent and approved presentation

Replace the fragmented `frameit run` console with the approved terminal
mockup's execution report. Researchers should be able to identify the current
operation, observed progress, expected remaining time where measurable,
publication state, resource context and recoverable failures during a local
or Slurm run. The complete admitted log and exception traceback belong to the
attempt's `logs/` directory.

The interactive display is an inline Rich view, with scrolling milestones and
a compact live timeline rather than a full-screen application. Use teal
(`#00978F`) for active work and structure, amber (`#FFBF00`) for starts,
warnings and publication waits, green for completed work and red for failures.
At narrow or short terminal sizes, simplify the timeline and omit graphical
bars before dropping text. Batch and redirected execution use append-only,
timezone-qualified timestamped text. `--plain` forces that presentation;
ordinary Slurm batch files need no flag, and an interactive Slurm terminal
can still use Rich. Respect terminal encoding, `TERM` and `NO_COLOR`.

## Approaches considered

1. Reformat existing log messages: inexpensive, but cannot explain quiet
   metadata scans or lazy parallel computation.
2. Extend the existing owned reporter and add two presentations of its scalar
   observations (selected): works with the established execution and publication
   boundaries, exposes real measurable progress and preserves batch output.
3. Full-screen dashboard, external monitoring service or runtime profiling
   framework: unnecessary dependencies and unsuitable for scheduler logs.

## Execution and estimates

The run plan controls the applicable stages: request/source preparation,
lazy source views, calculated tracking when selected, requested product
preparation, enabled export, and finalization. A prepared lazy view or graph
is not completed scientific computation. The existing metadata callback
provides files inspected per source. Use tracker loop boundaries where they
actually report completed samples; coupled centroid preparation is distinct
from its iterative trajectory solution. Other opaque operations have elapsed
time and last observed activity but no invented denominator.

Export rows identify requested source/product pairs after publication flags.
Queued is not started, and only the existing retained parent publication
facts mark products published. Use local Dask scheduler callbacks to observe
completed tasks in a particular compute/write batch, including in spawned
export processes. Multiple scheduler batches are possible. A percentage or
ETA for a batch is not an overall product or run percentage/ETA. When a
writer is between batches or committing/verifying a product, state that the
remaining time is unavailable. Use monotonic elapsed time, observed rates,
at least two measured completions, and retire stale estimates. Never
enumerate graphs, force computation, inspect payloads or scan files to obtain
progress. Bound worker messages and periodic notices; do not add a worker
pool, a distributed scheduler or a monitoring service.

Resource reporting uses the resolved CPU and worker budget, selected Slurm
allocation identifiers, a valid scheduler-provided end timestamp when
available, and explicitly scoped memory observations (Linux cgroup where
available, otherwise parent peak RSS where supported). No scheduler polling,
environment dump, assumed memory limit or claimed job-wide RSS from a single
process. Missing observations remain unavailable; they do not alter scheduling.

## Logs, errors and final report

Start logging before configuration loading in the CLI; direct execution starts
at its entry. Use a private temporary journal until the existing input/path
checks and exclusive run ownership allow the `logs/` directory. Transfer the
early admitted records into a unique, exclusively created attempt log there.
If ownership cannot be acquired or transfer fails, retain and report the
temporary path. Never append to an occupied log or follow a log-directory
symlink. Restore caller handlers, levels and warning filters on every exit.

The existing `logging.level` and `--log-level` govern admitted records. Console
warnings deduplicate exact repeated text while every admitted occurrence remains
in the journal. Known scientific warning policies are unchanged. Console errors
show the original code/message, available operation and source/product context,
troubleshooting reference and full local log path; tracebacks go to the file.
Preserve the primary exception and its attached cleanup notes. A broken
presentation must not substitute another failure for it.

The final interactive report shows state, elapsed and stage durations, observed
resource context, warning summary and actual product inventory with sizes from
existing recorded product facts. Planned but unpublished products remain
distinguishable. Keep the established plain stdout run-summary fields and
attestation limitations for automation and `frameit status`; enrich them with
the concise operational facts and log path. `run-status.yaml` and provenance
remain authoritative for saved completion and outputs, not liveness; heartbeats
must not write records. No success is reported before cleanup, record
finalization and ownership release. A kept incomplete track is incomplete.

## Scope and acceptance

- No scientific, numerical, configuration-schema, product-format, selection,
  resource-budget, overwrite, cancellation or output-publication changes.
- Use existing Textual/Rich installation (declare the directly used Rich
  dependency); no new scientific dependency.
- Support synchronous and spawned NetCDF/Zarr publication, fixed/prescribed
  centres, calculated tracking, independent source clocks, track-only,
  polar-only and no-export runs. Preserve direct Python API behavior and
  other commands' stdout/JSON contracts.
- Test deterministic clocks, unknown/stale estimates, bounded quiet reporting,
  duplicate warning retention, exclusive journal transfer, early errors,
  log levels, redirected/TTY/Slurm-like modes, narrow displays, resource
  availability, worker failure/interruption/draining and actual retained
  product counts. Reopen existing numerical fixtures independently and verify
  source preservation. No additional scientific reads for presentation.
- Use `frameit_env`, Python 3.13. Run the relevant regressions and full suite
  with the repository's timeout requirements; update the canonical CLI, HPC,
  output and troubleshooting documentation and check its strict build.

The mockup's numbers were illustrative. Production data and estimates must
come from the above observed boundaries.
