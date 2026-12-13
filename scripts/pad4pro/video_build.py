#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Rebuild only #1310's Android payloads. No USB operations."""
import os
import subprocess as sp
import tempfile
from pathlib import Path
from check_lab import require, verify
from deploy_lab import FILES, KEYS, OUT, ROOT, sha
from wallpaper import payload_diff, repack

BASE = OUT/FILES['wallpaper']
HASH = 'aa42903f065b8ba55aea034ed905baa8ec69aa8429036f12dd5a854a4fddda3e'
KERNEL = 'lib/arm64-v8a/libikernel.so'
GPU = {'lib/arm64-v8a/libreims_vgpu.so':'lib/libreims_vgpu.so',
       'lib/arm64-v8a/libreims_vgpu_compile.so':'bin/reims-vgpu-compile'}


def check_video(candidate):
    require(sha(BASE)==HASH,'Wrong wallpaper baseline')
    payload_diff(BASE,candidate,{KERNEL,*GPU})


def build():
    os.umask(0o077)
    require(sha(BASE)==HASH,'Wrong wallpaper baseline')
    verify(BASE,KEYS/'official.apk')
    sp.run(['git','diff','--exit-code','6b10b08','--','kernel','gpu','scripts/build.sh',
            'scripts/build-gpu.sh','CMakeLists.txt'],cwd=ROOT,check=True)
    with tempfile.TemporaryDirectory(dir=OUT) as folder:
        tmp=Path(folder)
        env=dict(os.environ,CARGO_BUILD_JOBS='1',JOBS='1',CMAKE_BUILD_PARALLEL_LEVEL='1',
                 TMPDIR=str(tmp),JAVA_TOOL_OPTIONS='-XX:ActiveProcessorCount=1')
        for cmd in (['scripts/gpu-sources.sh','reims-vgpu','metal2vulkan'],
                    ['scripts/build-gpu.sh','lib'], ['scripts/build.sh']):
            sp.run(['nice','-n','15',*cmd],cwd=ROOT,env=env,check=True)
        strip=Path(env['ANDROID_NDK'])/'toolchains/llvm/prebuilt/darwin-x86_64/bin/llvm-strip'
        files={KERNEL:ROOT/'build/android/ikernel'}
        for path,src in GPU.items():
            files[path]=tmp/Path(path).name
            sp.run([strip,'-o',files[path],ROOT/'build/gpu/dist'/src],check=True)
        repack(BASE,tmp,'PadLab-video',files,env)
        check_video(OUT/FILES['video'])


if __name__=='__main__':
    build()
