#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Stage a private test app. Never edit upstream paths or deploy an APK."""
from pathlib import Path
import os
import secrets
import shutil
import subprocess as sp
import tempfile

ROOT = Path(__file__).resolve().parents[2]
PKG = 'dev.pad4pro.lab'
ORIG = 'dev.idroid.panel'
KEYS = ROOT/'work/pad/sign'
OUT = ROOT/'build/pad4pro'
ICON = """<vector xmlns:android="http://schemas.android.com/apk/res/android"
 android:width="108dp" android:height="108dp" android:viewportWidth="108" android:viewportHeight="108">
 <path android:fillColor="#56DDCB" android:pathData="M28,33H80V69H28Z M33,38V64H75V38Z" android:fillType="evenOdd"/>
 <path android:fillColor="#FFFFFF" android:pathData="M42,74H66V78H42Z M41,43L51,51L41,59L38,55L44,51L38,47Z M53,55H68V59H53Z"/>
</vector>
"""


def replace(path, old, new):
    s = path.read_text()
    if s.count(old) != 1:
        raise RuntimeError(f'Review upstream change in {path.name}: {old!r}')
    path.write_text(s.replace(old, new))


def stage(d, build_root=ROOT/'build'):
    shutil.copytree(ROOT/'app', d/'app')
    for src in ['kernel/display_link.h','tools/display-relay.c','scripts/build-apk.sh',
                'scripts/build-fwprep.sh','LICENSE']:
        p = d/src
        p.parent.mkdir(exist_ok=True)
        shutil.copy2(ROOT/src,p)
    (d/'tools/fwprep').symlink_to(ROOT/'tools/fwprep')
    (d/'build/android').mkdir(parents=True)
    for folder in ['gpu','camera','guest-dns','guest-installer','guest-location','guest-audio','guest-audio-mac','android/ikernel']:
        (d/'build'/folder).symlink_to(build_root/folder)
    for p in (d/'app').rglob('*'):
        if p.suffix in ('.java','.xml','.c'):
            text = p.read_text().replace(ORIG,PKG).replace('dev_idroid_panel','dev_pad4pro_lab')
            if p.suffix == '.xml':
                text = text.replace('iDroid','PadLab')
            p.write_text(text)
    res = d/'app/res/drawable'
    for icon in ['foreground','monochrome']:
        (res/f'ic_launcher_{icon}.xml').write_text(ICON)
    java = d/'app/src/dev/idroid/panel'
    shutil.copy2(ROOT/'scripts/pad4pro/BootAnimation.java.in',java/'BootAnimation.java')
    shutil.copy2(ROOT/'scripts/pad4pro/MacUnicodeHex.java.in',java/'MacUnicodeHex.java')
    # Do not register an alternate IPA share target or handle external imports.
    manifest = d/'app/AndroidManifest.xml'
    s = manifest.read_text()
    begin = s.index('<activity\n            android:name=".InstallActivity"')
    end = s.index('</activity>',begin)+len('</activity>')
    manifest.write_text(s[:begin]+s[end:])
    # v0.9 serves the panel and audio over sockets in this app's private directory,
    # so the old TCP port-range isolation is no longer needed.
    kernel = java/'Kernel.java'
    replace(d/'kernel/display_link.h','"idroid-display"','"pad4pro-lab-display"')
    replace(d/'app/jni/display.c','ASurfaceControl_create(new_parent, "iDroid panel")',
            'ASurfaceControl_create(new_parent, "PadLab display")')
    replace(d/'app/jni/display.c','ASurfaceControl_createFromWindow(new_window, "iDroid panel host")',
            'ASurfaceControl_createFromWindow(new_window, "PadLab display host")')
    # Guest audio must not change the user's Android media volume.
    main = java/'MainActivity.java'
    for activity in (main, java/'SetupActivity.java'):
        replace(activity, 'UpdateCheck.onLaunch(this);', '// Lab does not offer upstream packages.')
    s = main.read_text()
    a = s.index('    private void applyGuestVolume() {')
    b = s.index('\n    }',a)
    main.write_text(s[:a]+'    private void applyGuestVolume() {\n        // Lab leaves the host volume unchanged.'+s[b:])
    # Reuse the app's existing once-per-second sampler. Counts are submissions, not FPS.
    replace(java/'PanelView.java',
            '''                stats.sample(android.os.SystemClock.elapsedRealtime(), DisplayLink.frames() + linkFrames - linkBaseline,
                        externalHolder == null ? hz : 0);
''',
            '''                stats.sample(android.os.SystemClock.elapsedRealtime(), DisplayLink.frames() + linkFrames - linkBaseline,
                        externalHolder == null ? hz : 0);
            if (mac) {
                long size = DisplayLink.frameSize();
                android.util.Log.i("PadLabFrames", "uptime=" + android.os.SystemClock.elapsedRealtime()
                    + " direct=" + DisplayLink.frames() + " copied=" + linkFrames
                    + " mode=" + (size >>> 32) + "x" + (size & 0xffffffffL));
            }
''')
    replace(kernel, 'cmd.add("--panel");',
            '''Log.i("PadLabFrames", "requested=" + geom[0] + "x" + geom[1] + "@" + geom[2]);
            cmd.add("--panel");''')
    # ColorOS forces its secure keyboard for VISIBLE_PASSWORD, and NO_SUGGESTIONS makes
    # suggestion-driven IME languages such as Chinese unavailable. Use an ordinary text field.
    replace(java/'MacControls.java',
            '''            outAttrs.inputType = InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_VISIBLE_PASSWORD
                    | InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS;
''',
            '''            outAttrs.inputType = InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_NORMAL;
''')
    # Forward non-ASCII IME commits through macOS Unicode Hex Input, which the guest selects.
    replace(java/'MacControls.java',
            '''    private void typeText(CharSequence text) {
        for (int i = 0; i < text.length(); i++) typeChar(text.charAt(i));
    }

''',
            '''    private void typeText(CharSequence text) {
        for (int i = 0; i < text.length(); ) {
            int codePoint = Character.codePointAt(text, i);
            i += Character.charCount(codePoint);
            if (codePoint <= 0x7F) typeChar((char) codePoint);
            else typeUnicodeHex(codePoint);
        }
    }

    /**
     * macOS Unicode Hex Input: hold Option while typing four hex digits for each UTF-16
     * code unit. The guest must have selected that input source.
     */
    private void typeUnicodeHex(int codePoint) {
        int[] units = MacUnicodeHex.utf16Units(codePoint);
        releaseLatchedModifiers();
        sendHid(HID_LALT, true);
        for (int unit : units) {
            for (int shift = 12; shift >= 0; shift -= 4) {
                int usage = MacUnicodeHex.hexUsage((unit >> shift) & 0xF);
                sendHid(usage, true);
                sendHid(usage, false);
            }
        }
        sendHid(HID_LALT, false);
    }

''')
    apk = d/'scripts/build-apk.sh'
    s = apk.read_text()
    a = s.index('KS=build/debug.keystore')
    b = s.index('ls -l "$O/idroid.apk"',a)
    apk.write_text(s[:a]+'''"$BT/apksigner" sign --ks "$LAB_STORE" --ks-pass file:"$LAB_PASS" --out "$O/idroid.apk" "$O/aligned.apk"
'''+s[b:])


