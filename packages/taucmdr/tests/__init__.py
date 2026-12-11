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
"""Unit test initializations and utility functions."""

import os
import sys
import glob
import shutil
import atexit
import subprocess
import tempfile
import time
import unittest
from unittest import skipIf, skipUnless
from taucmdr.util import cleanup_dtemp, get_command_output, rmtree, tmpfs_prefix
from io import StringIO
from taucmdr import logger
from taucmdr.error import ConfigurationError, InternalError
from taucmdr.cf.compiler import InstalledCompiler
from taucmdr.cf.storage.levels import PROJECT_STORAGE, USER_STORAGE, SYSTEM_STORAGE
from taucmdr.cf.storage import StorageError

_DIR_STACK = []
_CWD_STACK = []
_NOT_IMPLEMENTED = []

REPO_DIR = os.environ.get('__TAUCMDR_REPO_DIR__') or \
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
"""str: Absolute path to the TAU Commander source checkout.

It comes from the environment variable ``__TAUCMDR_REPO_DIR__``, which ``scripts/run_tests.py`` defines.
Without it, this is the checkout containing this file.
"""

RESULTS_DIR = os.environ.get('__TAUCMDR_TEST_RESULTS_DIR__') or os.path.join(REPO_DIR, 'build', 'test-results')
"""str: Directory for JUnit XML and timings.

It comes from the environment variable ``__TAUCMDR_TEST_RESULTS_DIR__``, which ``scripts/run_tests.py`` defines.
"""

TIMING_FILE = os.path.join(RESULTS_DIR, 'test-timings.csv')
"""str: CSV file to which each test appends its run time."""

LOGGER = logger.get_logger(__name__)


def _report_cleanup_error(_, path, exc):
    sys.stderr.write(f"\nERROR: Failed to clean up testing directory {path}: {exc}\n")


def _destroy_test_workdir(path):
    try:
        cleanup_dtemp(path)
    except OSError:
        if os.path.isdir(path.name):
            rmtree(path.name, onexc=_report_cleanup_error)


def push_test_workdir():
    """Create a new working directory for a unit test.

    Sets the current working directory and :any:`tempfile.tempdir` to the newly created test directory.

    Directories created via this method are tracked.  If any of them exist when the program exits then
    an error message is shown for each.
    """
    path = tmpfs_prefix()
    try:
        test_src = os.path.join(REPO_DIR, '.testfiles', 'foo_launcher')
        test_dst = os.path.join(path.name, 'foo_launcher')
        shutil.copy(test_src, test_dst)
        get_command_output(os.path.join(path.name, 'foo_launcher'))
    except OSError:
        cleanup_dtemp(path)
        path = tempfile.TemporaryDirectory(dir=os.getcwd())
    _DIR_STACK.append(path)
    _CWD_STACK.append(os.getcwd())
    os.chdir(path.name)
    LOGGER.debug(f"Testing in {path.name}")


def pop_test_workdir():
    """Recursively deletes the most recently created unit test working directory.

    Restores the current working directory and :any:`tempfile.tempdir` to their values before
    :any:`push_test_workdir` was called.
    """
    os.chdir(_CWD_STACK.pop())
    _destroy_test_workdir(_DIR_STACK.pop())


def get_test_workdir():
    """Return the current unit test's working directory."""
    return _DIR_STACK[0].name


def cleanup():
    """Checks that any files or directories created during testing have been removed."""
    if _DIR_STACK:
        for path in _DIR_STACK:
            sys.stderr.write("\nWARNING: Test directory '%s' still exists, attempting to clean now...\n" % path.name)
            _destroy_test_workdir(path)


atexit.register(cleanup)


def run_python_subprocess(args, env=None, cwd=None, isolated=True):
    """Run this Python interpreter in a new process.

    Args:
        args (list): Arguments to the interpreter.
        env (dict): Changes to the environment.  A value of None unsets the variable.
        cwd (str): Working directory of the new process.
        isolated (bool): If True, run in isolated mode (``-I``), as the ``tau`` launcher does.  Otherwise
                         ``PYTHONPATH`` is set to this interpreter's ``sys.path``, so the new process imports
                         the same :py:mod:`taucmdr`.

    Returns:
        subprocess.CompletedProcess: The finished process, with text output captured.
    """
    child_env = dict(os.environ, PYTHONPATH=os.pathsep.join(sys.path))
    for key, value in (env or {}).items():
        if value is None:
            child_env.pop(key, None)
        else:
            child_env[key] = value
    cmd = [sys.executable, '-I', *args] if isolated else [sys.executable, *args]
    return subprocess.run(cmd, env=child_env, cwd=cwd, capture_output=True, text=True, check=False)


