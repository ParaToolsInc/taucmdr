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
from taucmdr.cf.compiler.host import CC
from taucmdr.cli.commands.experiment.edit import COMMAND as EXPERIMENT_EDIT_COMMAND
from taucmdr.cli.commands.trial.list import COMMAND as LIST_COMMAND
from taucmdr.cli.commands.trial.create import COMMAND as CREATE_COMMAND


class ListTest(tests.TestCase):
    """Tests for :any:`trial.list`."""

    def test_notrials(self):
        self.reset_project_storage()
        stdout, stderr = self.assertCommandReturnValue(0, LIST_COMMAND, [])
        self.assertIn("No trials.", stdout)
        self.assertFalse(stderr)

    def test_notrials_one(self):
        self.reset_project_storage()
        stdout, stderr = self.assertNotCommandReturnValue(0, LIST_COMMAND, ['100'])
        self.assertIn("No trial with number='100'", stderr)
        self.assertFalse(stdout)

    def test_list(self):
        self.reset_project_storage()
        self.assertManagedBuild(0, CC, [], 'hello.c')
        self.assertCommandReturnValue(0, CREATE_COMMAND, ['./a.out'])
        stdout, stderr = self.assertCommandReturnValue(0, LIST_COMMAND, [])
        self.assertIn('./a.out', stdout)
        self.assertIn('  0  ', stdout)
        self.assertIn('Selected experiment:', stdout)
        self.assertFalse(stderr)

    def test_list_one(self):
        self.reset_project_storage()
        self.assertManagedBuild(0, CC, [], 'hello.c')
        self.assertCommandReturnValue(0, CREATE_COMMAND, ['./a.out'])
        stdout, stderr = self.assertCommandReturnValue(0, LIST_COMMAND, ['0'])
        self.assertIn('./a.out', stdout)
        self.assertIn('  0  ', stdout)
        self.assertIn('Selected experiment:', stdout)
        self.assertFalse(stderr)

    def test_list_multiple(self):
        self.reset_project_storage()
        self.assertManagedBuild(0, CC, [], 'hello.c')
        for _ in range(3):
            self.assertCommandReturnValue(0, CREATE_COMMAND, ['./a.out'])
        stdout, stderr = self.assertCommandReturnValue(0, LIST_COMMAND, ['0', '1', '2'])
        self.assertIn('./a.out', stdout)
        self.assertIn('  0  ', stdout)
        self.assertIn('  1  ', stdout)
        self.assertIn('  2  ', stdout)
        self.assertIn('Selected experiment:', stdout)
        self.assertFalse(stderr)

    def test_list_multiple_subset(self):
        self.reset_project_storage()
        self.assertManagedBuild(0, CC, [], 'hello.c')
        for _ in range(4):
            self.assertCommandReturnValue(0, CREATE_COMMAND, ['./a.out'])
        stdout, stderr = self.assertCommandReturnValue(0, LIST_COMMAND, ['1', '3'])
        self.assertIn('./a.out', stdout)
        self.assertIn('  1  ', stdout)
        self.assertIn('  3  ', stdout)
        self.assertNotIn('  0  ', stdout)
        self.assertNotIn('  2  ', stdout)
        self.assertIn('Selected experiment:', stdout)
        self.assertFalse(stderr)

    def test_list_one_invalid(self):
        self.reset_project_storage()
        self.assertManagedBuild(0, CC, [], 'hello.c')
        self.assertCommandReturnValue(0, CREATE_COMMAND, ['./a.out'])
        stdout, stderr = self.assertNotCommandReturnValue(0, LIST_COMMAND, ['100'])
        self.assertIn("No trial with number='100'", stderr)
        self.assertFalse(stdout)

    def _create_trial(self, record_output=False):
        self.reset_project_storage()
        if record_output:
            self.assertCommandReturnValue(0, EXPERIMENT_EDIT_COMMAND, ['targ1-app1-sample', '--record-output'])
        self.assertManagedBuild(0, CC, [], 'hello.c')
        self.assertCommandReturnValue(0, CREATE_COMMAND, ['./a.out'])

    def test_json_long_trial(self):
        self._create_trial()
        stdout, _ = self.assertCommandReturnValue(0, LIST_COMMAND, ['--format', 'json'])
        record = json.loads(stdout)['project'][0]
        self.assertRegex(record['begin_time'], r'^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(\.\d+)?Z$')
        self.assertIsInstance(record['environment'], dict)
        self.assertIn('PATH', record['environment'])
        self.assertIsInstance(record['data_size'], int)
        self.assertEqual(record['experiment'], 'targ1-app1-sample')

    def test_json_long_trial_output(self):
        self._create_trial(record_output=True)
        stdout, _ = self.assertCommandReturnValue(0, LIST_COMMAND, ['--format', 'json'])
        output = json.loads(stdout)['project'][0]['output']
        self.assertIsInstance(output, str)
        self.assertIn('Hello World', output)

    def test_json_long_trial_without_output(self):
        self._create_trial()
        stdout, _ = self.assertCommandReturnValue(0, LIST_COMMAND, ['--format', 'json'])
        self.assertIsNone(json.loads(stdout)['project'][0].get('output'))

    def test_json_dashboard_trial(self):
        self._create_trial()
        stdout, _ = self.assertCommandReturnValue(0, LIST_COMMAND, ['--format', 'json', '-d'])
        record = json.loads(stdout)['project'][0]
        self.assertEqual(list(record), ['number', 'data_size', 'command', 'description', 'phase', 'elapsed'])
        self.assertIsInstance(record['data_size'], int)

    def test_json_value_undecodable(self):
        """Stored base64 values for which decoding fails are returned unchanged."""
        self.assertEqual(LIST_COMMAND.json_value('environment', 'not base64!'), 'not base64!')
        self.assertEqual(LIST_COMMAND.json_value('output', 'bm90IGEgbGl0ZXJhbA=='), 'bm90IGEgbGl0ZXJhbA==')

    def test_json_value_not_string(self):
        """Stored values that aren't strings are returned unchanged."""
        self.assertIsNone(LIST_COMMAND.json_value('environment', None))
        self.assertEqual(LIST_COMMAND.json_value('output', 42), 42)
