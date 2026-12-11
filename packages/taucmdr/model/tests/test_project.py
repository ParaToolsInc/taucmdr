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

Functions used for unit tests of project.py.
"""

import os
from unittest import mock
from taucmdr import tests
from taucmdr.cf.storage.levels import PROJECT_STORAGE
from taucmdr.error import ProjectSelectionError
from taucmdr.mvc.controller import Controller
from taucmdr.model.experiment import Experiment
from taucmdr.model.project import Project
from taucmdr.model.application import Application
from taucmdr.model.measurement import Measurement
from taucmdr.model.target import Target
from taucmdr.model.tests import add_trial, experiment_in_unselected_project, same_named_experiment_in_new_project
from taucmdr.model.trial import Trial


class ProjectTest(tests.TestCase):
    """Unit tests for :py:class:`taucmdr.model.project.ProjectController`."""

    def test_unselect(self):
        self.reset_project_storage()
        proj_ctrl = Project.controller()
        self.assertEqual(proj_ctrl.selected()['name'], 'proj1')
        proj_ctrl.unselect()
        self.assertRaises(ProjectSelectionError, proj_ctrl.selected)
        self.assertNotIn('selected_project', proj_ctrl.storage)

    def _project_experiments(self, proj):
        # pylint: disable=unexpected-keyword-arg
        return [expr for expr in Experiment.controller().all(context=False) if expr['project'] == proj.eid]

    def test_delete_selected_project_deletes_experiments(self):
        self.reset_project_storage()
        proj_ctrl = Project.controller()
        proj_ctrl.create({'name': 'proj2'})
        proj1 = proj_ctrl.one({'name': 'proj1'})
        expr = proj1.experiment()
        add_trial(expr)
        expr_prefix = expr.prefix
        self.assertTrue(os.path.isdir(expr_prefix))
        proj_ctrl.delete({'name': 'proj1'})
        self.assertFalse(self._project_experiments(proj1))
        # pylint: disable=unexpected-keyword-arg
        self.assertFalse(Trial.controller(PROJECT_STORAGE).all(context=False))
        self.assertFalse(os.path.exists(expr_prefix))
        self.assertRaises(ProjectSelectionError, proj_ctrl.selected)
        self.assertNotIn('selected_project', proj_ctrl.storage)

    def test_delete_unselected_project_deletes_experiments(self):
        self.reset_project_storage()
        proj_ctrl = Project.controller()
        proj_ctrl.select(proj_ctrl.create({'name': 'proj2'}))
        proj1 = proj_ctrl.one({'name': 'proj1'})
        self.assertTrue(self._project_experiments(proj1))
        proj_ctrl.delete({'name': 'proj1'})
        self.assertFalse(self._project_experiments(proj1))
        self.assertEqual(proj_ctrl.selected()['name'], 'proj2')

    def test_delete_unselected_project_with_trials(self):
        expr = experiment_in_unselected_project(self)
        expr_prefix = expr.prefix
        self.assertTrue(os.path.isdir(expr_prefix))
        Project.controller().delete({'name': 'proj1'})
        # pylint: disable=unexpected-keyword-arg
        self.assertFalse(Trial.controller(PROJECT_STORAGE).all(context=False))
        self.assertFalse(os.path.exists(expr_prefix))

    def test_delete_keeps_other_projects_records(self):
        expr1, expr2 = same_named_experiment_in_new_project(self)
        expr2_prefix = expr2.prefix
        proj2 = Project.controller().one({'name': 'proj2'})
        Project.controller().delete({'name': 'proj1'})
        # pylint: disable=unexpected-keyword-arg
        self.assertIsNotNone(Experiment.controller().one(expr2.eid, context=False))
        self.assertTrue(Trial.controller(PROJECT_STORAGE).search({'experiment': expr2.eid}))
        self.assertTrue(os.path.isdir(expr2_prefix))
        for attr, model in ('target', Target), ('application', Application), ('measurement', Measurement):
            self.assertEqual(model.controller(PROJECT_STORAGE).one(expr1[attr])['projects'], [proj2.eid])

    def test_failed_delete_keeps_selection(self):
        self.reset_project_storage()
        proj_ctrl = Project.controller()
        with mock.patch.object(Controller, 'delete', side_effect=RuntimeError('delete failed')):
            self.assertRaises(RuntimeError, proj_ctrl.delete, {'name': 'proj1'})
        self.assertEqual(proj_ctrl.selected()['name'], 'proj1')
