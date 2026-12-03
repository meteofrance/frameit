Contributing documentation
==========================

Before each commit
------------------

Review what a researcher needs to know about the change: commands, settings and
defaults, processing, outputs, installation and limitations. Update the affected
canonical pages, examples, template comments and figures in the same change. If
none are affected, record ``Docs: no user-facing impact because ...`` in the
commit or handover.

Build documentation strictly in ``frameit_env``, run the publication check and
inspect the affected HTML. Show visual changes in a browser and
keep the preview available for feedback.

Writing for researchers
-----------------------

Write for researchers who know bash, YAML, Python and their data, but not FrameIt.
Use plain, professional language, without slogans or artificial encouragement.
Explain consequential scientific
choices where the reader makes them, then link to the equations, evidence and
reference details rather than repeating them throughout the site.

Use short sentences and direct verbs. Put one main idea in each sentence.
Explain FrameIt, not basic YAML, bash or meteorology. Remove repeated cautions
and words that do not help the reader make a choice. Keep a sentence only if it
helps the reader choose settings, run a task, interpret results or solve a problem.
Remove recaps of what the preceding steps do not require, defensive asides,
development progress reports and unsupported feature plans. Keep consequential
scientific assumptions, limits and failure behavior beside the relevant choice;
link to the full method record instead of repeating it.

Keep **Your first run** and **Quick start** distinct. The first run teaches the
YAML through a checked example. Quick start is a short template/edit/check/run
reminder for users who know their data. Installation should show one clear route;
advanced setup belongs in the environment reference. Show the commands to run,
not commentary about alternative steps the reader was never asked to take.

Keep analysis and display in downstream tools. Documentation figures may explain
the data and methods. HPC instructions must use site-neutral paths and settings.

Document the current integer ``schema_version: 3`` only. Do not publish schema history,
conversion instructions or upgrade pages. Internal development and provenance
records are separate from user guidance.

Keep the README short. Use a guided first run followed by task-oriented guides,
with scientific concepts, reference and troubleshooting available separately.
Reuse sound explanations, method notes and figures; preserve useful page URLs
and anchors when changing navigation. Development records belong outside
``docs/source`` and must not be included in published search, downloads or
inventories.

Distinguish implemented behavior, planned work, experimental methods and
remaining validation gaps. Check claims against the implementation and actual
evidence, not just the roadmap. A passing test or plausible figure is not proof
of scientific validity or human scientific approval.

Write troubleshooting entries in very simple English. Cover one problem
in one context. Name the exact file, setting or command to check, what
to do next, and how to tell the fix worked. Cut filler and vague advice.
Each code or symptom must be understandable when opened directly or in the
interactive issue detail. Include the request or run directory argument
in check commands, name the relevant report/record fields, and link the
specific method or configuration contract. Preserve the distinction between
errors, warnings, deferred checks and recorded completion states.
Keep existing code and symptom anchors when revising headings.
When adding a code, test the message and add its help entry and code-index
link in the same change. Never reuse a code for a different cause.

Templates and executable examples
----------------------------------

Every guide explaining a starter template must show its exact generation
command, tested against the documented revision. Keep starter templates minimal
but retain relevant comments about adaptation points, units, assumptions and
non-obvious consequences. Do not hide a consequential scientific declaration
merely to shorten the YAML. Exhaustive settings belong in reference/inspection;
the effective configuration belongs in provenance, not in a starter catalogue.

Describe commands as runnable only after verification. Do not silently substitute
quantities, infer ambiguous units, change
defaults, fill missing samples or enable unrequested processing to make an
example work. Preserve the distinction between missing and zero, sampling
location, vector basis, reference-frame motion and time support.

Use compact synthetic fixtures first and label them instructional rather than
real-producer qualification. Keep source data read-only, use fresh output
directories and check values and metadata with ordinary readers. Do not include
private paths, credentials or unapproved data in examples or preview artifacts.

Figures
-------

Place a figure beside the decision it clarifies. Give it meaningful alternative
text, a caption, labels, units and a legend where needed; do not rely on color
alone. Identify schematics, synthetic examples, real results and validation
evidence accurately. Keep the editable SVG or a reproducible generation recipe
with the figure. Avoid decorative illustrations and do not change scientific
data colormaps to match documentation branding.

Check every figure at desktop and narrow widths, including 320 px. Check its
displayed bounds **and** the SVG drawing/text bounds; a correct image box does not
prove that labels fit. Keep space around text and strokes. Fit the image to the
page and viewport without distortion, and add a full-size image target. Do not
use a fixed height that crops content. Remove the screen-height limit for print.

Use the supplied FrameIt artwork and shared accessible styling throughout the
documentation. Preserve that artwork and existing scientific
distinctions; do not introduce another logo or theme during an unrelated edit.

Brand assets and restrained styling
------------------------------------

The unchanged masters are ``_static/logo/frameit_logo_vector.svg`` and
``frameit_logo_symbol_vector.svg``. The **full wordmark** identifies the site on a
light background; the **symbol** is the favicon/compact mark. Keep the original
colors, aspect ratio and clear space. Do not crop, stretch, invert or recolor them.

``html_logo`` uses the outlined ``_static/logo/frameit_logo.svg``, not the
text-bearing master. The source uses **Simpletix**, Version 1. Its 2172×724
composition, centred baseline and colors are preserved by ``docs/outline_logo.py``.
Regeneration needs FontTools and that
exact font face. From the repository root:

.. code-block:: bash

   fc-match -f '%{family} %{style}\n%{file}\n' simpletix
   FONT=$(fc-match -f '%{file}' simpletix)
   conda run --no-capture-output -n frameit_env python docs/outline_logo.py --font "$FONT" --output docs/source/_static/logo/frameit_logo.svg

