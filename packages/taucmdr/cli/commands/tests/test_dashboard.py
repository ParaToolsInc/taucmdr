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

Functions used for unit tests of dashboard.py.
"""


import json
from contextlib import redirect_stdout
from io import StringIO
from unittest import mock
from taucmdr import tests
from taucmdr.cli.commands.dashboard import COMMAND as dashboard_cmd
from taucmdr.cli.commands.project.create import COMMAND as project_create_cmd
from taucmdr.cli.commands.project.delete import COMMAND as project_delete_cmd
from taucmdr.error import ProjectSelectionError
from taucmdr.model.project import ProjectController

class DashboardTest(tests.TestCase):
    """Unit tests for `taucmdr dashboard`"""

    def test_dashboard(self):
        self.reset_project_storage()
        self.assertCommandReturnValue(0, dashboard_cmd, [])

    def test_h_arg(self):
        self.reset_project_storage()
        stdout, _ = self.assertCommandReturnValue(0, dashboard_cmd, ['-h'])
        self.assertIn('Show this help message and exit', stdout)

    def test_help_arg(self):
        self.reset_project_storage()
        stdout, _ = self.assertCommandReturnValue(0, dashboard_cmd, ['--help'])
        self.assertIn('Show this help message and exit', stdout)

    def test_dashboard_json(self):
        self.reset_project_storage()
        stdout, _ = self.assertCommandReturnValue(0, dashboard_cmd, ['--format', 'json'])
        data = json.loads(stdout)
        self.assertEqual(len(data['project']), 1)
        project = data['project'][0]
        self.assertEqual(project['name'], 'proj1')
        self.assertIsInstance(project['targets'][0], dict)

    def test_dashboard_json_dashboard_style(self):
        self.reset_project_storage()
        stdout, _ = self.assertCommandReturnValue(0, dashboard_cmd, ['--format', 'json', '-d'])
        target = json.loads(stdout)['project'][0]['targets'][0]
        self.assertEqual(list(target),
                         ['name', 'host_os', 'host_arch', 'host_compilers', 'mpi_compilers', 'shmem_compilers'])

    def test_dashboard_json_long_style(self):
        self.reset_project_storage()
        stdout, _ = self.assertCommandReturnValue(0, dashboard_cmd, ['--format', 'json', '-l'])
        target = json.loads(stdout)['project'][0]['targets'][0]
        self.assertIn('name', target)

    def test_dashboard_json_no_project_selected(self):
        self.reset_project_storage()
        stdout = StringIO()
        unselected = mock.patch.object(ProjectController, 'selected', side_effect=ProjectSelectionError('none'))
        with unselected, redirect_stdout(stdout), self.assertRaises(ProjectSelectionError) as ctx:
            dashboard_cmd.main(['--format', 'json'])
        self.assertEqual(stdout.getvalue(), '')
        self.assertEqual(ctx.exception.value,
                         "No project configuration selected. There are 1 configurations available.")

    def test_dashboard_json_no_projects(self):
        self.reset_project_storage()
        self.assertCommandReturnValue(0, project_delete_cmd, ['proj1'])
        stdout = StringIO()
        with redirect_stdout(stdout), self.assertRaises(ProjectSelectionError) as ctx:
            dashboard_cmd.main(['--format', 'json'])
        self.assertEqual(stdout.getvalue(), '')
        self.assertEqual(ctx.exception.value, "No project configurations exist.")
        self.assertIn('`%s`' % project_create_cmd, ctx.exception.hints[0])
