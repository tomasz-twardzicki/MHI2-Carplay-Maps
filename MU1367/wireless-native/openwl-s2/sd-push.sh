#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Put an openwl package ZIP onto the SD card that is in the unit, over SSH from a Mac on the car's hotspot.
# Copies only files whose checksum differs, then checks every file on the card again. Writes only to the card.
# Usage: sd-push.sh MU1367_791_openwl-....zip     (MIB_HOST, MIB_KEY override the address and the key file)
set -euo pipefail
ZIP=$(cd "$(dirname "${1:?usage: sd-push.sh PACKAGE.zip}")" && pwd)/$(basename "$1")
HOST=${MIB_HOST:-root@10.173.189.1}
KEY=${MIB_KEY:-$HOME/.ssh/id_rsa}
W=$(mktemp -d)
trap 'rm -rf "$W"' EXIT
unzip -q "$ZIP" -d "$W"
cd "$W"
mib() { ssh -o HostKeyAlgorithms=+ssh-rsa -o PubkeyAcceptedAlgorithms=+ssh-rsa -o ConnectTimeout=10 -i "$KEY" "$HOST" "$@"; }

SD=$(mib 'for d in /fs/sda0 /fs/sdb0; do if [ -d $d/Toolbox ]; then echo $d; break; fi; done')
[ -n "$SD" ] || { echo "FAIL: no SD card with a Toolbox folder in the unit"; exit 1; }
mib "mount -uw $SD"
echo "card: $SD"
V=Custom/carplay_mu1367_openwl/verify
FILES=$(find . -type f | sed 's|^\./||' | LC_ALL=C sort)
if echo "$FILES" | grep -q '[^A-Za-z0-9_./-]'; then echo "FAIL: unexpected characters in a file name"; exit 1; fi

push() {   # $1 = path inside the card; written next to the target first, so a dropped connection leaves no half file
    mib "mkdir -p '$SD/$(dirname "$1")' && cat > '$SD/$1.part' && mv '$SD/$1.part' '$SD/$1'" < "$1"
    echo "copied $1"
}
sums() {   # "hash path" for every package file on the card (- when missing)
    mib "cd $SD && for f in $(echo $FILES); do h=\$($SD/$V \$f 2>/dev/null) || h=-; echo \"\$h \$f\"; done"
}
mib "test -f $SD/$V" || push "$V"   # the card's own hash tool, needed by sums
WANT=$(for f in $FILES; do echo "$(shasum -a 256 "$f" | cut -c1-64) $f"; done)
for f in $(LC_ALL=C comm -13 <(sums | LC_ALL=C sort) <(echo "$WANT" | LC_ALL=C sort) | cut -d' ' -f2); do push "$f"; done
mib sync
if [ "$(sums | LC_ALL=C sort)" = "$(echo "$WANT" | LC_ALL=C sort)" ]; then
    echo "OK: all $(echo "$FILES" | wc -l | tr -d ' ') files on the card match $(basename "$ZIP")"
else
    echo "FAIL: some files differ; run this again"; exit 1
fi
