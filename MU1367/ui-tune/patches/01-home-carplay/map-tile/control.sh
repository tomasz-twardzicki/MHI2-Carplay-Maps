#!/bin/ksh
# SPDX-License-Identifier: GPL-3.0-or-later
# UI-tuning patch 1b: the CarPlay map in the home screen's big tile.
# Installs cptile and run.sh under /mnt/app/ui-tuning/02-map-tile. Nothing in
# lsd.sh changes: the UI-tuning HMI JAR (patch 1a step 4, P1a-7) starts run.sh while
# the ENABLED marker exists, so this needs P1a-7 installed (and booted).
#   /bin/ksh control.sh <sd|-> status|install|uninstall
# A copy is kept in the install folder, so uninstall also works without the SD:
#   /bin/ksh /mnt/app/ui-tuning/02-map-tile/control.sh - uninstall
set -u
V=${1:--}
ACTION=${2:-status}
M=${CPMAP_TEST_ROOT:-}
APP=$M/mnt/app
ROOT=$APP/ui-tuning/02-map-tile
P1A=$APP/ui-tuning/01-audio-tile
P1A_JAR=$APP/eso/hmi/lsd/jars/UITuning.jar
SHIM=$APP/carplaymaps/libcpvc-dmdt-query.so
LOCK=$M/ramdisk/.carplay-guidance-install-lock # shared with CarPlay Maps installers
BUILD=@BUILD@
CPTILE_SHA=@CPTILE_SHA256@
RUN_SHA=@RUN_SHA256@
P1A_JAR_SHA=@P1A_JAR_SHA256@
JXE=09167f1d0ae5340e992821bf92a56bcc5d45965b1dc24af3e4cc9d096a07507a
OWN=no

regular(){ [ -f "$1" ] && [ ! -L "$1" ]; }
check(){ regular "$1" && [ "$("$VERIFY" "$1" 2>/dev/null)" = "$2" ]; }
remount(){ [ -n "$M" ] || mount -uw /mnt/app >/dev/null 2>&1; }
fail(){ echo "UITUNE_MAP_FAIL=$1";exit 1; }
cleanup(){ if [ "$OWN" = yes ];then rm -f "$ROOT/cptile.new" "$ROOT/run.sh.new";rm -rf "$LOCK";fi; }
trap cleanup EXIT
trap 'fail INTERRUPTED' HUP INT TERM

[ -s "$M/ifs/lsd.jxe" ] || fail RUN_ON_MMX
case "$ACTION" in status|install|uninstall) ;; *) fail INVALID_ACTION;;esac
VERIFY=""
for F in "$APP"/carplay-mu1367*/verify;do regular "$F" && { VERIFY=$F;break; };done
[ -n "$VERIFY" ] || fail NEEDS_CARPLAY_MAPS_VERIFY_TOOL
check "$M/ifs/lsd.jxe" "$JXE" || fail EXACT_MU1367_K4525_REQUIRED
[ "$(cat "$APP/carplaymaps/PROFILE" 2>/dev/null)" = MU1367/791 ] || fail MU1367_791_ONLY
[ ! -L "$ROOT" ] && [ ! -L "$APP/ui-tuning" ] || fail TARGET_SYMLINK

