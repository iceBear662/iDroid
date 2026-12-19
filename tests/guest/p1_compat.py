# SPDX-License-Identifier: GPL-3.0-or-later
"""Run under iDroid macOS. Only touches a temporary directory, never forces pressure."""
import ctypes as c
import errno
import mmap
import os
import tempfile

lib = c.CDLL(None, use_errno=True)
errors = []
def check(name, result, expected=0):
    actual = c.get_errno() if result == -1 else 0
    print(name, "errno", actual, "expected", expected)
    if actual != expected:
        errors.append(name)

with tempfile.TemporaryDirectory() as d:
    os.mkdir(d + "/real")
    os.symlink("real", d + "/via")
    direct = os.fsencode(d + "/real/file")
    via = os.fsencode(d + "/via/file")
    name = b"org.idroid.p1.test"
    os.symlink("cycle", d + "/cycle")
    lib.sandbox_check.argtypes = [c.c_int, c.c_char_p, c.c_int]
    check("sandbox unresolved path", lib.sandbox_check(
        os.getpid(), b"file-read-data", 1, os.fsencode(d + "/cycle")), errno.ELOOP)
    with open(direct, "w+b") as f:
        f.truncate(16384)
        with mmap.mmap(f.fileno(), 16384) as mm:
            mm[0] = 73
            addr = c.c_void_p(c.addressof(c.c_char.from_buffer(mm)))
            for flags, want in [(1, 0), (16, 0), (17, errno.EINVAL)]:
                check("msync " + str(flags), lib.msync(addr, 16384, flags), want)
            lib.syscall.argtypes = [c.c_int]
            check("msync_nocancel", lib.syscall(405, addr, c.c_size_t(16384), 16))
            check("fdatasync", lib.syscall(187, f.fileno()))
            check("fdatasync invalid", lib.syscall(187, -1), errno.EBADF)
        assert os.pread(f.fileno(), 1, 0) == b"I"
        check("set", lib.setxattr(direct, name, b"x", 1, 0, 0))
        buf = c.create_string_buffer(2)
        check("get followed", lib.getxattr(via, name, buf, 2, 0, 0))
        assert buf.raw[:1] == b"x"
        check("get restricted", lib.getxattr(via, name, buf, 2, 0, 64), errno.ELOOP)
        check("set restricted", lib.setxattr(via, name, b"y", 1, 0, 64), errno.ELOOP)
        check("remove restricted", lib.removexattr(via, name, 64), errno.ELOOP)
        check("get beneath", lib.getxattr(direct, name, buf, 2, 0, 128), errno.ENOTSUP)
        check("verify unchanged", lib.getxattr(direct, name, buf, 2, 0, 0))
        if buf.raw[:1] != b"x":
            errors.append("unchanged value")
if errors:
    raise SystemExit("FAILED " + ", ".join(errors))
print("PASS P1 guest compatibility")
