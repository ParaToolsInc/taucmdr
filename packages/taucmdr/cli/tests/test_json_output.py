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
"""Test functions.

Functions used for unit tests of json_output.py.
"""

import json
import os
import sys
from io import StringIO
from taucmdr import EXIT_FAILURE, EXIT_WARNING, logger, tests
from taucmdr.cli import arguments
from taucmdr.cli.json_output import add_format_flag, json_output
from taucmdr.error import ConfigurationError


class JsonOutputTest(tests.TestCase):
    """Tests for the JSON output context and the --format option."""

    # pylint: disable=protected-access

    def _run(self, body):
        """Run `body(emit)` inside json_output with swapped streams and return (stdout, stderr)."""
        stdout = StringIO()
        stderr = StringIO()
        orig_stdout = sys.stdout
        orig_stderr = sys.stderr
        orig_stream = logger._STDOUT_HANDLER.stream
        try:
            sys.stdout = stdout
            sys.stderr = stderr
            logger._STDOUT_HANDLER.stream = stdout
            with json_output() as emit:
                body(emit)
        finally:
            sys.stdout = orig_stdout
            sys.stderr = orig_stderr
            logger._STDOUT_HANDLER.stream = orig_stream
        return stdout.getvalue(), stderr.getvalue()

    def test_emit_writes_document(self):
        out, err = self._run(lambda emit: emit({'a': [1, True, None]}))
        self.assertEqual(json.loads(out), {'a': [1, True, None]})
        self.assertEqual(err, '')

    def test_emit_raw(self):
        out, err = self._run(lambda emit: emit('{"a": 1}', raw=True))
        self.assertEqual(out, '{"a": 1}\n')
        self.assertEqual(err, '')

    def test_print_written_to_stderr(self):
        def body(emit):
            print('noise')
            emit([])
        out, err = self._run(body)
        self.assertEqual(json.loads(out), [])
        self.assertIn('noise', err)

    def test_logging_written_to_stderr(self):
        def body(emit):
            logger.get_logger('x').warning('careful')
            emit({})
        out, err = self._run(body)
        self.assertEqual(json.loads(out), {})
        self.assertIn('careful', err)

    def _run_failing(self, exc):
        """Raise `exc` inside json_output and return (exit code, stdout, stderr, restored)."""
        stdout = StringIO()
        stderr = StringIO()
        orig_stdout = sys.stdout
        orig_stderr = sys.stderr
        orig_stream = logger._STDOUT_HANDLER.stream
        try:
            sys.stdout = stdout
            sys.stderr = stderr
            logger._STDOUT_HANDLER.stream = stdout
            with self.assertRaises(SystemExit) as ctx:
                with json_output():
                    raise exc
            restored = sys.stdout is stdout and logger._STDOUT_HANDLER.stream is stdout
        finally:
            sys.stdout = orig_stdout
            sys.stderr = orig_stderr
            logger._STDOUT_HANDLER.stream = orig_stream
        return ctx.exception.code, stdout.getvalue(), stderr.getvalue(), restored

    def test_streams_restored_after_error(self):
        code, out, err, restored = self._run_failing(ValueError('boom'))
        self.assertNotEqual(code, 0)
        self.assertEqual(out, '')
        self.assertIn('boom', err)
        self.assertTrue(restored)

    def test_configuration_error_reported_on_stderr(self):
        code, out, err, restored = self._run_failing(ConfigurationError('bad thing'))
        self.assertEqual(code, EXIT_FAILURE)
        self.assertEqual(out, '')
        self.assertIn('bad thing', err)
        self.assertTrue(restored)

    def test_unexpected_error_reported_on_stderr(self):
        code, out, err, restored = self._run_failing(RuntimeError('surprise'))
        self.assertEqual(code, EXIT_FAILURE)
        self.assertEqual(out, '')
        self.assertIn('surprise', err)
        self.assertIn('This is a bug in TAU Commander', err)
        self.assertTrue(restored)

    def test_keyboard_interrupt(self):
        code, out, err, restored = self._run_failing(KeyboardInterrupt())
        self.assertEqual(code, EXIT_WARNING)
        self.assertEqual(out, '')
        self.assertIn('Received keyboard interrupt', err)
        self.assertTrue(restored)

    def test_system_exit_passes_through(self):
        code, out, err, restored = self._run_failing(SystemExit(2))
        self.assertEqual(code, 2)
        self.assertEqual(out, '')
        self.assertEqual(err, '')
        self.assertTrue(restored)

    def test_nested_emit_writes_to_stdout(self):
        def body(_):
            with json_output() as inner_emit:
                print('noise')
                inner_emit({'inner': True})
            print('more noise')
        out, err = self._run(body)
        self.assertEqual(json.loads(out), {'inner': True})
        self.assertIn('noise', err)
        self.assertIn('more noise', err)

    def test_closed_pipe_exits_quietly(self):
        read_fd, write_fd = os.pipe()
        os.close(read_fd)
        stderr = StringIO()
        orig_stdout = sys.stdout
        orig_stderr = sys.stderr
        try:
            # Closing `pipe` flushes it again, as Python does to stdout at exit.
            with open(write_fd, 'w', encoding='utf-8') as pipe:
                sys.stdout = pipe
                sys.stderr = stderr
                with self.assertRaises(SystemExit) as ctx:
                    with json_output() as emit:
                        emit({'a': 1})
        finally:
            sys.stdout = orig_stdout
            sys.stderr = orig_stderr
        self.assertEqual(ctx.exception.code, 141)
        self.assertEqual(stderr.getvalue(), '')

    def test_format_flag(self):
        parser = arguments.get_parser(prog='x', usage='x')
        add_format_flag(parser)
        self.assertEqual(parser.parse_args([]).format, 'text')
        self.assertEqual(parser.parse_args(['--format', 'json']).format, 'json')
        with self.assertRaises(SystemExit):
            with StringIO() as err:
                orig = sys.stderr
                sys.stderr = err
                try:
                    parser.parse_args(['--format', 'yaml'])
                finally:
                    sys.stderr = orig
