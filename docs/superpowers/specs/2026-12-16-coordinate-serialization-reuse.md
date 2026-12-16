# Reuse coordinate JSON during metadata hashing

Approved task: reduce full validation time by reusing serialized coordinate
arrays; benchmark the same supplied GRIB and five BATSIRAI NetCDF files.

Approaches: binary hashing could be faster but changes identifiers; persistent
reuse requires freshness policy changes. Choose temporary JSON-fragment reuse,
which preserves the existing canonical JSON and SHA-256 identifiers exactly.

Keep the ordinary serializer unchanged. Opt-in metadata hashing can stream
canonical container punctuation and cached array JSON into SHA-256 rather than
re-encoding shared arrays inside each grid identity. Use array object identity,
retain a strong reference, and never assume equality from a filename or shape.
Callers own the cache only while coordinates are unchanged: one GRIB source
inventory or one output-layout build. Clear it at scope end. Cap retained JSON
at 128 MiB; oversized arrays are serialized without retention. This cap is an
internal resource bound, not a new configuration option.

Preserve string escaping, key sorting, tuples/lists, scalar NumPy handling,
NaN/infinities, signed zero, non-contiguous arrays and failure behavior. Fall
back to the legacy serializer for unsupported container/key forms. Cache
eviction must affect performance only. No scientific payload reads, fewer
per-file checks, scientific changes, defaults or output-schema changes.

Acceptance: exact legacy digests and complete output layouts, fewer actual
array serializations across GRIB groups/layout signatures, bounded retention,
fresh results after changed coordinates in a later scope, and independently
equal real outputs. Use Python 3.13 `frameit_env`. No full suite, subagents,
source-data writes or push. Commit verified work locally.
