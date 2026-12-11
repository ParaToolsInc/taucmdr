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

Functions used for unit tests of list.py.
"""


import json
from unittest import mock
from taucmdr import logger, tests
from taucmdr.cf.compiler.host import CC
from taucmdr.cli.commands.measurement.edit import COMMAND as measurement_edit_cmd
from taucmdr.cli.commands.project.create import COMMAND as project_create_cmd
from taucmdr.cli.commands.project.select import COMMAND as project_select_cmd
from taucmdr.cli.commands.project.list import COMMAND as list_cmd
from taucmdr.cli.commands.target.list import COMMAND as target_list_cmd

class ListTest(tests.TestCase):
    """Tests for :any:`project.edit`."""

    def test_list(self):
        self.reset_project_storage()
        stdout, stderr = self.assertCommandReturnValue(0, list_cmd, [])
        self.assertIn('proj1', stdout)
        self.assertFalse(stderr)

    def test_wrongname(self):
        self.reset_project_storage()
        stdout, stderr = self.assertNotCommandReturnValue(0, list_cmd, ['proj2'])
        self.assertIn("No project with name='proj2'", stderr)
        self.assertFalse(stdout)

    def _select_other_project(self):
        self.reset_project_storage()
        self.assertCommandReturnValue(0, project_create_cmd, ['proj2'])
        self.assertCommandReturnValue(0, project_select_cmd, ['proj2'])

    def test_long_unselected_project(self):
        self._select_other_project()
        stdout, _ = self.assertCommandReturnValue(0, list_cmd, ['-l'])
        self.assertIn('proj1', stdout)

    def test_json_unselected_project(self):
        self._select_other_project()
        stdout, _ = self.assertCommandReturnValue(0, list_cmd, ['--format', 'json'])
        project = next(proj for proj in json.loads(stdout)['project'] if proj['name'] == 'proj1')
        self.assertTrue(project['experiments'])
        self.assertIn(project['experiment'], project['experiments'])

    def test_json_single_unselected_project_nested(self):
        self._select_other_project()
        stdout, _ = self.assertCommandReturnValue(0, list_cmd, ['proj1', '--format', 'json'])
        project = json.loads(stdout)['project'][0]
        self.assertTrue(project['experiments'])
        self.assertIn(project['experiment'], [expr['name'] for expr in project['experiments']])

    def test_json_single_project_nested(self):
        self.reset_project_storage()
        stdout, _ = self.assertCommandReturnValue(0, list_cmd, ['proj1', '--format', 'json'])
        data = json.loads(stdout)
        project = data['project'][0]
        self.assertEqual(project['name'], 'proj1')
        targets = project['targets']
        self.assertEqual(targets[0]['name'], 'targ1')
        self.assertEqual(targets[0][CC.keyword]['role'], CC.keyword)
        for prop in 'applications', 'measurements', 'experiments':
            self.assertTrue(project[prop])
            self.assertTrue(all(isinstance(record, dict) for record in project[prop]))

    def test_json_single_project_dashboard(self):
        self.reset_project_storage()
        stdout, _ = self.assertCommandReturnValue(0, list_cmd, ['proj1', '--format', 'json', '-d'])
        project = json.loads(stdout)['project'][0]
        self.assertEqual(list(project['targets'][0]),
                         ['name', 'host_os', 'host_arch', 'host_compilers', 'mpi_compilers', 'shmem_compilers'])
        self.assertIn('experiment_count', project)
        self.assertTrue(all(isinstance(record, dict) for record in project['experiments']))

    def test_json_single_project_short(self):
        self.reset_project_storage()
        stdout, _ = self.assertCommandReturnValue(0, list_cmd, ['proj1', '--format', 'json', '-s'])
        self.assertEqual(json.loads(stdout), {'project': ['proj1']})

    def test_json_all_projects(self):
        self.reset_project_storage()
        stdout, _ = self.assertCommandReturnValue(0, list_cmd, ['--format', 'json'])
        project = json.loads(stdout)['project'][0]
        self.assertEqual(project['targets'], ['targ1'])
        self.assertIn('profile', project['measurements'])

    def test_json_single_project_with_force_tau_options(self):
        self.reset_project_storage()
        self.assertCommandReturnValue(0, measurement_edit_cmd, ['profile', '--force-tau-options=-optVerbose'])
        stdout, _ = self.assertCommandReturnValue(0, list_cmd, ['proj1', '--format', 'json'])
        project = json.loads(stdout)['project'][0]
        profile = next(m for m in project['measurements'] if m['name'] == 'profile')
        self.assertEqual(profile['force_tau_options'], ['-optVerbose'])

    def test_json_unknown_project(self):
        self.reset_project_storage()
        stdout, _ = self.assertNotCommandReturnValue(0, list_cmd, ['proj2', '--format', 'json'])
        self.assertFalse(stdout)

    def test_json_single_project_without_project_storage(self):
        self.assertJsonFailsOutsideProject(['project', 'list', 'proj1', '--format', 'json'],
                                           'Project directory not found')

    def test_json_single_project_warning_during_conversion(self):
        """Warnings logged while building the nested document are redirected to stderr."""
        self.reset_project_storage()
        real = target_list_cmd.records_data

        def noisy(records, style):
            logger.get_logger(__name__).warning("conversion warning")
            print("conversion print")
            return real(records, style)

        with mock.patch.object(target_list_cmd, 'records_data', side_effect=noisy):
            stdout, stderr = self.assertCommandReturnValue(0, list_cmd, ['proj1', '--format', 'json'])
        self.assertEqual(json.loads(stdout)['project'][0]['name'], 'proj1')
        self.assertIn('conversion warning', stderr)
