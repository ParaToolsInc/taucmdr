#
# Copyright (c) 2026, ParaTools, Inc.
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
"""Tests for :any:`target.metrics`."""

import json
from taucmdr import tests
from taucmdr.cli.commands.target.metrics import COMMAND as METRICS_COMMAND


class MetricsTest(tests.TestCase):
    """Tests for :any:`target.metrics`."""

    def test_json_tau_metrics(self):
        self.reset_project_storage()
        stdout, _ = self.assertCommandReturnValue(0, METRICS_COMMAND, ['targ1', '--systems', 'TAU', '--format', 'json'])
        data = json.loads(stdout)
        self.assertEqual(list(data), ['TAU'])
        self.assertTrue(data['TAU']['TIME'].startswith('Alias for GET_TIME_OF_DAY'))
        self.assertNotIn('\x1b', stdout)

    def test_json_unknown_target(self):
        self.reset_project_storage()
        stdout, stderr = self.assertNotCommandReturnValue(
            0, METRICS_COMMAND, ['nosuchtarget', '--systems', 'TAU', '--format', 'json'])
        self.assertFalse(stdout)
        self.assertIn("nosuchtarget", stderr)

    def test_text_unchanged(self):
        self.reset_project_storage()
        stdout, _ = self.assertCommandReturnValue(0, METRICS_COMMAND, ['targ1', '--systems', 'TAU'])
        self.assertIn('TAU Metrics on Target', stdout)

    def test_json_without_project_storage(self):
        self.assertJsonFailsOutsideProject(['target', 'metrics', 'targ1', '--format', 'json'],
                                           'Project directory not found')
