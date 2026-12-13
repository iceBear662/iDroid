#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Preserve the private Mac root on matched, same-key Lab upgrades."""
import argparse
import os
import re
import shlex
import subprocess as sp
import tempfile
from pathlib import Path
from lab import OUT, ORIG, PKG, KEYS
from check_lab import output, require, signer, verify
from deploy_lab import FILES, identity, sandbox, sha
from probe import shell

def version(apk):
    line=output('aapt2','dump','badging',apk).splitlines()[0]
    match=re.match(r"package: name='dev\.pad4pro\.lab' versionCode='(\d+)'",line)
    require(match,'Not a Lab artifact')
    return int(match[1])


def validate_change(installed, new):
    require(signer(installed)==signer(new),'Signing certificate mismatch')
    require(version(installed)<=version(new),'No downgrade permitted')


def installed_path():
    name=shell('pm path '+PKG).removeprefix('package:')
    require(re.fullmatch(r'/data/app/[^\s]+/dev\.pad4pro\.lab-[^/]+/base\.apk',name),
            'Missing or unexpected Lab install')
    return name


def state():
    host,lab=identity(ORIG),identity(PKG)
    require(host[0]!=lab[0] and host[1]!=lab[1],'UID or path collision')
    # No guest files are changed by these checks.
    root=sandbox('test "$(cat files/device)" = MacBookAir10,1; '
                 'test ! -L files/mac/root; test -f files/mac/root/sbin/launchd; '
                 'stat -c "%d:%i" files/mac/root files/mac/root/private/var')
    return host,lab,root


def idle():
    require(not shell('pidof '+PKG+' || true'),'Close Lab before upgrading')
    procs=sandbox('ps -u $(id -u) -o NAME')
    require(not re.search(r'lib(?:ikernel|gpuhost|idroidrelay|fwprep)\.so',procs),'Lab helpers active')


def upgrade(variant, exclusive):
    require(shell('getprop ro.product.model')=='OPD2409' and shell('am get-current-user')=='0',
            'Unexpected device or profile')
    new=OUT/FILES[variant]
    verify(new,KEYS/'official.apk')
    if variant == 'wallpaper':
        from wallpaper import BASE, APK, payload_diff
        require(sha(APK)==BASE, 'Original comparison APK required')
        payload_diff(APK,new)
    if variant == 'video':
        from video_build import check_video
        check_video(new)
    before=state()
    path=installed_path()
    free=int(shell('df -k /data | tail -1').split()[3])*1024
    require(free>max(1024**3,10*new.stat().st_size),'Low space for APK update')
    with tempfile.TemporaryDirectory(dir=OUT) as folder:
        old=Path(folder)/'installed.apk'
        with old.open('wb') as stream:
            sp.run(['adb','-d','exec-out','cat '+shlex.quote(path)],stdout=stream,check=True,timeout=90)
        validate_change(old,new)
        require(sha(old)==shell('sha256sum '+shlex.quote(path)).split()[0],'Installed package changed')
        if sha(old)==sha(new):
            print('Selected build already installed')
            return
        if not exclusive:
            print('Upgrade preflight passed. No write requested.')
            return
        idle()
        require(installed_path()==path,'Package changed, recheck')
        backup=OUT/('prior-'+sha(old)[:16]+'.apk')
        if not backup.exists():
            old.replace(backup)
        require(sha(backup)==shell('sha256sum '+shlex.quote(path)).split()[0],'Backup mismatch')
        sp.run(['adb','-d','install','--no-incremental','-r',new],check=True,timeout=180)
        require(state()==before,'UID or Mac directory changed')
        require(sha(new)==shell('sha256sum '+shlex.quote(installed_path())).split()[0],
                'Updated package mismatch')
        print('Verified '+variant+' APK. UID and Mac root directory identities retained.')


if __name__=='__main__':
    os.umask(0o077)
    parser=argparse.ArgumentParser()
    parser.add_argument('variant',choices=FILES)
    parser.add_argument('--exclusive',action='store_true')
    args=parser.parse_args()
    upgrade(args.variant,args.exclusive)
