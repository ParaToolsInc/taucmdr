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

Functions used for unit tests of trial.py.
"""

import os
import warnings
from datetime import datetime, timedelta, timezone
from taucmdr import tests
from taucmdr.cf.storage.levels import PROJECT_STORAGE
from taucmdr.model.tests import same_named_experiment_in_new_project
from taucmdr.model.trial import Trial, TrialController

class TrialTest(tests.TestCase):
    """Tests for :any:`taucmdr.model.trial.Trial`."""

    def test_delete_keeps_same_number_in_other_experiment(self):
        expr1, expr2 = same_named_experiment_in_new_project(self)
        ctrl = Trial.controller(PROJECT_STORAGE)
        other = ctrl.one({'experiment': expr2.eid, 'number': 0})
        other_prefix = other.prefix
        ctrl.delete({'experiment': expr1.eid, 'number': 0})
        self.assertIsNone(ctrl.one({'experiment': expr1.eid, 'number': 0}))
        self.assertIsNotNone(ctrl.one(other.eid))
        self.assertTrue(os.path.isdir(other_prefix))


class TrialControllerTest(tests.TestCase):
    """Tests for :any:`TrialController`."""

    def test_mark_time(self):
        """Trial timestamps are naive UTC times, as stored trial records have them."""
        with warnings.catch_warnings():
            warnings.simplefilter('error', DeprecationWarning)
            timestamp = TrialController._mark_time('BEGIN', {'name': 'expr1'})
        parsed = datetime.fromisoformat(timestamp)
        self.assertIsNone(parsed.tzinfo)
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        self.assertLess(abs(now - parsed), timedelta(minutes=1))
