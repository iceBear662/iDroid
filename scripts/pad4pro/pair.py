#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Build a matched pair with identical app code. Change only eventless routing.

The control takes the v0.6 condition for the first eventless swap. Keep all
current GPU-host failure handling and reference management in both binaries.
No changes to the development checkout and no install step.
"""
import os
from pathlib import Path
import shutil
import subprocess as sp
import tempfile
from zipfile import ZipFile

from lab import KEYS, OUT, ROOT, replace, signing, stage
from check_lab import require, verify

BEFORE = '    if (swap.waits.empty() && swap.signals.empty()) {'
AFTER = '    if (swap.waits.empty() && swap.signals.empty() && (!gpu::present() || gpu::kept_from_here())) {'
KERNEL = 'lib/arm64-v8a/libikernel.so'


def git(*args):
    return sp.check_output(['git',*args],cwd=ROOT,text=True).strip()


def check_pair(a,b):
    with ZipFile(a) as left, ZipFile(b) as right:
        require(set(left.namelist())==set(right.namelist()),'Entry list changed')
        diff = {n for n in left.namelist() if left.read(n)!=right.read(n)}
        # A changed binary necessarily changes its JAR digest and signature.
        diff -= {'META-INF/MANIFEST.MF','META-INF/PADLAB.SF','META-INF/PADLAB.RSA'}
        require(diff=={KERNEL},'Unexpected payload differences '+str(diff))
        print('Matched pair: only '+KERNEL+' differs.')


def build():
    os.umask(0o077)
    require(BEFORE in git('show','v0.6:kernel/iokit.cpp'),'Missing baseline branch')
    require(not git('status','--porcelain','--','kernel','app','gpu','tools','CMakeLists.txt'),
            'Unexpected local product edits')
    OUT.mkdir(parents=True,exist_ok=True)
    env=dict(os.environ,**signing(),VERSION_CODE=git('rev-list','--count','HEAD'),
             VERSION_NAME='lab-'+git('rev-parse','--short','HEAD'),CMAKE_BUILD_PARALLEL_LEVEL='6')
    with tempfile.TemporaryDirectory(dir=OUT) as tmp:
        d=Path(tmp)
        stage(d)
        # Never follow the symlink to the upstream build target.
        link=d/'build/android/ikernel'
        require(link.is_symlink(),'Unexpected build layout')
        link.unlink()
        shutil.copytree(ROOT/'kernel',d/'kernel',dirs_exist_ok=True,ignore=shutil.ignore_patterns('display_link.h'))
        shutil.copy2(ROOT/'CMakeLists.txt',d)
        shutil.copy2(ROOT/'scripts/build.sh',d/'scripts')
        for variant in ('PadLab','PadLab-control'):
            if variant.endswith('control'):
                replace(d/'kernel/iokit.cpp',AFTER,BEFORE)
            sp.run(['scripts/build.sh'],cwd=d,env=env,check=True)
            sp.run(['scripts/build-apk.sh'],cwd=d,env=env,check=True)
            apk=d/(variant+'.apk')
            (d/'build/apk/idroid.apk').replace(apk)
            verify(apk,KEYS/'official.apk')
        check_pair(d/'PadLab.apk',d/'PadLab-control.apk')
        for name in ('PadLab.apk','PadLab-control.apk'):
            (d/name).replace(OUT/name)


if __name__=='__main__':
    build()
