#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
# Source from repository root.
export ANDROID_HOME="$PWD/work/pad/sdk"
export ANDROID_NDK="$ANDROID_HOME/ndk/29.0.14206865"
export JAVA_HOME="/opt/homebrew/opt/openjdk@21/libexec/openjdk.jdk/Contents/Home"
export CARGO_HOME="$PWD/work/pad/cargo" RUSTUP_HOME="$PWD/work/pad/rust"
export GOPATH="$PWD/work/pad/go" GOCACHE="$PWD/work/pad/gocache"
export PATH="$JAVA_HOME/bin:$CARGO_HOME/bin:$ANDROID_HOME/build-tools/36.0.0:$PATH"
export RUSTUP_TOOLCHAIN=nightly-2026-11-03
# Match upstream APK CI and verify the source-matched shader records.
export RVG_COMMITTED_METALLIBS=1
