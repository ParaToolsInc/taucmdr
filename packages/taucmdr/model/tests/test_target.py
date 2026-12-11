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
"""Unit tests for :py:mod:`taucmdr.model.target`."""

import os
import tempfile
from unittest import mock
from taucmdr import tests
from taucmdr.error import ConfigurationError, ImmutableRecordError
from taucmdr.cf.compiler.host import CC
from taucmdr.cf.compiler.mpi import MPI_CC
from taucmdr.cf.platforms import DARWIN, HOST_OS
from taucmdr.cf.storage.levels import PROJECT_STORAGE
from taucmdr.cli.commands.target.create import COMMAND as target_create_cmd
from taucmdr.cli.commands.target.list import COMMAND as target_list_cmd
from taucmdr.model import target
from taucmdr.model.compiler import Compiler
from taucmdr.model.target import Target
from taucmdr.model.experiment import Experiment
from taucmdr.model.project import Project
from taucmdr.model.tests import add_trial, experiment_in_unselected_project
from taucmdr.model.trial import Trial


class TargetTest(tests.TestCase):
    """Tests for :any:`taucmdr.model.target.Target`."""

    def _target_with(self, data):
        self.reset_project_storage()
        PROJECT_STORAGE.update(data, {'name': 'targ1'}, table_name=Target.name)
        return Target.controller(PROJECT_STORAGE).one({'name': 'targ1'})

    def test_delete_used_in_unselected_project(self):
        expr = experiment_in_unselected_project(self)
        name = expr.populate('target')['name']
        ctrl = Target.controller(PROJECT_STORAGE)
        with self.assertRaisesRegex(ImmutableRecordError, expr['name']):
            ctrl.delete({'name': name})
        self.assertTrue(ctrl.exists({'name': name}))

    def test_delete_used_in_unselected_project_without_data(self):
        """Deleting a target deletes the experiments that use it in other projects, and their trials."""
        expr = experiment_in_unselected_project(self, data_size=0)
        expr_prefix = expr.prefix
        Target.controller(PROJECT_STORAGE).delete({'name': expr.populate('target')['name']})
        # pylint: disable=unexpected-keyword-arg
        self.assertIsNone(Experiment.controller().one(expr.eid, context=False))
        self.assertFalse(Trial.controller(PROJECT_STORAGE).all(context=False))
        self.assertFalse(os.path.exists(expr_prefix))
        self.assertEqual(Project.selected()['name'], 'proj2')

    def test_delete_keeps_experiments_of_other_targets(self):
        self.reset_project_storage()
        self.assertCommandReturnValue(0, target_create_cmd, ['targ2'])
        expr1 = Project.selected().experiment()
        expr2 = Experiment.controller(PROJECT_STORAGE).create({
            'name': 'exp2', 'project': expr1['project'],
            'target': Target.controller(PROJECT_STORAGE).one({'name': 'targ2'}).eid,
            'application': expr1['application'], 'measurement': expr1['measurement']})
        add_trial(expr1, data_size=0)
        add_trial(expr2)
        Target.controller(PROJECT_STORAGE).delete({'name': 'targ1'})
        # pylint: disable=unexpected-keyword-arg
        self.assertIsNone(Experiment.controller().one(expr1.eid, context=False))
        self.assertIsNotNone(Experiment.controller().one(expr2.eid, context=False))
        self.assertTrue(Trial.controller(PROJECT_STORAGE).search({'experiment': expr2.eid}))

    def test_rename_used_by_experiment(self):
        self.reset_project_storage()
        expr = Project.selected().experiment()
        add_trial(expr)
        ctrl = Target.controller(PROJECT_STORAGE)
        with self.assertRaisesRegex(ImmutableRecordError, expr['name']):
            ctrl.update({'name': 'targ3'}, {'name': 'targ1'})
        self.assertTrue(ctrl.exists({'name': 'targ1'}))

    def test_edit_used_in_unselected_project(self):
        expr = experiment_in_unselected_project(self)
        with self.assertRaisesRegex(ImmutableRecordError, expr['name']):
            Target.controller(PROJECT_STORAGE).update({'name': 'renamed'}, expr['target'])

    @tests.skipUnlessHaveCompiler(MPI_CC)
    def test_unset_compiler_of_selected_target(self):
        """Unsetting a compiler of the selected target reports that a rebuild is required."""
        self.reset_project_storage()
        targ_ctrl = Target.controller(PROJECT_STORAGE)
        targ = targ_ctrl.one({'name': 'targ1'})
        self.assertTrue(targ.is_selected())
        old_path = targ.populate(MPI_CC.keyword)['path']
        targ_ctrl.pop_topic('rebuild_required')
        targ_ctrl.unset([MPI_CC.keyword], targ.eid)
        self.assertNotIn(MPI_CC.keyword, targ_ctrl.one({'name': 'targ1'}))
        self.assertEqual(targ_ctrl.pop_topic('rebuild_required'), [{MPI_CC.keyword: (old_path, None)}])

    def test_reconfigured_compiler_of_selected_target(self):
        """A compiler record with the same path but a different configuration reports that a rebuild is required."""
        self.reset_project_storage()
        targ_ctrl = Target.controller(PROJECT_STORAGE)
        targ = targ_ctrl.one({'name': 'targ1'})
        self.assertTrue(targ.is_selected())
        old_comp = targ.populate(CC.keyword)
        data = dict(old_comp, uid=old_comp['uid'] + '-reconfigured', compiler_flags=['-DRECONFIGURED'])
        new_comp = Compiler.controller(PROJECT_STORAGE).create(data)
        targ_ctrl.pop_topic('rebuild_required')
        targ_ctrl.update({CC.keyword: new_comp.eid}, targ.eid)
        self.assertEqual(targ_ctrl.pop_topic('rebuild_required'),
                         [{CC.keyword: (old_comp['path'], old_comp['path'])}])

    def test_unknown_host_arch(self):
        """A target saved with an architecture this version doesn't know gives a clear error."""
        targ = self._target_with({'host_arch': 'NoSuchArch'})
        self.assertCommandReturnValue(0, target_list_cmd, [])
        with self.assertRaisesRegex(ConfigurationError, 'NoSuchArch'):
            targ.architecture()

    def test_unknown_host_os(self):
        """A target saved with an operating system this version doesn't know gives a clear error."""
        targ = self._target_with({'host_os': 'NoSuchOS'})
        self.assertCommandReturnValue(0, target_list_cmd, [])
        with self.assertRaisesRegex(ConfigurationError, 'NoSuchOS'):
            targ.operating_system()

    def test_legacy_ompt_source(self):
        """A target stored with a removed OMPT download variant still loads and lists."""
        self.reset_project_storage()
        PROJECT_STORAGE.update({'ompt_source': 'download-tr6'}, {'name': 'targ1'}, table_name=Target.name)
        stored = PROJECT_STORAGE.get({'name': 'targ1'}, table_name=Target.name)
        self.assertEqual(stored['ompt_source'], 'download-tr6')
        targ = Target.controller(PROJECT_STORAGE).one({'name': 'targ1'})
        self.assertEqual(targ.sources()['ompt'], 'download')
        self.assertCommandReturnValue(0, target_list_cmd, [])

    def test_tau_source_override_missing(self):
        """An override_tau_source file with a missing directory produces a warning."""
        system_prefix = tempfile.mkdtemp(dir=os.getcwd())
        missing = os.path.join(system_prefix, 'no-such-tau')
        with open(os.path.join(system_prefix, 'override_tau_source'), 'w', encoding='utf-8') as fout:
            fout.write(missing)
        with mock.patch.object(target, 'SYSTEM_STORAGE', mock.Mock(prefix=system_prefix)), \
                self.assertLogs('taucmdr.model.target', 'WARNING') as logs:
            self.assertEqual(target.tau_source_default(), 'download')
        self.assertIn(missing, logs.output[0])

    def test_pdt_default(self):
        self.assertEqual(Target.attributes['pdt_source']['default'], None if HOST_OS is DARWIN else 'download')


class DarwinTargetTest(tests.DarwinTestCase):
    """Tests for targets on macOS."""

    def test_pdt_default(self):
        self.assertEqual(self.python("from taucmdr.model.target import Target\n"
                                     "print(Target.attributes['pdt_source']['default'])"), 'None')

    def test_pdt_refused(self):
        self.assertSucceeded(self.tau('initialize', '--bare'))
        proc = self.tau('target', 'create', 'targ1', '--pdt', 'download')
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn('pdt', (proc.stdout + proc.stderr).lower())

    def test_target_without_pdt(self):
        self.assertSucceeded(self.tau('initialize', '--bare'))
        self.assertSucceeded(self.tau('target', 'create', 'targ1'))
