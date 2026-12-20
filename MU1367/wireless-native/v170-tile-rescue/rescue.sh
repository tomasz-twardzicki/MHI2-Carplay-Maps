#!/bin/ksh
# SPDX-License-Identifier: GPL-3.0-or-later
# CarPlay Maps v1.7.0-e tile rescue. A second v1.5.5 install over an installed home media tile (UI-Tune P1a) writes back
# its own lsd.sh without the UITuning.jar entry, while the tile's record still says installed. INSTALL then stops at
# INSTALLED_FILES_CHANGED_RUN_RECOVER and RESTORE OEM at BOOT_CHANGED_USE_RECOVER_AFTER_REVIEW, and no menu runs the tile's
# recover. This finishes the uninstall the base layers already half did (the entry is gone; take the JAR off, mark the
# record removed) and keeps lsd.sh as the installed v1.5.5 layers wrote it. Before any change it copies the boot file
# and the saved snapshots to the SD and dry-runs the wireless lsd.sh merge (GENERATE_k22). Runs on MMX from the SD.
set -u
P=${1:-${0%/*}}
M=${CPMAP_TEST_ROOT:-}
[ -n "$M" ] || export PATH=/proc/boot:/bin:/usr/bin:/usr/sbin:/sbin:/mnt/app/armle/bin:/mnt/app/armle/sbin:/mnt/app/armle/usr/bin:/mnt/app/armle/usr/sbin
CUSTOM=${P%/*}
SD=${CPMAP_TEST_SD:-}
[ -n "$M" ] || SD=${CUSTOM%/Custom}
APP=$M/mnt/app
LSD=$APP/eso/hmi/lsd/lsd.sh
JAR=$APP/eso/hmi/lsd/jars/UITuning.jar
U=$APP/ui-tuning/01-audio-tile
OWR=$APP/carplay-mu1367-openwl-s2
OWL=$CUSTOM/carplay_mu1367_openwl
VERIFY=$OWL/verify
LOCK=$M/ramdisk/.carplay-guidance-install-lock
TMP=$M/ramdisk/cpmap-tile-rescue.merge
TOKEN='$BASE_DIR/lsd/jars/UITuning.jar'
OWN=no
OUT=
if [ -n "$SD" ];then
 [ -n "$M" ] || mount -uw "$SD" 2>/dev/null
 mkdir -p "$SD/Log/cpmap-v170" 2>/dev/null && OUT=$SD/Log/cpmap-v170/tile-rescue.log
fi
say(){ echo "$1";if [ -n "$OUT" ];then echo "$1" >> "$OUT" 2>/dev/null;fi; }
fail(){ say "RESCUE_FAIL=$1";[ -z "$OUT" ] || sync;exit 1; }
cleanup(){ rm -f "$TMP";if [ "$OWN" = yes ];then rm -rf "$LOCK";fi; }
trap cleanup EXIT
regular(){ [ -f "$1" ] && [ ! -L "$1" ]; }
absent(){ [ ! -e "$1" ] && [ ! -L "$1" ]; }
st(){ if regular "$1/STATE";then cat "$1/STATE";else echo absent;fi; }
tokens(){ awk -v t="$TOKEN" 'index($0,t){n++} END{print n+0}' "$LSD"; }
merge(){ rm -f "$TMP";if /bin/sh "$OWL/merge-openwl.sh" lsd "$1" "$TMP" >/dev/null 2>&1;then echo OK;else echo "FAIL_$?";fi; }

say "RESCUE_ACTION=tile-rescue PACKAGE=v1.7.0-e"
[ -n "$SD" ] || fail SD_NOT_FOUND
regular "$VERIFY" && regular "$OWL/merge-openwl.sh" || fail COPY_THE_WHOLE_V1_7_0_E_ZIP_FIRST
regular "$LSD" || fail NO_BOOT_FILE

# 1. read only: copies for review, also when nothing needs fixing
N=0;while [ -e "$SD/Log/cpmap-v170/rescue-$N" ];do N=$((N+1));done
D=$SD/Log/cpmap-v170/rescue-$N
mkdir -p "$D" || fail SD_NOT_WRITABLE
cp "$LSD" "$D/lsd.sh" || fail SAVE_BOOT_FILE
for F in STATE VERSION backup/boot backup/boot.sha256;do regular "$U/$F" && cp "$U/$F" "$D/media-tile.${F##*/}";done
regular "$APP/ui-tuning/02-map-tile/STATE" && cp "$APP/ui-tuning/02-map-tile/STATE" "$D/map-tile.STATE"
for F in STATE VERSION backup.index;do regular "$OWR/$F" && cp "$OWR/$F" "$D/wireless.$F";done
regular "$OWR/backup/k22" && cp "$OWR/backup/k22" "$D/wireless-snapshot.lsd.sh"
{
 echo "lsd.sh $("$VERIFY" "$LSD")"
 echo "uituning_entries $(tokens)"
 if regular "$JAR";then echo "UITuning.jar $("$VERIFY" "$JAR")";else echo "UITuning.jar absent";fi
 ls -ld "$APP"/ui-tuning/* "$APP"/carplay-mu1367-openwl-s2* 2>&1
} > "$D/summary.txt"
say "RESCUE_LOGS=$D"
say "RESCUE_WIRELESS_MERGE_NOW=$(merge "$LSD")"
regular "$OWR/backup/k22" && say "RESCUE_WIRELESS_MERGE_FIRST_INSTALL=$(merge "$OWR/backup/k22")"

# 2. the one case this fixes
S=$(st "$U");E=$(tokens)
say "RESCUE_MEDIA_TILE_STATE=$S UITUNING_ENTRIES=$E"
if [ "$S" != installed ] || [ "$E" = 1 ];then
 sync;say "RESCUE_NOTHING_TO_FIX"
 say "NEXT: keep this SD and its Log folder; run INSTALL or RESTORE OEM as before"
 exit 0
fi
[ "$E" = 0 ] || fail MORE_THAN_ONE_UITUNING_ENTRY_PRESERVED
case "$(st "$OWR")" in absent|removed) :;; *) fail REMOVE_OR_RECOVER_WIRELESS_FIRST;;esac
[ ! -e "$M/dev/ipod0" ] && [ ! -e "$M/ramdisk/carplay-altstream.ready" ] && [ ! -e "$M/dev/shmem/wcp_cp_session" ] || fail DISCONNECT_PHONES_AND_RESTART_FIRST
# only the JAR this tile installed: its controller pins the hash
SAVED=$(awk -F= '$1=="JAR_SHA"{print $2;exit}' "$U/control.sh" 2>/dev/null)
[ "${#SAVED}" = 64 ] || fail MEDIA_TILE_CONTROLLER_MISSING_PRESERVED
absent "$JAR" || "$VERIFY" "$JAR" "$SAVED" || fail UNKNOWN_UITUNING_JAR_PRESERVED
absent "$JAR.uitune-new" && absent "$LSD.uitune-new" || fail STALE_STAGE_PRESERVED
mkdir "$LOCK" 2>/dev/null || fail OPERATION_LOCKED_BY_ANOTHER_INSTALLER
OWN=yes
[ -n "$M" ] || mount -uw /mnt/app || fail APP_REMOUNT
rm -f "$JAR" || fail REMOVE_JAR
echo removed > "$U/STATE.new" && mv "$U/STATE.new" "$U/STATE" && sync || fail STATE_MARKER
[ "$(st "$U")" = removed ] && absent "$JAR" && [ "$(tokens)" = 0 ] || fail READBACK
say "RESCUE_MEDIA_TILE_RECORD_CLOSED (lsd.sh unchanged, UITuning.jar removed)"
say "NEXT: restart the unit with the phones off, then run INSTALL (or RESTORE OEM) as usual"
