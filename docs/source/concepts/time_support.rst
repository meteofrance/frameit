Time labels and temporal support
================================

Check both the sample label and the time interval represented by the value.
An instantaneous atmosphere field at 06:00 differs from an ocean mean over
05:00–06:00, even if both use a 06:00 label. Forecasts with different start
times can also share a valid time; see :doc:`../task_guides/forecast_archive`.

.. figure:: ../_static/figures/exact-time-association.svg
   :target: ../_static/figures/exact-time-association.svg
   :width: 540px
   :alt: An atmospheric snapshot is labelled 06:00 and a NEMO hourly mean is labelled 05:30. Their labels differ. The preceding-hour association pairs the 05:00 to 06:00 interval with the 06:00 snapshot.

   Schematic. If the trajectory has centres only on the hour, ``exact`` cannot
   supply a centre at 05:30. ``common`` excludes the unmatched labels.
   ``preceding_hour`` pairs the mean with the centre at 06:00; the mean retains
   its original interval.

.. _choose-a-coupled-policy:

Choose a centre association
---------------------------

For independent full-domain extraction, keep each source's own selected
samples; their clocks need not overlap. For crops or other operations needing
centres, set ``region.sources_coupling_time_association`` according to the
comparison you intend:

* ``exact`` (default) requires a centre at every selected source time. Source
  clocks may differ if the centre provider covers each one. Extra trajectory
  times are allowed; missing required centres fail.
* Choose ``common`` to retain only matching timestamps for the operation needing
  association. Excluded records are reported per source. No common times is an
  error.
* Choose ``preceding_hour`` to pair AROME instantaneous NetCDF fields at T with
  NEMO NetCDF means bounded by [T-1 hour, T]. It requires unique physical
  records, declared instantaneous/mean sampling, decoded one-hour bounds and
  compatible selected cycles. It does not apply to CROCO, FA or AROME GRIB.
  Missing partners remove the whole pairing with a recorded warning; malformed
  required metadata or no remaining pairs fails.

For NetCDF fields, existing ``cell_methods="time: point"`` or
``GRIB_stepType="instant"`` provides evidence of instantaneous sampling.
Contradictory averaging metadata still fails; missing evidence is not inferred.

Check the `preceding-hour input contract
<../user_guide/ocean_netcdf.html#preceding-hour-association-no-interpolation>`_
before choosing ``preceding_hour``.

Check the associated samples
----------------------------

Read ``time_alignment`` in ``run-status.yaml`` or ``run-provenance.yaml``;
``time_alignment.omitted_pairings`` lists omitted preceding-hour pairings.
Regional crops retain their native sample label in ``time`` and the associated
centre time in ``center_time(time)``. Check ``cell_methods``, units, bounds and
forecast identity in the files.

Association selects records. It does not widen source selections, change
unrelated native extraction, fill fields, interpolate centres, deaccumulate
energy or turn a mean into a snapshot. For a worked preceding-hour case, see
:doc:`../task_guides/coupled_clocks`.
