#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# The cluster supervisor of CarPlay Maps v1.5.5 with Karan's cluster-supervisor.patch (time limit per dmdt call, the dash
# follows the ignition). Usage: build-supervisor.sh OUT_DIR (fresh, below $HOME: the colima VM shares only that).
# Needs docker with qnx65-armv7-toolchain:8.5 (DOCKER_HOST of the VM wlcp-build). Built twice, must be identical.
# OUT/unpatched is the same source without the patch, to compare with the shipped one.
set -euo pipefail
OUT=${1:?out dir}
H=$(cd "$(dirname "$0")" && pwd)
[ ! -e "$OUT" ] || { echo "FAIL: exists: $OUT" >&2; exit 1; }
mkdir -p "$OUT"; OUT=$(cd "$OUT" && pwd)
for d in plain patched; do cp -R "$H/../../settings-v2/vendor/vc-runtime" "$OUT/$d"; done
(cd "$OUT/patched" && patch -s -p0 < "$H/cluster-supervisor.patch")
docker run --rm --platform=linux/amd64 -v "$OUT":/w qnx65-armv7-toolchain:8.5 bash -c '
set -e
export PATH=/opt/qnx650/host/linux/x86/usr/bin:$PATH QNX_HOST=/opt/qnx650/host/linux/x86 QNX_TARGET=/opt/qnx650/target/qnx6
P=arm-unknown-nto-qnx6.5.0eabi
b() { cd /w/$1/runtime; $P-gcc -O2 -std=gnu99 -Wall -Wextra -Werror -Wno-unused-parameter -Wno-unused-function carplay_cluster_supervisor.c -o /w/$2; $P-strip --strip-debug /w/$2; }
b plain unpatched; b patched carplay-cluster-supervisor; b patched second'
cmp "$OUT/carplay-cluster-supervisor" "$OUT/second"; rm "$OUT/second"
(cd "$OUT" && shasum -a 256 unpatched carplay-cluster-supervisor)
