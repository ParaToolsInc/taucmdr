#
# Copyright (c) 2016-2026, ParaTools, Inc.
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
"""Test functions.

Functions used for unit tests of show.py.
"""

import contextlib
import glob
import json
import os
import shutil
import tempfile
from unittest import mock
from taucmdr import tests
from taucmdr.cli.commands.trial import show, create
from taucmdr.cf.compiler.host import CC
from taucmdr.cf.software.tau_installation import TauInstallation
from taucmdr.error import ConfigurationError
from taucmdr.model.measurement import Measurement
from taucmdr.model.project import Project
from taucmdr.model.trial import Trial

class ShowTest(tests.TestCase):

    def test_show(self):
        self.reset_project_storage()
        self.assertManagedBuild(0, CC, [], 'hello.c')
        self.assertCommandReturnValue(0, create.COMMAND, ['./a.out'])
        argv = ['0', '--profile-tool', 'pprof']
        self.assertCommandReturnValue(None, show.COMMAND, argv)

    def test_multiple_trials(self):
        """Issue #240"""
        self.reset_project_storage()
        self.assertManagedBuild(0, CC, [], 'hello.c')
        self.assertCommandReturnValue(0, create.COMMAND, ['./a.out'])
        self.assertCommandReturnValue(0, create.COMMAND, ['./a.out'])
        self.assertCommandReturnValue(0, create.COMMAND, ['./a.out'])
        argv = ['0', '2', '--profile-tool', 'pprof']
        stdout, stderr = self.assertCommandReturnValue(None, show.COMMAND, argv)
        self.assertFalse(stderr)
        self.assertIn('Current trial/metric directory: 0', stdout)
        self.assertIn('Current trial/metric directory: 2', stdout)
        self.assertNotIn('Current trial/metric directory: 1', stdout)

    def test_missing_trial_number(self):
        self.reset_project_storage()
        self.assertManagedBuild(0, CC, [], 'hello.c')
        self.assertCommandReturnValue(0, create.COMMAND, ['./a.out'])
        expected = "Experiment 'targ1-app1-sample' has no trial with number(s): 99, 100."
        with self.assertRaises(ConfigurationError) as context:
            self.exec_command(show.COMMAND, ['99', '100', '--profile-tool', 'pprof'])
        self.assertEqual(str(context.exception), expected)
        stdout, stderr = self.assertNotCommandReturnValue(0, show.COMMAND, ['99', '100', '--format', 'json'])
        self.assertEqual(stdout, '')
        self.assertIn(expected, stderr)

    def test_profile_file(self):
        """A TAU profile file is shown with the other profiles in its directory."""
        self.reset_project_storage()
        self.assertManagedBuild(0, CC, [], 'hello.c')
        self.assertCommandReturnValue(0, create.COMMAND, ['./a.out'])
        profile, = glob.glob(os.path.join('.tau', '**', 'profile.0.0.0'), recursive=True)
        stdout, stderr = self.assertCommandReturnValue(None, show.COMMAND, [profile, '--profile-tool', 'pprof'])
        self.assertFalse(stderr)
        self.assertIn('Current trial/metric directory: 0', stdout)

    def test_profiles_in_one_dir(self):
        """Profile files and their directory, given together, show that directory once."""
        self.reset_project_storage()
        self.assertManagedBuild(0, CC, [], 'hello.c')
        self.assertCommandReturnValue(0, create.COMMAND, ['./a.out'])
        profile, = glob.glob(os.path.join('.tau', '**', 'profile.0.0.0'), recursive=True)
        profile_dir = os.path.dirname(profile)
        other = shutil.copy(profile, os.path.join(profile_dir, 'profile.1.0.0'))
        argv = [profile, other, profile_dir, '--profile-tool', 'pprof']
        stdout, stderr = self.assertCommandReturnValue(None, show.COMMAND, argv)
        self.assertFalse(stderr)
        self.assertEqual(stdout.count('Current trial/metric directory: 0'), 1)

    def test_trace_tool_is_passed(self):
        self.reset_project_storage()
        self.assertManagedBuild(0, CC, [], 'hello.c')
        self.assertCommandReturnValue(0, create.COMMAND, ['./a.out'])
        with mock.patch.object(TauInstallation, 'show_data_files', return_value=0) as show_data_files:
            self.assertCommandReturnValue(0, show.COMMAND, ['0', '--trace-tool', 'vampir'])
        show_data_files.assert_called_once()
        self.assertEqual(show_data_files.call_args.args[2], ['vampir'])

    def _json_trial(self, *flags):
        self.reset_project_storage()
        self.assertManagedBuild(0, CC, [], 'hello.c')
        self.assertCommandReturnValue(0, create.COMMAND, ['./a.out'])
        stdout, _ = self.assertCommandReturnValue(0, show.COMMAND, ['0', '--format', 'json', *flags])
        return json.loads(stdout)

    def test_json_profile(self):
        data = self._json_trial()
        self.assertIsInstance(data, dict)
        apps = [key for key in data if key != 'Workflow metadata']
        self.assertEqual(len(apps), 1)
        self.assertTrue(data[apps[0]]['Timers'])
        self.assertEqual(data['Workflow metadata']['profile-json-version'], '1.0')

    def test_json_summary_passthrough(self):
        data = self._json_trial('--summary')
        app, = (key for key in data if key != 'Workflow metadata')
        self.assertIn('Summary', data[app])

    def test_json_compact_passthrough(self):
        data = self._json_trial('--compact')
        self.assertEqual(data['Workflow metadata']['profile-json-version'], '1.0-compact')

    def test_json_rejects_non_tau_profile(self):
        with self.assertRaises(ConfigurationError) as context:
            show.profile_json({'sqlite': ['/x/tauprofile.db']}, [])
        self.assertIn('sqlite', str(context.exception))

    def _write_profile(self, profile_dir, metric='TIME'):
        os.mkdir(profile_dir)
        with open(os.path.join(profile_dir, 'profile.0.0.0'), 'w', encoding='utf-8') as fout:
            fout.write(f'1 templated_functions_MULTI_{metric}\n'
                       '# Name Calls Subrs Excl Incl ProfileCalls #\n'
                       '".TAU application" 1 0 10 10 0 GROUP="TAU_DEFAULT"\n'
                       '0 aggregates\n')

    def _profile_dir(self, name='profiles'):
        profile_dir = os.path.join(tempfile.mkdtemp(dir=tests.get_test_workdir()), name)
        self._write_profile(profile_dir)
        return profile_dir

    def test_json_ignores_traces(self):
        data = json.loads(show.profile_json({'tau': [self._profile_dir()], 'otf2': ['/x/traces.otf2']}, []))
        self.assertEqual(len([key for key in data if key != 'Workflow metadata']), 1)

    def test_json_only_traces(self):
        with self.assertRaises(ConfigurationError) as context:
            show.profile_json({'otf2': ['/x/traces.otf2']}, [])
        self.assertIn('No TAU profiles exist to convert', str(context.exception))

    def test_json_dash_directory(self):
        """A profile directory whose name starts with a dash isn't read as an option."""
        profile_dir = self._profile_dir('-profiles')
        with contextlib.chdir(os.path.dirname(profile_dir)):
            data = json.loads(show.profile_json({'tau': ['-profiles']}, []))
        self.assertEqual(len([key for key in data if key != 'Workflow metadata']), 1)

    def test_json_multiple_metrics(self):
        """The MULTI__<metric> directories of a multi-metric trial are merged into one application."""
        trial_dir = tempfile.mkdtemp(dir=tests.get_test_workdir())
        for metric in 'TIME', 'PAPI_TOT_CYC':
            self._write_profile(os.path.join(trial_dir, f'MULTI__{metric}'), metric)
        data = json.loads(show.profile_json({'tau': [trial_dir]}, []))
        app, = (key for key in data if key != 'Workflow metadata')
        self.assertEqual(sorted(data[app]['Metrics']), ['PAPI_TOT_CYC', 'TIME'])
        self.assertEqual(sorted(timer['Metric'] for timer in data[app]['Timers']), ['PAPI_TOT_CYC', 'TIME'])

    def test_json_negative_node_profile(self):
        profile_dir = self._profile_dir()
        profile = os.path.join(profile_dir, 'profile.-1.0.0')
        os.rename(os.path.join(profile_dir, 'profile.0.0.0'), profile)
        stdout, _ = self.assertCommandReturnValue(0, show.COMMAND, [profile, '--format', 'json'])
        data = json.loads(stdout)
        self.assertEqual([prof['Filename'] for prof in data[profile_dir]['Profiles']], ['profile.-1.0.0'])

    def test_json_skips_trace_postprocessing(self):
        self.reset_project_storage()
        self.assertManagedBuild(0, CC, [], 'hello.c')
        self.assertCommandReturnValue(0, create.COMMAND, ['./a.out'])
        original_get = Measurement.get

        def get_slog2(meas, key, default=None):
            return 'slog2' if key == 'trace' else original_get(meas, key, default)

        with mock.patch.object(Measurement, 'get', get_slog2), \
                mock.patch.object(Trial, '_postprocess_slog2') as postprocess, \
                mock.patch.object(TauInstallation, 'get_minimal') as get_minimal:
            stdout, _ = self.assertCommandReturnValue(0, show.COMMAND, ['0', '--format', 'json'])
            postprocess.assert_not_called()
            get_minimal.assert_not_called()
            self.assertIn('slog2', Project.selected().experiment().trials()[0].get_data_files())
            postprocess.assert_called_once()
        self.assertIn('Timers', stdout)

    def test_json_malformed_profile(self):
        profile_dir = tempfile.mkdtemp(dir=tests.get_test_workdir())
        with open(os.path.join(profile_dir, 'profile.0.0.0'), 'w', encoding='utf-8') as fout:
            fout.write('garbage\n')
        retval, stdout, stderr = self.exec_command(show.COMMAND, [profile_dir, '--format', 'json'])
        self.assertNotEqual(retval, 0)
        self.assertEqual(stdout, '')
        self.assertIn('incomplete TAU profile header', stderr)
        user = tempfile.mkdtemp(dir=tests.get_test_workdir())
        backend = os.environ.get('__TAUCMDR_DB_BACKEND__')
        proc = tests.run_tau_subprocess(['trial', 'show', profile_dir, '--format', 'json'],
                                        backend, profile_dir, user)
        self.assertCleanExit(proc)
        self.assertNotEqual(proc.returncode, 0)
        self.assertEqual(proc.stdout, '')
        # The logger wraps long lines and prefixes each with [TAU].
        message = ' '.join(proc.stderr.replace('[TAU]', ' ').split())
        self.assertIn('incomplete TAU profile header', message)

    def test_json_rejects_profile_tools(self):
        argv = ['0', '--format', 'json', '--profile-tools', 'pprof']
        stdout, _ = self.assertNotCommandReturnValue(0, show.COMMAND, argv)
        self.assertEqual(stdout, '')

    def test_summary_requires_json(self):
        self.assertNotCommandReturnValue(0, show.COMMAND, ['0', '--summary'])
