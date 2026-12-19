# SPDX-License-Identifier: GPL-3.0-or-later
"""Run inside the guest to check socket inheritance across exec."""
import select
import socket
import subprocess

for inherit in (True, False):
    left, right = socket.socketpair()
    with left, right:
        right.set_inheritable(inherit)
        with subprocess.Popen(["/bin/sleep", "1"], close_fds=False) as child:
            right.close()
            readable = select.select([left], [], [], 0.4)[0]
            assert child.poll() is None, "child exited before the check"
            assert bool(readable) != inherit, (inherit, readable)
            if readable:
                assert left.recv(1) == b""
        assert child.returncode == 0
print("PASS inherited socket and CLOEXEC EOF")
