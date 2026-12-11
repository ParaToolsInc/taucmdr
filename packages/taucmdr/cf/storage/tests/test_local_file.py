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
"""Unit tests for :py:mod:`taucmdr.cf.storage.local_file`."""

import os
import uuid
import warnings
import taucmdr
from taucmdr import tests
from taucmdr.cf.storage import StorageError
from taucmdr.cf.storage.local_file import LocalFileStorage


class LocalFileTest(tests.TestCase):
    """Tests for :py:mod:`taucmdr.cf.storage.local_file`."""

    def test_vendored_tinydb(self):
        """TAU Commander uses its vendored TinyDB and never imports a top-level ``tinydb``."""
        # Import TAU Commander the way the `tau` command does.
        code = ("import sys\n"
                "import taucmdr.cli.commands.__main__\n"
                "from taucmdr.cf.storage import local_file\n"
                "print(local_file.tinydb.__name__)\n"
                "print('tinydb' in sys.modules)\n")
        proc = tests.run_python_subprocess(['-c', code], isolated=False)
        self.assertSucceeded(proc)
        self.assertEqual(proc.stdout.split()[-2:], ['taucmdr._vendor.tinydb', 'False'])

    def test_vendored_code_compiles(self):
        """The vendored packages compile without warnings."""
        vendor_dir = os.path.join(os.path.dirname(os.path.abspath(taucmdr.__file__)), '_vendor')
        for dirpath, _, filenames in os.walk(vendor_dir):
            for filename in filenames:
                if filename.endswith('.py'):
                    path = os.path.join(dirpath, filename)
                    with open(path, encoding='utf-8') as fin, warnings.catch_warnings():
                        warnings.simplefilter('error')
                        compile(fin.read(), path, 'exec')

    def test_disconnect_empty_database(self):
        """An empty database is closed on disconnect and is reopened on subsequent reconnection."""
        name = uuid.uuid4().hex[-8:]
        storage = LocalFileStorage(name, tests.get_test_workdir())
        storage.connect_database()
        self.assertEqual(len(storage), 0)
        storage.disconnect_database()
        os.remove(storage.dbfile)
        storage['key'] = 'value'
        storage.disconnect_database()
        self.assertEqual(LocalFileStorage(name, tests.get_test_workdir())['key'], 'value')

    def _storage_with_file(self, content):
        storage = LocalFileStorage(uuid.uuid4().hex[-8:], tests.get_test_workdir())
        with open(storage.dbfile, 'w', encoding='utf-8') as fout:
            fout.write(content)
        return storage

    def test_empty_file(self):
        """An empty database file holds no records."""
        storage = self._storage_with_file('')
        self.assertEqual(len(storage), 0)
        storage.disconnect_database()

    def test_damaged_database(self):
        """A database file that isn't valid JSON is reported, not read as empty or overwritten."""
        for content in 'garbage\n', '{"_default": {', '[1, 2]':
            with self.subTest(content=content):
                storage = self._storage_with_file(content)
                with self.assertRaises(StorageError) as context:
                    len(storage)
                self.assertIn('is damaged', context.exception.value)
                with self.assertRaises(StorageError) as context:
                    storage['key'] = 'value'
                self.assertIn('is damaged', context.exception.value)
                storage.disconnect_database()
                with open(storage.dbfile, encoding='utf-8') as fin:
                    self.assertEqual(fin.read(), content)
