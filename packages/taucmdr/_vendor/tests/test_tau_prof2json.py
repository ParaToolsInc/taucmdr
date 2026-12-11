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
"""Tests for the vendored ``tau_prof2json`` converter."""

import contextlib
import json
import os
import tempfile
from io import StringIO
from taucmdr import tests
from taucmdr._vendor import tau_prof2json


def _write_profile(directory, name='profile.0.0.0', executable=None, start=None, end=None, metric=None):
    attributes = []
    for key, value in (('Executable', executable), ('Starting Timestamp', start),
                       ('Ending Timestamp', end), ('Metric Name', metric)):
        if value is not None:
            attributes.append(f'<attribute><name>{key}</name><value>{value}</value></attribute>')
    os.makedirs(directory, exist_ok=True)
    with open(os.path.join(directory, name), 'w', encoding='utf-8') as fout:
        fout.write('1 templated_functions_MULTI_TIME\n'
                   f'# Name Calls Subrs Excl Incl ProfileCalls # <metadata>{"".join(attributes)}</metadata>\n'
                   '"main" 1 0 10 10 0 GROUP="TAU_USER"\n'
                   '0 aggregates\n')


class TauProf2JsonTest(tests.TestCase):
    """Tests for :any:`tau_prof2json.main`."""

    def setUp(self):
        super().setUp()
        self.workdir = tempfile.mkdtemp(dir=tests.get_test_workdir())

    def convert(self, *indirs, options=()):
        """Convert `indirs`, relative to the work directory, and return the decoded output."""
        with contextlib.chdir(self.workdir), contextlib.redirect_stdout(StringIO()) as out:
            tau_prof2json.main([*options, '--', *indirs])
        return json.loads(out.getvalue())

    def path(self, *parts):
        return os.path.join(self.workdir, *parts)

    def components(self, data):
        return data['Workflow metadata']['Workflow Component']

    def test_negative_node(self):
        """TAU writes node -1 when MPI (or similar) was never initialized."""
        _write_profile(self.path('run'), 'profile.-1.0.0')
        data = self.convert('run')
        self.assertEqual([prof['Filename'] for prof in data['run']['Profiles']], ['profile.-1.0.0'])
        self.assertEqual(data['run']['Timers'][0]['process index'], -1)

    def test_negative_node_with_other_nodes(self):
        _write_profile(self.path('run'), 'profile.-1.0.0')
        _write_profile(self.path('run'), 'profile.0.0.0')
        data = self.convert('run')
        self.assertEqual([prof['Filename'] for prof in data['run']['Profiles']],
                         ['profile.-1.0.0', 'profile.0.0.0'])

    def test_same_basename_without_executable(self):
        """Directories with the same basename stay separate when the profiles don't record the executable."""
        _write_profile(self.path('run'), start=100, end=110)
        _write_profile(self.path('other', 'run'), start=200, end=230)
        components = self.components(self.convert('run', 'other/run'))
        self.assertEqual([(comp['name'], comp['start-timestamp'], comp['total_time']) for comp in components],
                         [('run', '100', 10), ('other/run', '200', 30)])

    def test_directory_named_like_executable(self):
        _write_profile(self.path('run1'), executable='run2', start=100, end=110)
        _write_profile(self.path('run2'), executable='run2', start=200, end=230)
        components = self.components(self.convert('run1', 'run2'))
        self.assertEqual([(comp['start-timestamp'], comp['total_time']) for comp in components],
                         [('100', 10), ('200', 30)])

    def test_same_executable_component_ids(self):
        _write_profile(self.path('a'), executable='/bin/app')
        _write_profile(self.path('b'), executable='/bin/app')
        components = self.components(self.convert('a', 'b'))
        self.assertEqual(len(components), 2)
        self.assertNotEqual(components[0]['id'], components[1]['id'])
        self.assertEqual(components[0]['application-id'], components[1]['application-id'])

    def test_workflow_file_component(self):
        """A component in the workflow file is filled in from the directory it names."""
        workflow = {'Workflow Component': [{'id': 7, 'name': 'run', 'location-id': 1, 'application-id': 1}]}
        with open(self.path('workflow.json'), 'w', encoding='utf-8') as fout:
            json.dump(workflow, fout)
        _write_profile(self.path('a', 'run'), executable='/bin/app', start=100, end=110)
        _write_profile(self.path('b', 'run'), executable='/bin/app', start=200, end=230)
        components = self.components(self.convert('a/run', 'b/run', options=['-w', 'workflow.json']))
        self.assertEqual([(comp['name'], comp['start-timestamp']) for comp in components],
                         [('run', '100'), ('/bin/app', '200')])
        self.assertEqual(components[0]['id'], 7)
        self.assertNotEqual(components[1]['id'], 7)

    def test_reserved_directory_name(self):
        _write_profile(self.path('Workflow metadata'))
        with self.assertRaisesRegex(ValueError, r'\./Workflow metadata'):
            self.convert('Workflow metadata')
        data = self.convert('./Workflow metadata')
        self.assertEqual(data['Workflow metadata']['profile-json-version'], '1.0')
        self.assertIn('Timers', data['./Workflow metadata'])

    def test_missing_end_timestamp(self):
        """A profile without an end timestamp, and no time metric to estimate one from, has no end."""
        _write_profile(self.path('timed'), start=100, end=110)
        _write_profile(self.path('cycles'), start=200, metric='PAPI_TOT_CYC')
        data = self.convert('timed', 'cycles')
        workflow = data['Workflow metadata']
        self.assertEqual(workflow['Workflow Instance']['execution_time'], 10)
        cycles = self.components(data)[1]
        self.assertEqual(cycles['start-timestamp'], '200')
        self.assertNotIn('end-timestamp', cycles)
        self.assertNotIn('end-timestamp', workflow['Application-instance'][1])
