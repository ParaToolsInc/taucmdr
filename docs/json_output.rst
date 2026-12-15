JSON Output
===========

TAU Commander commands that list or display data accept ``--format json`` to produce machine-readable
JSON output for use by scripts and external tools. The ``--format`` option is supported by the following commands:

* :doc:`cli/target_list`, :doc:`cli/application_list`, :doc:`cli/measurement_list`,
  :doc:`cli/experiment_list`, :doc:`cli/project_list`, and :doc:`cli/trial_list`
* :doc:`cli/dashboard`
* :doc:`cli/target_metrics`
* :doc:`cli/trial_show`

The default is ``--format text``, which produces the standard human-readable output.

When ``--format json`` is specified, TAU Commander writes a single JSON document to standard output and
nothing else.  Log messages, warnings, progress bars, and output from subprocesses are redirected to
standard error in JSON mode so that output can be piped directly into JSON tools such as ``jq`` (for example,
``tau target list --format json | jq .``).  If a command fails, it writes a plain-text error message to
standard error, leaves standard output empty, and exits with a non-zero status.  If the program reading the
output closes the pipe early, the command exits with status 141.

List commands
-------------

List commands output a JSON object whose keys are storage levels, in the order ``system``, ``user``,
``project``.  Only the levels selected with ``-@`` appear (``project`` by default). Selected levels with
no records are represented as ``[]``.

Output styles
~~~~~~~~~~~~~

While ``--format`` selects the output encoding, the style options ``-s``/``--short``,
``-d``/``--dashboard``, and ``-l``/``--long`` control how much detail is included for each record.
When no style option is given, ``--format json`` defaults to ``--long``.

``--short`` outputs only record keys (names for targets, applications, measurements, experiments, and
projects, or integer trial numbers for trials):

.. code-block:: console

   $ tau target list -s --format json
   {
     "project": [
       "t1"
     ]
   }

``--dashboard`` outputs an object for each record containing the fields shown in the dashboard table:

.. code-block:: console

   $ tau target list -d --format json
   {
     "project": [
       {
         "name": "t1",
         "host_os": "Linux",
         "host_arch": "x86_64",
         "host_compilers": "GNU",
         "mpi_compilers": "System",
         "shmem_compilers": null
       }
     ]
   }

.. code-block:: console

   $ tau trial list -d --format json
   {
     "project": [
       {
         "number": 0,
         "data_size": 44065,
         "command": "./matmult 100",
         "description": null,
         "phase": "completed",
         "elapsed": 10.015547752380371
       }
     ]
   }

``--long`` includes all attributes of each record, except a trial's `environment <Trial environment_>`_.

Timestamps
~~~~~~~~~~

Timestamps, such as a trial's ``begin_time`` and ``end_time``, are formatted as UTC ISO 8601 strings
with a trailing ``Z``:

.. code-block:: json

   {
     "begin_time": "2026-12-10T12:34:56.123456Z"
   }

Trial environment
~~~~~~~~~~~~~~~~~

TAU Commander stores all environment variables with each trial, which are omitted from JSON output by default.
To include them as an ``environment`` object in each trial's record, add ``--environment``:

.. code-block:: console

   $ tau trial list 0 --format json --environment

``--environment`` requires ``--format json`` and can't be combined with ``--short`` or ``--dashboard``.


Experiments
~~~~~~~~~~~

``tau experiment list --current --format json`` outputs only the currently selected experiment, or
``{"project": []}`` if no experiment is selected:

.. code-block:: console

   $ tau experiment list --current --format json
   {
     "project": [
       {
         "name": "t1-matmult-compiler-inst",
         "project": "demo",
         "target": "t1",
         "application": "matmult",
         "measurement": "compiler-inst",
         "trials": [
           0
         ],
         "record_output": false,
         "tau_makefile": "Makefile.tau-49802fcb-pthread"
       }
     ]
   }


Projects
--------

In short style, ``tau project list`` lists only project names.  In long style, each project's ``targets``,
``applications``, ``measurements``, and ``experiments`` are lists of names.  Dashboard style lists the names
of targets, applications, and measurements, and replaces ``experiments`` with ``experiment_count``.

When you give exactly one project name and one storage level, long and dashboard styles instead hold the
project's records in those four fields, in the same style.  Dashboard style also includes ``experiment_count``:

.. code-block:: console

   $ tau project list demo -d --format json
   {
     "project": [
       {
         "name": "demo",
         "targets": [
           {
             "name": "t1",
             "host_os": "Linux",
             "host_arch": "x86_64",
             "host_compilers": "GNU",
             "mpi_compilers": "System",
             "shmem_compilers": null
           }
         ],
         "applications": [ ... ],
         "measurements": [ ... ],
         "experiment_count": 2,
         "experiments": [
           {
             "name": "t1-matmult-sample",
             "trial_count": 0,
             "data_size": 0,
             "target": "t1",
             "application": "matmult",
             "measurement": "sample",
             "record_output": false,
             "tau_makefile": "Makefile.tau-49802fcb-pthread"
           }
         ]
       }
     ]
   }

``tau dashboard --format json`` outputs the same single-project document for the currently selected
project.  It accepts ``-d``/``--dashboard`` and ``-l``/``--long``, defaulting to ``--long``.
Long-style project records also include ``init_options`` and the selected ``experiment``.


Target metrics
--------------

``tau target metrics --format json`` outputs a JSON object with one key per selected measurement system
(``TAU``, ``PAPI_PRESET``, ``PAPI_NATIVE``, or ``CUPTI``).  The ``--systems`` option chooses which
measurement systems to query (defaulting to ``TAU`` and ``PAPI_PRESET``), while ``--all`` selects
``TAU``, ``PAPI_PRESET`` and ``PAPI_NATIVE`` and includes modifiers. Each  metric names is mapped to
a description:

.. code-block:: console

   $ tau target metrics t1 --systems TAU --format json
   {
     "TAU": {
       "LOGICAL_CLOCK": "Logical clock that increments on each request.",
       "GET_TIME_OF_DAY": "Wall clock that calls gettimeofday.",
       "CLOCK_GET_TIME": "Wall clock that calls clock_gettime.",
       ...
     }
   }

When ``--modifiers`` or ``--all`` is specified, PAPI systems also include event modifiers.  Each
modifier appears as a separate entry alongside its base event under its fully qualified name, such as
``ix86arch::UNHALTED_CORE_CYCLES:e=0`` alongside ``ix86arch::UNHALTED_CORE_CYCLES``.


Trial data
----------

``tau trial show --format json`` converts TAU text profiles from the specified trials (or the most
recent trial if none are given) into a single JSON document.  The conversion uses TAU's ``tau_prof2json``
script.

.. code-block:: console

   $ tau trial show 0 --format json 2>/dev/null
   {
     "Workflow metadata": { ... },
     "/path/to/project/.tau/demo/t1-matmult-compiler-inst/0": {
       "metadata": { ... },
       "Timers": [ ... ],
       "Aggregates": [ ... ],
       "Counters": [ ... ],
       "Profiles": [ ... ],
       "Metrics": [ "TIME" ],
       "Metric": "TIME"
     }
   }

Two additional options customize the JSON profile output (both require ``--format json``):

* ``--summary`` adds counts and per-metric summary statistics to each profile directory entry.
* ``--compact`` uses a smaller layout that stores each repeated string once.

Only TAU text profiles (``profile.*``) can be converted.  Specifying other profile formats (such as
``merged`` or ``cubex``) or trials with no profiles results in an error, and trace files are ignored.
