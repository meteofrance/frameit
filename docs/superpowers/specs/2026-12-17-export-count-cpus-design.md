# Output-count CPU default

Approved policy: omitted `resources.cpus` resolves to
`min(available_cpu_limit, max(1, enabled_export_count))`.
Count one enabled model-grid and one enabled polar publication per selected
source, plus one enabled track publication. Disabled/unselected outputs and
internal records/shards do not add CPUs. Explicit CPU settings still override
the default and must fit machine/affinity/Slurm limits.

Use the existing schema-resolved publication descriptors and publication flags;
do not reopen inputs or infer counts from filenames. Pass configuration to the
shared resource resolver so run, bound/unbound preflight, effective configuration,
cache checks and provenance agree. Bare low-level options without configuration
retain their existing behavior; deprecated legacy execution is not reworked.

Alternative considered: calculate CPUs during `ExecutionOptions.from_config`.
Reject it because options should remain unresolved until allocation checking;
it would also obscure the existing automatic-vs-explicit provenance.

Keep worker/native-thread safety checks and explicit synchronous behavior.
Explicit worker demands that exceed the smaller automatic budget must fail
actionably, rather than silently increasing CPUs or oversubscribing.
No scientific methods, selections, values or output schema changes.

Use Python 3.13 `frameit_env`. Targeted tests only, no full-suite rerun or
subagents. Update canonical defaults/migration guidance; strict docs/publication
checks and live desktop/narrow preview. Commit and push the current branch.
