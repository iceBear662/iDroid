#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Test guest readability of exact APK assets inside the private Lab root."""
import argparse
import hashlib
import json
import os
from pathlib import Path
from zipfile import ZipFile
from deploy_lab import ROOT, KEYS, OUT, FILES, ORIG, verify, check_app, require, sandbox, shell
from upgrade_lab import idle, state

BUNDLE='files/mac/root/System/Library/Extensions/reims-graphics.bundle'
DIRS=['.', 'Contents','Contents/MacOS','Contents/Resources','Contents/_CodeSignature']
ASSETS=['Contents/Info.plist','Contents/MacOS/reims-graphics',
        'Contents/Resources/wire-version-3','Contents/_CodeSignature/CodeResources']
BACKUP=ROOT/'work/pad/gpu1310/plugin-modes.json'


def inspect(apk):
    command=['test "$(stat -c %a .)" = 700']
    for part in Path(BUNDLE).parts:
        command.extend([f'test ! -L {part}',f'cd {part}'])
    with ZipFile(apk) as z:
        for p in DIRS+ASSETS:
            command.append(f'test ! -L {p}')
            if p in DIRS:
                command.append(f'test -d {p}')
            else:
                digest=hashlib.sha256(z.read('assets/gpu-mac/reims-graphics.bundle/'+p)).hexdigest()
                command.extend([f'test -f {p}',f'test "$(stat -c %h {p})" = 1',
                                f'test "$(sha256sum {p} | cut -c1-64)" = {digest}'])
            command.append(f'stat -c %a {p}')
    raw=sandbox('; '.join(command)).splitlines()
    return dict(zip(DIRS+ASSETS,raw,strict=True))


def apply(modes):
    sandbox('cd '+BUNDLE+'; '+'; '.join('chmod '+modes[p]+' '+p for p in DIRS+ASSETS))


def change(variant,action):
    require(shell('getprop ro.product.model')=='OPD2409' and shell('am get-current-user')=='0','Wrong device')
    require(not shell('pidof '+ORIG+' || true'),'Official session active')
    apk=OUT/FILES[variant]
    verify(apk,KEYS/'official.apk')
    check_app(apk)
    idle()
    root=state()[-1]
    current=inspect(apk)
    original={p:'700' if p in DIRS else '600' for p in DIRS+ASSETS}
    shared={p:'755' if p in DIRS else '644' for p in DIRS+ASSETS}
    if action=='check':
        print(current)
        return
    BACKUP.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    if action=='readable' and not BACKUP.exists():
        require(current==original,'Unexpected initial modes')
        with BACKUP.open('x') as f:
            json.dump(dict(root=root,modes=current),f)
    require(json.loads(BACKUP.read_text())==dict(root=root,modes=original),'Backup mismatch')
    require(current in (original,shared),'Unexpected current modes')
    desired=shared if action=='readable' else original
    try:
        apply(desired)
        require(inspect(apk)==desired,'Plugin mode verification failed')
    except BaseException:
        apply(current)
        raise
    print('Verified',action,'and all plugin asset digests')


if __name__=='__main__':
    os.umask(0o077)
    parser=argparse.ArgumentParser()
    parser.add_argument('variant',choices=('wallpaper','video'))
    parser.add_argument('action',choices=('check','readable','restore'),default='check',nargs='?')
    parser.add_argument('--exclusive',action='store_true')
    args=parser.parse_args()
    if args.action!='check' and not args.exclusive:
        parser.error('Exclusive permission required')
    change(args.variant,args.action)
