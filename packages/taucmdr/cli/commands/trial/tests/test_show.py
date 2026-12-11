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

import glob
import os
import shutil
from unittest import mock
from taucmdr import tests
from taucmdr.cli.commands.trial import show, create
from taucmdr.cf.compiler.host import CC
from taucmdr.cf.software.tau_installation import TauInstallation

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
