# SPDX-License-Identifier: GPL-3.0-or-later
"""Exercise the Mach send wait boundary with deterministic scheduler delays."""
import os
from pathlib import Path
import shlex
import subprocess
import tempfile

kernel = Path(__file__).resolve().parents[2] / "kernel"
ipc = (kernel / "ipc.cpp").read_text()
shm = (kernel / "shm.cpp").read_text()
start = ipc.index("        enum class WaitOutcome { kRetry, kInterrupted, kTimedOut };", ipc.index("uint64_t mach_msg("))
stop = ipc.index("        if (outcome == WaitOutcome::kInterrupted)", start)
code = r"""
#include <atomic>
#include <cstdint>
#include <cstdio>
#include <cassert>
struct ThreadHost { std::atomic<uint32_t>* location_wait=nullptr; };
struct Port { std::atomic<uint32_t> send_seq{0}, send_waiters{1}; };
int elapsed, delay, waits, guards;
bool pending, interrupt, signal_on_enter;
namespace threads {
struct BlockingGuard {
  BlockingGuard() { ++guards; elapsed+=delay; pending=signal_on_enter; }
  ~BlockingGuard() { --guards; }
};
}
bool guest_signal_has_pending(ThreadHost*) {return pending;}
bool thread_ending() {return false;}
int64_t remaining_ns(int deadline) {return deadline-elapsed;}
namespace shm {
bool wait_raw(std::atomic<uint32_t>*,uint32_t,int64_t left,bool* interrupted) {
  assert(guards==1);
  ++waits;
  *interrupted=interrupt;
  if (left<0 || interrupt) return true;
  elapsed+=left;
  return false;
}
"""
code += shm[shm.index("bool wait(std::atomic"):shm.index("void init()", shm.index("bool wait(std::atomic"))]
code += r"""
}
int run(int handoff, bool signal, bool intr, bool timed=true) {
  elapsed=waits=guards=0;
  pending=false; signal_on_enter=signal; interrupt=intr; delay=handoff;
  Port port; Port* waitp=&port;
  ThreadHost th{};
  struct {ThreadHost* th;} c{&th};
  struct {int timeout_ms;} a{40};
  bool has_send_timeout=timed;
  int send_deadline=40, sseq=0;
"""
code += ipc[start:stop]
code += r"""
  assert(!guards && !th.location_wait && port.send_waiters.load()==0);
  return outcome==WaitOutcome::kInterrupted ? 1 : outcome==WaitOutcome::kTimedOut ? 2 : 0;
}
int main() {
  assert(run(15,false,false)==2);
  printf("40 ms budget, 15 ms handoff: elapsed=%d ms\n",elapsed);
  assert(elapsed==40 && waits==1);
  assert(run(50,false,false)==2 && elapsed==50 && !waits);
  assert(run(5,true,false)==1 && !waits);
  assert(run(0,false,true)==1 && waits==1);
  assert(run(0,false,false,false)==0 && waits==1);
}
"""
with tempfile.TemporaryDirectory() as d:
    cpp = Path(d) / "deadline.cpp"
    cpp.write_text(code)
    exe = cpp.with_suffix("")
    subprocess.run(shlex.split(os.getenv("CXX", "c++")) + [
        "-std=c++20", cpp, "-o", exe], check=True)
    subprocess.run([exe], timeout=10, check=True)
print("PASS deadline, pre-sleep signal, interruption, wake and cleanup")
