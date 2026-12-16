#!/bin/ksh
# Independent v1.2.0 compatibility layer. Never changes the core, JARs or OEM backups.
# SPDX-License-Identifier: GPL-3.0-or-later
set -u
ACTION=${1:-legacy-adapter-status}
P=${2:-${0%/*}}
M=${CPMAP_TEST_ROOT:-}
if [ -z "$M" ] && [ ! -s /ifs/lsd.jxe ];then M=/net/mmx;fi
APP=$M/mnt/app
ROOT=$APP/carplay-mu1427-v120-adapter
OLD=$APP/carplaymaps
RG=$APP/carplay-route-guidance
B4=$APP/route-guidance-b1
JARS=$APP/eso/hmi/lsd/jars
LOCK=$M/ramdisk/.carplay-guidance-install-lock
REBOOT=$M/ramdisk/.mu1427-v120-adapter-reboot
TEMP=$M/ramdisk/.mu1427-v120-adapter-boot-$$
STAGE=$ROOT.stage-$$
OWN=no
WRITING=no
STAGING=no
L_DIO_WRAPPER_HASH=@OLD_WRAPPER@
@TABLE@
regular(){ [ -f "$1" ] && [ ! -L "$1" ]; }
absent(){ [ ! -e "$1" ] && [ ! -L "$1" ]; }
parents(){ D=$1;while [ -n "$D" ] && [ "$D" != / ];do [ ! -L "$D" ] || return 1;D=${D%/*};done; }
native(){
 if [ -n "${CPMAP_TEST_ROOT:-}" ];then case "$1" in mount) return 0;;esac;"$@"
 elif [ "$M" = /net/mmx ];then C=$1;shift;case "$C" in /net/mmx/*) C=${C#/net/mmx};;esac;on -f mmx "$C" "$@"
 else "$@";fi
}
check(){ regular "$1" && parents "$1" || return 1;F=$1;[ "$M" != /net/mmx ] || F=${F#/net/mmx};native "$P/verify" "$F" "$2"; }
digest(){ F=$1;[ "$M" != /net/mmx ] || F=${F#/net/mmx};native "$P/verify" "$F"; }
target(){ case "$1" in boot) echo "$APP/eso/hmi/lsd/lsd.sh";;dio) echo "$APP/eso/bin/apps/dio_manager";;driver) echo "$APP/armle/lib/dll/ipod-drvr-iap2.so";;config) echo "$M/mnt/system/etc/mm/iap2.cfg";;runtime-wrapper) echo "$OLD/dio_manager.wrapper.sh";;esac; }
safe_state(){ { absent "$ROOT/STATE.new" || regular "$ROOT/STATE.new"; } && { absent "$ROOT/STATE" || regular "$ROOT/STATE"; }; }
phase(){ safe_state || return 1;echo "$1" > "$ROOT/STATE.new" && mv "$ROOT/STATE.new" "$ROOT/STATE" && sync; }
backups(){ check "$ROOT/backup/dio" @OLD_WRAPPER@ && check "$ROOT/backup/runtime-wrapper" @OLD_WRAPPER@; }
restore(){
 backups && safe_state || return 1
 for K in dio runtime-wrapper;do
  T=$(target "$K");parents "$T" && { check "$T" @OLD_WRAPPER@ || check "$T" "$H_LEGACY_WRAPPER"; } || return 1
  regular "$T.mu1427-adapter-new" || absent "$T.mu1427-adapter-new" || return 1
 done
 native mount -uw /mnt/app || return 1
 for K in dio runtime-wrapper;do
  T=$(target "$K");rm -f "$T.mu1427-adapter-new" || return 1
  cp -p "$ROOT/backup/$K" "$T.mu1427-adapter-new" && check "$T.mu1427-adapter-new" @OLD_WRAPPER@ && mv "$T.mu1427-adapter-new" "$T" || return 1
 done
 phase removed || return 1
 : > "$REBOOT" || return 1
 sync
 echo MU1427_V120_ADAPTER_DISABLED_FULL_REBOOT_REQUIRED
}
cleanup(){
 rm -f "$TEMP"
 if [ "$STAGING" = yes ] && [ -d "$STAGE" ] && [ ! -L "$STAGE" ];then rm -rf "$STAGE";fi
 if [ "$OWN" = yes ];then rm -rf "$LOCK";fi
}
fail(){
 echo "MU1427_V120_ADAPTER_FAIL=$1"
 if [ "$WRITING" = yes ];then WRITING=no;restore || echo MU1427_V120_ADAPTER_RESTORE_INCOMPLETE_USE_DISABLE;fi
 exit 1
}
trap cleanup EXIT
for C in cat awk cp mv rm mkdir chmod sync mount;do command -v "$C" >/dev/null 2>&1 || fail "MISSING_$C";done
parents "$ROOT" && parents "$OLD" && parents "$LOCK" && parents "$REBOOT" && parents "$STAGE" || fail SYMLINK_PARENT
check "$P/verify" "$H_VERIFY" && check "$M/ifs/lsd.jxe" "$H_JXE" || fail EXACT_FIRMWARE_OR_VERIFIER
case "$ACTION" in legacy-adapter-status)
 if regular "$ROOT/STATE";then echo "MU1427_V120_ADAPTER_STATE=$(cat "$ROOT/STATE")";else echo MU1427_V120_ADAPTER_STATE=off;fi
 if regular "$REBOOT";then echo FULL_REBOOT_REQUIRED;fi
 exit 0;;
 legacy-adapter-on|legacy-adapter-off) :;;*) fail UNKNOWN_ACTION;;esac
[ ! -e "$REBOOT" ] || regular "$REBOOT" || fail REBOOT_MARKER_PATH
mkdir "$LOCK" || fail LOCK_BUSY
OWN=yes
if [ "$ACTION" = legacy-adapter-off ];then
 if absent "$ROOT";then echo MU1427_V120_ADAPTER_ALREADY_OFF;exit 0;fi
 restore || fail RESTORE_REFUSED_KEEP_BACKUPS
 exit 0
fi
absent "$APP/carplay-mu1427-v154" && absent "$APP/carplay-mu1427-v120-upgrade" || fail LEGACY_V1_2_0_ONLY
check "$P/legacy-adapter.so" "$H_LEGACY_ADAPTER" && check "$P/legacy-dio.wrapper.sh" "$H_LEGACY_WRAPPER" || fail PAYLOAD_HASH
if regular "$ROOT/STATE";then
 STATE=$(cat "$ROOT/STATE")
 case "$STATE" in
 installed)
  backups && check "$ROOT/legacy-adapter.so" "$H_LEGACY_ADAPTER" || fail INSTALLED_ADDON_CHANGED
  L_DIO_WRAPPER_HASH=$H_LEGACY_WRAPPER;;
 removed) backups && check "$ROOT/legacy-adapter.so" "$H_LEGACY_ADAPTER" || fail BACKUP_OR_LIBRARY_DAMAGED;;
 *) fail INCOMPLETE_ADDON_USE_DISABLE;;esac
else absent "$ROOT" || fail INCOMPLETE_ADDON_USE_DISABLE;STATE=absent;fi
validate_legacy(){
@VALIDATOR@
}
validate_legacy
if [ "$STATE" = installed ];then echo MU1427_V120_ADAPTER_ALREADY_ENABLED;exit 0;fi
for K in dio runtime-wrapper;do T=$(target "$K");parents "$T" && absent "$T.mu1427-adapter-new" || fail UNSAFE_TARGET;done
native mount -uw /mnt/app || fail APP_REMOUNT
if [ "$STATE" = absent ];then
 absent "$STAGE" || fail STAGE_PRESENT
 mkdir -p "$STAGE/backup" || fail CREATE_SNAPSHOT
 STAGING=yes
 for K in dio runtime-wrapper;do cp -p "$(target "$K")" "$STAGE/backup/$K" && check "$STAGE/backup/$K" @OLD_WRAPPER@ || fail SAVE_WRAPPER;done
 cp "$P/legacy-adapter.sh" "$STAGE/legacy-adapter.sh" && cp "$P/verify" "$STAGE/verify" || fail SAVE_RECOVERY
 chmod 755 "$STAGE/verify" || fail VERIFIER_MODE
 cp "$P/legacy-adapter.so" "$STAGE/legacy-adapter.so" && check "$STAGE/legacy-adapter.so" "$H_LEGACY_ADAPTER" || fail STAGE_LIBRARY
 chmod 644 "$STAGE/legacy-adapter.so" || fail LIBRARY_MODE
 echo prepared > "$STAGE/STATE" && mv "$STAGE" "$ROOT" || fail COMMIT_SNAPSHOT
else
 phase prepared || fail PREPARED_STATE
fi
WRITING=yes
for K in dio runtime-wrapper;do
 T=$(target "$K")
 cp -p "$T" "$T.mu1427-adapter-new" && cat "$P/legacy-dio.wrapper.sh" > "$T.mu1427-adapter-new" && check "$T.mu1427-adapter-new" "$H_LEGACY_WRAPPER" && mv "$T.mu1427-adapter-new" "$T" || fail COMMIT_WRAPPER
 done
phase installed || fail INSTALLED_STATE
: > "$REBOOT" || fail REBOOT_MARKER
sync
WRITING=no
echo MU1427_V120_ADAPTER_ENABLED_FULL_REBOOT_REQUIRED
