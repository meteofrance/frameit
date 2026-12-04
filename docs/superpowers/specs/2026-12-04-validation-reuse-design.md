# Automatic reuse of full validation

Status: proposed design; automatic caching is not implemented.

## Intent and agreed approach

Avoid repeating expensive source metadata discovery and scientific request binding
when a researcher runs `frameit validate request.yaml` followed by
`frameit run request.yaml`. The user selected automatic reuse on 2026-12-04,
including fast file-freshness checks rather than full input-content hashing.

### Approaches

1. **Automatic cache, selected.** Successful full validation publishes a local
   prepared-plan cache. Execution discovers it without another argument, checks
   freshness, and restores the prepared handoff. This preserves existing commands.
2. **Explicit plan artifact, not selected.** The researcher would save a named plan
   and pass it to execution. This exposes the handoff but adds manual bookkeeping
   without removing the need for freshness checks.

This is a focused multi-module change, not a workflow manager or general caching
framework. It needs a prepared-state persistence boundary, integration at the
existing validation/execution boundary, regression tests and user documentation.

## Current implementation

- `cli._cmd_validate()` collects a report through `collect_preflight()`. Full
  validation calls `coupled.bind_sources()`, which returns a report, prepared
  child configurations and source plans.
- `execution._execute_owned_simulation()` calls the same `bind_sources()` and
  passes its result to the runner. The resulting plans already contain field,
  level, unit and method bindings, coordinates, time associations, region facts,
  optional polar preparation, catalogue evidence and output layouts.
- `DatasetResources` shares opened NetCDF datasets only within its lifetime.
  Persisting live datasets or keeping a background process is neither required
  nor appropriate for reuse between two CLI invocations.
- Reports are not executable snapshots: `reports._metadata_view()` deliberately
  omits large coordinates and loses types. The existing JSON/YAML report or
  `resolved-config.yaml` must not be loaded as an executable prepared plan.
- `_discover_source_files()` already expands declared patterns and records
  device/inode, size and nanosecond modification times without decoding fields.

## Goals and boundaries

- On a valid cache hit, skip the previous source inventory reads, coordinate and
  static-support inspection, catalogue lookup, binding, time association and
  geometry preparation. Reconstruct the same prepared handoff used by execution.
- Keep configuration/schema loading and cheap freshness checks. Open input
  datasets when actual computation needs them; do not promise zero header I/O.
- Preserve numerical methods, units, masks, defaults, output schemas, optional
  diagnostics, ownership/locking and overwrite protection.
- Keep `run` usable without a prior `validate`, without a writable cache, and with
  no extra dependency, configuration setting or required CLI argument.
- Do not cache scientific field payloads, results of tracking, reader handles,
  Dask task graphs, arbitrary Python objects or evidence of scientific validity.
- Do not introduce partial/per-file invalidation, a daemon, cache-management
  commands, a distributed cache or full-archive hashing in this change.

## Cache lifecycle and location

Use the existing user-cache convention: an absolute `XDG_CACHE_HOME`, otherwise
`~/.cache`, with a separate `frameit/preflight/` directory. Cache files are local,
private implementation artifacts, not scientific outputs or portable run records.
Validation must not create the configured output directory just to save a cache.

Use one replaceable artifact per resolved effective request, including its
resolved paths and authored operational overrides. This bounds growth for
revalidating the same request after input changes; different requests may have
separate entries. No automatic broad cleanup is introduced.

Full `validate` always performs fresh validation. It publishes only after the
entire report is successful and every required preparation/binding has completed.
Execution-dependent checks may remain deferred, as today; blocked prerequisites
and unfinished selections cannot be cached as executable clearance. Schema-only
validation, inspection, effective-config display, failed validation and cancelled
validation do not publish or consume a prepared cache.

Compare cheap inventories and auxiliary-input fingerprints before and after
building a candidate. If inputs changed during validation, do not publish it.
Write a complete temporary file in the cache directory and atomically replace
the entry only after encoding and integrity checks succeed. Use restrictive
permissions and do not follow a cache-entry symlink for writing.

Cache persistence is best effort: an unwritable directory, an unsupported value,
an oversized entry or a failed write leaves validation's scientific outcome
unchanged and is reported as cache unavailability. Never damage an existing run
or source file. Concurrent writers may replace only complete entries; readers
see either the previous complete artifact or the new one.

## Freshness contract

Load current configuration normally before considering reuse. A hit requires:

1. Matching cache-format version and a canonical digest of the complete effective
   request before metadata binding, including resolved presets, defaults, source
   declarations, output choices and explicit operational overrides.
2. Matching FrameIt implementation and semantic resources. Fingerprint installed
   package code and relevant packaged presets/catalogue resources, not just the
   release string or Git commit: editable, uncommitted changes must invalidate.
3. Matching Python/interpreter and relevant dependency versions, plus the selected
   external reader runtime and decoding configuration. Include applicable GRIB
   definition/sample and projection-resource configuration. If a reader's
   environment cannot be reliably identified, use ordinary fresh preparation
   rather than granting an unverifiable hit.
4. Fresh expansion of every declared input pattern using existing discovery
   rules. Compare membership, ordering, aliases, exclusions and resolved targets,
   not merely the selected files: a previously irrelevant file can become a
   competing provider. Check every non-excluded inventoried file, including
   time-excluded and irrelevant files.
5. Matching file identity, size, nanosecond modification and change times for
   those files and all external support read during preparation, including a
   prescribed track. Missing, inaccessible or changed inputs cause a miss.
6. A structurally valid, complete prepared handoff and matching artifact integrity
   checks. Reject mismatched source/product names, absent bindings/layouts,
   unexpected tags, unsupported dtypes, invalid references or inconsistent shapes.

