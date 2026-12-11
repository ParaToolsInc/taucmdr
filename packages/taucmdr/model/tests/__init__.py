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
"""Unit tests for :py:mod:`taucmdr.model`."""

import os
from taucmdr.cf.storage.levels import PROJECT_STORAGE
from taucmdr.model.project import Project
from taucmdr.model.trial import Trial


def add_trial(expr, data_size=1):
    """Create a trial record of an experiment without running anything.

    Args:
        expr (Experiment): Experiment the trial belongs to.
        data_size (int): Size of the trial's data in bytes; an experiment whose trials have no data can be changed.

    Returns:
        Trial: The new trial.
    """
    return Trial.controller(PROJECT_STORAGE).create({'number': expr.next_trial_number(), 'experiment': expr.eid,
                                                     'command': 'a.out', 'cwd': os.getcwd(),
                                                     'data_size': data_size})


def experiment_in_unselected_project(testcase, data_size=1):
    """Give the selected project's experiment a trial, then select a new project.

    Args:
        testcase (TestCase): Test case whose project storage is reset.
        data_size (int): Size of the trial's data in bytes.

    Returns:
        Experiment: The experiment, which belongs to a project that is no longer selected.
    """
    testcase.reset_project_storage()
    proj_ctrl = Project.controller()
    expr = proj_ctrl.selected().experiment()
    add_trial(expr, data_size)
    proj_ctrl.select(proj_ctrl.create({'name': 'proj2'}))
    return expr
