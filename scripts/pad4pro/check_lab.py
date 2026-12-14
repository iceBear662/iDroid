#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Verify real APK contents and signer before any installation."""
import hashlib
import plistlib
import re
import subprocess as sp
from zipfile import ZipFile
from lab import PKG, ORIG, KEYS, OUT, ROOT


def require(ok, message):
    if not ok:
        raise ValueError(message)


def output(*args):
    return sp.check_output(args,text=True)


def signer(apk):
    certs = re.findall(r'^Signer #\d+ certificate SHA-256 digest: ([a-fA-F0-9]{64})$',
                       output('apksigner','verify','--print-certs',apk),re.M)
    require(len(certs)==1, 'Expected one verified signer')
    return certs[0]


def verify_mac_audio(z):
    path = 'assets/audio-mac/iDroidAudio.driver/Contents/'
    info = plistlib.loads(z.read(path+'Info.plist'))
    require(info.get('CFBundleExecutable') == 'iDroidAudio' and
            'MacOSX' in info.get('CFBundleSupportedPlatforms', []), 'Wrong macOS audio bundle')
    binary = z.read(path+'MacOS/iDroidAudio')
    require(len(binary) >= 32 and binary[:8] == bytes.fromhex('cffaedfe0c000001'),
            'Missing arm64 macOS audio plug-in')


def verify(apk, official, *, keys=KEYS):
    require("package: name='"+ORIG+"'" in output('aapt2','dump','badging',official),
            'Reference APK is not the installed package')
    cert = signer(apk)
    pub = sp.check_output(['keytool','-exportcert','-alias','padlab','-keystore',
                           keys/'padlab.p12','-storepass:file',keys/'padlab.pass'])
    require(cert == hashlib.sha256(pub).hexdigest(), 'Not the dedicated signing key')
    require(cert != signer(official), 'Signer overlaps official version')
    if (ROOT/'build/apk/idroid.apk').is_file():
        require(cert != signer(ROOT/'build/apk/idroid.apk'), 'Shared upstream debug key')
    manifest = output('aapt2','dump','xmltree',apk,'--file','AndroidManifest.xml')
    shortcut = output('aapt2','dump','xmltree',apk,'--file','res/xml/shortcuts.xml')
    for token in [f'package="{PKG}"',PKG+'.logs',PKG+'.settings','allowBackup']:
        require(token in manifest, 'Missing manifest field '+token)
    require('sharedUserId' not in manifest and 'InstallActivity' not in manifest and
            'android.intent.action.SEND' not in manifest and ORIG not in manifest+shortcut and
            re.search(r'allowBackup[^\n]*=false',manifest), 'Isolation failure')
    require(PKG+'.SettingsActivity' in shortcut and PKG in shortcut,'Shortcut mismatch')
    labels = output('aapt2','dump','badging',apk)
    require("application-label:'PadLab'" in labels and
            f"launchable-activity: name='{PKG}.MainActivity'" in labels,'Wrong launcher')
    with ZipFile(apk) as z:
        require(z.testzip() is None, 'Corrupt APK')
        verify_mac_audio(z)
        dex = z.read('classes.dex')
        require(b'Ldev/pad4pro/lab/BundleAssets;' in dex, 'Missing upstream bundle permission repair')
        require(ORIG.encode() not in dex and b'dev/idroid/panel' not in dex and
                b'@dev.pad4pro.lab.gpu' in dex and b'dev.pad4pro.lab.logs' in dex,
                'Stale application identity')
        for lib in ('libidroidpanel','libidroidrelay'):
            code = z.read('lib/arm64-v8a/'+lib+'.so')
            require(b'pad4pro-lab-display' in code and b'idroid-display' not in code,
                    'Display socket mismatch')
            if lib == 'libidroidpanel':
                require(b'PadLab display\x00' in code and b'PadLab display host\x00' in code and
                        b'iDroid panel' not in code, 'Unexpected display layer names')
                for method in ('setSurface','setPacing','onScreenNative','setFrameRate','setPanel','setAlpha','frameCount','frameSizeNative'):
                    require(('Java_dev_pad4pro_lab_DisplayLink_'+method).encode() in code, 'JNI mismatch')
        for lib in ['libgpuhost','libikernel','libfwprep','libreims_vgpu','libreims_vgpu_compile']:
            require(z.getinfo('lib/arm64-v8a/'+lib+'.so').file_size>0,lib)
        for asset in ['daemons-mac/idroid-dns','gpu-mac/reims-graphics.bundle/Contents/MacOS/reims-graphics']:
            require(z.getinfo('assets/'+asset).file_size>0,asset)
    print('PadLab identity, signer, DEX, JNI, display sockets, guest dependencies verified')
    print('SHA256',hashlib.sha256(apk.read_bytes()).hexdigest())


if __name__ == '__main__':
    verify(OUT/'PadLab.apk',KEYS/'official.apk')
