#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""USB only. Default is read-only. Motion requires separate user consent."""
import argparse
import collections
import json
import math
import os
import re
import shlex
import subprocess
import time
from pathlib import Path

OFFICIAL = 'dev.idroid.panel'
LAB = 'dev.pad4pro.lab'
PKG = OFFICIAL
ROOT = Path(__file__).resolve().parents[2]


def shell(cmd):
    return subprocess.check_output(['adb', '-d', 'shell', cmd], timeout=15,
                                   text=True, errors='replace').strip()


def guard():
    focus = shell('dumpsys window | grep mCurrentFocus')
    if PKG + '/' + PKG + '.MainActivity' not in focus:
        raise SystemExit('iDroid not focused')
    if subprocess.run(['pgrep', '-x', 'scrcpy'], stdout=subprocess.DEVNULL).returncode == 0:
        raise SystemExit('Close scrcpy first')


def parse(raw):
    return {int(b) for _, b, _ in re.findall(r'(?m)^(\d+)[ \t]+(\d+)[ \t]+(\d+)\r?$', raw)
            if 0 < int(b) < 2**63-1}


def pooled(runs):
    # Never include the pause between two swipes.
    intervals = []
    for run in runs:
        stamps = sorted(set(run['present_ns']))
        intervals.extend((b-a)/1e6 for a, b in zip(stamps, stamps[1:]))
    if not intervals:
        raise ValueError('No intervals')
    d = sorted(intervals)
    return dict(intervals=len(d), fps=len(d)*1000/sum(d),
                **{f'p{p}_ms': d[math.ceil(len(d)*p/100)-1] for p in (50,95,99,100)})


def summarize(stamps):
    t = sorted(set(stamps))
    if len(t) < 2:
        raise ValueError('Insufficient presents')
    stats = pooled([dict(present_ns=t)])
    return dict(frames=len(t), span_ms=(t[-1]-t[0])/1e6, **stats)


def app_start(stat, pid, name, hz, tap, seen):
    # /proc limits comm to 15 bytes. A running app or recycled PID cannot
    # establish first launch, so retain the GPU observation on its own.
    if hz <= 0 or not stat.startswith(f'{pid} ({name[:15]}) '):
        return None
    fields = stat.rsplit(')',1)[1].split()
    if len(fields) < 20 or not fields[19].isdecimal():
        return None
    start = int(fields[19])/hz
    return start if tap <= start <= seen else None


def measure_dock(report, name):
    hz = int(shell('getconf CLK_TCK'))
    query = rf"run-as {PKG} grep -aE 'client [0-9]+ opened \([0-9]+ {name}\)' files/mac/gpu-host.log"
    # grep exit 1 means no matches. Do not swallow a missing or inaccessible log.
    query = 'set -o pipefail; (' + query + ' || test $? -eq 1) | tail -1'
    shell(f'run-as {PKG} test -r files/mac/gpu-host.log')
    previous = shell(query)
    guard()
    report.update(action='dock', app=name, clock_ticks=hz, gpu_seen_s=None, process_start_s=None)
    tap = float(shell('cat /proc/uptime; input tap 1000 1000').split()[0])
    report['tap_s'] = tap
    lower = tap
    for _ in range(100):
        lines = shell('cat /proc/uptime; '+query+' && cat /proc/uptime').splitlines()
        if len(lines) == 3 and lines[1] != previous:
            match = re.search(r'opened \((\d+) '+re.escape(name)+r'\)', lines[1])
            if not match:
                raise ValueError('Unexpected GPU client')
            seen = float(lines[-1].split()[0])
            report.update(gpu_seen_s=seen, gpu_last_absent_s=lower)
            pid = match[1]
            try:
                stat = shell(f'run-as {PKG} cat /proc/{pid}/stat')
            except subprocess.CalledProcessError:
                break
            report['process_start_s'] = app_start(stat, pid, name, hz, tap, seen)
            break
        lower = float(lines[0].split()[0])
        time.sleep(.1)
    # A window can appear without a per-app GPU connection. Only search our
    # own UID and accept one process created since this tap.
    if report['process_start_s'] is None:
        cmd = 'ps -u $(id -u) -o PID,CMD'
        rows = shell(f'run-as {PKG} sh -c '+shlex.quote(cmd))
        matches = re.findall(r'(?m)^ *([0-9]+) +'+re.escape(name)+r' *$',rows)
        if len(matches)==1:
            pid = matches[0]
            stat = shell(f'run-as {PKG} cat /proc/{pid}/stat 2>/dev/null || true')
            now = float(shell('cat /proc/uptime').split()[0])
            report['process_start_s'] = app_start(stat,pid,name,hz,tap,now)
    guard()


def snapshot():
    # Restrict /proc reads to processes identified by this app, then use its UID.
    gpu = shell(f"run-as {PKG} tail -c 1048576 files/mac/gpu-host.log")
    names = re.findall(r'client \d+ opened \((\d+) WindowServer\)', gpu)
    ids = {'panel':shell('pidof ' + PKG), 'WindowServer':names[-1] if names else ''}
    sample = {'uptime':float(shell('cat /proc/uptime').split()[0]), 'processes':{}}
    for name, pid in ids.items():
        if not pid.isdecimal():
            continue
        line = shell(f'run-as {PKG} cat /proc/{pid}/stat')
        fields = line.rsplit(')',1)[1].split()
        if name == 'WindowServer' and '(WindowServer)' not in line:
            continue
        sample['processes'][name] = dict(pid=int(pid), start=int(fields[19]),
            ticks=int(fields[11])+int(fields[12]), rss_pages=int(fields[21]))
    return sample