if [ "$ACTION" = status ];then
    if [ ! -e "$ROOT" ];then S=not-installed
    elif [ "$(cat "$ROOT/VERSION" 2>/dev/null)" != "$BUILD" ];then S=older
    elif regular "$ROOT/ENABLED" && check "$ROOT/cptile" "$CPTILE_SHA" && check "$ROOT/run.sh" "$RUN_SHA";then S=installed
    else S=drift;fi
    regular "$ROOT/VERSION" && echo "UITUNE_MAP_VERSION=$(cat "$ROOT/VERSION")"
    [ "$(cat "$P1A/STATE" 2>/dev/null)" = installed ] && check "$P1A_JAR" "$P1A_JAR_SHA" && echo UITUNE_MAP_STARTER=p1a-7 || echo UITUNE_MAP_STARTER=missing-install-p1a-7
    L=$M/ramdisk/uitune-map.last.log
    if regular "$L";then
        grep -E 'CPTILE_RESULT|stopping|stalled|context|failed|rc=' "$L" | awk '{print "UITUNE_MAP_LAST_" $0}'
        case "$V" in /fs/sda0|/fs/sdb0)
            if [ -d "$M$V" ] && [ ! -L "$M$V" ] && [ ! -L "$M$V/Log" ];then
                [ -n "$M" ] || mount -uw "$V" >/dev/null 2>&1
                mkdir -p "$M$V/Log"
                N=$$
                while [ -e "$M$V/Log/uitune-map-last-$N.log" ];do N=$((N+1));done
                cp "$L" "$M$V/Log/uitune-map-last-$N.log" && echo "UITUNE_MAP_LOG_SAVED=$V/Log/uitune-map-last-$N.log"
            fi;;
        esac
    else
        echo UITUNE_MAP_LAST=none
    fi
    echo "UITUNE_MAP_STATE=$S"
    exit 0
fi

mkdir "$LOCK" 2>/dev/null || fail OPERATION_LOCKED_BY_ANOTHER_INSTALLER
OWN=yes

if [ "$ACTION" = install ];then
    # A unit SD (the Green Menu wrapper) is below the test root; CarPlay Maps passes the path of the SD it runs from.
    case "$V" in /fs/sda0|/fs/sdb0) P=$M$V;; *) P=$V;; esac
    P=$P/Custom/ui_tuning/02-map-tile
    check "$P/cptile" "$CPTILE_SHA" && check "$P/run.sh" "$RUN_SHA" || fail PAYLOAD_HASH
    [ "$(cat "$P1A/STATE" 2>/dev/null)" = installed ] && check "$P1A_JAR" "$P1A_JAR_SHA" || fail INSTALL_P1A_7_FIRST
    regular "$SHIM" || fail NEEDS_CARPLAY_MAPS_DMDT_SHIM
    if [ "$(cat "$ROOT/VERSION" 2>/dev/null)" = "$BUILD" ] && regular "$ROOT/ENABLED" && check "$ROOT/cptile" "$CPTILE_SHA" && check "$ROOT/run.sh" "$RUN_SHA";then
        echo UITUNE_MAP_ALREADY_INSTALLED;exit 0
    fi
    OLDV=$(cat "$ROOT/VERSION" 2>/dev/null)
    remount || fail APP_REMOUNT
    mkdir -p "$ROOT" || fail INSTALL_DIR
    # Disabled while files change; a reinstall over any older version replaces everything.
    rm -f "$ROOT/ENABLED" || fail DISABLE
    cp "$P/cptile" "$ROOT/cptile.new" && cp "$P/run.sh" "$ROOT/run.sh.new" && chmod 755 "$ROOT/cptile.new" "$ROOT/run.sh.new" || fail STAGE
    check "$ROOT/cptile.new" "$CPTILE_SHA" && check "$ROOT/run.sh.new" "$RUN_SHA" || fail STAGE_HASH
    mv "$ROOT/cptile.new" "$ROOT/cptile" && mv "$ROOT/run.sh.new" "$ROOT/run.sh" || fail COMMIT
    cp "$0" "$ROOT/control.sh" && chmod 755 "$ROOT/control.sh" || fail SAVE_CONTROL
    echo "$BUILD" > "$ROOT/VERSION" && : > "$ROOT/ENABLED" && sync || fail ENABLE
    [ -n "$OLDV" ] && echo "UITUNE_MAP_REPLACED=$OLDV"
    echo UITUNE_MAP_INSTALLED_NO_REBOOT_NEEDED
    exit 0
fi

# uninstall: the marker first, so no new run starts; a running one ends when you leave the home screen.
[ -e "$ROOT" ] || fail NOT_INSTALLED
remount || fail APP_REMOUNT
rm -f "$ROOT/ENABLED" && sync || fail DISABLE
rm -rf "$ROOT" || fail REMOVE
rmdir "$APP/ui-tuning" 2>/dev/null
echo UITUNE_MAP_REMOVED_NO_REBOOT_NEEDED
