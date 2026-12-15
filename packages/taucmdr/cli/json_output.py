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
"""JSON output for commands.

Commands that support ``--format json`` are required to write a single JSON document, and
nothing else, to stdout. Any non-JSON output that would normally be written to stdout is
instead redirected to stderr.
"""

import json
import os
import signal
import sys
from contextlib import contextmanager
from taucmdr import error, logger

FORMATS = ('text', 'json')


def add_format_flag(parser):
    """Add the ``--format`` option to an argument parser.

    Args:
        parser (argparse.ArgumentParser): Parser to add the option to.
    """
    parser.add_argument('--format',
                        help="output format: text or json",
                        metavar='<format>',
                        dest='format',
                        choices=FORMATS,
                        default='text')


_ACTIVE_EMIT = None


@contextmanager
def json_output():
    """Redirect stdout and console logging to stderr and provide a function to emit a JSON document.

    All exceptions other than :any:`SystemExit` raised in the context are reported on stderr, matching
    how :any:`taucmdr.error.excepthook` would report it. Nested contexts share the outermost context's
    redirection and handling.

    Yields:
        callable: ``emit(document, raw=False)`` writes `document` as JSON to the original stdout.
        With ``raw=True``, `document` is a string that already holds JSON and is written unchanged,
        ending with a newline.

    Raises:
        SystemExit: An exception was raised in the context, or the reader of stdout closed it early.
    """
    global _ACTIVE_EMIT  # pylint: disable=global-statement
    if _ACTIVE_EMIT is not None:
        yield _ACTIVE_EMIT
        return
    # pylint: disable=protected-access
    saved_stdout = sys.stdout
    handler = logger._STDOUT_HANDLER
    saved_stream = handler.stream
    sys.stdout = handler.stream = sys.stderr

    def emit(document, raw=False):
        text = document if raw else json.dumps(document, indent=2, allow_nan=False)
        try:
            saved_stdout.write(text if text.endswith('\n') else text + '\n')
            saved_stdout.flush()
        except BrokenPipeError:
            # Python flushes stdout again at exit, which would fail again if stdout were still the closed pipe.
            devnull = os.open(os.devnull, os.O_WRONLY)
            os.dup2(devnull, saved_stdout.fileno())
            os.close(devnull)
            # Shells report this status for a program killed by SIGPIPE.
            raise SystemExit(128 + signal.SIGPIPE) from None

    _ACTIVE_EMIT = emit
    try:
        yield emit
    except (SystemExit, GeneratorExit):
        raise
    except BaseException as err:  # pylint: disable=broad-exception-caught
        # Report now, while console logging is still written to stderr.
        # Once the streams are restored, the top-level excepthook would write the report to stdout.
        raise SystemExit(error.report_exception(type(err), err, err.__traceback__)) from err
    finally:
        _ACTIVE_EMIT = None
        sys.stdout = saved_stdout
        handler.stream = saved_stream
