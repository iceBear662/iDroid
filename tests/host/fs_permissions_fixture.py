# SPDX-License-Identifier: GPL-3.0-or-later
"""Compile the production permission decisions with controlled inode metadata."""
from pathlib import Path
import os
import shlex
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
bsd = (root / "kernel/bsd.cpp").read_text()
parent = (root / "kernel/guest_parent.h").read_text()
code = r"""
#include <cassert>
#include <cerrno>
#include <cstdint>
#include <cstring>
#include <string>
#include <fcntl.h>
#include <sys/stat.h>
#include <unistd.h>
static uint16_t mode;
static int failure; static bool supplementary;
namespace path { constexpr int kMax=4096; }
namespace proc {
struct Cred { unsigned euid,egid; };
Cred cred() { return {501,88}; }
bool has_supplementary(gid_t gid) { return supplementary && gid == 88; } }
namespace darwin {
bool g_macos_ssv=true;
constexpr char kModeAttr[] = "mode";
void apply_guest_mode(struct stat& st, const char*, int, bool, bool, bool) {
  st.st_uid = 501; st.st_gid = 88;
}
}
namespace d = darwin;
ssize_t getxattr(const char*,const char*,void* data,size_t) {
  if (failure) { errno = failure; return -1; }
  *static_cast<uint16_t*>(data) = mode;
  return sizeof mode;
}
ssize_t fgetxattr(int,const char* key,void* data,size_t len) {
  return getxattr(nullptr,key,data,len);
}
""" + parent[parent.index("inline int parent_denied"):parent.index("}  // namespace idroid")] + bsd[bsd.index("bool needs_write("):bsd.index("// Only one slot left.")] + r"""
int main(int argc, char** argv) {
  assert(argc == 2);
  int fd = open(argv[1],O_CREAT|O_RDWR,0600);
  assert(fd >= 0);
  for (mode=0; mode<=0777; ++mode) {
    for (int byfd=0; byfd<=1; ++byfd) {
      for (int flags=0; flags<3; ++flags) {
        for (int trunc=0; trunc<2; ++trunc) {
          int f=flags|(trunc?O_TRUNC:0);
          auto test=[&](int uid,int gid,int bits) {
            bool allowed=(flags==O_WRONLY || (bits&4)) &&
                         ((flags==O_RDONLY && !trunc) || (bits&2));
            assert(open_denied(argv[1],byfd?fd:-1,uid,gid,f)==(allowed?0:EACCES));
          };
          test(501,88,mode>>6);
          test(502,88,mode>>3);
          test(503,99,mode); supplementary=true; test(503,99,mode>>3); supplementary=false;
          test(0,0,7);
        }
      }
    }
  }
  mode=0555;
  int flags=O_CREAT|O_RDWR;
  assert(!restrict_creation(argv[1],flags) && flags==O_RDWR);
  flags=O_CREAT|O_EXCL;
  assert(restrict_creation(argv[1],flags)==EEXIST);
  auto absent=std::string(argv[1])+".absent";
  assert(restrict_creation(absent.c_str(),flags)==EACCES);
  mode=0600;
  assert(parent_denied(argv[1])==EACCES);
  mode=0300;
  assert(!restrict_creation(absent.c_str(),flags) && (flags&O_CREAT));
  failure=ENODATA;
  assert(!open_denied(nullptr,fd,501,88,O_RDONLY));
  failure=EIO;
  assert(open_denied(nullptr,fd,501,88,O_RDONLY)==EACCES);
  close(fd);
}
"""
with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp)
    src = path / "mode.cpp"
    src.write_text(code)
    subprocess.run(shlex.split(os.environ.get("CXX", "c++")) +
                   ["-std=c++20", src, "-o", path / "mode"], check=True)
    subprocess.run([path / "mode", path / "data"], check=True, timeout=15)
print("PASS guest file modes, truncation, groups, root, path and descriptor")
