#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
# Runs standalone native tests. No APK, firmware or running guest required.
set -eu
if [ "$#" -ne 2 ] || [ -z "$1" ]; then
  echo "usage: sh run-fs-device-check.sh SERIAL DIRECTORY_WITH_TEST_BINARIES" >&2
  exit 2
fi
serial=$1
cd "$2"
for f in pathtest workqtest; do
  [ -s "$f" ] || { echo "missing $f" >&2; exit 2; }
done
device() { adb -s "$serial" "$@"; }
abi=$(device shell getprop ro.product.cpu.abilist | tr -d '\r')
case ",$abi," in *,arm64-v8a,*) ;; *) echo "arm64-v8a required" >&2; exit 2;; esac
api=$(device shell getprop ro.build.version.sdk | tr -d '\r')
case "$api" in ''|*[!0-9]*) exit 2;; esac
[ "$api" -ge 33 ] || { echo "Android API 33 or newer required" >&2; exit 2; }
dir=$(device shell mktemp -d /data/local/tmp/idroid-fs.XXXXXXXX | tr -d '\r')
suffix=${dir#/data/local/tmp/idroid-fs.}
case "$suffix" in ''|*[!a-zA-Z0-9]*) echo "unexpected device path" >&2; exit 1;; esac
[ "${#suffix}" -eq 8 ] && [ "$dir" = "/data/local/tmp/idroid-fs.$suffix" ] || exit 1
trap 'device shell "rm -rf $dir" || echo "cleanup failed: $dir" >&2' EXIT
trap 'exit 130' HUP INT TERM
device push pathtest workqtest "$dir/"
device shell "cd $dir && chmod 700 pathtest workqtest"
for test in pathtest workqtest; do
  echo "Running $test"
  device shell "cd $dir && export TMPDIR=$dir && timeout 180 ./$test"
done
echo "Both native tests passed"
