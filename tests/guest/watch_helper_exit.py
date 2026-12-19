# SPDX-License-Identifier: GPL-3.0-or-later
"""Observe an application's descendants across a manual quit. Sends no signals."""
import argparse
import ctypes as c
import os
import time

args = argparse.ArgumentParser()
args.add_argument("pid", type=int, help="main guest pid")
args.add_argument("--wait",type=int,default=120,help="seconds to wait for manual quit")
args.add_argument("--grace",type=int,default=20)
opt = args.parse_args()
lib = c.CDLL(None)
def snapshot():
    ids = (c.c_int * 1024)()
    size = lib.proc_listpids(1, 0, ids, c.sizeof(ids))
    if size <= 0:
        raise RuntimeError("process list unavailable")
    result = {}
    for pid in ids[:size//4]:
        info = (c.c_uint32 * 16)()
        if lib.proc_pidinfo(pid, 13, 0, info, 64) != 64:
            continue
        result[pid] = info[1]
    return result

def report(rows):
    for pid in sorted(known.intersection(rows)):
        path = c.create_string_buffer(4096)
        lib.proc_pidpath(pid, path, len(path))
        name = os.path.basename(os.fsdecode(path.value))
        task = (c.c_uint64*12)()
        if lib.proc_pidinfo(pid,4,0,task,96)!=96:
            continue
        fds = (c.c_int * 2048)()
        n = lib.proc_pidinfo(pid,1,0,fds,c.sizeof(fds))
        slots = fds[:max(0,n//4):2]
        kinds = fds[1:max(0,n//4):2]
        print(pid,rows[pid],name,"rssMiB",task[1]//1048576,"cpu_ticks",task[2]+task[3],
              "sockets",kinds.count(2),"pipes",kinds.count(6),"visible_high",sum(fd>=1024 for fd in slots),flush=True)

known={opt.pid}
rows=snapshot()
if opt.pid <= 1 or opt.pid not in rows:
    raise SystemExit("expected a running application pid")
deadline=time.monotonic()+opt.wait
first=True
while opt.pid in rows:
    while True:
        added={p for p,parent in rows.items() if parent in known and p not in known}
        if not added:
            break
        known.update(added)
    if first:
        report(rows)
        first=False
    if time.monotonic()>=deadline:
        raise SystemExit("parent still running")
    time.sleep(0.5)
    rows=snapshot()
print("parent no longer listed",flush=True)
report(rows)
time.sleep(max(0,opt.grace))
rows=snapshot()
report(rows)
print("still listed after grace:",sorted(known.intersection(rows)))
