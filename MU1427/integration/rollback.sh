#!/bin/ksh
# Full rollback covers the new suite, legacy v1.2.0 and interrupted upgrades.
# SPDX-License-Identifier: GPL-3.0-or-later
set -u
P=${2:-${0%/*}}
M=${CPMAP_TEST_ROOT:-}
if [ -z "$M" ] && [ ! -s /ifs/lsd.jxe ];then M=/net/mmx;fi
APP=$M/mnt/app
ROOT=$APP/carplay-mu1427-v154
U=$APP/carplay-mu1427-v120-upgrade
R=$APP/carplay-mu1427-oem-rollback
PREF=$M/mnt/icab/persistent/cpmap-ui
LOCK=$M/ramdisk/.carplay-guidance-install-lock
OWN=no
@TABLE@
regular(){ [ -f "$1" ] && [ ! -L "$1" ]; }
absent(){ [ ! -e "$1" ] && [ ! -L "$1" ]; }
parents(){ D=$1;while [ -n "$D" ] && [ "$D" != / ];do [ ! -L "$D" ] || return 1;D=${D%/*};done; }
fail(){ echo "MU1427_FULL_ROLLBACK_FAIL=$1";exit 1; }
native(){
 if [ -n "${CPMAP_TEST_ROOT:-}" ];then case "$1" in mount) return 0;;esac;"$@"
 elif [ "$M" = /net/mmx ];then C=$1;shift;case "$C" in /net/mmx/*) C=${C#/net/mmx};;esac;on -f mmx "$C" "$@"
 else "$@";fi
}
check(){ regular "$1" && parents "$1" || return 1;F=$1;[ "$M" != /net/mmx ] || F=${F#/net/mmx};native "$P/verify" "$F" "$2"; }
originals(){
 check "$APP/eso/hmi/lsd/lsd.sh" "$(factory boot)" &&
 check "$APP/eso/bin/apps/dio_manager" "$(factory dio)" &&
 check "$APP/armle/lib/dll/ipod-drvr-iap2.so" "$(factory driver)" &&
 check "$M/mnt/system/etc/mm/iap2.cfg" "$(factory config)"
}
for C in cat cp mv rm mkdir sync mount;do command -v "$C" >/dev/null 2>&1 || fail "MISSING_$C";done
parents "$PREF" && parents "$R" && parents "$ROOT" && parents "$U" && parents "$LOCK" || fail SYMLINK_PARENT
check "$P/verify" "$H_VERIFY" && check "$M/ifs/lsd.jxe" "$H_JXE" || fail FIRMWARE_OR_VERIFIER
check "$P/control.sh" "$H_CONTROL" && check "$P/upgrade.sh" "$H_UPGRADE" || fail RECOVERY_TOOL_HASH
UP=$P;[ "$M" != /net/mmx ] || UP=${UP#/net/mmx}
LA=$APP/carplay-mu1427-v120-adapter
parents "$LA" || fail LEGACY_ADAPTER_PATH
if [ -d "$LA" ] && [ "$(cat "$LA/STATE" 2>/dev/null)" != removed ];then
 check "$P/legacy-adapter.sh" "$H_LEGACY_CONTROLLER" || fail LEGACY_ADAPTER_RECOVERY_HASH
 native /bin/ksh "$UP/legacy-adapter.sh" legacy-adapter-off "$UP" || fail LEGACY_ADAPTER_RECOVERY
fi
if regular "$ROOT/BACKUPS_READY";then
 native /bin/ksh "$UP/control.sh" recover "$UP" || fail SNAPSHOT_RESTORE_FAILED
elif [ -d "$APP/carplaymaps" ] || [ -d "$U" ];then
 native /bin/ksh "$UP/upgrade.sh" recover "$UP"
 RESULT=$?
 case "$RESULT" in 0|10) :;;*) fail LEGACY_RECOVERY_FAILED;;esac
else
 originals || fail NO_VERIFIED_RECOVERY_SNAPSHOT
fi
# Both child controllers release their lock. Acquire it for the final identity
# check and preference archival, and stop if any competing operation won it.
mkdir "$LOCK" || fail LOCK_BUSY_RETRY
OWN=yes
trap 'if [ "$OWN" = yes ];then rm -rf "$LOCK";fi' EXIT
originals || fail OEM_VERIFY
absent "$APP/carplaymaps" && absent "$APP/carplay-route-guidance" && absent "$APP/route-guidance-b1" || fail ACTIVE_LEGACY_LAYER_REMAINS
for N in CarPlayClusterControls CarPlayRouteGuidanceD1 CarPlayMU1427Guidance CarPlayMU1427Audio CarPlayMU1427NavIgnore VCMenu NavActiveIgnore CarPlayNavigationPatch;do
 absent "$APP/eso/hmi/lsd/jars/$N.jar" || fail ACTIVE_HMI_ADAPTER_REMAINS
done
native mount -uw /mnt/app || fail APP_REMOUNT
mkdir -p "$R" || fail ROLLBACK_DIRECTORY
regular "$R/STATE.new" || absent "$R/STATE.new" || fail STATE_SYMLINK
regular "$R/STATE" || absent "$R/STATE" || fail STATE_SYMLINK
if [ -d "$PREF" ];then
 N=0
 while [ "$N" -lt 1000 ];do
  DEST=$M/mnt/icab/persistent/cpmap-ui-rollback-$N
  if absent "$DEST";then break;fi
  N=$((N+1))
 done
 [ "$N" -lt 1000 ] || fail SETTINGS_ARCHIVE_FULL
 # Same persistent filesystem: no cross-device directory move is required.
 mv "$PREF" "$DEST" || fail SETTINGS_ARCHIVE_FAILED_RETRY
else absent "$PREF" || fail INVALID_SETTINGS_PATH;fi
echo oem > "$R/STATE.new" && mv "$R/STATE.new" "$R/STATE" || fail STATE_MARKER
sync
echo MU1427_FULL_ROLLBACK_OEM_FULL_REBOOT_REQUIRED
