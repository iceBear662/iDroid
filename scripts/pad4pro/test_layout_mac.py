#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Extract the pure layout code from iDroid and run #1310's cases on Darwin.

The full Linux test uses ucontext and mmap APIs that Darwin does not offer.
This covers layout arithmetic only, with the alignment supplied by the tests.
"""
import subprocess as sp
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OLD, NEW = '948f5bd', 'e3c0e36'


def source(ref, name):
    return sp.check_output(['git', 'show', ref+':'+name], cwd=ROOT, text=True)


def run(folder, ref):
    tests = source(NEW, 'tests/host/iosurfacetest.cpp')
    begin = tests.index('  // Extended-border 4K')
    cases = tests[begin:tests.index('  if (failures)', begin)]
    if ref == OLD:
        # The old parser discards PlaneBase, so omit the two extra fields.
        cases = cases[:cases.index('    check(iosurface::layout(p)')]
        for tail in (', 0x200, true}', ', 0x1151200, true}'):
            if cases.count(tail) != 1:
                raise ValueError('Unexpected test fixture')
            cases = cases.replace(tail, '}')
        cases += '    check(!iosurface::layout(p), "old layout rejected 4K example");\n  }'
    for name in ('iosurface.h', 'vm.h'):
        (folder/name).write_text(source(ref, 'kernel/'+name))
    code = source(ref, 'kernel/iosurface.cpp')
    rows = code[code.index('uint64_t align('):code.index('\n}',code.index('bool layout_rows('))+2]
    layout = code[code.index('void compress_normalize('):code.index('void port_gone(')]
    cpp = folder/'layout.cpp'
    cpp.write_text(r'''// SPDX-License-Identifier: GPL-3.0-or-later
#include <algorithm>
#include <cstdio>
#include "iosurface.h"
#include "vm.h"
namespace idroid::gpu { uint64_t g_rows=64; uint64_t surface_row_alignment(){return g_rows;} }
namespace idroid::iosurface { namespace {
''' + rows + '\n' + layout + r'''
}
using namespace idroid;
int failures=0;
void check(bool ok,const char* msg){printf("%d %s\n",ok,msg);failures+=!ok;}
int main(){
''' + cases + 'return failures;}')
    sp.run(['nice','-n','15','clang++','-std=c++20','-O0',cpp,'-o',folder/'layout'],check=True)
    sp.run([folder/'layout'],check=True)


if __name__ == '__main__':
    out = ROOT/'build/pad4pro'
    out.mkdir(parents=True, exist_ok=True)
    for ref in (OLD, NEW):
        with tempfile.TemporaryDirectory(dir=out) as folder:
            run(Path(folder), ref)
