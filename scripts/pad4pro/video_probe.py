#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Compile locally by default. Run only with consent and an idle Lab sandbox."""
import argparse
import os
import re
import shlex
import subprocess as sp
import uuid
from deploy_lab import FILES, KEYS, OUT, ROOT, ORIG, check_app, require, runas, sandbox, sha, verify
from upgrade_lab import idle, state
from probe import shell

BINARY=OUT/'tests/video_probe'


def compile_guest():
    BINARY.parent.mkdir(parents=True, exist_ok=True)
    shader=ROOT/'work/src/reims-vgpu/crates/reims-vgpu-vulkan/metallibs/ycbcr_probe.metallib'
    require(sha(shader)=='7666fd31ee2c837462d95728c55186890031fdbb1bfc3794bb7a0979b7bc2084',
            'Review upstream shader version')
    frameworks=[arg for f in ('Foundation','IOSurface','Metal','IOKit') for arg in ('-framework',f)]
    sp.run(['nice','-n','15','xcrun','-sdk','macosx','clang','-arch','arm64e',
            '-mmacosx-version-min=27.0','-fobjc-arc','-Wall','-Wextra','-Werror',
            *frameworks,'-Wl,-sectcreate,__DATA,__metallib,'+str(shader),ROOT/'scripts/pad4pro/video_probe.m','-o',BINARY],check=True)
    sp.run(['codesign','-fs','-',BINARY],check=True)
    sp.run(['codesign','--verify','--strict',BINARY],check=True)


def measure(variant):
    require(shell('getprop ro.product.model')=='OPD2409' and shell('am get-current-user')=='0','Wrong device')
    require(not shell('pidof '+ORIG+' || true'),'Official session active')
    apk=OUT/FILES[variant]
    verify(apk,KEYS/'official.apk')
    libs=shlex.quote(check_app(apk))
    idle()
    state()
    nonce='video-'+uuid.uuid4().hex[:12]
    guest='/private/tmp/'+nonce
    prefix='cd files/mac; test ! -L root/private; test -d root/private/tmp; test ! -L root/private/tmp; '
    with BINARY.open('rb') as f:
        sp.run(['adb','-d','exec-in',runas(prefix+'umask 077; set -C; cat >root'+guest)],
               stdin=f,check=True,timeout=30)
    require(sandbox(prefix+'sha256sum root'+guest).split()[0]==sha(BINARY),'Probe digest mismatch')
    # The test host and each guest use unique scratch directories. Never use the app's live socket.
    result=sandbox(prefix+f'''
chmod 755 root{guest}
mkdir {nonce}
root="$PWD/root"
cd {nonce}
mkdir tmp initial desktop
export HOME="$PWD" TMPDIR="$PWD/tmp"
socket=@dev.pad4pro.lab.{nonce}
{libs}/libgpuhost.so -v --mode 2560x1810 "$socket" >host.log 2>&1 </dev/null &
host=$!
trap 'kill "$host" 2>/dev/null || true; wait "$host" 2>/dev/null || true' EXIT
i=0
until grep -q "listening on" host.log; do
    kill -0 "$host"
    i=$((i+1)); test "$i" -lt 150; sleep 0.1
done
for role in initial desktop; do
    status=0
    timeout -k 3 35 {libs}/libikernel.so --root "$root" --scratch "$PWD/$role" --panel-port 0 \
        --gpu "$socket" {guest} "$role" >"$role.log" 2>&1 || status=$?
    grep "^PadVideo " "$role.log" || true
    echo "exit $role $status"
done
''')
    print(nonce, result, sep='\n')
    return re.findall(r'^exit (initial|desktop) (\d+)$',result,re.M)==[('initial','0'),('desktop','0')]


if __name__=='__main__':
    os.umask(0o077)
    parser=argparse.ArgumentParser()
    parser.add_argument('--exclusive', action='store_true')
    parser.add_argument('--variant', choices=FILES)
    args=parser.parse_args()
    if args.exclusive and not args.variant:
        parser.error('Choose installed variant explicitly')
    compile_guest()
    if args.exclusive and not measure(args.variant):
        raise SystemExit('One or more guest checks failed')
