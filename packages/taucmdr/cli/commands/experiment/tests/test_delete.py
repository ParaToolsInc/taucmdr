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

Functions used for unit tests of delete.py.
"""


import os
from taucmdr import tests
from taucmdr.cf.storage.levels import PROJECT_STORAGE
from taucmdr.cli.commands.experiment.create import COMMAND as create_cmd
from taucmdr.cli.commands.experiment.delete import COMMAND as delete_cmd
from taucmdr.error import ExperimentSelectionError
from taucmdr.model.experiment import Experiment
from taucmdr.model.project import Project
from taucmdr.model.tests import add_trial
from taucmdr.model.trial import Trial


class DeleteTest(tests.TestCase):
    """Tests for :any:`experiment.delete`."""

    def test_delete(self):
        self.reset_project_storage()
        self.assertCommandReturnValue(0, create_cmd, ['exp2', '--target', 'targ1', '--application', 'app1',
                                                      '--measurement', 'profile'])
        stdout, stderr = self.assertCommandReturnValue(0, delete_cmd, ['exp2'])
        self.assertIn("Deleted experiment 'exp2'", stdout)
        self.assertFalse(stderr)
        self.assertIsNone(Experiment.controller().one({'name': 'exp2'}))

    def test_delete_selected_with_trials(self):
        self.reset_project_storage()
        expr = Project.selected().experiment()
        add_trial(expr)
        expr_prefix = expr.prefix
        self.assertTrue(os.path.isdir(expr_prefix))
        self.assertCommandReturnValue(0, delete_cmd, [expr['name']])
        self.assertIsNone(Experiment.controller().one(expr.eid))
        # pylint: disable=unexpected-keyword-arg
        self.assertFalse(Trial.controller(PROJECT_STORAGE).all(context=False))
        self.assertFalse(os.path.exists(expr_prefix))
        self.assertRaises(ExperimentSelectionError, Project.selected().experiment)

    def test_wrongname(self):
        self.reset_project_storage()
        stdout, stderr = self.assertNotCommandReturnValue(0, delete_cmd, ['exp2'])
        self.assertFalse(stdout)
        self.assertIn("No project-level experiment with name='exp2'", stderr)
