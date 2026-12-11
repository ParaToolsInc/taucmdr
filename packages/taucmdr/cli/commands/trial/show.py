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
"""``trial show`` subcommand."""

import contextlib
import os
from io import StringIO
from taucmdr import EXIT_SUCCESS
from taucmdr._vendor import tau_prof2json
from taucmdr.cli import arguments, json_output
from taucmdr.cli.command import AbstractCommand
from taucmdr.error import ConfigurationError
from taucmdr.model.project import Project
from taucmdr.cf.software.tau_installation import TauInstallation, PROFILE_ANALYSIS_TOOLS, TRACE_ANALYSIS_TOOLS


def profile_json(dataset, extra_args):
    """Convert TAU text profiles to a JSON document.

    Args:
        dataset (dict): Lists of data file or directory paths keyed by data format.  Trace formats are ignored.
        extra_args (list): Further ``tau_prof2json`` options, such as ``--summary`` or ``--compact``.

    Returns:
        str: The JSON document.

    Raises:
        ConfigurationError: `dataset` contains profiles in an unsupported format, contains no TAU profiles,
            or contains profiles that can't be read.
    """
    paths = []
    for fmt, fmt_paths in dataset.items():
        if fmt == 'tau':
            paths.extend(fmt_paths)
        elif TauInstallation.is_profile_format(fmt):
            raise ConfigurationError(f"Can't convert '{fmt}' profiles to JSON",
                                     "Only TAU text profiles (profile.*) can be converted.")
    if not paths:
        raise ConfigurationError("No TAU profiles exist to convert")
    try:
        with contextlib.redirect_stdout(StringIO()) as out:
            tau_prof2json.main([*extra_args, *paths])
    except (OSError, ValueError) as err:
        raise ConfigurationError(str(err)) from err
    return out.getvalue()


class TrialShowCommand(AbstractCommand):
    """``trial show`` subcommand."""

    def _construct_parser(self):
        usage = "%s [trial_number... | data_file...] [arguments]" % self.command
        parser = arguments.get_parser(prog=self.command, usage=usage, description=self.summary)
        parser.add_argument('--profile-tools',
                            help="specify profile analysis tools",
                            metavar='<tool>',
                            nargs='+',
                            choices=PROFILE_ANALYSIS_TOOLS,
                            default=arguments.SUPPRESS)
        parser.add_argument('--trace-tool',
                            help="specify trace analysis tool",
                            metavar='<tool>',
                            nargs='+',
                            choices=TRACE_ANALYSIS_TOOLS,
                            default=arguments.SUPPRESS)
        parser.add_argument('trial_numbers',
                            help="Display data from trials",
                            metavar='<trial_number>',
                            nargs='*',
                            default=arguments.SUPPRESS)
        parser.add_argument('data_files',
                            help="Display data from files",
                            metavar='<data_file>',
                            nargs='*',
                            default=arguments.SUPPRESS)
        json_output.add_format_flag(parser)
        parser.add_argument('--summary',
                            help="add per-metric summaries (JSON only)",
                            action='store_true')
        parser.add_argument('--compact',
                            help="use the compact JSON layout (JSON only)",
                            action='store_true')
        return parser

    @staticmethod
    def _dataset(data_files, trial_numbers, get_data_format):
        dataset = {}
        if not (data_files or trial_numbers):
            expr = Project.selected().experiment()
            for fmt, path in expr.trials()[0].get_data_files().items():
                dataset[fmt] = [path]
        elif trial_numbers:
            expr = Project.selected().experiment()
            for trial in expr.trials(trial_numbers):
                for fmt, path in trial.get_data_files().items():
                    dataset.setdefault(fmt, []).append(path)
        for path in data_files:
            fmt = get_data_format(path)
            if fmt == 'tau':
                path = os.path.abspath(path)
                if not os.path.isdir(path):
                    # TAU's profile tools read every profile file in a directory.
                    path = os.path.dirname(path)
            paths = dataset.setdefault(fmt, [])
            if path not in paths:
                paths.append(path)
        return dataset

    def main(self, argv):
        args = self._parse_args(argv)
        profile_tools = getattr(args, 'profile_tools', None)
        trace_tools = getattr(args, 'trace_tool', None)
        if args.format == 'json':
            if profile_tools or trace_tools:
                self.parser.error("--profile-tools and --trace-tool can't be used with --format json")
        elif args.summary or args.compact:
            self.parser.error("--summary and --compact require --format json")
        data_files = []
        trial_numbers = []
        for num in getattr(args, 'trial_numbers', []) + getattr(args, 'data_files', []):
            if os.path.exists(num):
                data_files.append(num)
            else:
                try:
                    trial_numbers.append(int(num))
                except ValueError:
                    self.parser.error("Invalid trial number: %s" % num)

        if args.format == 'json':
            extra_args = [flag for flag, wanted in (('--summary', args.summary), ('--compact', args.compact)) if wanted]
            with json_output.json_output() as emit:
                try:
                    dataset = self._dataset(data_files, trial_numbers, TauInstallation.get_data_format)
                    emit(profile_json(dataset, extra_args), raw=True)
                except ConfigurationError as err:
                    # Report the error while logging still goes to stderr, so stdout stays empty.
                    return err.handle(type(err), err, err.__traceback__)
            return EXIT_SUCCESS

        tau = TauInstallation.get_minimal()
        dataset = self._dataset(data_files, trial_numbers, tau.get_data_format)
        return tau.show_data_files(dataset, profile_tools, trace_tools)


COMMAND = TrialShowCommand(__name__, summary_fmt="Display trial data from a file path or trial number.")
