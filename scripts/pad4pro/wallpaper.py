#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Build a same-version APK with only the fwprep payload changed. Mac only."""
import os
import shutil
import subprocess as sp
import tempfile
from pathlib import Path
from zipfile import ZipFile
from lab import ROOT, KEYS, OUT, signing
from check_lab import require, verify
from deploy_lab import APK, sha
from upgrade_lab import validate_change

FW = 'lib/arm64-v8a/libfwprep.so'
BASE = '141180688a41796a8b724b316de66305987a4f86a03719af118a731383cc751e'
SIGNATURES = {'META-INF/MANIFEST.MF','META-INF/PADLAB.SF','META-INF/PADLAB.RSA'}


def payload_diff(base, candidate, expected=frozenset({FW})):
    with ZipFile(base) as a, ZipFile(candidate) as b:
        for apk in (a,b):
            require(len(apk.namelist()) == len(set(apk.namelist())), 'Duplicate entry')
        require(set(a.namelist()) == set(b.namelist()), 'Entry set changed')
        changes = {n for n in a.namelist() if n not in SIGNATURES and a.read(n) != b.read(n)}
        require(changes == expected, 'Unexpected payload differences '+str(changes))


def build():
    os.umask(0o077)
    require(sha(APK)==BASE, 'Use the verified December baseline')
    verify(APK,KEYS/'official.apk')
    env=dict(os.environ,GOMAXPROCS='1',GOFLAGS='-p=1',JAVA_TOOL_OPTIONS='-XX:ActiveProcessorCount=1')
    with tempfile.TemporaryDirectory(dir=OUT) as folder:
        temp=Path(folder)
        (temp/'scripts').mkdir()
        (temp/'tools').mkdir()
        shutil.copy2(ROOT/'scripts/build-fwprep.sh',temp/'scripts')
        # Export just the reviewed source at #1246, independent of later merges.
        src=sp.check_output(['git','archive','4d3e3cc','tools/fwprep'],cwd=ROOT)
        sp.run(['tar','-xf','-'],input=src,cwd=temp,check=True)
        env['TMPDIR']=str(temp)
        sp.run(['nice','-n','15','bash','scripts/build-fwprep.sh','android'],cwd=temp,env=env,check=True)
        repack(APK, temp, 'PadLab-wallpaper', {FW:temp/'build/android/fwprep'}, env)


def repack(base, temp, name, replacements, env):
    raw, aligned, candidate = [temp/(n+'.apk') for n in ('raw','aligned',name)]
    with ZipFile(base) as old, ZipFile(raw,'w') as new:
        for item in old.infolist():
            if item.filename in SIGNATURES:
                continue
            data = replacements[item.filename].read_bytes() if item.filename in replacements else old.read(item)
            new.writestr(item,data)
    sp.run(['zipalign','4',raw,aligned],env=env,check=True)
    key=signing()
    sp.run(['apksigner','sign','--ks',key['LAB_STORE'],'--ks-pass','file:'+key['LAB_PASS'],
            '--out',candidate,aligned],env=env,check=True)
    verify(candidate,KEYS/'official.apk')
    payload_diff(base,candidate,set(replacements))
    validate_change(base,candidate)
    validate_change(candidate,base)
    candidate.replace(OUT/candidate.name)


if __name__=='__main__':
    build()
