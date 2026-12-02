# Documentation reference site

The approved iteration-10 design becomes the normal Sphinx documentation.
Researchers can begin with a task, scientific concept, output field or error code
and reach the complete documented method, configuration or troubleshooting
article. Preserve the accepted visuals, selection toggles, citation dialog,
version switch and universal search.

## Implementation approach

Keep the existing Sphinx build, package dependencies and publication workflow.
Use one project layout and small templates for the interactive views. The
existing RST articles remain the detailed source of truth; their URLs, anchors,
equations, code examples, figures and downloads must remain available.

The prototype's curated summaries become one maintained catalogue. Generate
the complete error/warning records and article search index from Sphinx's
document trees during each HTML build. Use the same records for the searchable
panels and static fallback links. This avoids both maintaining copies of
rendered documentation and requiring a second website generator.

Serve ordinary articles without the explorer catalogue or document search
index. Load the catalogue only on interactive views, and the search index only
when search is used. Keep the existing native controls, readable text and
responsive layout. No frontend framework, package installation change or new
runtime dependency is required.

## Compatibility and acceptance

- Preserve the published stable/develop URL layout and relative navigation;
  the standalone build remains independent of another documentation tree.
- Retain the original code index, every registered code and no-code symptom,
  legacy article fragments and the original documentation contents.
- Keep the full annotated YAML and detailed scientific contracts accessible.
  Interactive summaries are entry points, not a new configuration contract.
- Keep the supplied moving-centre SVG and citation text exact.
- Build with Python 3.13 in `frameit_env`, verify publication boundaries and
  complete content coverage, inspect desktop and narrow browser behavior,
  measure initial asset loading, and test generated-data freshness.
- Do not change scientific implementation or package behavior. Commit locally
  and merge into the clean local `develop` branch after verification. Publishing
  or pushing is a separate operation.
