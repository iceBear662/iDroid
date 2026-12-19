# SPDX-License-Identifier: GPL-3.0-or-later
"""Compile the MIG statistics implementation with deterministic procfs samples."""
import os
from pathlib import Path
import shlex
import subprocess
import tempfile

s = (Path(__file__).resolve().parents[2] / "kernel/mig.cpp").read_text()
source = r'''
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <algorithm>
#include <vector>
#include <cassert>
#include <ctime>
struct sysinfo { unsigned long loads[3]; uint64_t freeram; uint32_t mem_unit; };
int sysinfo(struct sysinfo* si) { si->loads[0]=65536; si->loads[1]=32768; si->loads[2]=131072; return 0; }
int ncpu(){return 2;}
uint64_t host_page_size(){return 4096;}
FILE* sample(const char* path,const char*) {
 const char* data=nullptr;
 if(!strcmp(path,"/proc/stat"))data="cpu  100 2 20 50 5 2 3\\ncpu0 10 1 20 30 4 5 6\\ncpu1 40 2 50 60 7 8 9\\n";
 if(!strcmp(path,"/proc/meminfo"))data="MemFree: 160 kB\\nActive: 320 kB\\nInactive: 480 kB\\nSUnreclaim: 64 kB\\nActive(file): 320 kB\\n";
 if(!strcmp(path,"/proc/vmstat"))data="pgfault 99\\npgpgin 128\\npgpgout 160\\npswpin 24\\npswpout 32\\n";
 if(!data)return nullptr;
 FILE* f=tmpfile(); assert(f);fputs(data,f);rewind(f);return f;
}
#define fopen sample
'''.replace('\\\\n','\\n')+s[s.index('void processor_load('):s.index('uint64_t memsize()')]+s[s.index('uint32_t vm_stats('):s.index('uint32_t host_info(')]+'''
int main(){
 int32_t a[40]={};
 assert(statistics(3,a,4,false)==4);
 assert(a[0]==50 && a[1]==98 && a[2]==101 && a[3]==3);
 assert(statistics(3,a,3,false)==0);
 assert(statistics(1,a,6,false)==6 && a[0]==1000 && a[1]==500 && a[2]==2000);
 assert(statistics(2,a,15,false)==15 && a[0]==10 && a[1]==20 && a[2]==30 && a[3]==4);
 assert(a[6]==8 && a[7]==10 && a[8]==99);
 assert(statistics(4,a,38,true)==38 && a[28]==6 && a[30]==8 && a[34]==20);
 assert(statistics(4,a,15,true)==0 && statistics(99,a,40,false)==0);
 puts("statistics fixtures passed");
}
'''

with tempfile.TemporaryDirectory() as temp:
    path = Path(temp) / "stats.cpp"
    path.write_text(source)
    exe = path.with_suffix("")
    subprocess.run([*shlex.split(os.environ.get("CXX", "c++")), "-std=c++20",
                    "-fno-exceptions", "-fno-rtti", str(path), "-o", str(exe)], check=True)
    subprocess.run([str(exe)], check=True)
