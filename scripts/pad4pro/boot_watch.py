#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Time cold Lab GPU clients on device uptime. No screenshots, input or login."""
import argparse
import json
import os
import re
import shlex
import time
import subprocess
from probe import shell, LAB, OFFICIAL, ROOT, app_start
from check_lab import require
from deploy_lab import runas
from upgrade_lab import idle, state, installed_path, sha, FILES, OUT

NAMES = ('WindowServer', 'loginwindow', 'SecurityAgent', 'WallpaperAgent', 'Finder')
PATTERN = r'client [0-9]+ opened \(([0-9]+) ('+'|'.join(NAMES)+r')\)'


def collect(raw, launch, hz, seen, lower):
    rows = raw.splitlines()
    before, after = [float(line.split()[0]) for line in (rows[0], rows[-1])]
    require(launch <= before <= after, 'Invalid clock')
    for pid, name in re.findall(PATTERN, raw):
        if name in seen:
            continue
        stat = shell(f'run-as {LAB} cat /proc/{pid}/stat 2>/dev/null || true')
        start = app_start(stat, pid, name, hz, launch, after)
        # Gpu.start replaces the old log. Ignore the prior boot until the
        # PID, name and kernel creation time all belong to this boot.
        if start is not None:
            seen[name] = dict(created_s=round(start-launch,3),
                              gpu_interval_s=[round(max(start,lower)-launch,3),round(after-launch,3)])
            print(name, seen[name], flush=True)
    return before


def observe(variant):
    require(shell('getprop ro.product.model')=='OPD2409' and shell('am get-current-user')=='0',
            'Unexpected device or profile')
    require(subprocess.run(['pgrep','-x','scrcpy'],stdout=subprocess.DEVNULL).returncode == 1,
            'Close scrcpy first')
    state()
    require(shell('sha256sum '+shlex.quote(installed_path())).split()[0]==sha(OUT/FILES[variant]),'Wrong variant')
    require(not shell('pidof '+OFFICIAL+' || true'), 'Official session still active')
    idle()
    hz = int(shell('getconf CLK_TCK'))
    out = ROOT/'work/pad'/str(time.time_ns())
    out.mkdir(parents=True)
    activity = shell(f'cat /proc/uptime; am start -W -n {LAB}/.MainActivity; cat /proc/uptime')
    require('Status: ok' in activity and 'LaunchState: COLD' in activity, 'Not a cold launch')
    launch = lower = float(activity.split()[0])
    seen = {}
    report = dict(variant=variant, launch_uptime_s=launch, activity=activity, clients=seen)
    print(out, launch, flush=True)
    query = runas("if test -f files/mac/gpu-host.log; then grep -aE '"+PATTERN+
                  "' files/mac/gpu-host.log || test $? -eq 1; fi")
    deadline = time.monotonic()+180
    while time.monotonic() < deadline:
        raw = shell('cat /proc/uptime; '+query+' && cat /proc/uptime')
        lower = collect(raw, launch, hz, seen, lower)
        (out/'boot.json').write_text(json.dumps(report, indent=2))
        if 'Finder' in seen:
            break
        time.sleep(.5)
    print('GPU observations only. Visual confirmation is separate.')


if __name__ == '__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument('variant', choices=FILES)
    parser.add_argument('--exclusive', action='store_true', required=True)
    observe(parser.parse_args().variant)
