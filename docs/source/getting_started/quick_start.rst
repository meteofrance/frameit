Quick start
===========

A short reminder for users who know their data. Follow :doc:`installation`
first. If you need a worked example of the YAML and result checks, see
:doc:`first_run`.

Create, edit, check, run
------------------------------

Choose a starter
~~~~~~~~~~~~~~~~

Activate the environment in your working directory:

.. code-block:: bash

   conda activate frameit_env

Choose one starter for your input model and region. Each command creates
``region.yaml``; use only the one that matches your task.

* Fixed AROME region: ``frameit init arome --tracking fixed_box --output region.yaml``
* Fixed Meso-NH region: ``frameit init mesonh --tracking fixed_box --output region.yaml``
* Fixed NEMO region: ``frameit init nemo --output region.yaml``
* Fixed CROCO region: ``frameit init croco --output region.yaml``
* Fixed coupled AROME/NEMO region: ``frameit init arome --coupling nemo --output region.yaml``
* Fixed coupled Meso-NH/CROCO region: ``frameit init mesonh --coupling croco --output region.yaml``

For other centre providers or named workflows, choose from the
:ref:`starter catalogue <starter-catalogue>` and check the tracker input
requirements. Starter paths, fields and positions are examples.

Edit the YAML
~~~~~~~~~~~~~

Open ``region.yaml`` in your editor. Set the source file paths and formats,
save the file, then inspect the source inventory:

.. code-block:: bash

   frameit inspect region.yaml --cli

Use the inventory and your producer metadata to finish editing the YAML:

* ``sources``: each source's files, format, selected times, fields and native levels.
  Paths are relative to the YAML.
* ``region``: fixed centre, prescribed track or eligible tracker, and full
  widths in km.
* ``products``: the requested model-grid, polar and optional trajectory outputs.
  Polar sampling stays off unless selected.
* ``output``: choose the field format (NetCDF by default or Zarr). Set
  ``directory: ./results`` for this example; use a fresh run directory and keep
  ``overwrite: false`` unless replacement is intended.

For winds or currents, also check whether the declared components are
eastward/northward or grid-aligned, and choose the output representation.
For atmospheric winds, use the :ref:`source metadata or producer documentation
<wind-metadata>` to declare each pair.
See :doc:`../concepts/sampling_and_frames` for component directions and why a
moving window does not subtract storm motion.

Save the edited YAML.

Check and run
~~~~~~~~~~~~~

.. code-block:: bash

   frameit validate region.yaml --schema-only --cli
   frameit validate region.yaml --cli

Schema-only checks open no data. Full validation checks metadata, coordinates
and required support. Expect ``OK: validate`` in both reports. Confirm the
effective plan matches your intended fields, times, region and products before
running:

.. code-block:: bash

   frameit run region.yaml

Execution shows live progress in an interactive terminal and timestamped
text in redirected or Slurm batch output. Use ``--plain`` to force text.
The final report includes published products and the full log path.
See :ref:`run-progress-display` for the progress and ETA meanings.

Full validation saves its prepared plan for automatic reuse by ``run``.
Unchanged requests and matching file/code/reader fingerprints avoid repeating
metadata discovery and binding. A miss triggers ordinary preparation; runtime
value, mask and output-safety checks remain. See :ref:`validation-reuse` for
freshness limits and refreshing the cache. The validation report already
contains the effective configuration and plan; ``config show --effective``
performs a separate fresh input check.

For a faster initial look at a large file sequence, you can instead use:

.. code-block:: bash

   frameit validate region.yaml --sample --cli

Expect ``SAMPLED: validate`` and an inspected/discovered count. This reads one
file per source, not the complete batch, and saves no prepared plan. ``run`` still
checks the remaining inputs before using them; combined validation/run time may
not improve. See :ref:`sampled-validation` for the checks deferred by this mode.

.. _templates-and-results:

Check the result
----------------

After a successful process exit, read the saved status (using your configured
output directory):

.. code-block:: bash

   frameit status ./results

For a complete run, expect ``state: completed`` and ``tracking_complete: true``.
An accepted shortened trajectory can exit zero with ``state: incomplete``.
Use the product paths listed in ``run-status.yaml`` and open them with
xarray or another ordinary NetCDF/Zarr reader. Check the selected times, field
definitions, dimensions, units and masks against your scientific request.

Keep ``run-request.yaml``, ``resolved-config.yaml``, ``run-provenance.yaml``
and ``run-status.yaml`` with the data, along with ``records/trajectory.nc``
when centres exist. See :doc:`../user_guide/output_files`
for the reader commands and completion states.

Useful commands
---------------

.. code-block:: bash

   # Inspect the full source inventory.
   frameit inspect region.yaml --cli
   frameit inspect region.yaml --json
   # Show the authored mapping, without adding defaults.
   frameit config show region.yaml
   # Show settings after input metadata checks.
   frameit config show region.yaml --effective
   frameit capabilities
   frameit init --help
   frameit run --help

The :ref:`terminal explorer <inspect-sample>` reads one file per source.
Run ``frameit inspect region.yaml`` or ``frameit validate region.yaml`` on
their own to open the interactive views; press ``q`` to return to the shell
when idle. Execution reads the selected field values.

See :doc:`../task_guides/fixed_region` for a worked extraction,
:doc:`../task_guides/forecast_archive` for a worked forecast selection,
:doc:`../user_guide/configuration_file` for settings, and
:doc:`../task_guides/best_track_comparison` for an optional post-run diagnostic.
See :doc:`../troubleshooting` if a check fails or a result looks wrong.
