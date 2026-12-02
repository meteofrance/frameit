Input files and readers
=============================

Run ``frameit inspect frameit.yaml --cli`` for the full inventory of files,
fields and times. The :ref:`terminal explorer <inspect-sample>` inspects one
file per source. Neither proves the data support every requested calculation.

.. _e1201:

E1201: No input files match
-----------------------------------------------------------

Read the source name and pattern in the error. A path in the YAML
starts at the YAML file's directory. Check ``sources.<id>.files`` and
``sources.<id>.exclude`` for that source: the paths must match existing
files that are not excluded. Put a pattern such as
``"./data/*.nc"`` in ``files``, not on the command line in place of
the YAML path. Run ``frameit inspect frameit.yaml --cli`` and check
the selected file list.

.. _e1202:

E1202: FrameIt could not read an input file
-----------------------------------------------------------

Check the named file first. Can the account running FrameIt read it?
Is the copy complete, and can the reader for that format open it?
An extension such as ``.nc`` does not prove that a file is NetCDF.
Select a readable copy or the correct file in ``sources.<id>.files``.
Run ``frameit inspect frameit.yaml --cli`` again. See
:doc:`../reference/inputs` for supported inputs.

.. _e1203:

E1203: The selected files do not establish one source type
-----------------------------------------------------------

Check the named source's ``model``, ``format`` and ``profile`` against
the file headers and producer's notes. Do not group different models or
file types in one source. FrameIt also allows only one source of each
physical type: atmosphere, ocean, or surface. Keep only the compatible
files for the request and run ``frameit inspect frameit.yaml --cli``.
Do not rename a file to make it look like a different format.

.. _e1204:

E1204: The input grid is not supported
-----------------------------------------------------------

Read the grid or coordinate name in the error. Compare the dimensions,
coordinate values, and grid description of the named files. FrameIt
does not make different grids equal when it reads them. Use files on
a supported grid for the requested operation. Run
``frameit inspect frameit.yaml --json`` and check ``native_grids`` under
the named source in ``data.plan.sources``.
See :doc:`../reference/inputs` for supported grids.

.. _e1205:

E1205: The selected FA profile, grid, or record is not supported
----------------------------------------------------------------

Check the producer, profile, and native record name in
:doc:`../user_guide/fa_inputs`. A readable header does not mean the
record can be decoded. FrameIt does not turn spectral coefficients
into grid values or reconstruct packed SURFEX fields. Run
``frameit inspect frameit.yaml --json`` and check the record descriptor's
per-operation ``eligibility`` before selecting a different, scientifically
suitable input.

.. _e1206:

E1206: FrameIt could not establish FA scaling
-----------------------------------------------------------

Read the native record name and the scaling evidence in the decoder
message. Check the record with the producer. Do not assume it needs no
scaling. Declare ``allow_unscaled: true`` under the selected field's
``sources.<id>.field_metadata`` entry only when you can justify it
for that native record or logical cube.
See :doc:`../user_guide/fa_contracts` for the declaration and scaling contract.
After a small retry in a fresh directory, check ``scaling.status`` in
``run-provenance.yaml`` under ``sources.<id>.fa_decoder.field_observations``
and the decoder logs in ``logs/``. Inspection alone cannot verify decoding.

.. _e1207:

E1207: FrameIt could not use a selected file's metadata
----------------------------------------------------------------------

Read the file name and the first metadata error. Check that the
reader can open the file. Compare the named header, axis or record
with a supported example in :doc:`../reference/inputs`. Save a copy of
the YAML as ``probe.yaml`` beside the original, with only the named
file in ``sources.<id>.files``, and run
``frameit inspect probe.yaml --cli`` to isolate the problem.
Do not edit source metadata unless you can verify the correction.

.. _e1007:

E1007: An FA decoder request timed out
-----------------------------------------------------------

Save a copy of the YAML as ``probe.yaml`` beside the original, with
one file for that source, and run
``frameit inspect probe.yaml --cli``. Check that the input can be read from
the machine running FrameIt. If the request is sound but slow, check
``sources.<id>.reader.timeout_seconds``. Set a longer timeout only if
you understand the cost. Retry the small request first.

.. _e1008:

E1008: An FA record is larger than the point limit
-----------------------------------------------------------

Check the native grid size and ``sources.<id>.reader.max_points``.
Even a small crop can require reading a whole native field. A point limit
is not a memory limit. Use a smaller suitable input, or change the limit
only after checking the memory allocation. Run
``frameit validate frameit.yaml --json`` and check the plan before retrying
a small selection. See :ref:`estimate-run-ram`.

.. _w1201:

W1201: FrameIt used the default FA Earth radius
-----------------------------------------------------------

FrameIt used 6,371,229 m for a supported FA grid. Check the producer's
Earth radius. If it differs, declare ``sources.<id>.fa.earth_radius_m``
for that source and run ``frameit validate frameit.yaml --json``.
Check ``geometry_contract`` in that source's ``fa_inputs`` in
``run-provenance.yaml``.

.. _w1202:

W1202: The request allows a record to be used without FA scaling
----------------------------------------------------------------

The field's ``allow_unscaled: true`` under ``sources.<id>.field_metadata``
permits a fallback. It does not prove that it was needed or that unscaled
values are correct. Check the producer's evidence and ``scaling.status``
in the decoder logs under ``logs/`` before using the field. If you cannot
justify the declaration, remove it and run ``frameit validate frameit.yaml --cli``;
the actual scaling check still requires decoding.

.. _w1203:

W1203: The FA decoder printed a warning
-----------------------------------------------------------

Read the decoder text after the code. A warning about ``FMULTM`` or
``FMULTE`` does not prove that factors are missing. Check the recorded
``scaling.status`` in ``logs/fa-decoder-*.jsonl`` and any error that follows. See
:doc:`../user_guide/fa_environment` for native decoder messages.
