Your first run
==============

Learn how FrameIt uses a YAML file to select inputs, a region and outputs.
This example takes a small window from a generated scalar field. It needs no
model archive. First, follow :doc:`installation`.

Create the example
------------------

Activate the reference environment and use a new directory. This tutorial
uses the ``arome-fixed-scalar`` starter for the generated NetCDF input.
Choose a different directory name if ``frameit-first-run`` already exists.

.. code-block:: bash

   conda activate frameit_env
   mkdir frameit-first-run
   cd frameit-first-run
   python -m frameit.testing.documentation_example --output data/first-run.nc
   frameit init arome-fixed-scalar

You now have an input file and ``frameit.yaml``. The input has two times and a
17×17 grid around (-20°, 60°). Its scalar has units ``1``: the values have no
physical meaning. It uses the AROME NetCDF layout, but is **not an AROME producer
file or a physical simulation**.

Inspect the input
-----------------

In an interactive terminal, run this command on its own to open the Inspect
terminal user interface (TUI). Follow the controls below, then press ``q``
to return to the shell before continuing.

.. code-block:: bash

   frameit inspect frameit.yaml

Inspect reads metadata from one file per source. Use it to discover field names,
units, times and coordinates before selecting fields in YAML. The numbered
outlines in these compact terminal screenshots highlight what to check. A
wide terminal can show several Inspect panes together. Select a screenshot
for a full-size view.

.. figure:: ../_static/figures/first-run-inspect-fields.svg
   :figname: first-run-inspect-fields
   :target: ../_static/figures/first-run-inspect-fields.svg
   :width: 100%
   :alt: Inspect field table with numbered outlines around the sample scope (one of one files) and the one requested field, with units 1.

   Inspect's field table for the generated input.

1. **Source and sample.** Check that the source is ``atmosphere`` (AROME /
   NetCDF) and that the sample is ``first-run.nc``. Here, one of one files is
   inspected; for a larger archive, the sample represents only one file.
2. **Variables.** The single field is ``instructional_scalar`` (its name is
   shortened in the table). Units ``1`` mean dimensionless. **Requested** means
   the field is already selected in the YAML. Press ``/`` to search by name,
   units or native group, then Enter or Esc to return to the table.

Press ``2`` to focus the field table, then Enter (or press ``3``) to view the
selected field's details.

.. figure:: ../_static/figures/first-run-inspect-field.svg
   :figname: first-run-inspect-field
   :target: ../_static/figures/first-run-inspect-field.svg
   :width: 100%
   :alt: Inspect Field view with numbered outlines around the full field name, units and dimensions, and the YAML selector 2d containing instructional_scalar.

   Field details and the available YAML selector.

3. **Field metadata.** Check the full name, units and dimensions
   (``valid_time``, ``latitude``, ``longitude``). ``Unknown`` and
   ``Not reported`` indicate metadata that the sample report does not supply.
4. **YAML selector.** The offered ``2d`` selection belongs under
   ``sources.atmosphere.variables``. Press ``c`` to copy an offered selector to
   the terminal clipboard, or copy the visible YAML. The starter already
   contains this selection.

Press Esc to return to the table. Use ``1`` to switch sources when there is
more than one. Press ``4`` to open the source tabs and choose **Time** to see
the two timestamps or **Coordinates** to check the reported latitude and
longitude. Press ``?`` for help and ``q`` to quit when idle. Inspect leaves
the YAML unchanged.

For the full source inventory as a text report instead of the TUI, use
``frameit inspect frameit.yaml --cli``.
See :ref:`inspect-sample` for the other explorer controls.

Read the configuration
-----------------------

This is the starter created by ``frameit init``:

.. literalinclude:: ../../../src/frameit/templates/arome-fixed-scalar.yaml
   :language: yaml

The main choices are:

* Integer ``schema_version: 3`` identifies the configuration format.
* ``sources.atmosphere.model: arome`` selects the input adapter. Choose the
  adapter for your source, not the quantity you want to study.
