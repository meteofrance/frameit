# Sampled validation and static preparation reuse

The maintainer approved a representative-file check, deferred execution checks,
a timing comparison and local commit. No more subagents and no full test suite.

Add opt-in `frameit validate CONFIG --sample`, mutually exclusive with
`--schema-only`; leave existing full validation unchanged. Reuse the current
one-file-per-source metadata inspection machinery for GRIB, NetCDF and FA.
Report exactly which files were inspected, retain the discovered file inventory,
and label the result as partial in text, JSON, saved reports and the terminal UI.
Field/method binding, complete time coverage, geometry and output eligibility
remain deferred; a sample never produces executable prepared-plan clearance.

Execution still needs complete per-file times and physical record locations to
build the existing output arrays. Keep that discovery and its ambiguity checks;
do not fabricate uninspected GRIB locators or introduce a streaming output
architecture. `run` must still check every used file before payload processing.
Tests must prove a valid sample cannot hide a bad later file or alter full-plan
reuse. This is safe deferral from quick validation to ordinary execution
preparation, not a promise to eliminate mandatory discovery.

Reuse static horizontal/coordinate output-layout signatures when metadata is
the same object inside one layout build. Preserve canonical IDs, moving-grid
trajectories and output naming, and discard this reuse at the end of the call.
Do not assume equality from filenames, a common producer, or one sample alone.

Measure full and sampled validation plus actual execution on the maintainer's
read-only GRIB. Also exercise a small genuine multi-file fixture. Report separate
validation/run/combined times: a one-file sample cannot reduce file count, and
uncached execution can move work rather than remove it.

Update canonical CLI guidance and partial-report semantics; strict Sphinx,
publication checks and live GUI preview are required for those visible changes.
Keep scientific processing, defaults, output schemas and missing-data behavior
unchanged. No push, no full suite, no subagents.
