Fields, levels and units
=============================

.. _e1301:

E1301: No field or track was selected for output
----------------------------------------------------------------------

Run ``frameit inspect frameit.yaml --cli``. It lists available selectors
even before you select any fields. Copy the selector for the field you
need into ``sources.<id>.variables``. If you want only a public track,
set ``products.track: true`` with a region that supplies centres.
Run ``frameit validate frameit.yaml --json`` and check ``data.plan.products``.
See :doc:`../task_guides/field_selection`.

.. _e1302:

E1302: FrameIt cannot select the named field
----------------------------------------------------------------------

Read the source, field, time and file in the error. Run
``frameit inspect frameit.yaml --cli`` and check the exact name and
vertical group. The field must be present where the request needs it.
If two fields share a name, use the matching grouped selector in
``sources.<id>.variables``. If two files supply the same field at the
same time, use the source's ``files`` or ``exclude`` to keep the
intended file. Repeat inspection to check that other required records
remain selected. Do not substitute a different quantity. Run
``frameit validate frameit.yaml --cli`` and see :doc:`../task_guides/field_selection`.

.. _e1303:

E1303: FrameIt cannot select the requested levels
----------------------------------------------------------------------

Run ``frameit inspect frameit.yaml --cli`` and check the field's vertical axis.
An index is an original position in that axis. A value is a label, such
as a pressure level, with units. Do not treat one as the other. Check that
the requested indices or values are present in the selected source.
See :doc:`../reference/vertical_levels` for the ``levels`` settings under
``sources.<id>.variables``, including group-specific selectors.
Run ``frameit validate frameit.yaml --json`` and check the selected
levels in ``data.plan.sources.<id>.field_binding``.

.. _e1304:

E1304: The units do not support the requested operation
----------------------------------------------------------------------

Read the units in the error and the source field's metadata. If the
units are missing, get them from the producer. Declare them only when
you know what they are, under the field's entry in
``sources.<id>.field_metadata``. If the requested units describe a different
quantity, change the request, not the unit label. Run
``frameit validate frameit.yaml --json`` and check the bound field's units
and any planned conversion in ``data.plan.sources.<id>.field_binding``.
After execution, check the output units and the transformation facts in
``run-provenance.yaml``.

.. _e1305:

E1305: Selected fields describe incompatible samples
----------------------------------------------------------------------

Run ``frameit inspect frameit.yaml --json`` and check each named field's
time support, including any interval bounds. An instant, a mean over an
interval and an accumulation cannot be treated as the same sample.
Check any ``temporal_kind`` declaration in ``sources.<id>.field_metadata``
against the producer's evidence. Select fields with the support the method
needs, then run ``frameit validate frameit.yaml --json``. See
:doc:`../concepts/time_support`.

.. _e1306:

E1306: A Meso-NH wind rotation needs projection values
----------------------------------------------------------------------

Read the missing names in the error. Get ``BETA``, ``RPK`` and
``LON0`` from the producer. Supply the missing values in the pair's
``rotation`` under ``sources.<id>.wind_pairs`` if they are not in the
source. Use degrees for ``BETA`` and ``LON0``. Do not use ``LAT0`` in
place of ``LON0``.

In this fragment for a Meso-NH source, the field names and numbers are
examples, not defaults. Replace them with the actual names and producer values:

.. code-block:: yaml

   wind_pairs:
     - u: UT
       v: VT
       basis: grid
       rotation:
         method: mesonh_projection
         BETA: 0
         RPK: 0
         LON0: 54.2

``RPK`` has no unit and must be in [-1, 1]. Omitted values must be in
the source variables or attributes. FrameIt keeps an explicit zero and
rejects a conflict with reliable source metadata. Run
``frameit validate frameit.yaml --json`` and check the resolved rotation.
See :doc:`../task_guides/scalars_and_vectors` for a complete request
and :ref:`wind-grid-contract` for the basis rules.

.. _e1307:

E1307: The vector basis or rotation does not match the data
----------------------------------------------------------------------

Check the two component names, their sampling positions, ``basis``
and ``rotation`` in ``sources.<id>.wind_pairs``. A basis tells you which
directions the components use. Do not declare Earth directions to bypass
a known grid-direction flag. Use evidence from the files or producer.
Run ``frameit validate frameit.yaml --json`` and check the resolved pair.
See :ref:`wind-grid-contract`.

.. _e1308:

E1308: Required coordinate or mask data are missing
----------------------------------------------------------------------

Read the missing variable and grid in the error. Use the source file
or supported companion data that supply the coordinate, formula term,
or mask for that field. Check the files under ``sources.<id>.files``.
For example, CROCO current analysis may need the model's own rho-point
land/water mask; see :doc:`../user_guide/ocean_netcdf`. Do not fill a
missing mask with ones or zeros. Run ``frameit validate frameit.yaml --cli``
and confirm the required variable is found.

.. _w1301:

W1301: FrameIt used your declared Earth wind directions
----------------------------------------------------------------------