* Source ``files`` selects ``data/first-run.nc`` and ``format: netcdf`` declares
  its format. Relative paths start at the YAML file's directory.
* Source ``variables.2d`` selects the example scalar. Field names and units come
  from the source.
* ``region.center`` keeps one geographical centre at every time, in degrees
  north and east.
* ``region.width_km`` sets **full widths**, not half-widths. This 4×4 km request
  selects 5×5 native points on this grid. It does not create a new grid.
* ``products.model_grid: true`` requests native-grid fields only, without polar
  sampling or an exported trajectory.
* ``output.overwrite: false`` protects existing products.

Name your run
-------------

Edit two values in the existing blocks of ``frameit.yaml``. Leave the other keys
unchanged; do not add a second ``run`` or ``output`` block.

.. code-block:: yaml

   run:
     name: first-run
   output:
     directory: ./results

``run.name`` supplies the product filename prefix. ``output.directory`` sets the
run directory. These choices give filenames such as
``results/products/first-run.atmosphere.model_grid.nc``.

Check before running
---------------------

.. code-block:: bash

   frameit validate --schema-only --cli

The schema-only check examines YAML keys, types and declared choices without
opening data. Expect ``OK: validate``. Then run the input-aware check
on its own in the interactive terminal:

.. code-block:: bash

   frameit validate

Without a filename, these commands read ``frameit.yaml``. Full validation opens
the Validate TUI in an interactive terminal. Press ``1`` for **Overview** and
follow the controls below. Press ``q`` to return to the shell when done.

.. figure:: ../_static/figures/first-run-validate-overview.svg
   :figname: first-run-validate-overview
   :target: ../_static/figures/first-run-validate-overview.svg
   :width: 100%
   :alt: Validate Overview with numbered outlines around the passed metadata preflight, selected input, two times, fixed 4 by 4 km crop, planned model-grid output and advisory RAM estimate.

   Overview after changing the run name and output directory.

1. **Status.** Expect **Validation passed** with **Metadata preflight**.
   Validation checks input metadata, units, coordinates, required fields and
   needed static support.
2. **Processing summary.** Confirm one file, one model-grid output field, two
   times, a fixed centre with a 4×4 km crop and one planned model-grid product.
3. **RAM estimate.** The recommended allocation includes headroom over the
   estimated peak RSS. The estimate is advisory, not a runtime measurement.
   See :ref:`estimate-run-ram` for resource planning.

Press ``2`` for **Findings**, select the **During run** entry and press Enter.

.. figure:: ../_static/figures/first-run-validate-findings.svg
   :figname: first-run-validate-findings
   :target: ../_static/figures/first-run-validate-findings.svg
   :width: 100%
   :alt: Validate Findings with a numbered outline around the During run entry explaining that selected payload decoding, value and mask checks, calculation, publication and cleanup require execution.

   Findings for the successful preflight, showing the deferred execution checks.

4. **Deferred checks.** There are no validation errors for this example.
   **During run** identifies checks and operations that require execution,
   including reading the selected field values. A successful preflight does
   not establish scientific validity.

If an error or warning appears, select the finding and press Enter to read its
message and available repair. Use its code or symptom in
:doc:`../troubleshooting`. Save corrections to the YAML and press ``r`` to
revalidate.

Press ``3`` for **Details**. Use Tab to focus **Processing plan** and Enter to
expand it. Check that the planned product lists ``instructional_scalar`` and
the destination ends in ``results/products/first-run.atmosphere.model_grid.nc``.
**Effective configuration** shows the resolved settings. Press ``q`` to leave
Validate when idle.

For full validation as a text report instead of the TUI, use
``frameit validate --cli``. The report includes the effective configuration,
setting origins and plan; no separate input check is needed to display them.

Confirm the plan matches the request before running. These checks show the
intended work without writing data products. See
:doc:`../user_guide/configuration_file` for the full validation report controls.

