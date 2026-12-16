# Validation performance

The maintainer requested fixes, benchmarks and local commits after the GRIB
validation audit, explicitly deferring the full test suite.

## Approach

Remove repeated work inside the existing metadata-only validation pipeline.
Prefer scoped reuse and indexes over parallel readers or a replacement decoder:
parallelism would multiply allocation and I/O without removing the main work,
and a new reader would need separate scientific and compatibility qualification.

Preserve the exact grid identifiers, selected records, ambiguity checks, units,
wind declarations, output contracts and failure behavior. Keep the two independent
before/after freshness checks. Do not retain native handles or cache scientific
payloads. No dependency, CLI option or new user-selected policy.

## Scope

- Reuse GRIB coordinate metadata and canonical grid IDs within one source
  inventory; collect per-field levels in one pass.
- Index repeated operation/dependency record searches without changing selection.
- Encode NumPy scalars compactly and retain metadata-container references in the
  private cache codec, with existing allocation/integrity bounds and compatibility.
- Reduce redundant reader-resource traversal/resolution only where the same
  freshness evidence remains available; do not trade freshness for speed.
- Bound detailed progress traffic while retaining real stage transitions,
  completion and cancellation.
- Benchmark before/after in Python 3.13 `frameit_env`, using matched bounded GRIB
  workloads and fresh processes. Verify metadata/selection identity and no
  scientific payload reads. Record workload, timings, memory and limitations in
  `docs/development/validation-performance.md`.

## Non-goals

No full suite in this task, production 9-GiB run, source-data modification,
scientific simplification, storage migration or persistent cross-run index.
Ordinary encoded-message scanning remains necessary. The local probes do not
establish shared-filesystem performance or scientific validity.
