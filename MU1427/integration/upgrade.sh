#!/bin/ksh
# Trusted v1.2.0 -> v1.5.4-e transition. Never executes saved legacy code.
# SPDX-License-Identifier: GPL-3.0-or-later
set -u
ACTION=${1:-install}
P=${2:-${0%/*}}
M=${CPMAP_TEST_ROOT:-}
if [ -z "$M" ] && [ ! -s /ifs/lsd.jxe ];then M=/net/mmx;fi
APP=$M/mnt/app
U=$APP/carplay-mu1427-v120-upgrade
OLD=$APP/carplaymaps
RG=$APP/carplay-route-guidance
B4=$APP/route-guidance-b1
JARS=$APP/eso/hmi/lsd/jars
LOCK=$M/ramdisk/.carplay-guidance-install-lock
REBOOT=$M/ramdisk/.mu1427-v120-upgrade-reboot
TEMP=$M/ramdisk/.mu1427-v120-boot-$$
OWN=no
@TABLE@
@LEGACY_TABLE@
regular(){ [ -f "$1" ] && [ ! -L "$1" ]; }
absent(){ [ ! -e "$1" ] && [ ! -L "$1" ]; }
parents(){ D=$1;while [ -n "$D" ] && [ "$D" != / ];do [ ! -L "$D" ] || return 1;D=${D%/*};done; }
fail(){ echo "MU1427_UPGRADE_FAIL=$1";exit 1; }
native(){
 if [ -n "${CPMAP_TEST_ROOT:-}" ];then case "$1" in mount) return 0;;esac;"$@"
 elif [ "$M" = /net/mmx ];then C=$1;shift;case "$C" in /net/mmx/*) C=${C#/net/mmx};;esac;on -f mmx "$C" "$@"
 else "$@";fi
}
VERIFY=$P/verify
check(){ regular "$1" && parents "$1" || return 1;F=$1;[ "$M" != /net/mmx ] || F=${F#/net/mmx};native "$VERIFY" "$F" "$2"; }
digest(){ F=$1;[ "$M" != /net/mmx ] || F=${F#/net/mmx};native "$VERIFY" "$F"; }
target(){ case "$1" in boot) echo "$APP/eso/hmi/lsd/lsd.sh";;dio) echo "$APP/eso/bin/apps/dio_manager";;driver) echo "$APP/armle/lib/dll/ipod-drvr-iap2.so";;config) echo "$M/mnt/system/etc/mm/iap2.cfg";;esac; }
phase(){ echo "$1" > "$U/STATE.new" && mv "$U/STATE.new" "$U/STATE" && sync; }
previous(){
 check "$U/previous-index" "$(cat "$U/PREVIOUS_READY")" || return 1
 for K in boot dio driver config;do
  H=$(awk -v k="$K" '$1==k{print $2}' "$U/previous-index")
  check "$U/previous/$K" "$H" || return 1
 done
}
originals(){ for K in boot dio driver config;do check "$(target "$K")" "$(factory "$K")" || return 1;done; }
validate_oem(){ for K in boot dio driver config;do check "$U/oem/$K" "$(factory "$K")" || return 1;done; }
trap 'if [ "$OWN" = yes ];then rm -f "$TEMP";rm -rf "$LOCK";fi' EXIT
for C in cat awk cp mv rm mkdir chmod sync mount;do command -v "$C" >/dev/null 2>&1 || fail "MISSING_$C";done
parents "$U/archive" && parents "$U/oem" && parents "$U/previous" && parents "$LOCK" && parents "$OLD" && parents "$RG" && parents "$B4" && parents "$JARS" || fail SYMLINK_PARENT
check "$VERIFY" "$H_VERIFY" && check "$M/ifs/lsd.jxe" "$H_JXE" || fail FIRMWARE_OR_VERIFIER
mkdir "$LOCK" || fail LOCK_BUSY
OWN=yes
if regular "$U/STATE";then
 PHASE=$(cat "$U/STATE")
 case "$PHASE" in
  complete) exit 0;;
  reboot-required)
   validate_oem && originals || fail OEM_FILES_CHANGED
   if [ -e "$REBOOT" ] || [ -L "$REBOOT" ];then echo MU1427_UPGRADE_V1_2_0_REBOOT_THEN_INSTALL_AGAIN;exit 10;fi
   absent "$OLD" && absent "$RG" && absent "$B4" || fail LEGACY_PATH_REAPPEARED
   phase complete || fail COMPLETE_MARKER
   echo MU1427_UPGRADE_V1_2_0_READY
   exit 0;;
  prepared) validate_oem && previous || fail SAVED_SNAPSHOT_DAMAGED;;
  *) fail UNKNOWN_UPGRADE_STATE;;
 esac
else
 absent "$U" || fail INCOMPLETE_PREPARATION_KEEP_BACKUPS
 [ -d "$OLD" ] && [ ! -L "$OLD" ] || fail PREVIOUS_RELEASE_NOT_FOUND
 check "$OLD/PROFILE" "$L_PROFILE" && check "$OLD/VERSION" "$L_VIDEO_VERSION" || fail UNKNOWN_PREVIOUS_PROFILE_OR_VERSION
 for N in $L_RUNTIME;do
  H=$(digest "$OLD/$N") || fail LEGACY_RUNTIME_MISSING
  legacy_runtime "$N" "$H" || fail UNKNOWN_LEGACY_RUNTIME
 done
 check "$(target dio)" "$(legacy dio-wrapper)" && check "$JARS/CarPlayClusterControls.jar" "$(legacy controls)" || fail LEGACY_VIDEO_CHANGED
 check "$OLD/stock_first/dio_manager.real" "$(factory dio)" || fail DIO_BACKUP_DAMAGED
 HAS_RG=no
 if regular "$RG/VERSION";then
  HAS_RG=yes
  check "$RG/VERSION" "$L_GUIDANCE_VERSION" && check "$RG/control.sh" "$(legacy controller)" && check "$RG/rgi-observer" "$(legacy reader)" || fail UNKNOWN_GUIDANCE_RELEASE
  check "$JARS/CarPlayRouteGuidanceD1.jar" "$(legacy guidance)" || fail GUIDANCE_JAR_CHANGED
  check "$RG/driver-control.sh" "$(legacy driver-controller)" || fail DRIVER_CONTROLLER_CHANGED
 else absent "$RG" && absent "$JARS/CarPlayRouteGuidanceD1.jar" || fail UNKNOWN_GUIDANCE_STATE;fi
 HAS_B4=no
 if check "$(target driver)" "$(factory driver)" && check "$(target config)" "$(factory config)";then
  SOURCE_DRIVER=$(target driver);SOURCE_CONFIG=$(target config)
 else
  HAS_B4=yes
  check "$(target driver)" "$(legacy b4-driver)" && check "$(target config)" "$(legacy b4-config)" || fail UNKNOWN_DRIVER_PAIR
  check "$B4/VERSION" "$L_DRIVER_VERSION" && check "$B4/rg-b1.sh" "$(legacy driver-controller)" || fail UNKNOWN_DRIVER_BACKUP
  SOURCE_DRIVER=$B4/stock-driver.so;SOURCE_CONFIG=$B4/stock-iap2.cfg
 fi
 check "$SOURCE_DRIVER" "$(factory driver)" && check "$SOURCE_CONFIG" "$(factory config)" || fail OEM_DRIVER_CONFIG_BACKUPS_DAMAGED
 if [ -d "$B4" ];then
  check "$B4/stock-driver.so" "$(factory driver)" && check "$B4/stock-iap2.cfg" "$(factory config)" || fail OLD_DRIVER_BACKUPS_DAMAGED
 else absent "$B4" || fail OLD_DRIVER_PATH_INVALID;fi
 for N in CarPlayMU1427Guidance CarPlayMU1427Audio CarPlayMU1427NavIgnore VCMenu CarPlayNavigationPatch CarPlayNowPlaying;do absent "$JARS/$N.jar" || fail OTHER_ADDON_PRESENT;done
 if regular "$JARS/NavActiveIgnore.jar";then check "$JARS/NavActiveIgnore.jar" "$(legacy nai)" || fail UNKNOWN_NAI_JAR
 else absent "$JARS/NavActiveIgnore.jar" || fail NAI_SYMLINK;fi
 T=$APP/eso/hmi/lsd/lsd.sh.bu
 regular "$T" || absent "$T" || fail NAI_BACKUP_SYMLINK
 BOOT='/mnt/app/carplay-route-guidance/rgi-observer start-live /dev/ipod0/rgi-events /ramdisk/carplay-route-guidance >/dev/null 2>&1 || : # CPMAP_GUIDANCE_AUTOSTART'
 absent "$TEMP" && regular "$(target boot)" || fail BOOT_OR_TEMP_UNSAFE
 # Remove only this release's three prepend tokens and its exact reader line.
 # Requiring the result to hash to OEM rejects every unrelated modification.
 awk -v boot="$BOOT" '
  /CPMAP_GUIDANCE_AUTOSTART/{if($0!=boot)exit 7;next}
  /CarPlayRouteGuidanceD1.jar|CarPlayClusterControls.jar|NavActiveIgnore.jar/{
   if($0 !~ /^BOOTCLASSPATH="\$BOOTCLASSPATH -Xbootclasspath\/p:/)exit 8
   gsub(/\$BASE_DIR\/lsd\/jars\/(CarPlayRouteGuidanceD1|CarPlayClusterControls|NavActiveIgnore)\.jar:?/, "")
   if($0=="BOOTCLASSPATH=\"$BOOTCLASSPATH -Xbootclasspath/p:\"")next
  }
  {print}
 ' "$(target boot)" > "$TEMP" || fail LEGACY_BOOT_LAYOUT
 check "$TEMP" "$(factory boot)" || fail UNRELATED_BOOT_CHANGES
 for K in boot dio driver config;do T=$(target "$K");parents "$T" && absent "$T.mu1427-upgrade" || fail UNSAFE_TARGET;done
 # Persistent writes start only after the entire baseline and OEM originals pass.
 native mount -uw /mnt/app && native mount -uw /mnt/system || fail REMOUNT
 mkdir -p "$U/oem" "$U/previous" "$U/archive" || fail PREPARE_DIRECTORY
 cp "$0" "$U/control.sh" && cp "$VERIFY" "$U/verify" && chmod 755 "$U/verify" || fail SAVE_RECOVERY
 cp -p "$TEMP" "$U/oem/boot" && cp -p "$OLD/stock_first/dio_manager.real" "$U/oem/dio" && cp -p "$SOURCE_DRIVER" "$U/oem/driver" && cp -p "$SOURCE_CONFIG" "$U/oem/config" || fail COPY_OEM
 chmod 755 "$U/oem/boot" "$U/oem/dio" || fail OEM_MODES
 : > "$U/previous-index" || fail PREVIOUS_INDEX
 for K in boot dio driver config;do
  T=$(target "$K");H=$(digest "$T") || fail PREVIOUS_DIGEST
  cp -p "$T" "$U/previous/$K" && check "$U/previous/$K" "$H" || fail COPY_PREVIOUS
  echo "$K $H" >> "$U/previous-index"
 done
 digest "$U/previous-index" > "$U/PREVIOUS_READY" || fail PREVIOUS_READY
 for N in CarPlayClusterControls CarPlayRouteGuidanceD1 NavActiveIgnore;do
  if regular "$JARS/$N.jar";then cp -p "$JARS/$N.jar" "$U/previous/$N.jar" || fail COPY_PREVIOUS_JAR;fi
 done
 validate_oem || fail OEM_COPY_HASH
 phase prepared || fail PREPARED_MARKER
fi
# Resume safely after interruption. Never run either saved legacy controller.
validate_oem || fail SAVED_OEM_DAMAGED
previous || fail PREVIOUS_SNAPSHOT_DAMAGED
for K in boot dio driver config;do
 T=$(target "$K");parents "$T" && regular "$T" && { absent "$T.mu1427-upgrade" || regular "$T.mu1427-upgrade"; } || fail UNSAFE_TARGET
 H=$(awk -v k="$K" '$1==k{print $2}' "$U/previous-index")
 check "$T" "$(factory "$K")" || check "$T" "$H" || fail LIVE_FILE_CHANGED_DURING_UPGRADE
done
for N in CarPlayClusterControls CarPlayRouteGuidanceD1 NavActiveIgnore;do
 if regular "$JARS/$N.jar";then
  case "$N" in CarPlayClusterControls) H=$(legacy controls);;CarPlayRouteGuidanceD1) H=$(legacy guidance);;NavActiveIgnore) H=$(legacy nai);;esac
  check "$JARS/$N.jar" "$H" || fail LEGACY_JAR_CHANGED_DURING_UPGRADE
 else absent "$JARS/$N.jar" || fail JAR_SYMLINK;fi
done
[ ! -L "$REBOOT" ] || fail REBOOT_MARKER_SYMLINK
: > "$REBOOT" || fail REBOOT_MARKER
native mount -uw /mnt/app && native mount -uw /mnt/system || fail REMOUNT
for K in boot dio driver config;do
 T=$(target "$K")
 rm -f "$T.mu1427-upgrade" || fail REMOVE_OWN_STAGE
 cp -p "$U/oem/$K" "$T.mu1427-upgrade" && check "$T.mu1427-upgrade" "$(factory "$K")" && mv "$T.mu1427-upgrade" "$T" || fail RESTORE_INTERRUPTED_RUN_INSTALL_AGAIN
done
for N in CarPlayClusterControls CarPlayRouteGuidanceD1 NavActiveIgnore;do rm -f "$JARS/$N.jar" || fail REMOVE_OLD_JAR;done
for N in carplaymaps carplay-route-guidance route-guidance-b1;do
 if [ -d "$APP/$N" ] && [ ! -L "$APP/$N" ];then
  absent "$U/archive/$N" || fail ARCHIVE_COLLISION
  mv "$APP/$N" "$U/archive/$N" || fail ARCHIVE_INTERRUPTED_RUN_INSTALL_AGAIN
 else absent "$APP/$N" || fail LEGACY_PATH_SYMLINK;fi
done
T=$APP/eso/hmi/lsd/lsd.sh.bu
if regular "$T";then absent "$U/archive/lsd.sh.bu" && mv "$T" "$U/archive/lsd.sh.bu" || fail ARCHIVE_NAI_BACKUP
else absent "$T" || fail NAI_BACKUP_SYMLINK;fi
originals || fail RESTORE_VERIFY
phase reboot-required || fail REBOOT_STATE
echo MU1427_UPGRADE_V1_2_0_REBOOT_THEN_INSTALL_AGAIN
exit 10
