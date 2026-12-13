#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Fresh install only. Does not launch, stop, update, uninstall or change settings."""
import argparse
import hashlib
import os
import re
import shlex
import subprocess as sp
import uuid
import zlib
from lab import ROOT, PKG, ORIG, OUT, KEYS
from check_lab import require, verify
from probe import shell

FIRMWARE = ROOT/'work/pad/mac-fresh'
MEMBERS = {'DeviceTree.j313ap.im4p':43208,'141-12233-179.dmg':54525952,
           '141-12293-176.dmg.aea':2415919104,'141-12228-174.dmg.aea':11274289152}
# CRC-32 and uncompressed sizes from the Apple 26B131 ZIP central directory.
CRC = {'DeviceTree.j313ap.im4p':0xbbc170e3, '141-12233-179.dmg':0x14289136,
       '141-12293-176.dmg.aea':0xc49342c8, '141-12228-174.dmg.aea':0x8906fe31}
FILES = {'upstream':'PadLab.apk', 'control':'PadLab-control.apk',
         'wallpaper':'PadLab-wallpaper.apk', 'video':'PadLab-video.apk'}
APK = OUT/FILES['upstream']


def cache():
    hashes = {}
    for name,size in MEMBERS.items():
        p = FIRMWARE/name
        require(p.is_file() and not p.is_symlink() and p.stat().st_size==size,'Missing or incomplete '+name)
        digest, crc = hashlib.sha256(), 0
        with p.open('rb') as f:
            while data := f.read(4*1024*1024):
                digest.update(data)
                crc = zlib.crc32(data,crc)
        require(crc==CRC[name],'Cache checksum mismatch '+name)
        hashes[name] = digest.hexdigest()
        print('26B131 cache OK:',name,flush=True)
    return hashes


def runas(cmd):
    return 'run-as '+PKG+' sh -c '+shlex.quote('set -e; '+cmd)


def sandbox(cmd, timeout=300):
    return sp.check_output(['adb','-d','shell',runas(cmd)],text=True,timeout=timeout).strip()


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def identity(pkg):
    uid = shell('run-as '+pkg+' id -u')
    path = shell('run-as '+pkg+' pwd')
    require(uid.isdecimal() and int(uid)>=10000 and
            path in ('/data/user/0/'+pkg,'/data/data/'+pkg),'Unexpected UID or directory')
    return uid,path


def check_storage():
    free = int(shell('df -k /data | tail -1').split()[3])*1024
    require(free>65000000000,'Insufficient space for fresh Mac system')
    print('Available GiB',round(free/2**30,1),flush=True)


def install():
    require(not shell('pm list packages '+PKG),'Lab package already present. Will not replace.')
    before = identity(ORIG)
    check_storage()
    sp.run(['adb','-d','install','--no-incremental',APK],check=True,timeout=180)
    require(identity(ORIG)==before,'Official identity changed')
    check_app()


def check_app(apk=APK):
    uid,path = identity(PKG)
    official_uid,official_path = identity(ORIG)
    require(uid!=official_uid and path!=official_path,'Application identity collision')
    base = shell('pm path '+PKG).removeprefix('package:')
    require(re.fullmatch(r'/data/app/[^\s]+/dev\.pad4pro\.lab-[^/]+/base\.apk',base),
            'Unexpected installed package path')
    require(shell('sha256sum '+shlex.quote(base)).split()[0]==sha(apk),'Installed APK mismatch')
    require('versionName=0.6\n' in shell('dumpsys package '+ORIG+' | grep versionName')+'\n',
            'Reconfirm official build')
    print('Different UIDs and data roots, installed lab SHA256 verified',flush=True)
    return base.rsplit('/',1)[0]+'/lib/arm64'


