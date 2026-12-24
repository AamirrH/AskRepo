"""Bound the lifetime of a clone and its temporary checkout."""

from contextlib import contextmanager
import logging
import os
import signal
import subprocess
import tempfile
import time


def run_clone(command: list[str], timeout: float) -> None:
    # Git for Windows expects a normal destination, even with long paths enabled.
    if os.name == "nt" and command[-1].startswith("\\\\?\\"):
        dest = command[-1][4:]
        if dest.startswith("UNC\\"):
            dest = "\\\\" + dest[4:]
        command = [*command[:-1], dest]
    # subprocess.run kills only the immediate process on timeout. Git for
    # Windows can leave a child writing the checkout after its launcher exits.
    with subprocess.Popen(command, start_new_session=os.name != "nt") as process:
        try:
            status = process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            if process.poll() is None:
                try:
                    if os.name == "nt":
                        subprocess.run(
                            ["taskkill.exe", "/PID", str(process.pid), "/T", "/F"],
                            capture_output=True, check=True, timeout=5,
                        )
                    else:
                        os.killpg(process.pid, signal.SIGKILL)
                except (OSError, subprocess.SubprocessError):
                    # The launcher may have exited while stopping its helpers.
                    if process.poll() is None:
                        process.kill()
            raise
        if status:
            raise subprocess.CalledProcessError(status, command)


def _cleanup(directory):
    # Windows can briefly retain handles even after Git has exited.
    for delay in (0.05, 0.1, 0.2, 0.4, 0.8):
        try:
            directory.cleanup()
            return
        except PermissionError:
            time.sleep(delay)
    directory.cleanup()


@contextmanager
def checkout_directory():
    # Git's core.longpaths covers Git only. Python also needs an extended
    # Windows path when walking and removing deeply nested checkout files.
    base = os.path.abspath(tempfile.gettempdir())
    if os.name == "nt" and not base.startswith("\\\\?\\"):
        if base.startswith("\\\\"):
            base = "UNC\\" + base[2:]
        base = "\\\\?\\" + base
    directory = tempfile.TemporaryDirectory(prefix="verbatim-", dir=base)
    try:
        yield directory.name
    except BaseException:
        try:
            _cleanup(directory)
        except OSError:
            # Preserve the clone exception for the API's error handler.
            logging.getLogger(__name__).warning(
                "Could not remove temporary checkout after failed indexing"
            )
        raise
    else:
        _cleanup(directory)
