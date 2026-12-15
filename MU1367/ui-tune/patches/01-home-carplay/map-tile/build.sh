#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
# Build cptile for MU1367 (QNX 6.5 armv7): host clang compiles, the pinned SDK
# container links (same recipe as the CarPlay Maps home-tile prototype).
# Only libc is linked; NvSS, NvMedia, displayinit, EGL and GLES are dlopen'ed
# by their unit names. O must be in a folder the colima VM shares (under $HOME).
# Usage: sh build.sh <qnx-toolchain-dir> <CarPlay Maps vc-runtime/runtime dir> <new-output-dir>
set -eu
H=$(cd "$(dirname "$0")" && pwd)
Q=$1; RT=$2; O=$3
[ -f "$RT/altscreen_frame_protocol.h" ] || { echo "no altscreen_frame_protocol.h in $RT" >&2; exit 1; }
[ ! -e "$O" ] || { echo "output exists: $O" >&2; exit 1; }
mkdir -p "$O"; O=$(cd "$O" && pwd)
R=$Q/sdp/target/qnx6
clang --target=armv7-none-eabi -D__QNXNTO__ -D__QNX__ -D__ARM__ -D__LITTLEENDIAN__ \
  --sysroot="$R" -isystem "$R/usr/include" -march=armv7-a -mfloat-abi=softfp \
  -mno-unaligned-access -fno-short-enums -fno-stack-protector -fno-builtin -std=gnu99 -O2 \
  -Wall -Wextra -Werror -Wno-unused-parameter \
  -I"$RT" -c "$H/src/cptile.c" -o "$O/cptile.o"
L=/opt/qnx650/target/qnx6/armle-v7/lib
docker --context colima-cpmap-rgi run --rm --pull=never --network=none -v "$O:/w" cpmap-qnx65-sdp \
  arm-unknown-nto-qnx6.5.0eabi-ld -m armnto -Qy -E --dynamic-linker /usr/lib/ldqnx.so.2 \
  -L$L -L/opt/qnx650/target/qnx6/armle-v7/usr/lib $L/crt1.o $L/crti.o $L/crtbegin.o /w/cptile.o \
  -lc $L/crtend.o $L/crtn.o -o /w/cptile
rm "$O/cptile.o"
shasum -a 256 "$O/cptile"
