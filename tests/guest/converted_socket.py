# SPDX-License-Identifier: GPL-3.0-or-later
"""Guest test. Connect only to private loopback and never send a packet."""
import errno
import os
import socket
import subprocess
import sys

def identity(fd):
    s = os.fstat(fd)
    return s.st_dev, s.st_ino

if len(sys.argv) > 1:
    expected = tuple(map(int, sys.argv[1:3]))
    for arg in sys.argv[3:]:
        fd, keep = map(int, arg.split(","))
        try:
            retained = identity(fd) == expected
        except OSError as exc:
            if exc.errno != errno.EBADF:
                raise
            retained = False
        print("fd", fd, "retained", retained, "expected", bool(keep), flush=True)
        if retained != bool(keep):
            sys.exit(1)
    sys.exit(0)

with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s, s.dup() as other, s.dup() as keep:
    keep.set_inheritable(True)
    for endpoint in (s, other):
        endpoint.set_inheritable(True)
        endpoint.set_inheritable(False)
    before = identity(s.fileno())
    try:
        s.connect(("127.0.0.1", 1019))
    except OSError as exc:
        if exc.errno not in (errno.ECONNREFUSED, errno.ENOENT):
            raise
    after = identity(s.fileno())
    assert before != after, "loopback conversion not observed"
    assert after == identity(other.fileno()) == identity(keep.fileno())
    args = [sys.executable, __file__, *map(str, after)]
    for endpoint, expected in ((keep, True), (s, False), (other, False)):
        assert endpoint.get_inheritable() == expected
        args.append(f"{endpoint.fileno()},{int(expected)}")
    sys.exit(subprocess.run(args, close_fds=False, timeout=10).returncode)
