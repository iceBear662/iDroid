#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Upstream package identity. Never install this artifact.
set -eo pipefail
cd "$(dirname "$0")/../.."
source scripts/pad4pro/env.sh
for tool in go java ninja cmake rustc cargo apksigner; do command -v "$tool"; done
scripts/gpu-sources.sh reims-vgpu metal2vulkan
scripts/build-gpu.sh lib bundle host
for step in build build-camera build-audio build-dns build-installer build-apk; do
    "scripts/$step.sh"
done
apk=build/apk/idroid.apk
apksigner verify "$apk"
for entry in libikernel.so libfwprep.so libgpuhost.so libreims_vgpu.so assets/gpu-mac/; do
    unzip -Z1 "$apk" | grep -F "$entry" >/dev/null
done
aapt2 dump badging "$apk" | head -n 1 || true
shasum -a 256 "$apk"
