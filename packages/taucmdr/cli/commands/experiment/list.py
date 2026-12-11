#
# Copyright (c) 2015-2026, ParaTools, Inc.
# All rights reserved.
#
# Redistribution and use in source and binary forms, with or without
# modification, are permitted provided that the following conditions are met:
# (1) Redistributions of source code must retain the above copyright notice,
#     this list of conditions and the following disclaimer.
# (2) Redistributions in binary form must reproduce the above copyright notice,
#     this list of conditions and the following disclaimer in the documentation
#     and/or other materials provided with the distribution.
# (3) Neither the name of ParaTools, Inc. nor the names of its contributors may
#     be used to endorse or promote products derived from this software without
#     specific prior written permission.
#
# THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS"
# AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE
# IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE
# DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE LIABLE
# FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL
# DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR
# SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER
# CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY,
# OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE
# OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
#
"""``experiment list`` subcommand."""

from contextlib import nullcontext
from taucmdr import util, EXIT_SUCCESS
from taucmdr.error import ExperimentSelectionError
from taucmdr.cf.storage.levels import PROJECT_STORAGE
from taucmdr.cli.cli_view import ListCommand
from taucmdr.cli.json_output import json_output
from taucmdr.model.project import Project
from taucmdr.model.experiment import Experiment
from taucmdr.cli.commands.experiment.select import COMMAND as select_cmd
from taucmdr.cli.commands.project.select import COMMAND as project_select_cmd

def _data_size_bytes(expr):
    return sum(int(trial.get('data_size', 0)) for trial in expr['trials'])


def data_size(expr):
    return util.human_size(_data_size_bytes(expr))


DASHBOARD_COLUMNS = [{'header': 'Name', 'value': 'name', 'align': 'r'},
                     {'header': 'Trials', 'key': 'trial_count', 'function': lambda x: len(x['trials']),
                      'raw': lambda x: len(x['trials'])},
                     {'header': 'Data Size', 'key': 'data_size', 'function': data_size, 'raw': _data_size_bytes},
                     {'header': 'Target', 'key': 'target', 'function': lambda x: x['target']['name']},
                     {'header': 'Application', 'key': 'application', 'function': lambda x: x['application']['name']},
                     {'header': 'Measurement', 'key': 'measurement', 'function': lambda x: x['measurement']['name']},
                     {'header': 'Record Output', 'value': 'record_output'},
                     {'header': 'TAU Makefile', 'value': 'tau_makefile'}]

class ExperimentListCommand(ListCommand):
    """Base class for the `list` subcommand of command line views."""

    def _construct_parser(self):
        parser = super()._construct_parser()
        parser.add_argument('--current',
                            help="show the selected experiment",
                            default=False,
                            const=True,
                            action="store_const")
        return parser

    def main(self, argv):
        """Command program entry point.

        Args:
            argv (list): Command line arguments.

        Returns:
            int: Process return code: non-zero if a problem occurred, 0 otherwise
        """
        args = self._parse_args(argv)
        with json_output() if args.format == 'json' else nullcontext() as emit:
            return self._main(args, argv, emit)

    def _main(self, args, argv, emit):
        proj = Project.selected()
        if not args.current:
            return super().main(argv)
        try:
            expr = None if proj is None else proj.experiment()
        except ExperimentSelectionError:
            expr = None
        if args.format == 'json':
            records = [] if expr is None else [expr]
            emit({PROJECT_STORAGE.name: self.records_data(records, self._list_style(args))})
        elif proj is None:
            print(util.color_text('No project selected: ', 'red') +
                  'Use `%s` to select a project.' % project_select_cmd)
        elif expr is None:
            print(util.color_text('No selected experiment: ', 'red') +
                  'Use `%s` to create or select an experiment.' % select_cmd)
        else:
            print(expr['name'])
        return EXIT_SUCCESS

COMMAND = ExperimentListCommand(Experiment, __name__, dashboard_columns=DASHBOARD_COLUMNS, include_storage_flag=False)
