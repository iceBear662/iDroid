# SPDX-License-Identifier: GPL-3.0-or-later
"""Exercise IPC limit and pre-copyin decisions with an isolated mock port."""
from pathlib import Path
import os
import shlex
import subprocess
import tempfile

s = (Path(__file__).resolve().parents[2] / "kernel/ipc.cpp").read_text()
code = r"""
#include <cassert>
#include <cstdint>
#include <ctime>
struct IpcHold {};
struct Entry { bool recv=true; unsigned port=0, port_gen=1, send_urefs=1, dead_urefs=0; } owner;
enum class Kind { kNormal };
struct Port { unsigned count=1, qlimit=2; Kind kind=Kind::kNormal; };
struct State { Port ports[1]; } state, *g=&state;
Entry* entry(unsigned n) { return n==1 ? &owner : nullptr; }
unsigned kMaxQlimit=1024, kDead=~0u, wakes=0, g_task=0;
void on_queue_space(unsigned) { ++wakes; }
bool port_alive(unsigned, unsigned) { return true; }
uint64_t scan_msg_descriptors(...) { return 0; }
void arm_send_possible_on_timeout(...) {}
constexpr unsigned MACH_SEND_TIMED_OUT=0x10000004;
"""
code += s[s.index("int port_set_attributes("):s.index("int port_get_context(")]
code += s[s.index("int64_t remaining_ns("):s.index("void arm_send_possible_on_timeout(")]
code += r"""
uint64_t check(unsigned remote_disp, unsigned options, unsigned timeout) {
  struct Args { uint64_t options, timeout_ms, remote=1, send_size=24, bits=0; } a{options,timeout};
  Entry* re = &owner;
  void* buf=nullptr;
"""
a = s.index("    const bool has_send_timeout =")
code += s[a:s.index("    mig::Kobj kind =", a)]
a = s.index("          const bool send_right_disp =", a)
code += s[a:s.index("            waited_port = re->port;", a)]
code += r"""
    return 1; // enter blocking path
  }
  return 0; // proceed to copyin
}
int main() {
  int32_t n=1;
  assert(!port_set_attributes(1,1,&n,1));
  for (unsigned d=17; d<=20; ++d)
    assert(check(d,16,0)==(d==18 ? 0 : MACH_SEND_TIMED_OUT));
  assert(check(20,0,0)==1 && check(20,16,1000)==1);
  n=1025;
  assert(port_set_attributes(1,1,&n,1)==18 && wakes==0);
  n=2;
  assert(!port_set_attributes(1,1,&n,1) && wakes==1);
  assert(check(20,16,0)==0);
  owner.recv=false;
  assert(port_set_attributes(1,1,&n,1)==17);
}
"""
with tempfile.TemporaryDirectory() as d:
    src = Path(d) / "test.cpp"
    src.write_text(code)
    exe = Path(d) / "test"
    subprocess.run(shlex.split(os.getenv("CXX", "c++")) + [
        "-std=c++20", src, "-o", exe], check=True)
    subprocess.run([exe], timeout=10, check=True)
print("PASS qlimit, full, send-once, timeout selection, increase, invalid rights")