No grid-to-Earth rotation was applied to the named wind pair. Check
its ``basis: earth`` in ``sources.<id>.wind_pairs``
against the producer's evidence. If the winds cannot be treated as
eastward and northward, get the projection values and use the correct
rotation. See :ref:`wind-grid-contract`.

This warning applies only to a needed, explicitly declared Meso-NH
NetCDF wind pair when projection values are missing and the source
metadata meet the documented conditions.
An Earth declaration does not change the sample locations or remove
the need to place both components on the same grid. It is not allowed
for GRIB, other models, or implicit declarations. FrameIt still fails
if all three projection values are available and the declared basis
conflicts, or if the source evidence is invalid or contradictory.

Run ``frameit validate frameit.yaml --json`` to check the resolved request.
After execution, check ``wind_reference_frame_override`` on affected
operations in ``run-provenance.yaml`` under ``sources.<id>.operations``
and in affected output variables. Tracker-specific evidence is recorded
under ``sources.<id>.tracker_support``.
Original component metadata and superseded dataset flags have ``source_``
prefixes. For example, ``source_wind_reference_frame_metadata: grid``
records the original basis, not the user's declaration. Other raw
pairs keep their own basis metadata. An unused declaration does
not rotate or relabel native fields.

.. _w1302:

W1302: Native levels were kept without a usable altitude formula
----------------------------------------------------------------------

FrameIt kept the source level labels. One or more terms needed to
compute altitude were missing or inconsistent. If the warning names
``ZTOP``, run ``frameit validate frameit.yaml --json`` and check
``data.plan.sources.<id>.mnh_ztop``. See :ref:`mesonh-ztop`.
Native labels are not physical heights.
Select complete support if the analysis needs altitude.

.. _w1303:

W1303: The source did not say what units its level labels use
----------------------------------------------------------------------

The warning says whether the request supplied an assumption or
whether the units are still unknown. If the request supplied units,
the stored numbers were not rescaled from unknown units. Check the
producer's metadata and the level selector's ``units`` under
``sources.<id>.variables`` before using the selected levels.
Run ``frameit validate frameit.yaml --json`` to check the bound level
labels, units and their origin in ``data.plan.sources.<id>.field_binding``.

.. _w1304:

W1304: A level request did not match the older reader's data
----------------------------------------------------------------------

Read the named variable, axis, and labels or indices in the warning.
Open the actual product with an ordinary reader and check which
levels the reader kept. Use available levels on that
axis if they meet your needs. The warning does not mean every
requested level was returned.

.. _e1310:

E1310: The selected field cannot feed the requested method
----------------------------------------------------------------------

Read the operation, field and reason in the validation report.
Check the method's required inputs, grid and levels against
``frameit inspect frameit.yaml --cli``. Remove the operation only if you
do not need it. Do not change the field's meaning to make it fit.

If AROME reports that mass sampling is unsupported for ``u10`` or ``v10``,
change ``sampling: mass`` to ``sampling: native`` in
``sources.<id>.transforms``. Keep ``basis: earth`` if you want Earth-relative
output and verify the source wind-pair declaration. See :ref:`config-transforms`.

Run ``frameit validate frameit.yaml --json`` and check the operation's
binding under ``data.plan.sources.<id>.field_binding``.

.. _w1305:

W1305: A field check found missing variables
----------------------------------------------------------------------

Read the group name and missing variables in the warning. Check
the input inventory for those names; for a YAML request, run
``frameit inspect frameit.yaml --cli``. Do not assume the group contains
every requested field. Use the actual list when choosing what to analyse.

.. _w1306:

W1306: The catalogue supplied missing field metadata
----------------------------------------------------

Read the source, field and applied keys in the warning. You do not need to
edit YAML to use them. Run ``frameit validate frameit.yaml --json`` and
read ``data.plan.metadata_catalogue``. After execution, check
``sources.<id>.metadata_catalogue`` in ``run-provenance.yaml``.
FrameIt does not rewrite the input or configuration.

.. _w1307:

W1307: The metadata catalogue could not be used
-----------------------------------------------

Read the reason in the warning. Check that the installed FrameIt package
contains the catalogue manifest and compressed data under
``frameit/catalogue`` and that its cache is writable
(``$XDG_CACHE_HOME/frameit/metadata-catalogue`` or
``~/.cache/frameit/metadata-catalogue``). You can still declare supported
field metadata from producer evidence under ``sources.<id>.field_metadata``.
Run ``frameit validate frameit.yaml --json`` and see
`Resolve missing field metadata <../user_guide/configuration_file.html#resolve-missing-field-metadata>`_.

Results that look wrong
-----------------------

Run ``frameit status ./results`` with the actual run directory and
read its recorded state and published products. Check units, time bounds and
missing-value masks before comparing them to another product. A valid
zero is not a missing value. Ocean velocity components can be on
different native grids.
The location of a storm-centred sample does not change wind directions
or remove the storm's motion. See
:doc:`../task_guides/scalars_and_vectors` and
:doc:`../concepts/missingness_and_status`.
