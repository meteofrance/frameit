.. _a-question-about-a-key:

YAML keys and alternatives
==========================

Find a key in the :ref:`all-keys-example` below or download the
:download:`annotated YAML <../_static/configuration-reference.yaml>`.
Follow its detailed reference for accepted choices and defaults. This overview
combines mutually exclusive settings: **it is not runnable**.
To create a request, choose a :ref:`starter <starter-catalogue>`.

Paths, fields, dates, positions and scientific declarations are illustrative.
Match them to source evidence. Omit optional controls to use defaults;
do not write ``null`` outside ``metadata.extra``. For the complete installed
schema and capability lookup, see :ref:`config-capabilities`.

Find the detailed contract
--------------------------

* ``schema_version``, ``run`` and ``sources``:
  :ref:`config-identity`; precedence and overrides: :ref:`config-effective-views`.
* ``diagnostics.best_track`` selectors, support and resource settings:
  :doc:`../task_guides/best_track_comparison` and :doc:`../diagnostics/best_track`.
* Source ``files`` and ``exclude``: :ref:`input-file-inventory`;
  ``model`` and ``format``: :doc:`inputs`.
* Source ``field_metadata``, ``interpretation`` and ``reader``:
  :ref:`config-source-settings`; see :ref:`input-reader-settings` for NetCDF.
* Source FA ``profile``, ``fa`` and ``native_cubes``:
  :ref:`fa-field-declarations`, :ref:`fa-grid-zones` and
  :ref:`fa-cube-associations`.
* ``region.center``, ``region.track`` and ``region.width_km``:
  :ref:`config-regions`.
  For centre association, see :ref:`choose-a-coupled-policy`.
* ``region.tracker.method`` and method-specific settings:
  :doc:`tracking`.
* Source ``time``: :ref:`config-time-selection`; ``variables.2d/3d/levels``:
  :ref:`config-level-selection` and :doc:`vertical_levels`.
* Source ``wind_pairs``, ``transforms`` and ``derived``:
  :ref:`config-transforms`; output meanings and sampling: :ref:`wind-grid-contract`.
* ``products.model_grid`` and ``products.track``: :ref:`config-products`.
* ``products.polar`` geometry, interpolation, support and computation settings:
  :ref:`config-polar-geometry`, :ref:`config-polar-options` and
  :ref:`config-polar-processing`. See :doc:`../polar_projection/xESMF_proj`
  for the numerical methods.
* ``output`` formats, compression, chunk/shard sizes, attribution and metadata:
  :ref:`output-resources-and-metadata`, :ref:`sharded-zarr-output` and
  :ref:`config-resources`.
* ``resources`` and worker counts: :ref:`config-resources` and
  :doc:`../task_guides/storage_and_resources`.

.. _all-keys-example:

All-options example
-------------------

Each source uses field lists with a shared level selector, or
:ref:`vertical groups with local selectors <explicit-vertical-groups>`.
``2d`` means no selectable vertical axis, not necessarily the ground.
FA logical cube names and annotation keys are user-chosen; native record IDs
must match the input. Replace active choices with their commented alternatives;
do not add both.

.. literalinclude:: ../_static/configuration-reference.yaml
   :language: yaml
   :linenos:
