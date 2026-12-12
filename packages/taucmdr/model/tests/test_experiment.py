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

Functions used for unit tests of experiment.py.
"""


import os
from taucmdr import tests
from taucmdr.cf.storage.levels import PROJECT_STORAGE
from taucmdr.model.experiment import Experiment
from taucmdr.model.measurement import Measurement
from taucmdr.model.project import Project
from taucmdr.model.tests import add_trial, same_named_experiment_in_new_project
from taucmdr.model.trial import Trial


class ExperimentTest(tests.TestCase):
    """Unit tests for :py:class:`taucmdr.model.experiment.Experiment`."""

    def test_rebuild_required(self):
        self.reset_project_storage()
        expr_ctrl = Experiment.controller()
        expr_ctrl.pop_topic('rebuild_required')
        expr_ctrl.push_to_topic('rebuild_required', {'MPI_CC': ('/usr/bin/mpicc', None)})
        expr_ctrl.push_to_topic('rebuild_required', {'CC': (None, '/usr/bin/gcc')})
        expr_ctrl.push_to_topic('rebuild_required', {'metrics': (['TIME'], ['TIME', 'PAPI_TOT_CYC'])})
        expr_ctrl.push_to_topic('rebuild_required', {'CXX': ('/usr/bin/g++', '/usr/bin/g++')})
        self.assertEqual(Experiment.rebuild_required(),
                         "Application rebuild required:\n"
                         "  - MPI_CC is now unset\n"
                         "  - CC is now set to '/usr/bin/gcc'\n"
                         "  - metrics changed from [TIME] to [TIME, PAPI_TOT_CYC]\n"
                         "  - CXX '/usr/bin/g++' was reconfigured")
        self.assertEqual(Experiment.rebuild_required(), '')

    def test_delete_keeps_same_name_in_other_project(self):
        expr1, expr2 = same_named_experiment_in_new_project(self)
        expr2_prefix = expr2.prefix
        ctrl = Experiment.controller(PROJECT_STORAGE)
        ctrl.delete(expr1.eid)
        # pylint: disable=unexpected-keyword-arg
        self.assertIsNone(ctrl.one(expr1.eid, context=False))
        self.assertIsNotNone(ctrl.one(expr2.eid, context=False))
        self.assertTrue(Trial.controller(PROJECT_STORAGE).search({'experiment': expr2.eid}))
        self.assertTrue(os.path.isdir(expr2_prefix))

    def test_delete_ignores_stale_trial_ids(self):
        self.reset_project_storage()
        expr1 = Project.selected().experiment()
        ctrl = Experiment.controller(PROJECT_STORAGE)
        expr2 = ctrl.create({'name': 'exp2', 'project': expr1['project'], 'target': expr1['target'],
                             'application': expr1['application'],
                             'measurement': Measurement.controller(PROJECT_STORAGE).one({'name': 'profile'}).eid})
        trial = add_trial(expr2)
        # Older versions could leave a deleted trial's ID in an experiment's trial list, and a new trial may reuse it.
        PROJECT_STORAGE.update({'trials': [trial.eid]}, expr1.eid, table_name=Experiment.name)
        ctrl.delete(expr1.eid)
        self.assertIsNotNone(Trial.controller(PROJECT_STORAGE).one(trial.eid))
