#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Measure #1164's first query separately from the rest of application launch."""
import argparse
import re
import shlex
import subprocess as sp
import uuid
from deploy_lab import APK, KEYS, OUT, ROOT, check_app, require, runas, sandbox, sha, verify
from upgrade_lab import idle
from probe import shell


def compile_guest():
    src=ROOT/'scripts/pad4pro/color_wait.c'
    binary=OUT/'tests/color_wait'
    binary.parent.mkdir(parents=True,exist_ok=True)
    sp.run(['xcrun','-sdk','macosx','clang','-arch','arm64e','-mmacosx-version-min=27.0',
            '-O2','-Wall','-Wextra','-Werror','-framework','CoreFoundation',src,'-o',binary],check=True)
    sp.run(['codesign','-fs','-',binary],check=True)
    sp.run(['codesign','--verify','--strict',binary],check=True)
    return binary


def measure(binary):
    require(shell('getprop ro.product.model')=='OPD2409' and shell('am get-current-user')=='0','Wrong device')
    verify(APK,KEYS/'official.apk')
    libs=check_app()
    idle()
    # One immutable, unique probe path per experiment. Never run beside a live Lab boot.
    nonce='padlab-'+uuid.uuid4().hex[:12]
    guest='/private/tmp/'+nonce
    prefix='cd files/mac; test -f root/.system-volume; test ! -L root; test ! -L root/private; '
    prefix+='test -d root/private/tmp; test ! -L root/private/tmp; '
    cmd=runas(prefix+f'umask 077; set -C; cat >root{guest}')
    with binary.open('rb') as f:
        sp.run(['adb','-d','exec-in',cmd],stdin=f,check=True,timeout=30)
    require(sandbox(prefix+f'sha256sum root{guest}').split()[0]==sha(binary),'Probe digest mismatch')
    sandbox(prefix+f'chmod 700 root{guest}')
    for key in ('color','enclosure'):
        scratch=nonce+'-'+key
        result=sandbox(prefix+f'mkdir {scratch}; timeout 25 {shlex.quote(libs)}/libikernel.so '
                       f'--root "$PWD/root" --scratch "$PWD/{scratch}" --panel-port 0 {guest} {key} '
                       f'2>{scratch}.log')
        rows=re.findall(r'^PadLab '+key+r' pass=([12]) value_present=1 elapsed_ms=([0-9.]+)$',result,re.M)
        require([k for k,_ in rows]==['1','2'],'No valid guest answer')
        print(key,rows)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--exclusive',action='store_true')
    args=parser.parse_args()
    binary=compile_guest()
    if args.exclusive:
        measure(binary)
    else:
        print('Built and verified guest test. No device access.')
