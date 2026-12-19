# SPDX-License-Identifier: GPL-3.0-or-later
"""One live child, low/high sockets, explicit inherit and DUP2 controls."""
import ctypes as c
import fcntl
import os
import select
import socket

lib = c.CDLL(None)
attr, actions = c.c_void_p(), c.c_void_p()
def ok(rc):
    if rc:
        raise OSError(rc, os.strerror(rc))

ok(lib.posix_spawnattr_init(c.byref(attr)))
ok(lib.posix_spawn_file_actions_init(c.byref(actions)))
pid = c.c_int()
peers, targets = [], []
try:
    ok(lib.posix_spawnattr_setflags(c.byref(attr), 0x4000))
    for minimum in (50, 1024, 1820, 2100, 1200, 1300):
        left, right = socket.socketpair()
        peers.append(left)
        with right:
            targets.append(fcntl.fcntl(right, fcntl.F_DUPFD, minimum))
    assert all(map(os.get_inheritable, targets))
    ok(lib.posix_spawn_file_actions_addinherit_np(c.byref(actions), targets[-2]))
    ok(lib.posix_spawn_file_actions_adddup2(c.byref(actions), targets[-1], 1450))
    argv = (c.c_char_p * 3)(b"/bin/sleep", b"1", None)
    env = (c.c_char_p * 1)(None)
    ok(lib.posix_spawn(c.byref(pid), argv[0], c.byref(actions), c.byref(attr), argv, env))
    for fd in targets:
        os.close(fd)
    targets.clear()
    ready = set(select.select(peers, [], [], 0.3)[0])
    assert os.waitpid(pid.value, os.WNOHANG)[0] == 0, "child already gone"
    eof = [p in ready and p.recv(1) == b"" for p in peers]
    print("EOF for low, 1024, 1820, 2100, inherit, dup2:", eof)
    assert eof == [True]*4 + [False]*2
finally:
    for fd in targets:
        os.close(fd)
    for p in peers:
        p.close()
    lib.posix_spawnattr_destroy(c.byref(attr))
    lib.posix_spawn_file_actions_destroy(c.byref(actions))
    if pid.value > 0:
        try:
            os.waitpid(pid.value, 0)
        except ChildProcessError:
            pass