.. figure:: ../_static/figures/processing-products.svg
   :width: 440px
   :target: ../_static/figures/processing-products.svg
   :alt: Inputs and YAML pass checks, then scalar extraction writes data products and separate run records.

   This run extracts one scalar. Data products are separate from status,
   settings and provenance. Open the figure for a full-size view.

Run and check the result
------------------------

Run FrameIt after validation passes:

.. code-block:: bash

   frameit run

Watch the current step and its observed progress. The final report lists
published products and the full run log; an unavailable ETA means the current
work has no reliable measured remaining time. See :ref:`run-progress-display`.

The run automatically reuses the saved validation plan when its freshness
checks match. Otherwise, it prepares the inputs again. This does not skip
runtime field-value or output-safety checks. See :ref:`validation-reuse`.

After a successful process exit, check the recorded result:

.. code-block:: bash

   frameit status ./results

Expect ``state: completed`` and ``tracking_complete: true``. The product
inventory should contain only:

* ``results/products/first-run.atmosphere.model_grid.nc``: the scalar window and
  its native-grid coordinates.

The fixed centres are saved in ``results/records/trajectory.nc`` as a run
record. A fixed centre alone does not request a public track product.

Open the scalar with xarray, without importing FrameIt:

.. code-block:: bash

   python - <<'PY'
   import xarray as xr

   with xr.open_dataset("results/products/first-run.atmosphere.model_grid.nc",
                        engine="netcdf4") as ds:
       scalar = ds["instructional_scalar"]
       print(ds.sizes)
       print(ds.time.values)
       print(scalar.attrs["units"])
       print(scalar.isel(time=0).values)
       print(scalar.isel(time=1).values)
   PY

Check the dimensions (``time: 2``, ``y: 5``, ``x: 5``), the timestamps
2000-01-01 00:00 and 01:00, and units ``1``. The first time has these values:

.. code-block:: text

   [[-22. -21. -20. -19. -18.]
    [-12. -11. -10.  nan  -8.]
    [ -2.  -1.   0.   1.   2.]
    [  8.   9.  10.  11.  12.]
    [ 18.  19.  20.  21.  22.]]

Zero is a valid sample. ``nan`` is missing, not zero. The second time adds 1000
to finite samples. The source values follow ``1000*t + 10*(j-8) + (i-8)``;
``j=7,i=9`` is missing. Indices start at zero. The source file is unchanged.

Keep ``results/run-request.yaml``, ``results/resolved-config.yaml``,
``results/run-provenance.yaml``, ``results/run-status.yaml`` and the trajectory
record with the products.
They separate the captured request, effective settings, processing facts and
execution state. A failed run can leave earlier complete products, so check
status before using them.

.. _plot-the-result:

Optional plot
-------------

Compare the input and crop in a figure after checking the result.
Check the :ref:`plotting requirements <tutorial-plotting-requirements>`,
then download :download:`first_run.py <../../../example/plots/first_run.py>`
into ``frameit-first-run`` or save the script shown below there. In that
directory, run:

.. code-block:: bash

   python first_run.py data/first-run.nc results/products/first-run.atmosphere.model_grid.nc first-run.png

.. figure:: ../_static/figures/first-run.png
   :target: ../_static/figures/first-run.png
   :width: 100%
   :alt: First-time instructional input and its actual exported 5-by-5 crop. Both use the same dimensionless colour scale; the missing sample is grey and zero remains valid.

   Actual input and exported crop from this tutorial, not a simulation.
   The plotting code uses ordinary xarray and Matplotlib, without importing FrameIt.

.. literalinclude:: ../../../example/plots/first_run.py
   :language: python

Next steps
----------

Follow :doc:`../task_guides/fixed_region` to adapt the extraction to your data.
Use :doc:`quick_start` as a short CLI reminder. The
:doc:`configuration reference <../user_guide/configuration_file>` explains other
keys and defaults; :doc:`../user_guide/output_files` describes the outputs.
