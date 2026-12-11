#
# Copyright (c) 2015-2026, ParaTools, Inc.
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
"""``target list`` subcommand."""

from taucmdr.cf.compiler.host import CC
from taucmdr.cf.compiler.mpi import MPI_CC
from taucmdr.cf.compiler.shmem import SHMEM_CC
from taucmdr.cli.cli_view import ListCommand
from taucmdr.model.target import Target
from taucmdr.model.compiler import Compiler


def _family(role_keyword, fallback):
    def function(data):
        return data.get(role_keyword, {'family': fallback})['family']
    return function


def _raw_family(role_keyword):
    def raw(data):
        compiler = data.get(role_keyword)
        return compiler['family'] if compiler else None
    return raw


DASHBOARD_COLUMNS = [{'header': 'Name', 'value': 'name', 'align': 'r'},
                     {'header': 'Host OS', 'value': 'host_os'},
                     {'header': 'Host Arch', 'value': 'host_arch'},
                     {'header': 'Host Compilers', 'key': 'host_compilers',
                      'function': lambda data: data[CC.keyword]['family']},
                     {'header': 'MPI Compilers', 'key': 'mpi_compilers',
                      'function': _family(MPI_CC.keyword, 'None'), 'raw': _raw_family(MPI_CC.keyword)},
                     {'header': 'SHMEM Compilers', 'key': 'shmem_compilers',
                      'function': _family(SHMEM_CC.keyword, 'None'), 'raw': _raw_family(SHMEM_CC.keyword)}]

class TargetListCommand(ListCommand):

    def json_value(self, key, val):
        if self.model.attributes[key].get('model') is Compiler:
            if val is None:
                return None
            return {'path': val['path'], 'family': val['family'], 'role': val['role']}
        return super().json_value(key, val)

    def _format_long_item(self, key, val):
        fmt_key, fmt_val, flags, description = super()._format_long_item(key, val)
        attrs = self.model.attributes[key]
        if attrs.get('model') is Compiler:
            fmt_val = '{} ({})'.format(val['path'], val['family'])
        return fmt_key, fmt_val, flags, description


COMMAND = TargetListCommand(Target, __name__, dashboard_columns=DASHBOARD_COLUMNS)
