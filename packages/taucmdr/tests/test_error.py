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

Functions used for unit tests of error.py.
"""

from taucmdr import HELP_CONTACT, tests
from taucmdr.error import UnsupportedFeatureError


class ErrorTest(tests.TestCase):
    """Unit tests for :py:mod:`taucmdr.error`."""

    def test_unsupported_feature(self):
        """An unsupported feature is reported without a backtrace or a request for a bug report."""
        err = UnsupportedFeatureError("Frobnicating is not supported.", "Try something else.")
        self.assertEqual(str(err), "Frobnicating is not supported.")
        self.assertEqual(err.message, "Frobnicating is not supported.\n"
                                      "\n"
                                      "Hint: Try something else.\n"
                                      "Please contact %s for assistance." % HELP_CONTACT)
        self.assertEqual(UnsupportedFeatureError("Frobnicating is not supported.").message,
                         "Frobnicating is not supported.\n"
                         "\n"
                         "Please contact %s for assistance." % HELP_CONTACT)
