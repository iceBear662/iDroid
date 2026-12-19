# SPDX-License-Identifier: GPL-3.0-or-later
"""Isolated receive right, one slot and nonblocking MAKE_SEND messages."""
import ctypes as c
import time

lib = c.CDLL(None)
word = c.c_uint32
task = word.in_dll(lib, "mach_task_self_")
port = word()
assert lib.mach_port_allocate(task, 1, c.byref(port)) == 0
try:
    assert lib.mach_port_set_attributes(task, port, 1, c.byref(word(1)), 1) == 0
    def send(timeout):
        header = (word * 6)(20, 24, port.value, 0, 0, 123)
        return lib.mach_msg(header, 0x11, 24, 0, 0, timeout, 0)
    assert send(0) == 0
    rc = send(0)
    assert rc == 0x10000004, hex(rc)
    before = time.monotonic()
    assert send(25) == 0x10000004
    elapsed = time.monotonic() - before
    assert 0.015 <= elapsed < 1, elapsed
    buf = (word * 64)()
    assert lib.mach_msg(buf, 0x102, 0, 256, port, 100, 0) == 0
    assert send(0) == 0
    print("PASS Mach queue full, timeout, receive, resend", elapsed)
finally:
    lib.mach_port_destroy(task, port)
