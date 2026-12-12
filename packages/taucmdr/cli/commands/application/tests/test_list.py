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
import os
import tempfile
from taucmdr import tests
from taucmdr.cli.commands.application.delete import COMMAND as DELETE_COMMAND
from taucmdr.cli.commands.application.list import COMMAND as LIST_COMMAND

class ListTest(tests.TestCase):
    """Tests for :any:`application.list`."""

    def test_json_verbose(self):
        self.reset_project_storage()
        with tempfile.TemporaryDirectory() as user:
            proc = tests.run_tau_subprocess(['-v', 'application', 'list', '--format', 'json'],
                                            os.environ.get('__TAUCMDR_DB_BACKEND__'), os.getcwd(), user)
        self.assertSucceeded(proc)
        self.assertEqual(json.loads(proc.stdout)['project'][0]['name'], 'app1')
        self.assertIn('Verbosity level', proc.stderr)

    def test_list(self):
        self.reset_project_storage()
        stdout, stderr = self.assertCommandReturnValue(0, LIST_COMMAND, [])
        self.assertIn('app1', stdout)
        self.assertFalse(stderr)

    def test_wrongname(self):
        self.reset_project_storage()
        stdout, stderr = self.assertNotCommandReturnValue(0, LIST_COMMAND, ['app2'])
        self.assertIn("No application with name='app2'", stderr)
        self.assertFalse(stdout)

    def test_json_default_is_long(self):
        self.reset_project_storage()
        stdout, _ = self.assertCommandReturnValue(0, LIST_COMMAND, ['--format', 'json'])
        data = json.loads(stdout)
        self.assertEqual(list(data), ['project'])
        self.assertEqual(len(data['project']), 1)
        record = data['project'][0]
        self.assertEqual(record['name'], 'app1')
        self.assertIsInstance(record['openmp'], bool)
        self.assertIsInstance(record['projects'], list)
        for project in record['projects']:
            self.assertIsInstance(project, str)

    def test_json_short(self):
        self.reset_project_storage()
        stdout, _ = self.assertCommandReturnValue(0, LIST_COMMAND, ['--format', 'json', '-s'])
        self.assertEqual(json.loads(stdout), {'project': ['app1']})

    def test_json_dashboard(self):
        self.reset_project_storage()
        stdout, _ = self.assertCommandReturnValue(0, LIST_COMMAND, ['--format', 'json', '-d'])
        data = json.loads(stdout)
        self.assertEqual(list(data), ['project'])
        record = data['project'][0]
        self.assertEqual(list(record),
                         ['name', 'linkage', 'openmp', 'pthreads', 'tbb', 'mpi', 'cuda', 'opencl', 'shmem', 'mpc'])
        self.assertEqual(record['name'], 'app1')
        self.assertIsInstance(record['openmp'], bool)

    def test_json_levels(self):
        self.reset_project_storage()
        stdout, _ = self.assertCommandReturnValue(0, LIST_COMMAND, ['--format', 'json', '-@', 'project', 'user'])
        self.assertEqual(list(json.loads(stdout)), ['user', 'project'])

    def test_json_empty_level(self):
        self.reset_project_storage()
        self.assertCommandReturnValue(0, DELETE_COMMAND, ['app1'])
        stdout, _ = self.assertCommandReturnValue(0, LIST_COMMAND, ['--format', 'json'])
        self.assertEqual(json.loads(stdout), {'project': []})

    def test_json_wrongname(self):
        self.reset_project_storage()
        stdout, stderr = self.assertNotCommandReturnValue(0, LIST_COMMAND, ['NOPE', '--format', 'json'])
        self.assertEqual(stdout, '')
        self.assertIn("No application with name='NOPE'", stderr)

    def test_json_no_ansi(self):
        self.reset_project_storage()
        for style in ('-s', '-d', '-l'):
            stdout, _ = self.assertCommandReturnValue(0, LIST_COMMAND, ['--format', 'json', style])
            self.assertNotIn('\x1b[', stdout)

    def test_text_unchanged(self):
        self.reset_project_storage()
        default_stdout, _ = self.assertCommandReturnValue(0, LIST_COMMAND, [])
        text_stdout, _ = self.assertCommandReturnValue(0, LIST_COMMAND, ['--format', 'text'])
        self.assertEqual(default_stdout, text_stdout)