def stage_file(p, digest, dest):
    # ADB exec-in may return before the USB queue has drained. If a check
    # timed out, reverify our own uniquely named complete transfer first.
    listing = sandbox(f'for f in {dest} {dest}.*; do test ! -L "$f"; '
                      'if test -f "$f"; then stat -c "%s %n" "$f"; fi; done',timeout=1200)
    candidates = []
    for line in listing.splitlines():
        size, path = line.split(' ',1)
        if path == dest:
            require(int(size)==p.stat().st_size and
                    sandbox('sha256sum '+dest,timeout=1200).split()[0]==digest,
                    'Existing staged image mismatch')
            return
        if re.fullmatch(re.escape(dest)+r'\.[0-9a-f]{32}',path) and int(size)==p.stat().st_size:
            candidates.append(path)
    for tmp in candidates:
        if sandbox('sha256sum '+tmp,timeout=1200).split()[0]==digest:
            print('Recovered verified USB transfer',p.name,flush=True)
            break
    else:
        tmp = dest+'.'+uuid.uuid4().hex
        print('USB transfer',p.name,flush=True)
        with p.open('rb') as f:
            sp.run(['adb','-d','exec-in',runas('umask 077; set -C; cat > '+tmp)],stdin=f,check=True,timeout=1200)
        require(sandbox('sha256sum '+tmp,timeout=1200).split()[0]==digest,'USB hash mismatch')
    sandbox(f'test ! -e {dest}; test ! -L {dest}; mv {tmp} {dest}')


def stage():
    libs = check_app()
    check_storage()
    require(not shell('pidof '+PKG+' || true'),'Lab is running')
    hashes = cache()
    sandbox('test ! -L files; test ! -L files/mac; mkdir -p files/mac; cd files/mac; test ! -e root; test ! -L root; '
            'test ! -e ../device; test ! -L ../device; test ! -L firmware; mkdir -p firmware')
    for name in MEMBERS:
        p = FIRMWARE/name
        digest = hashes[name]
        dest = 'files/mac/firmware/'+name
        stage_file(p, digest, dest)
        print('SHA256 matched',name,flush=True)
    # Upstream fwprep ls caches Apple's public archive material beside the
    # matching image. Android background processes may have no DNS.
    for name in MEMBERS:
        if not name.endswith('.aea'):
            continue
        key = FIRMWARE/(name+'.key')
        if key.exists():
            require(not key.is_symlink() and key.is_file() and 0 < key.stat().st_size < 8192,
                    'Invalid archive cache')
            stage_file(key,sha(key),'files/mac/firmware/'+key.name)
    tmp = 'stage-'+uuid.uuid4().hex
    command = runas(f'cd files/mac; test ! -e root; test ! -e {tmp}; '
                    f'{shlex.quote(libs)}/libfwprep.so install -firmware "$PWD/firmware" '
                    f'-root "$PWD/{tmp}" -ikernel {shlex.quote(libs)}/libikernel.so '
                    f'-device MacBookAir10,1 >{tmp}.progress 2>{tmp}.log')
    print('Preparing fresh guest in Lab only:',tmp,flush=True)
    sp.run(['adb','-d','shell',command],check=True,timeout=1800)
    sandbox(f'cd files/mac; grep -q "^step done" {tmp}.progress; test -f {tmp}/sbin/launchd; '
            f'test -f {tmp}/.system-volume; test -f {tmp}/private/var/.data-volume; '
            f'test ! -e root; test ! -L root; mv {tmp} root; '
            'set -C; printf MacBookAir10,1 > ../device; touch setup-by-script')
    print('Fresh root ready. No app launched.')


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('action', choices=['check','install','stage','cache'])
    parser.add_argument('--exclusive',action='store_true')
    parser.add_argument('--variant', choices=FILES, default='upstream')
    args=parser.parse_args()
    if args.variant!='upstream' and args.action!='check':
        parser.error('--variant only selects the APK for a read-only check')
    if args.action=='cache':
        cache()
        return
    if args.action!='check' and not args.exclusive:
        parser.error('Exclusive permission required')
    os.umask(0o077)
    require(shell('getprop ro.product.model')=='OPD2409','Wrong device')
    require(shell('am get-current-user')=='0','Unexpected Android profile')
    apk=OUT/FILES[args.variant]
    verify(apk,KEYS/'official.apk')
    if args.action=='check':
        check_storage()
        identity(ORIG)
        if shell('pm list packages '+PKG):
            check_app(apk)
    elif args.action=='install':
        install()
    else:
        stage()


if __name__=='__main__':
    main()
