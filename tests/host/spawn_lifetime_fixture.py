# SPDX-License-Identifier: GPL-3.0-or-later
"""Deterministic spawn close policy and retained Mach port lifetime checks."""
from pathlib import Path
import os
import shlex
import subprocess
import tempfile

kernel = Path(__file__).resolve().parents[2] / "kernel"
proc = (kernel / "proc.cpp").read_text()
ipc = (kernel / "ipc.cpp").read_text()

def section(s, first, last):
    a = s.index(first)
    return s[a:s.index(last, a)]

source = r"""
#include <cassert>
#include <bitset>
#include <cerrno>
#include <cstdlib>
#include <cstdint>
#include <dirent.h>
#include <fcntl.h>
#include <unistd.h>
#include <sys/socket.h>
namespace fileport {
constexpr int kOpenFiles = 32768;
bool is_endpoint(int fd) { return fd == 2610; }
}
namespace gpu { bool is_host_pidfd(int fd) { return fd==2611; } }
bool is_image_fd(int fd) { return fd==2612; }
constexpr int kLogFd=1000;
const char* listing;
DIR* mock_open(const char*) {return listing ? opendir(listing) : nullptr;}
"""
source += section(proc,"using SpawnKeep =", "trap::Sys posix_spawn(").replace("opendir(", "mock_open(")
source += r"""
constexpr uint32_t kDead=UINT32_MAX, kMaxPorts=10;
constexpr int kMaxTasks=2, R_SEND=1;
struct IpcHold {};
struct Entry { uint32_t port=4, send_urefs=1; bool recv=false; } e;
Entry* entry(uint32_t n){return n==77 ? &e : nullptr;}
struct Port { bool used=true, alive=true; uint32_t gen=1; int srights=0; };
struct Task { uint64_t registered[3]{}; };
struct Table {
  Task tasks[2]; Port ports[10];
  uint64_t host_special[64]{};
  uint32_t host_port=1,host_priv_port=2;
} table,*g=&table;
void drop_send(uint32_t id){ if(id) --g->ports[id].srights; }
uint32_t insert(uint32_t id,int){return id;}
"""
source += section(ipc,'uint64_t port_key(uint32_t id) {','uint32_t try_alloc_name_in')
source += section(ipc,'int host_special_get(', 'namespace {')
source += 'void inherit(int parent, int t) {\n'
source += section(ipc,'  // Special and registered ports are inherited:', '  for (int i = 0; i < 16;')
source += r"""
}
void release(Task& tk) {
  auto consume=[](auto& key){auto old=key;key=0;return old;};
"""
source += next(x for x in ipc.splitlines() if 'right : tk.registered)' in x)
source += r"""
}
namespace reaper {
struct Info { int pid; };
enum { P_ALL, P_PID, W_EXIT=2, W_NOHANG=4, W_NOWAIT=8 };
void check(int ordinary, int adopted, int mode, int groups, int probes) {
  struct Kid { int host; bool adopted; } kids[512];
  int n=ordinary+adopted, all=0, single=0;
  for(int i=0;i<n;++i) kids[i]={i+1,i>=ordinary};
  bool running=false;
  auto waitid=[&](int type,unsigned id,Info* si,int flags){
    assert(flags==(W_EXIT|W_NOHANG|W_NOWAIT));
    if(type==P_ALL){
      ++all;
      if(mode<0) return -1;
      si->pid=mode;
    } else {
      assert(type==P_PID && id==unsigned(n-probes+single+1));
      ++single;
    }
    return 0;
  };
"""
probe = section(proc, "  bool only_adopted = false;", "    // If the host refused subreaper mode")
source += (probe.replace("siginfo_t", "Info").replace("si_pid", "pid")
           .replace("id_t>", "unsigned>").replace("WEXITED","W_EXIT")
           .replace("WNOHANG","W_NOHANG").replace("WNOWAIT","W_NOWAIT"))
source += r"""
    assert(result==0);
  }
  assert(all==groups && single==probes);
  assert(running==(groups && mode==0));
}
}
int main(int argc,char** argv){
  reaper::check(511,1,0,1,1);
  reaper::check(2,1,2,1,3);
  reaper::check(2,1,-1,1,3);
  reaper::check(1,1,0,0,2);
  reaper::check(2,0,0,1,0);
  reaper::check(0,2,0,0,2);
  assert(argc==2);
  int pair[2]; assert(!socketpair(AF_UNIX,SOCK_STREAM,0,pair));
  for(int fd : {50,1024,1820,2100,1200,1450,2610,2611,2612,2200})
    assert(fcntl(pair[1],F_DUPFD,fd)==fd);
  assert(!fcntl(2200,F_SETFD,FD_CLOEXEC));
  SpawnKeep keep{}; keep[1200]=keep[1450]=true;
  for(int fallback=0;fallback<2;++fallback){
    listing=fallback ? nullptr : argv[1];
    SpawnKeep closed{};
    close_unlisted(keep,[&](int fd){closed.set(fd);});
    for(int fd : {50,1024,1820,2100})assert(closed[fd]);
    for(int fd : {1000,1200,1450,2610,2611,2612,2200})assert(!closed[fd]);
  }
  uint32_t name=0;
  assert(!registered_set(0,1,77) && !host_special_set(4,77));
  inherit(0,1);
  assert(!registered_get(1,1,&name) && name==4);
  assert(!host_special_get(4,&name) && name==4);
  assert(g->ports[4].srights==5);
  ++g->ports[4].gen;
  g->ports[4].srights=9;
  assert(!registered_get(0,1,&name) && name==kDead);
  assert(!host_special_get(4,&name) && name==kDead);
  release(g->tasks[1]);
  inherit(0,1);
  assert(!registered_get(1,1,&name) && !name);
  assert(!registered_set(0,1,0) && !host_special_set(4,0));
  assert(g->ports[4].srights==9);
}
"""
with tempfile.TemporaryDirectory() as folder:
    d = Path(folder)
    cpp = d / "check.cpp"
    cpp.write_text(source)
    for fd in (50,1000,1024,1820,2100,1200,1450,2610,2611,2612,2200):
        (d / str(fd)).touch()
    exe = d / "check"
    subprocess.run(shlex.split(os.environ.get("CXX","c++")) +
                   ["-std=c++20",cpp,"-o",exe],check=True)
    subprocess.run([exe,d],timeout=15,check=True)
print("PASS mixed reaper, sparse and fallback close, inherit/dup2, private fds, live and recycled ports")