def storage_env(backend, user_prefix, system_prefix=None):
    """Return environment changes that give a new TAU Commander process the given storage.

    Args:
        backend (str): Value for ``__TAUCMDR_DB_BACKEND__``, or None to leave it unset.
        user_prefix (str): User-level storage prefix. ``HOME`` is set to it too, so nothing reaches the real one.
        system_prefix (str): System-level storage prefix, or None for no system level.

    Returns:
        dict: Changes for :any:`run_python_subprocess`'s `env`.
    """
    return {'__TAUCMDR_USER_PREFIX__': user_prefix,
            'HOME': user_prefix,
            'TAUCMDR_SYSTEM_PREFIX': system_prefix,
            '__TAUCMDR_SYSTEM_PREFIX__': system_prefix,
            '__TAUCMDR_DB_BACKEND__': backend}


def run_tau_subprocess(args, backend, cwd, user_prefix, system_prefix=None, env=None):
    """Run ``tau`` in a new process with the given storage.

    Args:
        args (list): Arguments to ``tau``.
        backend (str): Value for ``__TAUCMDR_DB_BACKEND__``, or None to leave it unset.
        cwd (str): Working directory of the new process.
        user_prefix (str): User-level storage prefix.
        system_prefix (str): System-level storage prefix, or None for no system level.
        env (dict): Further changes to the environment, as for :any:`run_python_subprocess`.

    Returns:
        subprocess.CompletedProcess: The finished process, with text output captured.
    """
    return run_python_subprocess(['-m', 'taucmdr', *args], cwd=cwd,
                                 env=dict(storage_env(backend, user_prefix, system_prefix), **(env or {})))


_PATCH_DARWIN = """
import platform
platform.machine = lambda: 'arm64'
platform.system = lambda: 'Darwin'
"""


def run_python_as_darwin(code, cwd, user_prefix, backend=None):
    """Run Python code in a new process that TAU Commander will identify as an Apple silicon Mac.

    Args:
        code (str): Source to run after the platform is patched and before anything is imported.
        cwd (str): Working directory of the new process.
        user_prefix (str): User-level storage prefix.
        backend (str): Value for ``__TAUCMDR_DB_BACKEND__``, or None to use the current one.

    Returns:
        subprocess.CompletedProcess: The finished process, with text output captured.
    """
    env = storage_env(backend or os.environ.get('__TAUCMDR_DB_BACKEND__'), user_prefix)
    # Either variable makes TAU Commander take the host for a Cray.
    env.update(PE_ENV=None, CRAYOS_VERSION=None)
    return run_python_subprocess(['-c', _PATCH_DARWIN + code], env=env, cwd=cwd)


def run_tau_as_darwin(args, cwd, user_prefix, backend=None):
    """Run ``tau`` in a new process that takes this host for an Apple silicon Mac.

    Building TAU is skipped: ``Experiment.configure`` does nothing.
    """
    code = ("import sys\n"
            "from unittest import mock\n"
            "from taucmdr.model.experiment import Experiment\n"
            "mock.patch.object(Experiment, 'configure').start()\n"
            "from taucmdr.cli.commands.__main__ import COMMAND\n"
            f"sys.exit(COMMAND.main({list(args)!r}))\n")
    return run_python_as_darwin(code, cwd, user_prefix, backend)


def not_implemented(cls):
    """Decorator for TestCase classes to indicate that the tests have not been written (yet)."""
    msg = "%s: tests have not been implemented" % cls.__name__
    _NOT_IMPLEMENTED.append(msg)
    return unittest.skip(msg)(cls)


def _null_decorator(_):
    return _


def skipUnlessHaveCompiler(role):
    """Decorator to skip test functions when no compiler fills the given role.

    If no installed compiler can fill this role then skip the test and report "<role> compiler not found".

    Args:
        role (_CompilerRole): A compiler role.
    """
    # pylint: disable=invalid-name
    try:
        InstalledCompiler.find_any(role)
    except ConfigurationError:
        return unittest.skip("%s compiler not found" % role)
    return _null_decorator


