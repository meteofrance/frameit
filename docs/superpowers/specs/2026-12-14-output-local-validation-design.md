# Output-local validation plans

Status: approved by the maintainer on 2026-12-14, including implementation and
a local commit on `develop`. The full test suite is explicitly deferred.

## Intent and approach

Keep the prepared validation plan with the destination selected by
`output.directory`, rather than depending on a user's home cache for the
`validate` → `run` handoff on a team server.

The approved layout is `<output.directory>/preflight/<request-key>.npz`.
This amends the storage-location and directory-creation rules in the
[original validation-reuse design](2026-12-04-validation-reuse-design.md).

## Approaches

- **Output-local plan, selected:** reuse the current request-keyed archive and
  lifecycle in the configured destination. Validation may create that directory,
  but does not publish scientific products or execution-status records.
- **Home-cache fallback, rejected:** leaves the handoff dependent on another
  location. Existing home-cache entries are neither read nor removed.

## Constraints and acceptance

- Both validation and execution use only the approved output-local location.
- Preserve atomic publication, private artifact permissions, freshness checks,
  failed/cancelled revalidation revocation and nonfatal persistence failures.
- Reject redirected plan directories instead of modifying external files.
- Schema-only validation and inspection do not create the destination.
- No new options, dependencies, numerical methods or product-schema changes.
- Update the canonical configuration/output documentation and affected tests.
- Use Python 3.13 in `frameit_env`; run focused tests and strict documentation
  checks, not the full test suite.
