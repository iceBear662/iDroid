# SPDX-License-Identifier: GPL-3.0-or-later
"""Inject metadata storage errors into the production chmod implementation."""
from pathlib import Path
import os
import shlex
import subprocess
import tempfile

src = (Path(__file__).resolve().parents[2] / "kernel/darwin.cpp").read_text()
code = r"""
#include <cassert>
#include <cstdint>
#include <cerrno>
#include <sys/stat.h>
#include <fcntl.h>
#include <unistd.h>
bool is_read_only_host_path(const char*) {return false;}
bool is_read_only_fd(int) {return false;}
constexpr int EROFS_=EROFS;
int err(int n) {return n;}
constexpr char kModeAttr[]="mode";
int fail;
int result() {errno=fail; return fail ? -1 : 0;}
int fsetxattr(int,const char*,const void*,size_t,int) {return result();}
int setxattr(const char*,const char*,const void*,size_t,int) {return result();}
int fremovexattr(int,const char*) {return result();}
int removexattr(const char*,const char*) {return result();}
""" + src[src.index("int set_guest_mode("):src.index("constexpr const char* kOwnerAttr")] + r"""
int main(int, char** argv) {
  int fd = open(argv[1],O_CREAT|O_EXCL|O_RDWR,0600);
  assert(fd>=0);
  for (int i=0;i<2;++i) {
    auto change=[&](int bits){return set_guest_mode(i?argv[1]:nullptr,i?-1:fd,bits,true);};
    struct stat st;
    fail=ENOSPC;
    assert(change(0044)==ENOSPC);
    assert(!fstat(fd,&st) && (st.st_mode&0777)==0600);
    fail=EIO;
    assert(change(0644)==EIO);
    assert(!fstat(fd,&st) && (st.st_mode&0777)==0600);
    fail=ENODATA;
    assert(!change(0600));
    fail=0;
    assert(!change(0));
  }
  close(fd);
}
"""
with tempfile.TemporaryDirectory() as temp:
    folder = Path(temp)
    (folder / "check.cpp").write_text(code)
    subprocess.run(shlex.split(os.environ.get("CXX", "c++")) + [
        "-std=c++20", folder / "check.cpp", "-o", folder / "check"], check=True)
    subprocess.run([folder / "check", folder / "data"], check=True, timeout=15)
print("PASS chmod and fchmod metadata failure rollback")
