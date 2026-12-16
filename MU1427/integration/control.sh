#!/bin/ksh
# MU1427 / 791 v1.5.4 wired port. SPDX-License-Identifier: GPL-3.0-or-later
set -u
ACTION=${1:-status}
P=${2:-${0%/*}}
M=${CPMAP_TEST_ROOT:-}
if [ -z "$M" ] && [ ! -s /ifs/lsd.jxe ]; then M=/net/mmx; fi
APP=$M/mnt/app
ROOT=$APP/carplay-mu1427-v154
LOCK=$M/ramdisk/.carplay-guidance-install-lock
OWN=no
WRITING=no
@TABLE@
regular(){ [ -f "$1" ] && [ ! -L "$1" ]; }
absent(){ [ ! -e "$1" ] && [ ! -L "$1" ]; }
parents(){
 D=${1%/*}
 while [ -n "$D" ] && [ "$D" != / ] && [ "$D" != "$M" ]; do
  [ ! -L "$D" ] || return 1
  if [ -e "$D" ]; then [ -d "$D" ] || return 1; fi
  D=${D%/*}
 done
}
native(){
 if [ -n "${CPMAP_TEST_ROOT:-}" ]; then case "$1" in mount) return 0;; esac; "$@"
 elif [ "$M" = /net/mmx ]; then C=$1; shift; case "$C" in /net/mmx/*) C=${C#/net/mmx};; esac; on -f mmx "$C" "$@"
 else "$@"; fi
}
VERIFY=$ROOT/verify
if regular "$P/verify"; then VERIFY=$P/verify; fi
check(){
 regular "$1" && parents "$1" || return 1
 F=$1; if [ "$M" = /net/mmx ]; then F=${F#/net/mmx}; fi
 native "$VERIFY" "$F" "$2"
}
digest(){ F=$1; if [ "$M" = /net/mmx ]; then F=${F#/net/mmx}; fi; native "$VERIFY" "$F"; }
target(){ case "$1" in boot) echo "$APP/eso/hmi/lsd/lsd.sh";; config) echo "$M/mnt/system/etc/mm/iap2.cfg";; *) echo "$APP/$(destination "$1")";; esac; }
state(){ echo "$1" > "$ROOT/STATE.new" && mv "$ROOT/STATE.new" "$ROOT/STATE" && sync; }
current(){
 if regular "$ROOT/CARDS" && [ "$(cat "$ROOT/CARDS")" = on ]; then
  case "$1" in core) echo "$H_CORE_CARD";return;; menu) echo "$H_MENU_CARD";return;; esac
 fi
 expected "$1"
}
snapshot_valid(){
 check "$ROOT/backup-index" "$BACKUP_INDEX" || return 1
 for K in boot $KEYS; do
  T=$(target "$K") || return 1
  parents "$T" && { regular "$T" || absent "$T"; } && { regular "$T.mu1427-new" || absent "$T.mu1427-new"; } || return 1
  H=$(awk -v k="$K" '$1==k {print $2}' "$ROOT/backup-index")
  case "$K" in
   boot|driver|config|dio) [ "$H" = "$(factory "$K")" ] && check "$ROOT/backup/$K" "$H" || return 1;;
   *) [ "$H" = absent ] && regular "$ROOT/backup/$K.absent" || return 1;;
  esac
 done
 return 0
}
restore(){
 snapshot_valid || return 1
 native mount -uw /mnt/app || return 1
 native mount -uw /mnt/system || return 1
 # Disable loading first. Backups and saved controller are retained.
 for K in boot $KEYS; do
  T=$(target "$K") || return 1
  rm -f "$T.mu1427-new" || return 1
  if regular "$ROOT/backup/$K.absent"; then rm -f "$T" || return 1
  else cp -p "$ROOT/backup/$K" "$T.mu1427-new" && mv "$T.mu1427-new" "$T" || return 1; fi
 done
 # Remove the active runtime path without deleting any residual files. Both
 # directories are on /mnt/app, so this archival rename stays on one filesystem.
 if [ -d "$APP/carplaymaps" ];then
  N=0
  while [ "$N" -lt 1000 ];do
   KEEP=$ROOT/runtime-snapshot-$N
   if absent "$KEEP";then break;fi
   N=$((N+1))
  done
  [ "$N" -lt 1000 ] && mv "$APP/carplaymaps" "$KEEP" || return 1
 else absent "$APP/carplaymaps" || return 1;fi
 state removed || return 1
 echo MU1427_V154_RESTORED_FULL_REBOOT_REQUIRED
}
cleanup(){ if [ "$OWN" = yes ]; then rm -rf "$LOCK"; fi; }
fail(){
 echo "MU1427_V154_FAIL=$1"
 if [ "$WRITING" = yes ]; then
  WRITING=no
  for K in boot $KEYS; do T=$(target "$K"); rm -f "$T.mu1427-new"; done
  restore || echo MU1427_V154_ROLLBACK_INCOMPLETE_USE_SAVED_RECOVER
 fi
 exit 1
}
trap cleanup EXIT
trap 'fail INTERRUPTED' HUP INT TERM
for C in cat awk cp mv rm mkdir chmod sync mount; do command -v "$C" >/dev/null 2>&1 || fail "MISSING_$C"; done
parents "$ROOT/control.sh" && parents "$LOCK/x" || fail SYMLINK_PARENT
[ ! -L "$ROOT" ] && [ ! -L "$LOCK" ] || fail SYMLINK_ROOT_OR_LOCK
if [ "$ACTION" = status ]; then
 if regular "$ROOT/STATE"; then cat "$ROOT/STATE"; else echo MU1427_V154_NOT_INSTALLED; fi
 exit 0
fi
check "$VERIFY" "$H_VERIFY" || fail VERIFIER_HASH
check "$M/ifs/lsd.jxe" "$H_JXE" || fail EXACT_K3342_MU1427_REQUIRED
# The independent legacy shim must be detached before a full upgrade. A
# recover operation may detach it itself before restoring the v1.2.0 snapshot.
LA=$APP/carplay-mu1427-v120-adapter
if [ "$ACTION" = install ] || [ "$ACTION" = recover ];then
 parents "$LA/control" || fail LEGACY_ADAPTER_PATH
 if [ -e "$LA" ] || [ -L "$LA" ];then
  LA_STATE=$(cat "$LA/STATE" 2>/dev/null)
  if [ "$LA_STATE" != removed ];then
   if [ "$ACTION" = install ];then fail REMOVE_LEGACY_ADAPTER_AND_REBOOT_FIRST;fi
   check "$P/legacy-adapter.sh" "$H_LEGACY_CONTROLLER" || fail LEGACY_ADAPTER_RECOVERY_HASH
   LP=$P;[ "$M" != /net/mmx ] || LP=${LP#/net/mmx}
   native /bin/ksh "$LP/legacy-adapter.sh" legacy-adapter-off "$LP" || fail LEGACY_ADAPTER_RECOVERY
  fi
 fi
 if [ "$ACTION" = install ] && { [ -e "$M/ramdisk/.mu1427-v120-adapter-reboot" ] || [ -L "$M/ramdisk/.mu1427-v120-adapter-reboot" ]; };then
  fail LEGACY_ADAPTER_FULL_REBOOT_REQUIRED
 fi
fi
if [ "$ACTION" = install ] && absent "$ROOT";then
 check "$P/ident.txt" "$H_IDENT" || fail PAYLOAD_IDENT
 for K in $KEYS;do [ "$K" = config ] && continue;check "$P/$(payload "$K")" "$(expected "$K")" || fail "PAYLOAD_$K";done
 check "$P/core-turn-cards.so" "$H_CORE_CARD" && check "$P/VCMenu-turn-cards.jar" "$H_MENU_CARD" || fail CARD_PAYLOAD
fi
if { [ "$ACTION" = install ] || [ "$ACTION" = recover ]; } && absent "$ROOT" && { [ -d "$APP/carplaymaps" ] || [ -d "$APP/carplay-mu1427-v120-upgrade" ]; };then
 check "$P/upgrade.sh" "$H_UPGRADE" || fail UPGRADE_CONTROLLER_HASH
 UP=$P;[ "$M" != /net/mmx ] || UP=${UP#/net/mmx}
 native /bin/ksh "$UP/upgrade.sh" "$ACTION" "$UP"
 R=$?
 case "$R" in 0) :;;10) exit 0;;*) exit "$R";;esac
 if [ "$ACTION" = recover ];then echo MU1427_V154_RESTORED_FULL_REBOOT_REQUIRED;exit 0;fi
fi
mkdir "$LOCK" || fail INSTALL_LOCK_BUSY
OWN=yes
if [ "$ACTION" = recover ] || [ "$ACTION" = remove ]; then
 regular "$ROOT/BACKUPS_READY" || fail NO_COMPLETE_SNAPSHOT
 BACKUP_INDEX=$(cat "$ROOT/BACKUPS_READY")
 restore || fail RESTORE_FAILED_KEEP_SNAPSHOT
 exit 0
fi
if [ "$ACTION" = cards-on ] || [ "$ACTION" = cards-off ]; then
 [ "$(cat "$ROOT/STATE" 2>/dev/null)" = installed ] && [ "$(cat "$ROOT/VERSION" 2>/dev/null)" = "$BUILD" ] || fail INSTALL_FIRST
 for K in $KEYS; do check "$(target "$K")" "$(current "$K")" || fail INSTALLED_FILE_CHANGED; done
 check "$(target boot)" "$(cat "$ROOT/installed-boot.sha256")" || fail BOOT_CHANGED
 BACKUP_INDEX=$(cat "$ROOT/BACKUPS_READY")
 for K in core menu; do
  if [ "$ACTION" = cards-on ]; then
   case "$K" in core) S=core-turn-cards.so;H=$H_CORE_CARD;;menu) S=VCMenu-turn-cards.jar;H=$H_MENU_CARD;;esac
  else S=$(payload "$K");H=$(expected "$K");fi
  check "$P/$S" "$H" || fail CARD_PAYLOAD
 done
 native mount -uw /mnt/app || fail APP_REMOUNT
 WRITING=yes
 for K in core menu; do
  if [ "$ACTION" = cards-on ]; then
   case "$K" in core) S=core-turn-cards.so;H=$H_CORE_CARD;;menu) S=VCMenu-turn-cards.jar;H=$H_MENU_CARD;;esac
  else S=$(payload "$K");H=$(expected "$K");fi
  T=$(target "$K")
  absent "$T.mu1427-new" || fail STALE_STAGE
  cp -p "$T" "$T.mu1427-new" && cat "$P/$S" > "$T.mu1427-new" && check "$T.mu1427-new" "$H" && mv "$T.mu1427-new" "$T" || fail CARD_COMMIT
 done
 if [ "$ACTION" = cards-on ]; then echo on > "$ROOT/CARDS.new";else echo off > "$ROOT/CARDS.new";fi
 mv "$ROOT/CARDS.new" "$ROOT/CARDS" || fail CARD_STATE
 sync;WRITING=no
 echo MU1427_V154_CARD_MODE_CHANGED_FULL_REBOOT_REQUIRED
 exit 0
fi
[ "$ACTION" = install ] || fail UNKNOWN_ACTION
check "$P/ident.txt" "$H_IDENT" || fail PAYLOAD_IDENT
for K in $KEYS; do
 [ "$K" = config ] && continue
 check "$P/$(payload "$K")" "$(expected "$K")" || fail "PAYLOAD_$K"
done
if regular "$ROOT/STATE"; then
 [ "$(cat "$ROOT/STATE")" = installed ] || fail SAVED_SNAPSHOT_PRESENT_USE_RECOVER
 [ "$(cat "$ROOT/VERSION")" = "$BUILD" ] || fail OTHER_BUILD_PRESENT
 # Revision 3: update only a byte-identified published predecessor core.
 # All unchanged payloads, the saved boot and the complete OEM snapshot must
 # still validate. Unknown/modified cores remain refused before any write.
 OLD_CORE=no
 for K in $KEYS;do
  if check "$(target "$K")" "$(current "$K")";then :
  elif [ "$K" = core ];then
   OLD=$H_PREVIOUS_CORE
   if regular "$ROOT/CARDS" && [ "$(cat "$ROOT/CARDS")" = on ];then OLD=$H_PREVIOUS_CORE_CARD;fi
   check "$(target core)" "$OLD" || fail INSTALLED_FILE_CHANGED
   OLD_CORE=yes
  else fail INSTALLED_FILE_CHANGED;fi
 done
 check "$(target boot)" "$(cat "$ROOT/installed-boot.sha256")" || fail BOOT_CHANGED
 if [ "$OLD_CORE" = yes ];then
  BACKUP_INDEX=$(cat "$ROOT/BACKUPS_READY")
  snapshot_valid || fail UPDATE_SNAPSHOT_INVALID
  regular "$ROOT/control.sh" && absent "$ROOT/control.sh.refresh" || fail SAVED_CONTROLLER_PATH
  absent "$(target core).mu1427-new" || fail STALE_STAGE
  S=$(payload core)
  if regular "$ROOT/CARDS" && [ "$(cat "$ROOT/CARDS")" = on ];then S=core-turn-cards.so;fi
  check "$P/$S" "$(current core)" || fail CORE_UPDATE_PAYLOAD
  native mount -uw /mnt/app || fail APP_REMOUNT
  WRITING=yes
  cp -p "$(target core)" "$(target core).mu1427-new" &&
   cat "$P/$S" > "$(target core).mu1427-new" &&
   check "$(target core).mu1427-new" "$(current core)" || fail CORE_UPDATE_STAGE
  cp "$P/control.sh" "$ROOT/control.sh.refresh" || fail UPDATE_RECOVERY_STAGE
  mv "$(target core).mu1427-new" "$(target core)" || fail CORE_UPDATE_COMMIT
  mv "$ROOT/control.sh.refresh" "$ROOT/control.sh" || fail UPDATE_RECOVERY_COMMIT
  sync;WRITING=no
  echo MU1427_V154_ADAPTER_UPDATE_INSTALLED_FULL_REBOOT_REQUIRED
  exit 0
 fi
 # Repackaged support tools may change while all runtime bytes remain equal.
 # Refresh the saved recovery controller during the ordinary repeat install.
 regular "$ROOT/control.sh" && absent "$ROOT/control.sh.refresh" || fail SAVED_CONTROLLER_PATH
 if [ "$0" != "$ROOT/control.sh" ];then
  cp "$P/control.sh" "$ROOT/control.sh.refresh" && mv "$ROOT/control.sh.refresh" "$ROOT/control.sh" || fail REFRESH_RECOVERY_CONTROLLER
 fi
 echo MU1427_V154_ALREADY_INSTALLED
 exit 0
fi
absent "$ROOT" && absent "$APP/carplaymaps" || fail REMOVE_OLDER_CARPLAY_MAPS_AND_REBOOT_FIRST
for K in driver config dio boot; do check "$(target "$K")" "$(factory "$K")" || fail "FACTORY_$K_REQUIRED_REMOVE_OLD_ADDONS"; done
for K in $KEYS; do
 T=$(target "$K"); parents "$T" || fail TARGET_PARENT_SYMLINK
 case "$K" in driver|config|dio) :;; *) absent "$T" || fail TARGET_ALREADY_PRESENT;; esac
 absent "$T.mu1427-new" || fail STALE_STAGE
done
for N in NavActiveIgnore CarPlayNavigationPatch CarPlayRouteGuidance CarPlayNowPlaying; do
 absent "$APP/eso/hmi/lsd/jars/$N.jar" || fail REMOVE_OLD_HMI_ADDON_AND_REBOOT_FIRST
done
for N in carplay-route-guidance carplay-now-playing-n1 carplay-artwork-n2 carplay-artwork-n3 route-guidance-b1; do
 absent "$APP/$N" || fail OLD_ADDON_RECOVERY_PRESENT
done
absent "$(target boot).mu1427-new" || fail STALE_BOOT_STAGE
[ "$(awk '/^\$J9 .*\$BOOTCLASSPATH .*-jxe/{n++} END{print n+0}' "$(target boot)")" = 1 ] || fail UNKNOWN_LAUNCH_LAYOUT
native mount -uw /mnt/app || fail APP_REMOUNT
native mount -uw /mnt/system || fail SYSTEM_REMOUNT
mkdir -p "$ROOT/backup" || fail CREATE_SNAPSHOT
cp "$0" "$ROOT/control.sh" && cp "$VERIFY" "$ROOT/verify" || fail SAVE_RECOVERY
chmod 755 "$ROOT/verify" || fail VERIFIER_MODE
VERIFY=$ROOT/verify
: > "$ROOT/backup-index" || fail BACKUP_INDEX
for K in boot $KEYS; do
 T=$(target "$K")
 if absent "$T"; then
  : > "$ROOT/backup/$K.absent" || fail BACKUP_MARKER
  echo "$K absent" >> "$ROOT/backup-index"
 else
  cp -p "$T" "$ROOT/backup/$K" && digest "$T" > "$ROOT/backup/$K.sha256" || fail BACKUP_COPY
  H=$(cat "$ROOT/backup/$K.sha256")
  check "$ROOT/backup/$K" "$H" || fail BACKUP_VERIFY
  echo "$K $H" >> "$ROOT/backup-index"
 fi
done
digest "$ROOT/backup-index" > "$ROOT/BACKUPS_READY" || fail BACKUPS_READY
echo "$BUILD" > "$ROOT/VERSION" || fail SAVE_VERSION
state prepared || fail PREPARED_STATE
BACKUP_INDEX=$(cat "$ROOT/BACKUPS_READY")
WRITING=yes
cat "$ROOT/backup/config" "$P/ident.txt" > "$ROOT/config.new" && check "$ROOT/config.new" "$(expected config)" || fail CONFIG_RENDER
mkdir -p "$APP/carplaymaps/stock_first" "$APP/eso/hmi/lsd/jars" || fail RUNTIME_DIRECTORY
cp -p "$ROOT/backup/dio" "$APP/carplaymaps/stock_first/dio_manager.real" || fail SAVE_FACTORY_DIO
TARGET='$BASE_DIR/lsd/jars/CarPlayMU1427Guidance.jar:$BASE_DIR/lsd/jars/CarPlayMU1427Audio.jar:$BASE_DIR/lsd/jars/CarPlayMU1427NavIgnore.jar:$BASE_DIR/lsd/jars/CarPlayClusterControls.jar:$BASE_DIR/lsd/jars/VCMenu.jar'
BOOT='/mnt/app/carplay-mu1427-v154/rgi-observer start-live /dev/ipod0/rgi-events /ramdisk/carplay-route-guidance >/dev/null 2>&1 || : # MU1427_V154_AUTOSTART'
awk -v target="$TARGET" -v boot="$BOOT" '
 /^\$J9 .*\$BOOTCLASSPATH .*-jxe/{print "BOOTCLASSPATH=\"$BOOTCLASSPATH -Xbootclasspath/p:" target "\""; print boot}
 {print}
' "$ROOT/backup/boot" > "$ROOT/boot.new" || fail BOOT_RENDER
/bin/ksh -n "$ROOT/boot.new" || fail BOOT_SYNTAX
for K in $KEYS boot; do
 T=$(target "$K")
 if regular "$T"; then cp -p "$T" "$T.mu1427-new" || fail STAGE_MODE
 else : > "$T.mu1427-new" && chmod "$(mode "$K")" "$T.mu1427-new" || fail STAGE_MODE; fi
 if [ "$K" = boot ]; then cat "$ROOT/boot.new" > "$T.mu1427-new" || fail STAGE_BOOT
 else
  S=$P/$(payload "$K"); [ "$K" = config ] && S=$ROOT/config.new
  cat "$S" > "$T.mu1427-new" && check "$T.mu1427-new" "$(expected "$K")" || fail STAGE_PAYLOAD
 fi
 mv "$T.mu1427-new" "$T" || fail COMMIT_PAYLOAD
done
digest "$(target boot)" > "$ROOT/installed-boot.sha256" || fail SAVE_BOOT_HASH
state installed || fail INSTALLED_STATE
WRITING=no
echo MU1427_RELEASE_1_5_4_INSTALLED_FULL_REBOOT_REQUIRED
