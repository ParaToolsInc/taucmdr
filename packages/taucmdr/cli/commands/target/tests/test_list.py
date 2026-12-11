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


import glob
import json
import os
import tempfile
from taucmdr import tests
from taucmdr.cf.compiler.host import CC
from taucmdr.cf.compiler.mpi import MPI_CC
from taucmdr.cf.storage.levels import PROJECT_STORAGE
from taucmdr.model.target import Target
from taucmdr.cli.commands.target.list import COMMAND as LIST_COMMAND, DASHBOARD_COLUMNS

class ListTest(tests.TestCase):
    """Tests for :any:`target.list`."""

    def test_list(self):
        self.reset_project_storage()
        stdout, stderr = self.assertCommandReturnValue(0, LIST_COMMAND, [])
        self.assertIn('targ1', stdout)
        self.assertFalse(stderr)

    def test_wrongname(self):
        self.reset_project_storage()
        stdout, stderr = self.assertNotCommandReturnValue(0, LIST_COMMAND, ['INVALID_NAME'])
        self.assertIn("No target with name='INVALID_NAME'", stderr)
        self.assertFalse(stdout)

    def test_unknown_project(self):
        """Listing targets of a project that doesn't exist produces an error."""
        self.reset_project_storage()
        _, stderr = self.assertNotCommandReturnValue(0, LIST_COMMAND, ['--project', 'nosuchproject'])
        self.assertIn("nosuchproject", stderr)

    def test_json_without_project_storage(self):
        self.assertJsonFailsOutsideProject(['target', 'list', '--format', 'json', '--project', 'proj1'],
                                           'Project directory not found')

    def test_json_outside_project(self):
        """Without a project, there are no project-level targets."""
        with tempfile.TemporaryDirectory() as root:
            proc = tests.run_tau_subprocess(['target', 'list', '--format', 'json'],
                                            os.environ.get('__TAUCMDR_DB_BACKEND__'), root, root)
        self.assertSucceeded(proc)
        self.assertEqual(json.loads(proc.stdout), {'project': []})

    @tests.skipIf(os.geteuid() == 0, "File permissions don't stop root from reading")
    def test_json_unreadable_database(self):
        self.reset_project_storage()
        dbfile, = glob.glob(os.path.join('.tau', 'project.*'))
        os.chmod(dbfile, 0)
        try:
            with tempfile.TemporaryDirectory() as user:
                proc = tests.run_tau_subprocess(['target', 'list', '--format', 'json'],
                                                os.environ.get('__TAUCMDR_DB_BACKEND__'), os.getcwd(), user)
        finally:
            os.chmod(dbfile, 0o644)
        self.assertCleanExit(proc)
        self.assertNotEqual(proc.returncode, 0)
        self.assertEqual(proc.stdout, '')
        self.assertIn('Failed to access project database', ' '.join(proc.stderr.replace('[TAU]', ' ').split()))

    def test_damaged_database(self):
        self.reset_project_storage()
        dbfile, = glob.glob(os.path.join('.tau', 'project.*'))
        with open(dbfile, 'w', encoding='utf-8') as fout:
            fout.write('garbage\n')
        with tempfile.TemporaryDirectory() as user:
            proc = tests.run_tau_subprocess(['target', 'list', '--format', 'json'],
                                            os.environ.get('__TAUCMDR_DB_BACKEND__'), os.getcwd(), user)
        self.assertCleanExit(proc)
        self.assertNotEqual(proc.returncode, 0)
        self.assertEqual(proc.stdout, '')
        self.assertIn('is damaged', ' '.join(proc.stderr.replace('[TAU]', ' ').split()))
        with open(dbfile, encoding='utf-8') as fin:
            self.assertEqual(fin.read(), 'garbage\n')

    def test_json_long_compilers(self):
        self.reset_project_storage()
        stdout, _ = self.assertCommandReturnValue(0, LIST_COMMAND, ['--format', 'json'])
        record = json.loads(stdout)['project'][0]
        compiler = record[CC.keyword]
        self.assertEqual(set(compiler), {'path', 'family', 'role'})
        self.assertEqual(compiler['role'], CC.keyword)
        self.assertTrue(os.path.isabs(compiler['path']))

    def test_json_dashboard_keys(self):
        self.reset_project_storage()
        stdout, _ = self.assertCommandReturnValue(0, LIST_COMMAND, ['--format', 'json', '-d'])
        record = json.loads(stdout)['project'][0]
        self.assertEqual(list(record),
                         ['name', 'host_os', 'host_arch', 'host_compilers', 'mpi_compilers', 'shmem_compilers'])
        self.assertIsInstance(record['host_compilers'], str)

    def test_json_dashboard_without_mpi(self):
        """Unset compiler roles are represented as None in JSON and 'None' in text."""
        self.reset_project_storage()
        Target.controller(PROJECT_STORAGE).unset([MPI_CC.keyword], {'name': 'targ1'})
        stdout, _ = self.assertCommandReturnValue(0, LIST_COMMAND, ['--format', 'json', '-d'])
        self.assertIsNone(json.loads(stdout)['project'][0]['mpi_compilers'])
        stdout, _ = self.assertCommandReturnValue(0, LIST_COMMAND, ['--format', 'json'])
        self.assertIsNone(json.loads(stdout)['project'][0].get(MPI_CC.keyword))
        stdout, _ = self.assertCommandReturnValue(0, LIST_COMMAND, ['-d'])
        self.assertIn('None', stdout)
        column = next(col for col in DASHBOARD_COLUMNS if col.get('key') == 'mpi_compilers')
        self.assertIsNone(column['raw']({}))
        self.assertEqual(column['function']({}), 'None')