class TestCase(unittest.TestCase):
    """Base class for unit tests.

    Performs tests in a temporary directory and reconfigures :py:mod:`taucmdr.logger` to work with :any:`unittest`.
    """
    # Follow the :any:`unittest` code style.
    # pylint: disable=invalid-name

    @classmethod
    def setUpClass(cls):
        push_test_workdir()
        # Reset stdout logger handler to use buffered unittest stdout
        # pylint: disable=protected-access
        cls._orig_stream = logger._STDOUT_HANDLER.stream
        logger._STDOUT_HANDLER.stream = sys.stdout

    @classmethod
    def tearDownClass(cls):
        PROJECT_STORAGE.destroy(ignore_errors=False)
        # Reset stdout logger handler to use original stdout
        # pylint: disable=protected-access
        logger._STDOUT_HANDLER.stream = cls._orig_stream
        pop_test_workdir()

    def setUp(self) -> None:
        self.startTime = time.time()

    def tearDown(self) -> None:
        _done = time.time() - self.startTime
        self._result_stream.write(f"{_done:.4g}s ... ")
        os.makedirs(RESULTS_DIR, exist_ok=True)
        with open(TIMING_FILE, mode='a', encoding='utf-8') as f:
            f.write(f"{self.id()}, {_done:.6g}\n")

    def run(self, result=None):
        # Whenever running a test, set the terminal size large enough to avoid any regex failures due to line wrap
        logger.TERM_SIZE = (150, 150)
        logger.LINE_WIDTH = logger.TERM_SIZE[0]
        logger._STDOUT_HANDLER.setFormatter(logger.LogFormatter(line_width=logger.LINE_WIDTH, printable_only=True))
        logger._STDERR_HANDLER.setFormatter(logger.LogFormatter(line_width=logger.LINE_WIDTH, printable_only=True))
        # Nasty hack to give us access to what sys.stderr becomes when unittest.TestRunner.buffered == True
        # pylint: disable=attribute-defined-outside-init
        assert result is not None
        self._result_stream = result.stream
        LOGGER.debug(f"Running test {self} in {get_test_workdir()}.")
        test_result = super().run(result)
        LOGGER.debug(f"Finished test {self} in {get_test_workdir()}.")
        return test_result


    def reset_project_storage(self, init_args=None):
        """Delete and recreate project storage.

        Effectively the same as::

            > rm -rf .tau
            > tau initialize [init_args]

        Args:
            init_args (list): Command line arguments to `tau initialize`.
        """
        from taucmdr.cli.commands.initialize import COMMAND as initialize_cmd
        try:
            prefix = PROJECT_STORAGE.prefix
        except StorageError:
            pass
        PROJECT_STORAGE.destroy(ignore_errors=False)
        try:
            prefix = PROJECT_STORAGE.prefix
        except StorageError:
            pass
        else:
            raise InternalError(f'Prefix {prefix} should have been removed in reset_project_storage()')
        argv = ['--project-name', 'proj1', '--target-name', 'targ1', '--application-name', 'app1', '--tau', 'nightly']
        default_backend = os.environ.get('__TAUCMDR_DB_BACKEND__', None)
        if default_backend:
            argv.extend(['--backend', default_backend])
        if init_args is not None:
            argv.extend(init_args)
        built_prefix = (SYSTEM_STORAGE if SYSTEM_STORAGE is not None else USER_STORAGE).prefix
        if '--bare' in argv or glob.glob(os.path.join(built_prefix, 'tau', 'tau-nightly-*')):
            initialize_cmd.main(argv)
        else:
            # If this is the first time setting up TAU and dependencies then we need to emit output so
            # CI drivers like Travis don't think our unit tests have stalled.
            import threading
            def worker():
                initialize_cmd.main(argv)
            thread = threading.Thread(target=worker)
            tstart = time.time()
            thread.start()
            self._result_stream.write("\nInitializing TAU and dependencies:\n")
            system_prefix = SYSTEM_STORAGE.prefix if SYSTEM_STORAGE is not None else '<none>'
            self._result_stream.write("    @SYSTEM='%s'\n" % system_prefix)
            self._result_stream.write("    @USER='%s'\n" % USER_STORAGE.prefix)
            while thread.is_alive():
                time.sleep(5)
                self._result_stream.write('.')
                self._result_stream.flush()
            elapsed = time.time() - tstart
            self._result_stream.writeln('\nTAU initialized in %s seconds' % elapsed)

    def destroy_project_storage(self):
        """Delete project storage.

        Effectively the same as::

            > rm -rf .tau
        """
        PROJECT_STORAGE.destroy(ignore_errors=False)

    def exec_command(self, cmd, argv):
        """Execute a tau command's main() routine and return the exit code, stdout, and stderr data.

        Args:
            cmd (type): A command instance that has a `main` callable attribute.
            argv (list): Arguments to pass to cmd.main()

        Returns:
            tuple: (retval, stdout, stderr) results of running the command.
        """
        # pylint: disable=protected-access
        stdout = StringIO()
        stderr = StringIO()
        orig_stdout = sys.stdout
        orig_stderr = sys.stderr
        try:
            sys.stdout = stdout
            sys.stderr = stderr
            logger._STDOUT_HANDLER.stream = stdout
            try:
                retval = cmd.main(argv)
            except SystemExit as err:
                retval = err.code
            stdout_value = stdout.getvalue()
            stderr_value = stderr.getvalue()
            orig_stdout.write(stdout_value)
            orig_stderr.write(stderr_value)
            return retval, stdout_value, stderr_value
        finally:
            sys.stdout = orig_stdout
            sys.stderr = orig_stderr
            logger._STDOUT_HANDLER.stream = orig_stdout

    def copy_testfile(self, src, dst=None):
        test_src = os.path.join(REPO_DIR, '.testfiles', src)
        test_dst = os.path.join(get_test_workdir(), dst or src)
        LOGGER.info(f"Copying test file {test_src} to {test_dst}")
        shutil.copy(test_src, test_dst)

    def getCompiler(self, role, target_name='targ1'):
        from taucmdr.model.target import Target
        targ_ctrl = Target.controller(PROJECT_STORAGE)
        targ = targ_ctrl.one({'name': target_name})
        inf = targ.populate(role.keyword)
        if 'path' in inf :
            return inf['path']
        else :
            return None

    def assertCompiler(self, role, target_name='targ1'):
        path = self.getCompiler(role, target_name)
        if path is not None :
            return path
        else :
            self.fail(f"No {role} compiler in target '{target_name}'")

    def assertCleanExit(self, proc):
        """Check that a process from :any:`run_python_subprocess` printed no Python traceback.

        TAU Commander's own report of an unexpected exception goes to stdout, so both streams are checked.
        """
        output = proc.stdout + proc.stderr
        for text in 'Traceback', 'Exception ignored', 'This is a bug in TAU Commander':
            self.assertNotIn(text, output)

    def assertSucceeded(self, proc):
        """Check that a process from :any:`run_python_subprocess` exited with status 0 and no traceback."""
        self.assertCleanExit(proc)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def assertJsonFailsOutsideProject(self, args, message):
        """Check that ``tau`` with `args`, run in a directory with no project, reports `message` only on stderr and fails.

        The command runs in a new directory outside the test's working directory, which may hold a project.

        Args:
            args (list): Arguments to ``tau``.
            message (str): Text expected in stderr, with the logger's line wrapping and ``[TAU]`` prefixes removed.
        """
        with tempfile.TemporaryDirectory() as root:
            cwd, user = os.path.join(root, 'cwd'), os.path.join(root, 'user')
            os.mkdir(cwd)
            os.mkdir(user)
            proc = run_tau_subprocess(args, os.environ.get('__TAUCMDR_DB_BACKEND__'), cwd, user)
        self.assertCleanExit(proc)
        self.assertNotEqual(proc.returncode, 0)
        self.assertEqual(proc.stdout, '')
        self.assertIn(message, ' '.join(proc.stderr.replace('[TAU]', ' ').split()))

    def assertCommandReturnValue(self, return_value, cmd, argv):
        retval, stdout, stderr = self.exec_command(cmd, argv)
        self.assertEqual(retval, return_value)
        return stdout, stderr

    def assertNotCommandReturnValue(self, return_value, cmd, argv):
        retval, stdout, stderr = self.exec_command(cmd, argv)
        self.assertNotEqual(retval, return_value)
        return stdout, stderr

    def assertManagedBuild(self, return_value, compiler_role, compiler_args, src):
        from taucmdr.cli.commands.build import COMMAND as build_command
        self.copy_testfile(src)
        cc_cmd = self.assertCompiler(compiler_role)
        args = [cc_cmd] + compiler_args + [src]
        self.assertCommandReturnValue(return_value, build_command, args)

    def assertInLastTrialData(self, value, data_type='tau'):
        from taucmdr.model.project import Project
        trial = Project.selected().experiment().trials()
        data_files = trial[0].get_data_files()
        if data_type == 'tau':
            data = []
            for profile_file in glob.glob(os.path.join(data_files['tau'], 'profile.*.*.*')):
                with open(profile_file) as fin:
                    buff = fin.read()
                    if value in buff:
                        return
                    data.append(buff)
        else:
            raise NotImplementedError
        self.fail("'{}' not found in '{}'".format(value, '\n'.join(data)))


class DarwinTestCase(TestCase):
    """Base class for tests that run in processes which take this host for a Mac.

    Each test gets a new user prefix and an empty project directory.
    """

    def setUp(self):
        super().setUp()
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.user_prefix = os.path.join(tmp.name, 'user')
        self.project_dir = os.path.join(tmp.name, 'project')
        os.mkdir(self.user_prefix)
        os.mkdir(self.project_dir)

    def tau(self, *args):
        """Run ``tau`` as on a Mac, see :any:`run_tau_as_darwin`."""
        return run_tau_as_darwin(args, self.project_dir, self.user_prefix)

    def python(self, code):
        """Run Python code as on a Mac and return its output, see :any:`run_python_as_darwin`."""
        proc = run_python_as_darwin(code, self.project_dir, self.user_prefix)
        self.assertSucceeded(proc)
        return proc.stdout.strip()
