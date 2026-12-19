# SPDX-License-Identifier: GPL-3.0-or-later
"""Exercise P1 dispatch code with controlled guest memory, process slots and host operations."""
import os
from pathlib import Path
import shlex
import subprocess
import tempfile

kernel = Path(__file__).resolve().parents[2] / "kernel"
def part(name, start, end):
    source = (kernel / name).read_text()
    a = source.index(start)
    return source[a:source.index(end, a)]

src = r"""
#include <algorithm>
#include <atomic>
#include <thread>
#include <unistd.h>
#include <cassert>
#include <cstdint>
#include <cstring>
namespace d {
constexpr int EFAULT_=14, EINVAL_=22, ENAMETOOLONG_=63, ENOTSUP_=45, ENOMEM_=12, ESRCH_=3;
}
struct Sys { int err; static Sys fail(int e) { return {e}; } };
Sys host(int x) { return {x}; }
namespace threads { struct BlockingGuard { explicit BlockingGuard(bool=true) {} }; }
namespace vm {
constexpr unsigned kPage = 16384;
bool range_in_guest(uint64_t a, uint64_t n) { return a==kPage && n<=kPage; }
}
constexpr int MS_ASYNC=1, MS_INVALIDATE=2, MS_SYNC=4;
int calls=0, last=-1;
int msync(void*, uint64_t, int f) { ++calls; last=f; return 0; }
int fdatasync(int fd) { ++calls; last=fd; return fd<0 ? 9 : 0; }
enum { B_msync=65, B_msync_nocancel=405, B_fdatasync=187 };
Sys sync_call(int op, uint64_t* a) {
  Sys result{}, *out=&result;
  auto dispatch = [&]() -> bool {
    switch(op) {
"""
src += part("bsd_fs.cpp", "    case B_fdatasync:", "    // Same strategy as F_FULLFSYNC")
src += """
    default: return false;
    }
  };
  if (dispatch()) return result;
  switch(op) {
"""
src += part("bsd.cpp", "    case B_msync:", "\n    }\n") + r"""
    }
    default: return {78};
  }
}
char memory[4096];
bool copy_in(void* dst, uint64_t addr, size_t n) {
  if (!addr || addr>=sizeof memory || n>sizeof memory-addr) return false;
  memcpy(dst,memory+addr,n);
  return true;
}
namespace path {
constexpr size_t kMax=1024;
bool restricted;
int resolve(const char* guest, bool, char*, char* canon=nullptr, const char* =nullptr, bool no_links=false) {
  restricted=no_links;
  if (!strcmp(guest,"cycle") || (no_links && !strcmp(guest,"via"))) return 62;
  if (canon) strcpy(canon,"/canonical");
  return 0;
}
}
"""
src += part("bsd_fs.cpp", "constexpr size_t kDarwinPathMax", "// ---- getattrlist")
src += part("bsd_fs.cpp", "int xattr_name(", "// ---- setattrlist")
src += r"""
namespace sandbox {
constexpr size_t kMaxSubjectLen=1024;
enum class CheckResult { kAllow, kDeny, kNoSuchProcess, kUnsupported };
CheckResult check_path_for_pid(int pid, const char* path, bool write) {
  assert(!strcmp(path,"/canonical"));
  if (pid<0) return CheckResult::kNoSuchProcess;
  if (pid>1) return CheckResult::kUnsupported;
  return write ? CheckResult::kDeny : CheckResult::kAllow;
}
}
Sys query(int target_pid, bool is_write) {
  uint64_t a[3]={0,0,16}, args[3]{}, result=0;
"""
src += part("bsd.cpp", "      auto copy_in_str =", '      if (policy && strcmp(policy, "Sandbox")')
src += part("bsd.cpp", "            // Only PATH", "          }\n        }\n        if (!copy_out(args[0]")
src += r"""
  return {static_cast<int>(result)};
}
"""
src += part("proc.h","struct MemoryPressure {","MemoryPressure memory_pressure();")
src += part("proc.h","constexpr uint32_t pressure_note","uint32_t watch_pressure")
src += r"""
struct Knote { unsigned sig_total, p_pending; struct { unsigned fflags; } kev; bool active; };
Knote g_knotes[1]{};
int wakes=0;
void activate(int i) { ++wakes; g_knotes[i].active=true; }
void active_list_remove(int) {}
"""
src += r"""
struct Proc { bool used, exited, pressure_watched; int host_pid=90; uint64_t observed_peak=0; };
namespace shm { struct Hold { explicit Hold(int) {} }; }
struct Table {
  int lock=0;
  std::atomic<MemoryPressure> pressure{MemoryPressure{80,false}};
  Proc procs[4]={{true,false,false},{true,true,true},{false,false,true},{true,false,false}};
} table, *g=&table;
Proc& self() { return table.procs[0]; }
int batches=0, recipients=0;
struct Wakes {
  bool bumped=false;
  void add(const Proc& p) { assert(&p==&self()); ++recipients; }
  void bump() { bumped=true; }
  void send() { if (bumped) ++batches; }
};
"""
src += part("proc.cpp", "uint32_t watch_pressure(bool on)", "bool host_mem_available_bytes(")
src += part("proc.h","struct ShedLevels {","ShedLevels shed_levels(")
src += part("proc.cpp","ShedLevels shed_levels(", "int shed_tier(")
src += part("proc.cpp","int shed_budget(", "namespace {")
src += part("kevent.cpp", "void pressure_apply(", "// Brings process")
src += r"""
int self_pid() {return 8;}
Proc* by_pid(int pid) { return pid==7 ? &self() : nullptr; }
"""
src += part("proc.cpp","uint64_t observe_footprint(", "int32_t host_pid_of(")
src += r"""
namespace proc { int memorystatus_level(){return table.pressure.load().level;} using ::pressure_note; }
bool deliver(unsigned& flags) {
  constexpr int i=0;
  auto& k=g_knotes[0];
  struct Event { unsigned fflags=0; } event,*out=&event;
  constexpr int EVFILT_MEMORYSTATUS=-14;
  switch(EVFILT_MEMORYSTATUS) {
"""
src += part("kevent.cpp", "    case EVFILT_MEMORYSTATUS: {\n      // The process watcher", "    case EVFILT_SIGNAL: {")
src += r"""
  }
  flags=event.fflags;
  return true;
}
"""
src += r"""
int main() {
  uint64_t a[3]={16384,16384,17};
  assert(sync_call(65,a).err==22 && !calls);
  a[2]=1; assert(!sync_call(405,a).err && last==1);
  a[2]=18; assert(!sync_call(65,a).err && last==6);
  a[2]=0; assert(!sync_call(405,a).err && last==4);
  a[0]=16385; assert(sync_call(65,a).err==22);
  a[0]=16384; a[1]=UINT64_MAX; assert(sync_call(65,a).err==12);
  a[0]=7; assert(!sync_call(187,a).err && last==7);
  a[0]=UINT64_MAX; assert(sync_call(187,a).err==9);
  char name[256], guest[1024], hp[1024];
  bool follow=false;
  strcpy(memory+256,"via");
  assert(xattr_path(256,64,guest,hp,follow)==62 && !follow);
  assert(xattr_path(256,128,guest,hp,follow)==45);
  assert(!xattr_path(256,1,guest,hp,follow) && !follow);
  assert(!xattr_path(256,0,guest,hp,follow) && follow);
  assert(!xattr_name(256,name,sizeof name) && !strcmp(name,"user.via"));
  assert(xattr_name(0,name,sizeof name)==14);
  memset(memory+512,'x',251);
  assert(xattr_name(512,name,sizeof name)==63);
  uint64_t path_args[2]={1,256};
  memcpy(memory+40,path_args,sizeof path_args);
  assert(query(1,false).err==0 && query(1,true).err==1);
  assert(query(-1,false).err==3 && query(2,false).err==45);
  strcpy(memory+256,"cycle");
  assert(query(1,false).err==62);
  memset(memory+48,0,8); assert(query(1,false).err==14);
  memset(memory+40,0,8); assert(!query(1,false).err);
  assert(watch_pressure(true)==1);
  publish_pressure({25,false});
  publish_pressure({24,false});
  publish_pressure({20,false});
  publish_pressure({20,true});
  assert(batches==1 && recipients==1 && table.pressure.load().incomplete);
  publish_pressure({11,false});
  assert(batches==2 && recipients==2);
  assert(watch_pressure(false)==4);
  publish_pressure({80,false});
  assert(batches==2 && recipients==2);
  auto& k=g_knotes[0];
  k.sig_total=1; k.kev.fflags=6;
  for (int pct : {80,25,24,12,11,0,25}) pressure_apply(0,pressure_note(pct));
  assert(wakes==2 && !k.active && !k.p_pending);
  k.kev.fflags=7;
  pressure_apply(0,pressure_note(20)); assert(k.active && k.p_pending==2);
  pressure_apply(0,pressure_note(30)); assert(k.active && k.p_pending==1);
  assert(shed_budget(16000000,-1,0,0,100)==0);
  assert(shed_budget(16000000,4000000,8000000,-1,20)==0);
  assert(shed_budget(16000000,4000000,8000000,0,20)==4);
  assert(shed_budget(16000000,900000,0,0,0)==16);
  assert(shed_levels(7594836).ondemand_pct==17);
  unsigned flags=0;
  k.kev.fflags=2;
  publish_pressure({20,false}); pressure_apply(0,2);
  publish_pressure({80,false});
  assert(!deliver(flags) && !k.active && !k.p_pending);
  publish_pressure({20,false}); pressure_apply(0,2);
  assert(deliver(flags) && flags==2);
  k.kev.fflags=7;
  publish_pressure({10,false}); pressure_apply(0,4);
  publish_pressure({80,false});
  assert(deliver(flags) && flags==1);
  assert(observe_footprint(7,90,140)==140);
  assert(observe_footprint(7,90,100)==140);
  assert(observe_footprint(7,91,200)==200 && self().observed_peak==140);
  self()={true,false,false};
  assert(observe_footprint(7,90,80)==80);
  std::thread workers[4];
  for (unsigned i=0;i<4;i++) workers[i]=std::thread([i] {
    for (unsigned j=0;j<10000;j++) assert(observe_footprint(8,getpid(),4*j+i)>=4*j+i);
  });
  for (auto& w:workers) w.join();
  assert(observe_footprint(8,getpid(),0)==39999);
  MemoryPressure p{30,false};
  assert(p.sample(100,-1).incomplete && p.sample(100,-1).level==30);
}
"""
with tempfile.TemporaryDirectory() as d:
    cpp = Path(d) / "fixture.cpp"
    cpp.write_text(src)
    exe = Path(d) / "fixture"
    subprocess.run(shlex.split(os.getenv("CXX", "c++")) + [
        "-std=c++20", cpp, "-o", exe], check=True)
    subprocess.run([exe], check=True, timeout=10)
print("PASS 40000 concurrent peak updates, recovery-before-scan, lifetime peak, PID reuse, pressure transitions, xattr lookup, sandbox path errors, sync dispatch")
