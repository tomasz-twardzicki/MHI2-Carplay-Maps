#!/bin/ksh
# CarPlay diagnostics: read unit files; write only to the selected SD card.
# SPDX-License-Identifier: GPL-3.0-or-later
set -u
P=${2:-${0%/*}}
M=${CPMAP_TEST_ROOT:-}
if [ -z "$M" ] && [ ! -s /ifs/lsd.jxe ];then M=/net/mmx;fi
APP=$M/mnt/app
regular(){ [ -f "$1" ] && [ ! -L "$1" ]; }
parents(){ D=$1;while [ -n "$D" ] && [ "$D" != / ];do [ ! -L "$D" ] || return 1;D=${D%/*};done; }
fail(){ echo "MU1427_DIAG_FAIL=$1";exit 1; }
for C in cat cp ls awk mkdir sync;do command -v "$C" >/dev/null 2>&1 || fail "MISSING_$C";done
case "$P" in */Custom/carplay_mu1427_v154) VOL=${P%/Custom/carplay_mu1427_v154};;*) fail PACKAGE_CARD_NOT_FOUND;;esac
[ -d "$VOL" ] && parents "$VOL/Log" || fail CARD_PATH_UNSAFE
if [ -z "${CPMAP_TEST_ROOT:-}" ];then
 command -v mount >/dev/null 2>&1 || fail MISSING_mount
 mount -uw "$VOL" >/dev/null 2>&1 || fail CARD_REMOUNT
fi
mkdir -p "$VOL/Log" || fail LOG_DIRECTORY
N=0
while [ "$N" -lt 100 ];do
 OUT=$VOL/Log/cpmap-diag-$$-$N
 if [ ! -e "$OUT" ] && [ ! -L "$OUT" ] && mkdir "$OUT" 2>/dev/null;then break;fi
 N=$((N+1))
done
[ "$N" -lt 100 ] || fail OUTPUT_COLLISIONS
mkdir "$OUT/ramdisk" "$OUT/preferences" "$OUT/state" || fail OUTPUT_DIRECTORY
COUNT=0;TOTAL=0
: > "$OUT/collection.txt"
# Bounded ordinary text files only; no video ring, raw mailbox, pictures, pairing
# keys, saved OEM firmware or old-installation archive is copied.
copy_text(){
 SOURCE=$1;DEST=$2
 regular "$SOURCE" && parents "$SOURCE" || return 0
 LINE=$(ls -ln "$SOURCE" 2>/dev/null) || return 0
 set -- $LINE
 [ "$#" -ge 5 ] || return 0
 BYTES=$5
 case "$BYTES" in ''|*[!0-9]*) return 0;;esac
 if [ "$BYTES" -gt 524288 ] || [ "$COUNT" -ge 64 ] || [ $((TOTAL+BYTES)) -gt 8388608 ];then
  echo "SKIPPED_LIMIT $SOURCE" >> "$OUT/collection.txt";return 0
 fi
 # Cap copies even if a live log grows between its size check and read.
 awk 'BEGIN{n=0} {s=substr($0,1,4096);if(n+length(s)+1>524288)exit;print s;n+=length(s)+1}' "$SOURCE" > "$DEST" || fail COPY_LOG
 COUNT=$((COUNT+1));TOTAL=$((TOTAL+BYTES))
 echo "COPIED $SOURCE" >> "$OUT/collection.txt"
}
for F in "$M"/ramdisk/carplay*.log "$M"/ramdisk/altscreen*.log "$M"/ramdisk/cpmap*.log "$M"/ramdisk/cpvc*.log "$M"/ramdisk/carplay*.status "$M"/ramdisk/cpmap*.status;do
 copy_text "$F" "$OUT/ramdisk/${F##*/}"
done
for DIR in carplay_altscreen_handshake carplay-route-guidance carplaymaps-diagnostics;do
 for F in "$M/ramdisk/$DIR"/*.log "$M/ramdisk/$DIR"/*.txt "$M/ramdisk/$DIR"/*.status;do
  copy_text "$F" "$OUT/ramdisk/$DIR-${F##*/}"
 done
done
for F in settings.state settings.previous display.state display.previous animation.state animation.previous adapter-cluster.state adapter-cluster.previous stream-test.conf;do
 copy_text "$M/mnt/icab/persistent/cpmap-ui/$F" "$OUT/preferences/$F"
done
for DIR in carplay-mu1427-v154 carplay-mu1427-v120-upgrade carplay-mu1427-oem-rollback;do
 for F in STATE VERSION CARDS BACKUPS_READY backup-index previous-index installed-boot.sha256;do
  copy_text "$APP/$DIR/$F" "$OUT/state/$DIR-$F"
 done
done
copy_text "$APP/eso/hmi/lsd/lsd.sh" "$OUT/state/lsd.sh"
{
 echo 'MU1427 / 791 v1.5.4-e diagnostics (package revision 2)'
 echo '=== HMI identity (size only)'
 ls -ln "$M/ifs/lsd.jxe" 2>/dev/null
 echo '=== installed native files'
 ls -ln "$APP/carplaymaps" "$APP/eso/bin/apps/dio_manager" "$APP/armle/lib/dll/ipod-drvr-iap2.so" 2>/dev/null
 echo '=== installed HMI adapters'
 ls -ln "$APP/eso/hmi/lsd/jars/CarPlay"*.jar "$APP/eso/hmi/lsd/jars/VCMenu.jar" 2>/dev/null
 echo '=== MOST device nodes'
 ls -ln "$M/dev/mlb" 2>/dev/null
 echo '=== reboot guard'
 if [ -e "$M/ramdisk/.mu1427-v120-upgrade-reboot" ];then echo UPGRADE_REBOOT_PENDING;fi
 echo "TEXT_FILES=$COUNT"
 echo "SOURCE_BYTES=$TOTAL"
} > "$OUT/summary.txt"
# Optional factory commands remain optional. No environment or credentials dump.
if command -v pidin >/dev/null 2>&1;then
 pidin -F '%a %N' 2>/dev/null | awk 'NR<=400 {print substr($0,1,512)}' > "$OUT/processes.txt"
fi
if command -v sloginfo >/dev/null 2>&1;then
 sloginfo 2>/dev/null | awk 'NR<=1000 {print substr($0,1,512)}' > "$OUT/sloginfo.txt"
fi
sync
echo "Diagnostics written to: $OUT"
echo MU1427_DIAG_OK