def layer_for(layers, pkg, direct):
    # The BLAST SurfaceView can be idle under the separate AHardwareBuffer layer.
    pattern = (re.escape('PadLab display' if pkg == LAB else 'iDroid panel') + r'#\d+'
               if direct else r'[^{}\n]*SurfaceView\[' + re.escape(pkg) + r'/[^\]]+\]\(BLAST\)#\d+')
    names = re.findall(pattern, layers)
    if len(names) != 1:
        raise SystemExit('Expected a unique target layer')
    return names[0]


def diagnostics():
    pid = shell('pidof '+LAB)
    if not pid.isdecimal():
        raise SystemExit('No unique PadLab process')
    log = shell(f'logcat -d --pid={pid} -s PadLabFrames:I')
    samples = re.findall(r'uptime=(\d+) direct=(\d+) copied=(\d+) mode=(\d+x\d+)',log)
    if not samples:
        raise SystemExit('No PadLab frame counters')
    t,d,c,mode = samples[-1]
    return dict(ms=int(t), direct=int(d), copied=int(c), mode=mode)


def motion(direct=False):
    guard()
    if 'Physical size: 2400x3392' not in shell('wm size') or 'Override' in shell('wm size'):
        raise SystemExit('Unexpected display')
    layers = shell('dumpsys SurfaceFlinger --list | grep -F -e "' + PKG + '/" -e "PadLab display#" -e "iDroid panel#"')
    layer = layer_for(layers, PKG, direct)
    command = 'dumpsys SurfaceFlinger --latency ' + shlex.quote(layer)
    previous = parse(shell(command))
    if not previous:
        raise SystemExit('No layer history')
    results = []
    for n in range(8):
        guard()
        a, b = (800, 2200) if n % 2 == 0 else (2200, 800)
        shell(f'input swipe {a} 1200 {b} 1200 700')
        time.sleep(.12)
        history = shell(command)
        period = int(history.splitlines()[0])
        current = parse(history)
        if not previous.intersection(current):
            raise SystemExit('Lost frame history')
        if not current or max(current) < max(previous):
            raise SystemExit('Invalid frame counter')
        delta = sorted(t for t in current if t > max(previous))
        results.append(dict(present_ns=delta, period_after_ns=period, **summarize(delta)))
        previous = current
    guard()
    return results


def main():
    global PKG
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['info','logs','motion','launch'], nargs='?', default='info')
    parser.add_argument('--exclusive', action='store_true')
    parser.add_argument('--dock', choices=['Calculator', 'System Settings', 'Terminal', 'TextEdit'])
    parser.add_argument('--lab',action='store_true')
    parser.add_argument('--direct',action='store_true',help='Sample the GPU display layer, never the overlay')
    args = parser.parse_args()
    PKG = LAB if args.lab else OFFICIAL
    if args.dock and (not args.exclusive or args.action != 'info'):
        parser.error('Use --exclusive --dock APP only after confirming the pointer is over its icon')
    os.umask(0o077)
    if shell('getprop ro.product.model') != 'OPD2409':
        raise SystemExit('Wrong device')
    if args.action in ('launch', 'motion') and not args.exclusive:
        parser.error('Explicit exclusive consent required')
    out = ROOT/'work/pad'/str(time.time_ns())
    out.mkdir(parents=True)
    report = {'package':PKG,'action':args.action, 'context':shell(
        'getprop ro.soc.model; getprop ro.build.version.oplusrom; wm size; wm density; '
        f'dumpsys package {PKG} | grep -E "versionName=|versionCode="; '
        'dumpsys battery | grep -E "powered:|temperature:|level:"; '
        'dumpsys thermalservice | grep "Thermal Status"; df -k /data')}
    if 'versionName=' not in report['context']:
        raise SystemExit('Requested app unavailable')
    if args.action == 'logs':
        for name in ('gpu-host.log','gpu-probe.log','ikernel.log'):
            if name == 'gpu-probe.log' and shell(f'run-as {PKG} test -f files/mac/{name} || echo absent'):
                report['optional_probe_log'] = 'absent'
                continue
            data = shell(f'run-as {PKG} tail -c 4194304 files/mac/{name}')
            (out/name).write_text(data)
            if name == 'ikernel.log':
                report['signal_exits_in_tail'] = dict(collections.Counter(
                    re.findall('guest process ends on signal (\\d+)',data)))
    if args.action == 'launch':
        if subprocess.run(['pgrep','-x','scrcpy'],stdout=subprocess.DEVNULL).returncode == 0:
            raise SystemExit('Close scrcpy first')
        report['activity'] = shell(f'cat /proc/uptime; am start -W -n {PKG}/.MainActivity; cat /proc/uptime')
    if args.action == 'motion':
        guard()
        report['clock_ticks'] = int(shell('getconf CLK_TCK'))
        report['before'] = snapshot()
        report['layer'] = 'direct' if args.direct else 'BLAST'
        if args.lab:
            report['initial'] = diagnostics()
        report['runs'] = motion(args.direct)
        if args.lab:
            report['final'] = diagnostics()
            key = 'direct' if args.direct else 'copied'
            if report['final'][key] <= report['initial'][key]:
                raise SystemExit('Target path did not advance')
        report['after'] = snapshot()
        report['pooled'] = pooled(report['runs'])
        report['end'] = shell('dumpsys battery | grep temperature; dumpsys thermalservice | grep "Thermal Status"')
    if args.dock:
        measure_dock(report, args.dock)
    (out/'result.json').write_text(json.dumps(report,indent=2))
    print(out)
    for r in report.pop('runs', []):
        print({k:round(v,2) for k,v in r.items() if k!='present_ns'})
    print(report)


if __name__ == '__main__':
    main()
