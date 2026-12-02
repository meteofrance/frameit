# Documentation reference site implementation plan

> **For agentic workers:** use superpowers:executing-plans; verify each task before integration.

**Goal:** integrate the approved iteration-10 site into the existing Sphinx build.

**Architecture:** shared Jinja layout, curated catalogue, build-generated
troubleshooting and search data, and page-specific JavaScript. Canonical RST
articles remain the detailed source.

**Tech stack:** Sphinx 9.2, Python 3.13, Docutils, Jinja, vanilla HTML/CSS/JS.

**Spec:** `docs/superpowers/specs/2026-12-02-documentation-reference-site-design.md`.

## Constraints

- No new runtime dependencies or deployment changes.
- Preserve source content, original URLs, anchors and versioned publication.
- Use `frameit_env` with scratch package metadata matching the checkout.
- Merge locally into `develop` after tests and visual review.

## Tasks

- [x] Add regression checks for real Sphinx output: shared layout, home,
  additional views, generated issue/search records, fallback anchors, and
  local relative links. Observe failure on the current build.
- [x] Add the common layout, view templates, unchanged supplied SVG, catalogue
  data and responsive stylesheet. Preserve detailed RST and the full contents
  page through ordinary Sphinx rendering.
- [x] Implement the Sphinx extension: derive issues and section search records
  from canonical document trees; expose fallback records in templates; write
  generated JSON on successful builds, including incremental builds.
- [x] Adapt the approved JavaScript to shared modules and on-demand data,
  preserving selection, filtering, deep links and copy behavior. No catalogue
  or article index requests on ordinary pages before search.
- [x] Extend the publication checker for generated links; verify code registry
  coverage, old fragments, exact scientific content, the two-version artifact,
  incremental updates and the documentation build/publication tests.
- [x] Run browser checks at desktop and narrow widths, enlarged text, keyboard
  navigation, lookup/search/citation, and initial request sizes. Review the
  combined changes; correct material findings.

## Integration

Commit the verified documentation changes locally; fast-forward `develop` if
still at the base revision, otherwise merge only after checking its changes and
resolving compatibility. Recheck status and leave the integrated preview.
Record the actual commit and merge result in the session handover.

Verification before integration: strict standalone and combined-version Sphinx
builds, 13 version/reference-site tests, 23 publication tests, independent
review and recheck, and browser checks of all 81 development HTML pages at 320
and 1280 pixels with 100% and 200% text sizing. All 95 registered diagnostic
codes, six symptoms, 619 original article anchors, 81 equations and 32
downloads were checked. Runtime and scientific methods were unchanged.

## Review focus

- Ordinary source articles remain readable with JavaScript unavailable.
- Missing or changed topic pages cannot silently produce a stale issue index.
- All generated search targets, including field fragments, resolve under
  standalone and versioned hosting prefixes.
- A missing data request leaves a usable link to the full documentation.
- Exact code searches retain priority over symptom aliases.
