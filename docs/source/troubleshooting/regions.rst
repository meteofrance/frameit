Regions and tracks
=============================

.. _e1501:

E1501: A region centre could not be used
----------------------------------------------------------------------

Read the source and centre in the error. Check longitude, latitude,
and units in ``region.center`` or the selected trajectory. For a moving
region, check every affected centre against
each selected source grid. Use a valid domain or a scientifically
justified selection of times. Do not move centres to the grid edge
just to get output. Run ``frameit validate frameit.yaml --cli`` and
try a small run in a fresh directory.

.. _e1502:

E1502: The tracker cannot run with these inputs
----------------------------------------------------------------------

Check ``region.tracker.method`` and the selected source's model, format
and profile. Run ``frameit capabilities --json`` and see
:doc:`../reference/tracking`. A tracker can require a particular model,
grid or level type. For :doc:`../tracker/utrack`, check the AROME inputs,
optional packages and trusted ``region.tracker.weights_file``.
Use a supported method only if it fits the task, then run
``frameit validate frameit.yaml --cli`` against your files.

.. _e1503:

E1503: The tracker does not have the support it needs
----------------------------------------------------------------------

Read the missing input, seed, geometry, or time in the error.
Check the method's required fields and sample count with
``frameit inspect frameit.yaml --cli``. Run ``frameit validate frameit.yaml --json``
and read ``tracker_support`` under the atmospheric source in
``data.plan.sources`` if binding succeeds. A metadata check does not
check actual pressure or wind values. If validation passes but tracking
fails, inspect the named sample and the :doc:`method's limits <../reference/tracking>`.
Try a small run with valid inputs.

.. _e1504:

E1504: The request requires a complete track
----------------------------------------------------------------------

Read why the tracker stopped. The strict policy stopped the run
before product export. Check the inputs and the failed time for that method.
``region.tracker.on_incomplete: error`` is the default; the
``--require-complete-tracking`` run option also requires a complete track.
Only ``multifield_vortex`` supports ``keep_prefix``. Choose it only
if your analysis can use the retained part; see :ref:`w1501`.
After fixing the cause, use a new attempt directory, for example
``frameit run frameit.yaml --output-directory ./retry``.

.. _w1501:

W1501: The run kept a shorter track than requested
----------------------------------------------------------------------

The run can exit zero and still be ``incomplete``. Run
``frameit status ./results`` with the actual output directory and read
``tracking_termination_reason`` and ``products`` in ``run-status.yaml``.
Compare the retained times in ``records/trajectory.nc`` (or the saved
track product for an older run) with the requested times. Use the
published part only if those samples are enough for your analysis.
Do not treat the track as complete.

.. _w1502:

W1502: The experimental vortex tracker stopped early
----------------------------------------------------------------------

Read the first rejected time and the reason in the log. Check the
domain and the method's quality conditions at that time. The accepted
track does not include the rejected part. Do not fill its gaps to
make it look complete. See :doc:`../tracker/multifield_vortex` and
:ref:`e1504` or :ref:`w1501` for the completion policy.

.. _w1503:

W1503: FrameIt could not calculate track motion
----------------------------------------------------------------------

Read the named time dimension, position, or coordinate in the log.
Check the saved ``records/trajectory.nc`` or the actual track product's
times and geographic coordinates against the selected grid. Do not
assume that a track with centres also has usable speed or motion direction.

.. _w1504:

W1504: The extraction window has unexpected grid coordinates
----------------------------------------------------------------------

Check the source grid and the extracted box named in the warning.
Confirm that its dimensions, orientation, longitude and latitude
are what your analysis needs. Do not use a box index as a geographic
coordinate. Run a small selection and check it with an ordinary reader.
Use ``frameit status ./results`` with that run directory to identify
the published product to open.

.. _w1505:

W1505: An older Python tracker argument has a misleading name
----------------------------------------------------------------------

An older Python caller passed ``resolution_km`` to ``PressureWindTracker``.
It has always meant metres in that call. Pass ``grid_spacing_m`` with
the distance in metres. Do not divide an existing metre value by 1,000.

.. _w1506:

W1506: An older UTrack caller did not detect a centre
----------------------------------------------------------------------

The legacy caller returned the index pair ``(0, 0)`` for that sample.
It is not a detected centre. Current UTrack runs fail at a time without a
detection; see :ref:`e1503`.

.. _w1507:

W1507: An older reader did not create the tracker input group
----------------------------------------------------------------------

The named tracker did not match an input group in that caller.
Check which groups are present. Do not expect tracking fields in
a group the reader did not create. For current YAML, use
:doc:`../reference/tracking` to choose inputs and a method.
