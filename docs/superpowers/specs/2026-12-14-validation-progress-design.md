# Detailed validation progress and ETAs

Status: approved by the maintainer on 2026-12-14, including implementation,
full-suite verification, local commits and a push to `develop`.

## Intent and scope

Make long validation understandable after its source-file scan. Show real work
boundaries throughout the existing validation, not an animation presented as
evidence that a reader is healthy. Preserve the unpushed output-local preflight
cache work and test the combined development tree.

The activity view has four compact lines:

```text
Preparing wind transforms
atm · UT · 37/96 times checked
Step ETA ~02:10 · Overall ETA ~05:40
Elapsed 06:12 · Last progress 2 s ago
```

Only the current source, field or shortened filename is shown. Long detail is
ellipsized, not allowed to grow a checklist or wrap over the activity screen.
The existing progress bar refers to the current counted step, not the whole job.

Cover configuration/freshness, dependency checks, discovery, file metadata,
selection/catalogue/field metadata, tracker support, native field and transform
binding, time/geometry, output/resource/memory planning, cache publication and
verification, and report preparation. Do not execute extra scientific work to
produce progress.

## Approaches

- **Actual boundaries and learned timings, selected:** retain the existing
  terminal shell and passive notifications. Measure counted steps; learn an
  ordered timing profile from a successful comparable full validation.
- **Animation or timer alone, rejected:** does not distinguish completed work
  from a blocked read.
- **Fixed overall weights, rejected:** assigning the file scan an arbitrary
  fraction repeats the misleading estimate that prompted this change.

## Estimates and persistence

- Keep step and overall ETA labels visible. Before adequate observations,
  display `estimating`, not a fabricated number.
- Step estimates use observed completed units, or a matched previous duration
  for work with no measurable total. Reset rates at real step boundaries.
- Overall estimates include every remaining recorded step. Reuse an ordered
  timing profile only when the request and existing preflight input,
  implementation and reader fingerprint match. An unexpected step invalidates
  that forecast rather than silently dropping work.
- First-time requests may have no numerical overall ETA. Never substitute the
  current scan ETA for the remaining validation.
- Expired/stale estimates become unavailable; the elapsed and last-progress
  age continue updating. A stale estimate is not a diagnosis of a stalled read.
- Save bounded scalar JSON timing history beside the existing output-local
  plan as `<request-key>.timing.json`. No pickle, array data, new configuration
  option or dependency. Unsafe, malformed or unwritable history is nonfatal
  and cannot grant cache clearance. Failed/cancelled checks do not replace a
  successful timing profile.

## Compatibility and acceptance

Keep scientific methods, selections, values, product schemas, cache freshness,
revocation, overwrite safety, report JSON and inspection behavior unchanged.
Retain the four-argument preflight observer interface; detailed observations are
an optional internal channel, independent of Textual.

Test real boundary/count notifications without extra payload reads, ETA
calibration/matching/staleness, IPC transport, cancellation/revalidation and
compact/narrow displays. Use Python 3.13 in `frameit_env`. Run the full test
suite with at least a one-hour timeout, strict Sphinx/publication checks and
live GUI preview review before the final commit/push.
