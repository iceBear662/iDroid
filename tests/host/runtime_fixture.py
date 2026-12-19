# SPDX-License-Identifier: GPL-3.0-or-later
"""Run the real exec-close helpers and CPU sampler without booting Android."""
from pathlib import Path
import os
import shlex
import subprocess
import tempfile

kernel = Path(__file__).resolve().parents[2] / "kernel"
s = (kernel / "proc.cpp").read_text()
code = r"""
#include <cassert>
#include <initializer_list>
#include <atomic>
#include <unistd.h>
#include <fcntl.h>
#include <sys/stat.h>
#include <sys/socket.h>
#include "thread_usage.h"
namespace fileport { constexpr int kOpenFiles = 32768; }
constexpr int kLogFd = -1;
namespace kevent { int fd_closed(int) { return 0; } }
namespace trap { void net_fd_closed(int) {} }
"""
code += s[s.index("static std::atomic<mode_t> exec_types"):s.index("void record_exec_image(")]
mig = (kernel / "mig.cpp").read_text()
proc = (kernel / "proc.h").read_text()
code += r"""
#include <cstring>
#include <ctime>
namespace proc {
"""
code += proc[proc.index("struct Memory {"):proc.index("// Sum of non-PROT_NONE")]
code += r"""
}
namespace path { void format_proc_pid(char*, size_t, int, const char*) {} }
namespace vm {
uint64_t mapped_bytes() { return 1; }
constexpr uint64_t kGuestLo=0;
uint64_t guest_hi() { return 0; }
}
uint64_t host_page_size() { return 4096; }
const char* status;
int reads;
int mock_open(const char*, int) { return 1; }
int mock_close(int) { return 0; }
ssize_t mock_read(int, char* p, size_t n) {
  ++reads;
  assert(strlen(status)<n);
  strcpy(p,status);
  return strlen(status);
}
#define CLOCK_MONOTONIC_COARSE CLOCK_MONOTONIC
"""
part = mig[mig.index("void read_task_mem("):mig.index("// HOST_VM_INFO64 reports")]
code += part.replace("open(", "mock_open(").replace("read(", "mock_read(").replace("close(", "mock_close(")
code += r"""
void memory_checks() {
  status="Name: test\nVmRSS: 100 kB\nVmHWM: 150 kB\nRssAnon: 30 kB\nRssFile: 60 kB\nVmSwap: 20 kB\n";
  uint64_t v, rss, peak;
  proc::Memory m{};
  read_task_mem(0,&v,&rss,&peak);
  read_task_mem(0,&v,&rss,&peak,&m);
  assert(v>=rss && rss==102400 && peak==153600 && reads==1);
  assert(m.footprint()==51200 && m.file==61440);
  status="Name: test\nVmRSS: 100 kB\nRssAnon: 0 kB\n";
  read_task_mem(1,&v,&rss,&peak,&m);
  assert(m.footprint()==0);
  status="Name: test\nVmRSS: 100 kB\n";
  read_task_mem(1,&v,&rss,&peak,&m);
  assert(m.footprint()==rss);
}
"""
code += r"""
void mark(int fd) {
  assert(fcntl(fd, F_SETFD, FD_CLOEXEC) == 0);
  mark_exec_pipe(fd);
}
int main() {
  memory_checks();
  int a[2], b[2], p[2];
  assert(!socketpair(AF_UNIX, SOCK_STREAM, 0, a));
  assert(!socketpair(AF_UNIX, SOCK_STREAM, 0, b));
  assert(!pipe(p));
  mark(a[1]); mark(b[0]); mark(b[1]); mark(p[1]);
  assert(!fcntl(b[0], F_SETFD, 0));
  assert(dup2(a[0], b[1]) == b[1]);
  assert(!fcntl(b[1], F_SETFD, FD_CLOEXEC));
  assert(!fcntl(p[0], F_SETFD, FD_CLOEXEC));
  close_exec_pipes();
  assert(fcntl(a[1], F_GETFD) == -1 && fcntl(p[1], F_GETFD) == -1);
  assert(fcntl(b[0], F_GETFD) == 0 && fcntl(b[1], F_GETFD) == FD_CLOEXEC);
  assert(fcntl(p[0], F_GETFD) == FD_CLOEXEC);
  char c;
  assert(recv(a[0], &c, 1, MSG_DONTWAIT) == 0);
  int x[2], y[2];
  assert(!socketpair(AF_UNIX, SOCK_DGRAM, 0, x));
  assert(!socketpair(AF_UNIX, SOCK_DGRAM, 0, y));
  int alias = dup(x[0]);
  mark(x[0]); mark(alias);
  struct stat old{}, next{};
  assert(!fstat(x[0],&old) && !fstat(y[0],&next));
  for (int fd : {x[0], alias}) {
    assert(dup2(y[0],fd)==fd && !fcntl(fd,F_SETFD,FD_CLOEXEC));
    converted_socket(fd,old.st_ino,next.st_ino);
  }
  assert(!fcntl(y[0],F_SETFD,FD_CLOEXEC));
  converted_socket(y[0],old.st_ino,next.st_ino);
  close_exec_pipes();
  assert(fcntl(x[0],F_GETFD)==-1 && fcntl(alias,F_GETFD)==-1);
  assert(fcntl(y[0],F_GETFD)==FD_CLOEXEC);
  static idroid::UsageBucket buckets[1024]{};
  for (int i=0;i<1000;i++) {
    for (int tid : {20,4116,33,1045,2070,3095}) {
      auto& b=buckets[idroid::usage_bucket(tid)];
      assert(b.sample(tid,tid,1000+i*200000,1000+i*100000)==(i ? 500 : 0));
    }
  }
  auto& bucket=buckets[idroid::usage_bucket(20)];
  bucket.busy.test_and_set();
  bucket.after_fork();
  assert(bucket.sample(20,20,1000,0)==0 && bucket.sample(20,20,201000,100000)==500);
  idroid::ThreadUsage t;
  assert(t.sample(1, 3, 1000, 1000) == 0);
  assert(t.sample(1, 3, 101000, 41000) == 400);
  assert(t.sample(1, 3, 110000, 42000) == 400);
  assert(t.sample(1, 3, 201000, 151000) == 1000);
  assert(t.sample(1, 3, 301000, 151000) == 0);
  assert(t.sample(1, 3, 401000, 201000) == 500);
  assert(t.sample(2, 3, 501000, 251000) == 0);
  assert(t.sample(2, 3, 601000, 2000) == 0);
}
"""
with tempfile.TemporaryDirectory() as d:
    src = Path(d) / "test.cpp"
    src.write_text(code)
    exe = Path(d) / "test"
    subprocess.run(shlex.split(os.getenv("CXX", "c++")) + [
        "-std=c++20", "-I", kernel, src, "-o", exe], check=True)
    subprocess.run([exe], timeout=10, check=True)
print("PASS socket conversion, 6000 CPU samples, fork reset, socket EOF, pipe, fd reuse, inheritance, CPU sampling, VM accounting")
