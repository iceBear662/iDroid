# SPDX-License-Identifier: GPL-3.0-or-later
"""Offline preflight for an in-place PadLab update. Never installs an APK."""
import argparse
import hashlib
from pathlib import Path
import re
import subprocess
import zipfile


def require(ok, reason):
    if not ok:
        raise SystemExit(reason)


def metadata(path, tools):
    def run(tool, *args):
        return subprocess.check_output([tools / tool, *args, path], text=True)

    package = re.search(r"^package: name='([^']+)' versionCode='(\d+)'",
                        run("aapt2", "dump", "badging"), re.MULTILINE)
    require(package, f"Cannot read package metadata in {path}")
    certs = re.findall(r"^Signer #\d+ certificate SHA-256 digest: ([0-9a-fA-F]{64})$",
                       run("apksigner", "verify", "--print-certs"), re.MULTILINE)
    require(certs, f"Missing signer information in {path}")
    return package[1], int(package[2]), sorted(certs)


def digest(stream):
    h = hashlib.sha256()
    for chunk in iter(lambda: stream.read(1 << 20), b""):
        h.update(chunk)
    return h.hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("baseline", type=Path, help="Trusted installed PadLab APK")
    p.add_argument("candidate", type=Path)
    p.add_argument("--build-tools", type=Path, required=True)
    args = p.parse_args()
    name, version, cert = metadata(args.baseline, args.build_tools)
    new_name, new_version, new_cert = metadata(args.candidate, args.build_tools)
    require(name != "dev.idroid.panel" and name == new_name, "Wrong package or official application")
    require(cert == new_cert, "Signing certificate mismatch")
    require(new_version > version, "Candidate versionCode must exceed the baseline")
    libs = ["ikernel", "gpuhost", "reims_vgpu", "reims_vgpu_compile", "idroidpanel",
            "idroidrelay", "idroid_vulkan", "fwprep"]
    with zipfile.ZipFile(args.candidate) as apk:
        require(len(set(apk.namelist())) == len(apk.namelist()), "Duplicate ZIP paths")
        require(apk.testzip() is None, "APK CRC failure")
        for lib in libs:
            path = f"lib/arm64-v8a/lib{lib}.so"
            with apk.open(path) as stream:
                header = stream.read(64)
            require(len(header) == 64 and header[:6] == b"\x7fELF\x02\x01" and
                    int.from_bytes(header[18:20], "little") == 183, f"Expected ARM64 ELF in {path}")
            with apk.open(path) as stream:
                print(digest(stream), path)
        for path in ["classes.dex", "assets/daemons-mac/idroid-dns",
                     "assets/daemons-mac/idroid-mac-input",
                     "assets/audio-mac/iDroidAudio.driver/Contents/MacOS/iDroidAudio"]:
            require(apk.getinfo(path).file_size > 0, f"Empty {path}")
        prefix = "assets/gpu-mac/reims-graphics.bundle/Contents/MacOS/"
        require(any(x.filename.startswith(prefix) and x.file_size for x in apk.infolist()),
                "Missing macOS Metal executable")
    with args.candidate.open("rb") as stream:
        print(digest(stream), args.candidate)
    print(f"Preflight passed for {name} {version} -> {new_version}. Verify build provenance separately.")


if __name__ == "__main__":
    main()
