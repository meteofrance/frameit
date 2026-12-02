Times and paired sources
=============================

Look at the sample times, forecast cycles, and interval bounds shown
by ``frameit inspect frameit.yaml --cli``. A sample time labels a record.
A cycle is when the forecast started. Bounds mark the start and end
of an interval. They are not the same thing.

.. _e1401:

E1401: FrameIt could not read a consistent clock
-----------------------------------------------------------

Check the named time variable, calendar, units, and bounds in the file
header. Check that all selected files use a compatible clock. Ask the
producer if the meaning is unclear. Do not give dates to undecoded
numbers by guessing. Run ``frameit inspect frameit.yaml --cli`` again
and check the decoded labels.

.. _e1402:

E1402: The time selection left no usable records
-----------------------------------------------------------

Compare the requested ``values``, or ``start``, ``end`` and ``stride``
under ``sources.<id>.time`` with the source's sample times, not its
forecast start. To inspect available times when this selection fails,
save ``probe.yaml`` beside the original with the time range or value
selection removed (keep the intended forecast cycle). Run
``frameit inspect probe.yaml --cli``. Do not round labels to make a match. Run
``frameit validate frameit.yaml --json`` and check ``selected_times``
under ``data.plan.sources.<id>``.

.. _e1403:

E1403: The forecast cycle is missing, unclear, or disagrees
-----------------------------------------------------------

Run ``frameit inspect frameit.yaml --cli`` and read the forecast
reference times. If more than one cycle is present, select the
intended one with ``sources.<id>.time.cycle``.
If paired sources disagree, check the producer's forecast records.
Run ``frameit validate frameit.yaml --json`` and confirm the retained
records belong to the selected cycle.

.. _e1404:

E1404: Required sample times or centres do not match
-----------------------------------------------------------

Read the missing times in the error. Compare the source labels and,
if used, the track's time coverage with ``frameit inspect frameit.yaml --cli``
and the track file. For operations needing centres, check
``region.sources_coupling_time_association``. The default ``exact`` requires
a centre at every selected source time. ``common`` retains matching
timestamps only; no common times is still an error. Choose a policy only
if it suits the data. Do not shift a clock to hide gaps.
Run ``frameit validate frameit.yaml --json`` and check each source's
``region.associations`` under ``data.plan.sources``. See
:ref:`choose-a-coupled-policy`.

.. _e1405:

E1405: The preceding-hour rule cannot pair the input records
----------------------------------------------------------------------

The ``preceding_hour`` policy under ``region.sources_coupling_time_association``
requires instantaneous AROME NetCDF fields and NEMO NetCDF means over
the preceding hour. Use ``frameit inspect frameit.yaml --json`` to check
both clocks and each mean's decoded interval bounds and end time.
Do not use this rule for a snapshot or invent missing bounds.
Run ``frameit validate frameit.yaml --json`` and check the source
``region.associations`` under ``data.plan.sources``.
See :ref:`choose-a-coupled-policy` for the exact rule.

.. _e1406:

E1406: The prescribed track could not be read
-----------------------------------------------------------

Check the path under ``region.track.file`` and the error's coordinate
name. The track needs valid times and geographic coordinates on the
same trajectory. Use :doc:`../tracker/prescribed_track` to check the
file, then run ``frameit validate frameit.yaml --cli``. A valid track
file can still lack some source times; see :ref:`e1404`.

.. _w1401:

W1401: Common-time selection skipped samples
-----------------------------------------------------------

The result uses only the shared sample times. Read the skipped times
in the log and ``time_alignment.sources`` in ``run-status.yaml`` or
``run-provenance.yaml``. Check that the remaining times are enough for
your analysis before using the data.

.. _w1402:

W1402: Some preceding-hour pairs were left out
-----------------------------------------------------------

At least one source lacked a match for each omitted pair. Check
``time_alignment.omitted_pairings`` in ``run-status.yaml`` or
``run-provenance.yaml`` for the times and sources. If the analysis
needs those times, get the missing intervals or revise the request.
The warning does not say that missing samples were filled.
