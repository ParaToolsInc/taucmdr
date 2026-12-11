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
from taucmdr import tests
from taucmdr.cf.storage.levels import PROJECT_STORAGE
from taucmdr.model.project import Project
from taucmdr.cli.commands.experiment.list import COMMAND as LIST_COMMAND


class ListTest(tests.TestCase):
    """Tests for :any:`experiment.list`."""

    def test_json_dashboard_experiment(self):
        self.reset_project_storage()
        stdout, _ = self.assertCommandReturnValue(0, LIST_COMMAND, ['--format', 'json', '-d'])
        record = json.loads(stdout)['project'][0]
        self.assertEqual(list(record), ['name', 'trial_count', 'data_size', 'target', 'application',
                                        'measurement', 'record_output', 'tau_makefile'])
        self.assertEqual(record['trial_count'], 0)
        self.assertEqual(record['data_size'], 0)
        self.assertEqual(record['target'], 'targ1')
        self.assertEqual(record['application'], 'app1')

    def test_json_current(self):
        self.reset_project_storage()
        stdout, _ = self.assertCommandReturnValue(0, LIST_COMMAND, ['--current', '--format', 'json'])
        document = json.loads(stdout)
        self.assertEqual(list(document), ['project'])
        self.assertEqual(len(document['project']), 1)
        record = document['project'][0]
        self.assertEqual(record['name'], Project.selected().experiment()['name'])
        self.assertIn('record_output', record)

    def test_json_current_short(self):
        self.reset_project_storage()
        name = Project.selected().experiment()['name']
        stdout, _ = self.assertCommandReturnValue(0, LIST_COMMAND, ['--current', '--format', 'json', '-s'])
        self.assertEqual(json.loads(stdout), {'project': [name]})

    def test_json_current_none_selected(self):
        self.reset_project_storage()
        PROJECT_STORAGE.unset(['experiment'], {'name': 'proj1'}, table_name=Project.name)
        stdout, _ = self.assertCommandReturnValue(0, LIST_COMMAND, ['--current', '--format', 'json'])
        self.assertEqual(json.loads(stdout), {'project': []})

    def test_json_current_no_project_selected(self):
        self.reset_project_storage()
        Project.controller().unselect()
        stdout, _ = self.assertCommandReturnValue(0, LIST_COMMAND, ['--current', '--format', 'json'])
        self.assertEqual(json.loads(stdout), {'project': []})

    def test_current_no_project_selected(self):
        self.reset_project_storage()
        Project.controller().unselect()
        stdout, _ = self.assertCommandReturnValue(0, LIST_COMMAND, ['--current'])
        self.assertIn('No project selected', stdout)
        self.assertNotIn('No selected experiment', stdout)

    def test_current_none_selected(self):
        self.reset_project_storage()
        PROJECT_STORAGE.unset(['experiment'], {'name': 'proj1'}, table_name=Project.name)
        stdout, _ = self.assertCommandReturnValue(0, LIST_COMMAND, ['--current'])
        self.assertIn('No selected experiment', stdout)
        self.assertNotIn('No project selected', stdout)

    def test_json_without_project_storage(self):
        self.assertJsonFailsOutsideProject(['experiment', 'list', '--format', 'json'], 'Project directory not found')

    def test_json_current_without_project_storage(self):
        self.assertJsonFailsOutsideProject(['experiment', 'list', '--current', '--format', 'json'],
                                           'Project directory not found')