These are filesystem-metadata fingerprints, **not input-content checksums**.
They assume source files remain read-only during validation and execution. They
cannot detect all changes on filesystems that preserve or inadequately report
the compared metadata, and do not prevent modification after the final check.
Document this limitation beside reuse. A fresh full `validate` refreshes the
cache; removing the reported cache artifact forces ordinary preparation.

## Persistence boundary and restoration

Add a small, purpose-specific prepared-plan codec/store in the existing core.
Persist the lossless metadata handoff, not the public report serialization:

- Prepared source inventories, bound requests, source plans and output layouts.
- Parent planning state needed by the runner: products, warnings, common polar
  target, input inventory, time/region associations and centre-provider metadata.
- The explicitly enumerated metadata-derived child settings needed by execution,
  including discovered model/format, coordinate names and admitted FA settings.
- Catalogue-derived metadata, its origins and warning/evidence records exactly
  as produced by the original binding.

Rebuild configurations from the current effective request and the existing
`_source_child()` path. Attach only whitelisted prepared state. Do not deserialize
whole `SimulationConfig` instances, replace current user settings or resolve
inputs again through a different reader.

Use a versioned JSON manifest plus binary NumPy array members in one archive,
read with pickle disabled. Use explicit tags for the types the existing plan
actually needs: mappings, tuple/list distinctions, non-string mapping keys,
paths, bytes, NumPy scalars/arrays and exact datetime/timedelta units. Preserve
CF calendars and `has_year_zero` through allowlisted `cftime` constructors.
Materialized centre-provider datasets need an explicit metadata-only representation
of variables, coordinates, attributes and relevant encodings. Never encode lazy
arrays or arbitrary classes by evaluating them.

Preserve array dtype, shape, masks/nonfinite values and calendar precision. Keep
arrays binary rather than expanding grids into JSON lists. Reuse shared array
references where available. Validate archive member names, declared sizes,
shape/dtype consistency and a bounded total decoded size before allocation;
reject unknown members/types rather than guessing. The implementer should choose
and test conservative fixed safety limits without adding a public setting.

## Execution integration and reporting

At the existing execution prepare/bind boundary, try the store after resolving
current configuration and execution resources. A matching entry supplies the
same `(report, children, plans)` contract as `bind_sources()`; otherwise call
the existing binder unchanged. Do not partly restore a configuration and then
fall back: decode and check the candidate before attaching prepared state.

Never restore a cached host's CPU allocation, resolved worker counts, memory
estimate, permissions or ownership state. Recheck current dependencies and
output writability, and recompute the inexpensive resource/output-chunk plan
using today's effective execution options. Retain the existing executable-product,
input/output alias, lock, overwrite, tracking-completeness and publication checks.
Selected-payload decoding, value/mask validation and all scientific calculations
remain execution work.

Persist inside the full-validation collection path, before its prepared children
are discarded or its report crosses the terminal worker-process boundary. This
makes CLI, JSON and interactive validation behave alike.

Expose concise cache facts in existing reports/logs: saved/unavailable on full
validation; reused or missed with a reason during execution. Preserve existing
report envelopes and exit codes. Record reuse, cache format/key, validation
timestamp and fingerprint strategy through the existing run-provenance mechanism.
Keep local cache paths and unnecessarily identifying absolute input paths out of
portable provenance. Re-emit retained scientific warnings on hits.

## Acceptance and verification

Use Python 3.13 in `frameit_env`. Compact synthetic fixtures establish:

- A full `validate` in one process followed by `run` in another skips source
  discovery decoding and binding; spy checks must fail if those paths are called.
  Compare this with an otherwise identical uncached run.
- Both runs produce matching decoded values, coordinates, dimensions, metadata
  and warning/catalogue evidence. Reopen products in an independent process with
  an ordinary reader and without importing FrameIt.
- Cover native scalar and wind preparation, coupled/time-associated inputs,
  prescribed tracking metadata, optional polar products, CF calendars and current
  NetCDF/GRIB/FA prepared handoffs. Cover available reader runtimes explicitly;
  identify unavailable native checks rather than claiming them.
- Cache invalidation for configuration/default/preset/code/dependency changes,
  reader configuration, changed tracks/static support, file replacement or edits,
  additions/removals, alias/symlink retargeting and new competing providers.
- Failure/cancellation/schema-only never grant clearance; malformed/truncated/
  oversized/unknown-version archives, unsupported data and unwritable caches
  fall back safely. Test concurrent complete replacement and input changes during
  validation. Cache failures must not hide real validation/execution failures.
- Runtime permissions, changed resource allocation, missing optional dependencies,
  locks and input/output overlap must still fail as appropriate on a cache hit.

Measure uncached preparation, validation plus cache writing, cached preparation
and end-to-end execution on the same bounded workload. Include wall time, cache
size, memory and metadata/open counters; distinguish warm filesystem effects.
No universal speedup or real-world scientific validation claim follows from
these synthetic/regression checks.

Update the canonical validation/run workflow and CLI help where appropriate.
Explain freshness, force-refresh through full validation, cache location,
fallback and remaining runtime checks. Run strict Sphinx, the publication check
and live rendered-page inspection for those user-documentation changes.
Run targeted tests, relevant existing regressions and the full suite with at
least a 3,600,000-ms timeout. Review and commit locally; do not push.

## Builder decisions and approval

The implementer owns exact internal helper names, the prepared-state whitelist,
safe archive limits, selected-runtime fingerprint plumbing and compact fixture
choices, within the contracts above. Unknown/unattestable state must cause a
cache miss, not weaker validation.

The automatic approach is user-selected. Cache location, archive representation,
freshness details and integration boundaries above are agent proposals pending
approval. No new scientific method or scientific sign-off is proposed.