Verify the font identity, compare the outlined result to the supplied artwork,
and run the asset checks. If the exact face cannot be verified, request an
outlined master; never accept font substitution. The published wordmark must
contain no live text, script, bitmap or external font/resource dependency. Keep
the unchanged source masters separate from the served derivative.

Shared tokens live in ``_static/custom.css``:

* Navy ``#021633``: text, headings and structure.
* Teal ``#00978F``: artwork/diagram accent; darker ``#006B65`` for text links
  and selected controls.
* Orange ``#EC7600``: sparse artwork emphasis; ``#9A4400`` for text/focus on light surfaces.
* Amber ``#96600E``: starting-point cues and selected output-field highlights.
* Light orange ``#F79335``: trajectory details in the artwork.

Keep normal text/link contrast at least 4.5:1 and large text/relevant control
boundaries at least 3:1. Retain underlined links and visible keyboard focus.
Keep visited links in the same colors as unvisited links.
The shared ``_templates/layout.html`` extends Sphinx's basic theme and provides
the site navigation, version switch, search, article outline and footer.
Reserve the same wordmark space on the landing page to keep navigation aligned.
Keep native controls labelled and check navigation and detail panels at narrow
widths, including enlarged text.
Notes, warnings and errors keep distinct labels and contrast-tested headings;
color alone must not carry status. Keep body text in a readable face. Do not add
hosted fonts. Preserve the shared layout and scientific figures when editing
individual pages.
Explanatory SVGs share these tokens and readable labels, but **scientific data
colormaps retain their scientific meaning** rather than adopting a brand palette.

Reference views and search
--------------------------

Sphinx renders the complete RST articles and publishes their original URLs,
anchors and downloads. The home page links to the full documentation contents
at ``contents.html`` and to the interactive reference views. These views are
entry points to the scientific and configuration contracts.

Maintain short, decision-oriented summaries in ``_reference/catalogue.json``.
Keep their configuration paths, method maturity, field names, examples and
links in agreement with the full articles. When a scientific choice or output
contract changes, update its detailed RST first and revise the corresponding
summary in the same commit. Keep limitations and qualification gaps explicit.
The view templates are in ``_templates/reference`` and their JavaScript modules
in ``_static/reference``. Shared styling belongs in ``_static/custom.css``.

The ``_ext/reference_site.py`` Sphinx extension generates the troubleshooting
records and search index from the canonical document trees on every HTML build.
Add an error or warning in its troubleshooting topic with its explicit code
anchor and code-index link. Add optional related-key links or symptom aliases
in the catalogue when they help readers find the cause. Do not copy the repair
text into the catalogue or edit the generated JSON or HTML.

The article pages do not load the full search index until a reader opens search.
Each interactive view receives only the catalogue records it needs; the
troubleshooting view loads its generated records separately. The views retain
links to the full articles if JavaScript or a data request is unavailable.

``python docs/check_publication.py <artifact>`` checks configured source/build
marks, publication boundaries, local HTML links/assets/fragments, generated
reference targets and diagnostic-code coverage. Downloads
and URL-encoded filenames must resolve inside the artifact. External URLs are
not fetched; this does not verify scientific references. Use relative local URLs:
root-relative ``/_static/...`` links drop the site's hosting prefix and are rejected.

Local HTML preview
------------------

The displayed release uses ``frameit.__version__``, which reads
``project.version`` from the checkout's ``pyproject.toml``. There is no
separate documentation version to update.

The publication build sets ``FRAMEIT_DOCS_CHANNEL=main`` or
``FRAMEIT_DOCS_CHANNEL=develop`` to show the version links. Development pages
include an unreleased-content warning. Leave it unset for a standalone preview
without links to another documentation tree.

For a combined preview, build stable HTML at the site root and development HTML
under ``develop/``. Run ``python docs/check_doc_versions.py <site-root>`` and
``python docs/check_publication.py <site-root>/develop --site-root <site-root>``.
The explicit site root permits cross-version links but not filesystem escapes;
development-only publication rules still apply only to development content.

Run commands from the repository root. Use the required Python 3.13 environment
for builds and checks; if it is unavailable, report the blocker rather than
switching interpreters:

.. code-block:: bash

   conda run --no-capture-output -n frameit_env python -c 'import sys; assert sys.version_info[:2] == (3, 13); print(sys.version)'
   conda run --no-capture-output -n frameit_env sphinx-build -q -W --keep-going -b html docs/source build/docs-preview/baseline-01
   conda run --no-capture-output -n frameit_env python docs/check_publication.py build/docs-preview/baseline-01
   conda run --no-capture-output -n frameit_env python -m unittest discover -s docs -p test_check_publication.py
   conda run --no-capture-output -n frameit_env python -m unittest discover -s docs -p test_doc_versions.py

Choose a new iteration directory for each meaningful revision, such as
``baseline-02``. Do not overwrite an earlier iteration or delete a broad build
directory. A failed strict build is not a successful preview: report the failure
and label any last successful iteration accurately.

After the build and publication check succeed, serve only generated public HTML:

.. code-block:: bash

   conda run --no-capture-output -n frameit_env python -m http.server 8765 --bind 127.0.0.1 --directory build/docs-preview

Open ``http://127.0.0.1:8765/baseline-01/index.html`` in your browser. Check the
affected pages at desktop and narrow widths. Rebuild into a new iteration
directory after edits. Run ``docs/test_reference_site.js`` in a freshly loaded
home page's browser console to check search loading, explicit key links and
issue selection.

If port 8765 is occupied, choose another free port. Serve only generated HTML,
not the repository root or source datasets, and keep the server bound to
``127.0.0.1``. Stop the preview server with ``Ctrl+C`` when finished.