def signing(keys=KEYS, *, create=True):
    if create:
        keys.mkdir(parents=True,exist_ok=True)
    store, pw = keys/'padlab.p12', keys/'padlab.pass'
    if create and not store.exists() and not pw.exists():
        with pw.open('x') as f:
            f.write(secrets.token_urlsafe(36)+'\n')
        sp.run(['keytool','-genkeypair','-keystore',store,'-storetype','PKCS12',
                '-storepass:file',pw,'-alias','padlab','-keyalg','RSA','-keysize','3072',
                '-validity','10000','-dname','CN=PadLab Local Development'],check=True)
    if not all(p.is_file() and not p.is_symlink() and not p.stat().st_mode & 0o077 for p in (store,pw)):
        raise RuntimeError('Check private signing material')
    return dict(LAB_STORE=str(store),LAB_PASS=str(pw))


if __name__ == '__main__':
    os.umask(0o077)
    OUT.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory(dir=OUT) as temp:
        d=Path(temp)
        stage(d)
        env=dict(os.environ, **signing(), VERSION_NAME='lab-'+sp.check_output(
            ['git','describe','--always','--dirty'],cwd=ROOT,text=True).strip(),
            VERSION_CODE=sp.check_output(['git','rev-list','--count','HEAD'],cwd=ROOT,text=True).strip())
        sp.run(['scripts/build-apk.sh'],cwd=d,env=env,check=True)
        apk=d/'build/apk/idroid.apk'
        sp.run(['apksigner','verify',apk],check=True)
        apk.replace(OUT/'PadLab.apk')
