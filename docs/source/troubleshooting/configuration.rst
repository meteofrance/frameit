Commands and YAML
=================

Start with ``frameit validate frameit.yaml --schema-only --cli`` to
check the YAML without opening input files. Use your request file in
place of ``frameit.yaml``. Look up the reported setting in the
:doc:`YAML key reference <../reference/all_keys>`.

.. _checks-are-deferred:

Checks are deferred
-------------------

A deferred check has not run yet. In the JSON report from
``frameit validate frameit.yaml --json``, read ``deferred_checks`` for
the check status, message and any blocking prerequisites. For a
``blocked`` check, fix the reported errors before retrying.

The ``schema-only`` status records that input, dependency and execution
checks were skipped. After ``frameit validate frameit.yaml --schema-only --json``,
run ``frameit validate frameit.yaml --json`` to check the selected
metadata and plan. ``execution-dependent`` checks, including payload
decoding, field values, masks, calculations, publication and cleanup,
still require execution. Check warnings
separately. See
`Read the validation report <../user_guide/configuration_file.html#read-the-validation-report>`_.

.. _validation-is-quiet:

Validation is taking time after the file scan
---------------------------------------------

The file counter covers the current source scan, not all of
``frameit validate frameit.yaml``. Validation still checks selected fields,
tracker inputs, transformations, geometry and outputs, then saves/verifies its
prepared plan. Read the current step and field/file detail on the activity
screen. A rising completed count shows observed progress; elapsed time alone
does not.

``Step ETA`` estimates the current step. ``Overall ETA`` also needs matching
timings for the remaining work, so it can show ``estimating`` on a first run.
``unavailable`` means an estimate expired or observations became stale, not
proof that the process is stuck. Check the process or filesystem before
restarting. ``Ctrl+C`` requests cancellation, but a native read can delay it.
See `Terminal view <../user_guide/configuration_file.html#terminal-view>`_.

.. _e1101:

E1101: FrameIt could not read the YAML file
-------------------------------------------------------------

Check the path in the error and run ``pwd`` to see your current
directory. Pass the path to the YAML file explicitly. If the file
exists, check that you can open it and that it is not a directory.
Run ``frameit validate path/to/request.yaml --schema-only --cli`` with
the correct path.

.. _e1102:

E1102: FrameIt could not parse the YAML
---------------------------------------

Open the YAML at the line and column in the error. Check indentation,
quotes, and brackets on that line and the line above it. Use spaces,
not tabs, for indentation. The file must contain one set of named
settings, not a list or an empty document. If the error names a forbidden
character, remove it at the reported position. Save the file as UTF-8
and run ``frameit validate frameit.yaml --schema-only --cli`` again.

.. _e1103:

E1103: The same YAML key appears twice
--------------------------------------

Open the YAML file at the line in the error. Keep one copy of the named
key under that section. If ``files`` was repeated, put the paths you
want in a list under one ``files:`` key. Run schema-only validation
with ``frameit validate frameit.yaml --schema-only --cli`` again.
The duplicate-key error should be gone.

.. _e1104:

E1104: The schema version is not the number 3
-------------------------------------------------------------

Open the YAML file. Set the top-level line to ``schema_version: 3``.
Do not put quotes around ``3``. If the rest of the file does not match
:doc:`../user_guide/configuration_file`, create a fresh starter and
enter your settings there. See the :ref:`starter-catalogue` for the
generation command. Run ``frameit validate frameit.yaml --schema-only --cli``
on the corrected request.

.. _e1105:

E1105: A YAML setting is not accepted
-------------------------------------

Read the setting name and the expected value in the report. Check the
name, indentation, and allowed values in
:doc:`the configuration reference <../user_guide/configuration_file>`
and :doc:`the YAML key reference <../reference/all_keys>`. If the setting uses a path,
remember that a YAML path starts at the YAML file's directory.
Command-line paths start at the directory where you ran the command.
Run ``frameit validate frameit.yaml --schema-only --cli`` again. After
input-aware validation succeeds, ``frameit config show frameit.yaml --effective``
shows the effective settings.

.. _e1106:

E1106: The starter file already exists
--------------------------------------

``frameit init`` did not replace the file. Repeat the command with
``--output`` and an unused path, for example
``frameit init arome --output corrected.yaml`` for the AROME starter.
Use ``--force`` only if you intend to replace that one file. Check the
reported path before editing.

.. _e1107:

E1107: This starter and these options cannot be used together
-------------------------------------------------------------

For a named starter such as ``nemo-native``, remove ``--tracking``
and ``--coupling``: for example,
``frameit init nemo-native --output corrected.yaml``.
To combine options, use a model name, for example
``frameit init arome --coupling nemo --output corrected.yaml``.
Check the :ref:`starter-catalogue` and use an unused output path.
