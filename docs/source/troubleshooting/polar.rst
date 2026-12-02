Polar sampling
=============================

.. _e1601:

E1601: The radial step is smaller than the input supports
----------------------------------------------------------------------

Read the minimum spacing in the error. Set ``products.polar.radial_step_km``
to at least that value, or omit it to use supported native spacing.
A shared target must meet the limit of the coarsest participating grid.
Run ``frameit validate frameit.yaml --cli`` again. Schema-only
validation cannot check file spacing. See
:doc:`../polar_projection/xESMF_proj` for the geometry controls.

.. _e1602:

E1602: The selected data or settings cannot make this polar grid
----------------------------------------------------------------------

Read the named fields, grids, or methods in the error. Check the
requested geometry and ``products.polar.field_options`` against
:doc:`../task_guides/polar_sampling`. A shared target needs compatible
settings and centres. It does not make the source masks or physical
quantities equal. If the error names an unsupported dtype, check the stored and
decoded types. Use model-grid output for values that cannot be represented
accurately by the polar sampler. Run ``frameit validate frameit.yaml --json``
after fixing the specific conflict.

.. _e1603:

E1603: An older version required sampling kind
----------------------------------------------------------------------

Current polar sampling does not require ``kind``. If your input contains
unlabeled category codes, set ``interpolation: nearest`` for that field in
``products.polar.field_options.<id>.<field>``. Run
``frameit validate frameit.yaml --json`` and check the chosen method.

.. _e1604:

E1604: The polar target has too many points
----------------------------------------------------------------------

Read the count and limit in the error. Under ``products.polar``, check
``radius_km``, ``azimuth_count`` and ``radial_step_km``. Use a smaller
target or coarser spacing only if it is suitable for the task. Raise
``products.polar.processing.max_target_points`` only after checking
memory and cost; it bounds geometry points, not the memory of all
fields and levels. Run ``frameit validate frameit.yaml --json`` and
check the new plan. See :doc:`../polar_projection/xESMF_proj`.

.. _w1601:

W1601: The older polar path ignored a level selection
----------------------------------------------------------------------

Read which group and controls were ignored. Check the actual levels
in the product. For current YAML, select levels under
``sources.<id>.variables`` and run ``frameit validate frameit.yaml --cli``.
See :doc:`../reference/vertical_levels`.

.. _w1602:

W1602: An older Python caller used native spacing for its radial step
----------------------------------------------------------------------

No radial spacing was supplied to that caller. Check the spacing in
the warning against the input grid. For current YAML, use
``products.polar.radial_step_km`` if you need to set the step.
Read :ref:`e1601` before choosing a smaller step.

.. _w1603:

W1603: An older version supplied a missing polar kind
----------------------------------------------------------------------

Current polar sampling no longer adds ``kind: continuous`` from producer
matches. If another tool needs that attribute, declare it from the producer's
field definition under ``sources.<id>.field_metadata``. The default
interpolation is still bilinear for such fields.

Missing values in a polar result
--------------------------------

In the published polar product, check ``<field>_geometry_mapped``,
``<field>_support_fraction`` and ``<field>_interpolation_status`` for
the affected field. A target can lack source coverage or valid samples.
Use ``<field>_full_ring_valid`` before a complete-ring statistic.
See the
`coverage and validity outputs <../polar_projection/xESMF_proj.html#coverage-and-validity-outputs>`_.
Radial and tangential directions are undefined at radius zero. Finer
spacing does not create missing values, and default point sampling
does not conserve area totals.
