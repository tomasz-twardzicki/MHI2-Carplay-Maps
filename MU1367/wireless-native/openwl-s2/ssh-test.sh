#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Run an openwl test card over SSH from a Mac on the car's hotspot: put the card on the unit's SD, take an earlier
# openwl build off (with the controller it saved on the unit), then INSTALL, CHECK, RADIO TEST, ARM, LOGS and KEEP.
# Each step is the card's own RUN_*.sh; this script only starts them, waits through the restarts and fetches the logs.
#   ssh-test.sh PACKAGE.zip            guided: every step, asks you to restart the unit where one is needed
#   ssh-test.sh PACKAGE.zip STEP       one step: push status uninstall install check radio arm logs keep fetch
# MIB_HOST, MIB_KEY: address and key file. LOGDIR: where fetch puts the card's logs (default ../Logs/openwl/<build>).
set -euo pipefail
H=$(cd "$(dirname "$0")" && pwd)
ZIP=$(cd "$(dirname "${1:?usage: ssh-test.sh PACKAGE.zip [STEP]}")" && pwd)/$(basename "$1")
STEP=${2:-guide}
HOST=${MIB_HOST:-root@10.173.189.1}
KEY=${MIB_KEY:-$HOME/.ssh/id_rsa}
NAME=$(basename "$ZIP" .zip); NAME=${NAME#MU1367_791_openwl-}
LOGDIR=${LOGDIR:-$HOME/Documents/github/personal/Logs/openwl/$NAME}
WANT=$(unzip -p "$ZIP" Custom/carplay_mu1367_openwl/VERSION)
SAVED=/mnt/app/carplay-mu1367-openwl-s2
mib() { ssh -o HostKeyAlgorithms=+ssh-rsa -o PubkeyAcceptedAlgorithms=+ssh-rsa -o ConnectTimeout=10 -o ServerAliveInterval=5 -o ServerAliveCountMax=3 -i "$KEY" "$HOST" "$@"; }
sd() { mib 'for d in /fs/sda0 /fs/sdb0; do [ -f $d/Custom/carplay_mu1367_openwl/VERSION ] && { echo $d; break; }; done'; }
pause() { echo; echo ">>> $1"; read -r -p ">>> press Enter when done (Ctrl-C stops here) " _; }

wait_unit() {   # after a restart: the hotspot comes back and the Mac rejoins it
    echo "waiting for the unit (up to 10 minutes)..."
    for _ in $(seq 120); do mib true 2>/dev/null && { sleep 20; echo "unit is back"; return 0; }; sleep 5; done
    echo "FAIL: no SSH after 10 minutes; reconnect the Mac to the car's hotspot and run: $0 $ZIP status"; exit 1
}

act() {   # $1 RUN_ name, $2 what the last line must hold after OPENWL_ (install=OK, LOGS=/ ...); prints the card's output
    local S OUT
    S=$(sd); [ -n "$S" ] || { echo "FAIL: the openwl card is not in the unit (run: $0 $ZIP push)"; exit 1; }
    echo "--- $1 ($S)"
    OUT=$(mib "ksh $S/RUN_$1.sh" 2>&1) || true
    echo "$OUT" | sed 's/^/    /'
    if [ "$1" = RADIO_TEST ] && ! echo "$OUT" | grep -q "OPENWL_radio-test="; then
        echo "connection dropped during the radio test; reading its log from the card..."
        wait_unit; OUT=$(mib "tail -3 $(sd)/Log/openwl-s2/radio-test.log"); echo "$OUT" | sed 's/^/    /'
    fi
    echo "$OUT" | grep -q "OPENWL_$2" || { echo "FAIL: $1 did not give OPENWL_$2. Stop here and keep the card's Log folder."; exit 1; }
}

installed() { mib "cat $SAVED/STATE 2>/dev/null || echo absent"; }
build() { mib "cat $SAVED/VERSION 2>/dev/null || echo none"; }

fetch() {   # one connection: the step logs and the newest unit-N (the card never writes pairing keys there). The unit's
    # inetd stops sshd for minutes after too many connections a minute, so never one connection per file.
    local S; S=$(sd); mkdir -p "$LOGDIR"
    mib "cd $S/Log/openwl-s2 && N=0 && while [ -d unit-\$N ];do N=\$((N+1));done && for f in *.log unit-\$((N-1))/*;do if [ -f \"\$f\" ];then echo \"@@OPENWL-FILE@@ \$f\";cat \"\$f\";echo;fi;done" |
    python3 -c '
import sys, pathlib
d = pathlib.Path(sys.argv[1]); f = None; n = 0
for line in sys.stdin.buffer:
    if line.startswith(b"@@OPENWL-FILE@@ "):
        if f: f.close()
        r = line[16:].strip().decode(); assert ".." not in r and not r.startswith("/"), r
        p = d / r; p.parent.mkdir(parents=True, exist_ok=True); f = open(p, "wb"); n += 1
    elif f: f.write(line)
print("logs: %s (%d files)" % (d, n))' "$LOGDIR"
}

status() { echo "card build: $WANT"; echo "unit: $(installed), $(build)"; act STATUS ACTION=status; }

case "$STEP" in
push) [ "$(shasum -a 256 "$ZIP" | cut -c1-64)" = "$(cut -c1-64 "$ZIP.sha256")" ] || { echo "FAIL: ZIP checksum"; exit 1; }
      "$H/sd-push.sh" "$ZIP";;
status) status;;
uninstall) act UNINSTALL uninstall=OK;;
install) act INSTALL install=OK;;
check) act CHECK check=OK;;
radio) act RADIO_TEST radio-test=OK;;
arm) act ARM arm=OK;;
logs) act LOGS LOGS=/; fetch;;
keep) act KEEP keep=OK;;
fetch) fetch;;
guide)
    "$0" "$ZIP" push
    echo "card build: $WANT; unit: $(installed), $(build)"
    if [ "$(installed)" = installed ] && [ "$(build)" != "$WANT" ]; then
        pause "Switch the phones' Wi-Fi and Bluetooth off (or the earlier build reconnects them), then continue"
        act UNINSTALL uninstall=OK
        pause "Restart the unit now (hold the power knob ~10 s). Keep the phones off"
        wait_unit
    fi
    if [ "$(installed)" != installed ]; then
        act INSTALL install=OK
        pause "Restart the unit now (hold the power knob ~10 s). Phones stay off"
        wait_unit
    fi
    pause "Look at the screen, radio, media and Bluetooth menu: they must be normal"
    act CHECK check=OK
    act RADIO_TEST radio-test=OK
    act ARM arm=OK
    pause "Restart the unit now. This one start runs wireless CarPlay"
    wait_unit
    pause "On the phone: forget the car under CarPlay and Bluetooth, pair again, accept CarPlay. Then drive the test (see OPENWL_START_HERE.md), and stay in this start"
    act LOGS LOGS=/
    fetch
    read -r -p ">>> was this start good enough to KEEP wireless CarPlay on every start? [y/N] " k
    if [ "$k" = y ]; then act KEEP keep=OK; else echo "not kept: the next start uses the factory Bluetooth. ARM again for another trial: $0 $ZIP arm"; fi;;
*) echo "unknown step: $STEP"; exit 1;;
esac
