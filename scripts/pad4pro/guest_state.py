#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Inspect selectors and registry fields only. No boot, credentials or guest data export."""
import argparse
import json
import shlex
from probe import LAB, OFFICIAL, shell
from check_lab import require
from deploy_lab import identity

AERIAL = '/System/Library/Wallpapers/.default/DefaultAerial'
FIELDS = ('housing-color', 'syscfg-v2-data')


def inspect(pkg):
    require(pkg in (OFFICIAL, LAB), 'Unknown package')
    require(shell('getprop ro.product.model') == 'OPD2409' and
            shell('am get-current-user') == '0', 'Unexpected device or profile')
    identity(pkg)
    # Never follow absolute symlinks into Android. Compare their literal targets.
    command = f"""set -e
test "$(cat files/device)" = MacBookAir10,1
test ! -L files/mac/root
cd files/mac/root/System/Library
cd CoreServices
check() {{ if "$@"; then echo yes; else echo no; fi; }}
check test -L DefaultDesktop.heic
check test -e DefaultDesktop.heic
check test "$(readlink DefaultDesktop.heic 2>/dev/null)" = {AERIAL}.heic
check test "$(readlink DefaultDesktop.heic.idroid-original 2>/dev/null)" = {AERIAL}.heic
check test "$(readlink DefaultBackground.jpg 2>/dev/null)" = {AERIAL}.jpg
cd ..
jpeg=Wallpapers/.default/DefaultAerial.jpg
test ! -L "$jpeg"
test -f "$jpeg"
check test -s "$jpeg"
reg=Caches/idroid/registry.bin
test ! -L "$reg"
test -s "$reg"
for field in {' '.join(FIELDS)}; do
    if grep -aqF "$field" "$reg"; then echo yes; else test $? = 1; echo no; fi
done"""
    raw = shell('run-as '+pkg+' sh -c '+shlex.quote(command))
    return parse(raw)


def parse(raw):
    rows = raw.splitlines()
    require(len(rows) == 8 and set(rows) <= {'yes','no'}, 'Incomplete guest checks')
    link, present, stock, saved, jpg, image, color, cfg = [r == 'yes' for r in rows]
    return dict(stock_heic=stock, saved_heic=saved, jpeg_available=jpg and image,
                jpeg_selected=not (link or present) and saved and jpg and image,
                registry_fields=dict(zip(FIELDS, (color, cfg))))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--lab', action='store_true')
    pkg = LAB if parser.parse_args().lab else OFFICIAL
    print(json.dumps({pkg:inspect(pkg)}, indent=2))
