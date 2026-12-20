#!/bin/ksh
# SPDX-License-Identifier: GPL-3.0-or-later
# CarPlay Maps v1.7.0-e for MU1367/791: one INSTALL for CarPlay Maps v1.5.5 and native wireless CarPlay.
# Every run does the next step and says when to restart; run INSTALL again after each restart until V170_COMPLETE.
# The installers it runs are the unchanged ones on this SD: v1.5.5 (Custom/), v1.6.7-e only to take a v1.6.x
# wireless layer off (Custom/carplay_mu1367_v16_removal/Custom/), and the wireless layer (Custom/carplay_mu1367_openwl).
set -u
ACTION=${1:-status}
P=${2:-${0%/*}}
M=${CPMAP_TEST_ROOT:-}
[ -n "$M" ] || export PATH=/proc/boot:/bin:/usr/bin:/usr/sbin:/sbin:/mnt/app/armle/bin:/mnt/app/armle/sbin:/mnt/app/armle/usr/bin:/mnt/app/armle/usr/sbin
CUSTOM=${P%/*}
APP=$M/mnt/app
V155=$CUSTOM/carplay_mu1367_guidance_v3
UIT=$CUSTOM/ui_tuning
OWL=$CUSTOM/carplay_mu1367_openwl
V16=$CUSTOM/carplay_mu1367_v16_removal/Custom/carplay_mu1367_input_profile
OWR=$APP/carplay-mu1367-openwl-s2
W=$M/mnt/persist/wlcp
R=$M/ramdisk/wlcp
B=$M/ramdisk/.cpmap-v170-reboot
TMP=$M/ramdisk/cpmap-v170.out
# the v1.6.x layers the v1.6.7-e removal knows (its compatibility table and profile wrapper); any other one is refused
V16_KNOWN=" carplay-mu1367-wireless-native carplay-mu1367-wireless-native-v161 carplay-mu1367-wireless-native-v161t2 carplay-mu1367-wireless-native-v162 carplay-mu1367-wireless-native-v163t2 carplay-mu1367-wireless-native-v163t3 carplay-mu1367-wireless-native-v164t1 carplay-mu1367-wireless-native-v165t1 carplay-mu1367-wireless-native-v165t2 carplay-mu1367-wireless-native-v166 carplay-mu1367-profile-790-test carplay-mu1367-profile-790-test2 carplay-mu1367-profile-790-test3 carplay-mu1367-profile-790-v166 carplay-mu1367-profile-790-v167 carplay-mu1367-overlay-touch-test carplay-mu1367-overlay-touch-v166 "
SD=${CPMAP_TEST_SD:-}
[ -n "$M" ] || SD=${CUSTOM%/Custom}
OUT=
if [ -n "$SD" ];then
 [ -n "$M" ] || mount -uw "$SD" 2>/dev/null
 mkdir -p "$SD/Log/cpmap-v170" 2>/dev/null && OUT=$SD/Log/cpmap-v170/$ACTION.log
fi
say(){ echo "$1";if [ -n "$OUT" ];then echo "$1" >> "$OUT" 2>/dev/null;fi; }
fail(){ say "V170_FAIL=$1";if [ -n "$OUT" ];then sync;fi;exit 1; }
st(){ if [ -f "$1/STATE" ];then cat "$1/STATE";else echo absent;fi; }
# a child installer: its lines go to the screen and to the SD log, its exit status is kept
run(){
 "$@" > "$TMP" 2>&1;RC=$?
 while IFS= read -r L;do say "  $L";done < "$TMP"
 return $RC
}
step(){ say "V170_STEP=$1 (do not restart, wait for the last line)"; }
restart(){
 echo "$ACTION" > "$B" && sync || fail REBOOT_MARKER
 say "V170_RESTART_REQUIRED=$1"
 say "NEXT: $2"
}
idle(){ [ ! -e "$M/dev/ipod0" ] && [ ! -e "$M/ramdisk/carplay-altstream.ready" ] && [ ! -e "$M/dev/shmem/wcp_cp_session" ] || fail DISCONNECT_PHONES_AND_RESTART_FIRST; }
# 0 when a known v1.6.x layer is not removed; archived copies carry a suffix after a dot (.removed-N, .prepared-N, ...)
v16(){
 FOUND=
 for D in "$APP"/carplay-mu1367-wireless-native* "$APP"/carplay-mu1367-profile-790* "$APP"/carplay-mu1367-overlay-touch*;do
  N=${D##*/}
  case "$N" in *.*) continue;;esac
  [ -d "$D" ] || continue
  [ "$(st "$D")" = removed ] && continue
  case "$V16_KNOWN" in *" $N "*) FOUND=$N;;*) fail "UNKNOWN_WIRELESS_LAYER_$N";;esac
 done
 [ -n "$FOUND" ]
}
# v1.6.8 test builds (test1-test5, local only) put a recovery layer over the v1.6.x wireless layer. Its saved controller
# and verifier stay on the unit and take it off without its SD, as that SD's own removal does; only known controllers.
test_layer(){
 FOUND=
 for D in "$APP"/carplay-mu1367-health-v168*;do
  N=${D##*/}
  case "$N" in *.*) continue;;esac
  [ -d "$D" ] || continue
  [ "$(st "$D")" = removed ] && continue
  [ -z "$FOUND" ] || fail MORE_THAN_ONE_V168_TEST_LAYER_PRESERVED
  case "$N" in
   carplay-mu1367-health-v168t1) H=3cfb5cacc34c9ed6c6fff932670d5fb0503df0c4aee53be2984dbb0ca820e511;;
   carplay-mu1367-health-v168t2) H=c7c2922effc3a5d9e8289511f80c6154b2211a371956a39ce2b81cf2fa9b845a;;
   carplay-mu1367-health-v168t3) H=d2e16518dec942ed964339ad9d572448b658b40debf110f98ffd492d6b59cca1;;
   carplay-mu1367-health-v168t4) H=aea0c694ae253ee24089fd94e37efe6eec4c3171e456f8f5880e41cac5bb6ebb;;
   carplay-mu1367-health-v168t5) H=d72b2299bc872df7695a2ae165a7e435df26d9c63fc488cea655ec9f041fe2ef;;
   *) fail "UNKNOWN_TEST_LAYER_$N";;
  esac
  [ -f "$D/control.sh" ] && "$OWL/verify" "$D/control.sh" "$H" || fail "CHANGED_TEST_LAYER_CONTROLLER_PRESERVED_$N"
  FOUND=$N
 done
 [ -n "$FOUND" ]
}
test_layer_remove(){
 idle
 D=$APP/$FOUND;C=uninstall;[ "$(st "$D")" = installed ] || C=recover
 step "take the v1.6.8 test layer off ($FOUND: $C)"
 run /bin/ksh "$D/control.sh" "$C" "$D" || fail TEST_LAYER_REMOVAL_FAILED_KEEP_THIS_SD_AND_ITS_LOGS
 restart TEST_LAYER_REMOVED "$1"
}
# CarPlay Maps v1.5.5 is complete: the release's main layer, the base and both home tiles at the v1.5.5 build
v155_done(){
 MAIN=$APP/carplay-mu1367-guidance-v3
 [ "$(st "$MAIN")" = installed ] && [ "$(st "$APP/carplay-mu1367-map-only")" = installed ] || return 1
 RELEASE_CURRENT=no
 . "$V155/release-versions.sh" || return 1
 [ "$RELEASE_CURRENT" = yes ] || return 1
 /bin/ksh "$UIT/01-audio-tile/control.sh" - status > "$TMP" 2>&1
 grep -q '^UITUNE_P1A_STATE=installed$' "$TMP" || return 1
 /bin/ksh "$UIT/02-map-tile/control.sh" - status > "$TMP" 2>&1
 grep -q '^UITUNE_MAP_STATE=installed$' "$TMP"
}
P1A=$APP/ui-tuning/01-audio-tile
P1A_JAR=$APP/eso/hmi/lsd/jars/UITuning.jar
LSD=$APP/eso/hmi/lsd/lsd.sh
BUN=$APP/eso/hmi/lsd/config/bundles.properties
entries(){ awk 'index($0,"$BASE_DIR/lsd/jars/UITuning.jar"){n++} END{print n+0}' "$LSD"; }
# The v1.5.5 layers write their own lsd.sh. Run over an installed media tile, they drop its UITuning entry while its record
# still says installed, and the tile's install and uninstall both refuse (a tester's unit, 2026-12-18).
tiles_before_v155(){
 [ "$(st "$P1A")" = installed ] && [ -f "$LSD" ] || return 0
 case "$(entries)" in
  0)
   # finish the uninstall the base layers half did: the entry is already gone; the JAR off, the record removed
   SAVED=$(awk -F= '$1=="JAR_SHA"{print $2;exit}' "$P1A/control.sh" 2>/dev/null)
   [ "${#SAVED}" = 64 ] || fail MEDIA_TILE_CONTROLLER_MISSING_PRESERVED
   [ ! -e "$P1A_JAR" ] || "$OWL/verify" "$P1A_JAR" "$SAVED" || fail UNKNOWN_UITUNING_JAR_PRESERVED
   [ ! -e "$P1A_JAR.uitune-new" ] && [ ! -e "$LSD.uitune-new" ] || fail MEDIA_TILE_STALE_STAGE_PRESERVED
   [ -n "$M" ] || mount -uw /mnt/app || fail APP_REMOUNT
   rm -f "$P1A_JAR" && echo removed > "$P1A/STATE.new" && mv "$P1A/STATE.new" "$P1A/STATE" && sync || fail MEDIA_TILE_RECORD
   say "V170_MEDIA_TILE_RECORD_CLOSED (its boot entry was already gone)";;
  1)
   # install only: take it off by its own uninstall before the layers write lsd.sh; v1.5.5 puts it back as its step 11
   [ "$1" = install ] || return 0
   step "home media tile: off before the v1.5.5 layers write lsd.sh, put back at the end"
   run /bin/ksh "$UIT/01-audio-tile/control.sh" - uninstall || fail MEDIA_TILE_REMOVAL_FAILED_KEEP_THIS_SD_AND_ITS_LOGS;;
  *) fail MORE_THAN_ONE_UITUNING_ENTRY_PRESERVED;;
 esac
}
# the boot files the wireless layer merges, read only, before it takes its snapshot; a copy goes to the SD log
boot_files(){
 if [ -n "$OUT" ];then cp "$LSD" "${OUT%/*}/lsd-$1.sh" 2>/dev/null;cp "$BUN" "${OUT%/*}/bundles-$1.properties" 2>/dev/null;sync;fi
}
merge_ok(){
 for K in lsd:$LSD bundles:$BUN;do
  rm -f "$TMP.merge"
  /bin/sh "$OWL/merge-openwl.sh" "${K%%:*}" "${K#*:}" "$TMP.merge" >/dev/null 2>&1 || { rm -f "$TMP.merge";say "V170_WIRELESS_CANNOT_MERGE=${K%%:*}";return 1; }
 done
 rm -f "$TMP.merge"
}
owl(){ run /bin/ksh "$OWL/actions.sh" "$1" "$OWL"; }
owl_present(){ case "$(st "$OWR")" in absent|removed) return 1;;esac;return 0; }
owl_remove(){
 idle
 C=uninstall;[ "$(st "$OWR")" = installed ] || C=recover;[ "$1" = recover ] && C=recover
 step "wireless CarPlay: $C"
 owl "$C" || fail WIRELESS_REMOVAL_FAILED_RESTART_THEN_RUN_RECOVER_WIRELESS
 restart WIRELESS_REMOVED "$2"
}
BUILD=$(cat "$OWL/VERSION" 2>/dev/null)
case "$ACTION" in
 status)
  say "V170_PACKAGE=v1.7.0-e WIRELESS_BUILD=$BUILD"
  if [ -e "$B" ];then say V170_RESTART_PENDING=yes;fi
  if test_layer;then say "V170_TEST_LAYER=$FOUND";fi
  if v16;then say "V170_V16_LAYER=$FOUND";fi
  if v155_done;then say V170_CARPLAY_MAPS=v1.5.5;else say V170_CARPLAY_MAPS=not-complete;fi
  owl status;exit 0;;
 logs) owl logs;exit $?;;
 install|uninstall|restore-oem|remove-wireless|recover-wireless|wireless-retry) ;;
 *) fail INVALID_ACTION;;
esac
say "V170_ACTION=$ACTION PACKAGE=v1.7.0-e"
[ -n "$BUILD" ] && [ -s "$V155/actions.sh" ] && [ -s "$V16/actions.sh" ] || fail INCOMPLETE_SD_COPY_THE_WHOLE_ZIP
if [ "$ACTION" != recover-wireless ];then [ ! -e "$B" ] || fail RESTART_THE_UNIT_FIRST;fi
case "$ACTION" in
 remove-wireless)
  owl_present || { say V170_WIRELESS_NOT_INSTALLED;exit 0; }
  owl_remove uninstall "restart the unit. CarPlay Maps v1.5.5 stays; INSTALL puts wireless CarPlay back";exit 0;;
 recover-wireless)
  # a removed record (or one that never reached its receipt) has nothing to recover
  [ -d "$OWR" ] && [ "$(st "$OWR")" != removed ] || { say V170_WIRELESS_NOT_INSTALLED;exit 0; }
  owl_remove recover "restart the unit; INSTALL puts wireless CarPlay back";exit 0;;
 wireless-retry)
  [ "$(st "$OWR")" = installed ] && [ "$(cat "$OWR/VERSION" 2>/dev/null)" = "$BUILD" ] || fail RUN_INSTALL_FIRST
  idle;step "wireless CarPlay: new trial start"
  owl arm || fail WIRELESS_ARM_FAILED
  restart WIRELESS_TRIAL "restart the unit, connect the phone; if wireless CarPlay works, run INSTALL to keep it";exit 0;;
 uninstall|restore-oem)
  # wireless first: it changed the same boot files as the home tiles
  if owl_present;then owl_remove uninstall "restart the unit with the phones off, then run the same action again";exit 0;fi
  if test_layer;then test_layer_remove "restart the unit with the phones off, then run the same action again";exit 0;fi
  idle
  if [ "$ACTION" = restore-oem ] && v16;then
   step "complete OEM restore of the v1.6.x installation ($FOUND)"
   run /bin/ksh "$V16/actions.sh" base-restore-oem "$V16" || fail V16_OEM_RESTORE_FAILED_KEEP_THIS_SD_AND_ITS_LOGS
  else
   [ "$ACTION" = uninstall ] && v16 && fail V16_LAYER_INSTALLED_USE_RESTORE_OEM_OR_INSTALL
   tiles_before_v155 "$ACTION"
   step "CarPlay Maps v1.5.5: $ACTION"
   run /bin/ksh "$V155/actions.sh" "$ACTION" "$V155" || fail "CARPLAY_MAPS_${ACTION}_FAILED_KEEP_THIS_SD_AND_ITS_LOGS"
  fi
  if grep -q ALREADY "$TMP";then say V170_NOTHING_LEFT_TO_DO;exit 0;fi
  restart DONE_STEP "restart the unit, then run the same action again until it reports that nothing is left to do";exit 0;;
esac
# install
if owl_present && [ "$(cat "$OWR/VERSION" 2>/dev/null)" != "$BUILD" ];then
 say "V170_EARLIER_WIRELESS_BUILD=$(cat "$OWR/VERSION" 2>/dev/null)"
owl_remove uninstall "restart the unit with the phones off, then run INSTALL again";exit 0
fi
if owl_present && [ "$(st "$OWR")" != installed ];then owl_remove recover "restart the unit with the phones off, then run INSTALL again";exit 0;fi
if [ "$(st "$OWR")" = installed ];then
 if [ -e "$W/KEEP" ];then say "V170_COMPLETE: CarPlay Maps v1.5.5 and wireless CarPlay ($BUILD) are installed and on";exit 0;fi
 if [ -e "$W/FELL_BACK" ];then
  say "Wireless CarPlay switched itself off after three short starts in a row."
  fail WIRELESS_FELL_BACK_RUN_LOGS_THEN_REMOVE_WIRELESS_OR_WIRELESS_RETRY
 fi
 if [ -e "$W/ENABLED" ];then
  if [ -e "$R/bt-trial" ];then
   step "wireless CarPlay: keep (this was a clean trial start)"
   owl keep || fail TRIAL_START_NOT_CLEAN_RUN_LOGS_THEN_REMOVE_WIRELESS_OR_WIRELESS_RETRY
   say "V170_COMPLETE: wireless CarPlay now starts every time. If the screen ever stays black: restart three times within 3 minutes each and it switches itself off"
   exit 0
  fi
  idle;step "wireless CarPlay: the trial start ended without keep, a new one"
  owl arm || fail WIRELESS_ARM_FAILED
  restart WIRELESS_TRIAL "restart the unit, connect the phone; if wireless CarPlay works, run INSTALL once more to keep it";exit 0
 fi
 if [ ! -e "$W/CHECK_OK" ];then
  step "wireless CarPlay: check the one-time test start"
  if ! owl check;then
   # the unit restarted more than once since the install: the one-time test start is repeated, once
   if [ ! -e "$R/bt-probe-ok" ] && [ ! -e "$W/BT_PROBE" ] && [ ! -e "$W/PROBE_AGAIN" ];then
    : > "$W/BT_PROBE" && : > "$W/HMI_TRIAL" && : > "$W/PROBE_AGAIN" && sync || fail CANNOT_WRITE_WIRELESS_FLAGS
    restart WIRELESS_TEST_START_REPEATED "restart the unit once, then run INSTALL again";exit 0
   fi
   fail WIRELESS_CHECK_FAILED_RUN_LOGS_THEN_REMOVE_WIRELESS
  fi
 fi
 idle
 if [ ! -e "$W/RADIO_OK" ];then
  step "wireless CarPlay: radio test (the car's Wi-Fi hotspot must be on)"
  owl radio-test || fail RADIO_TEST_FAILED_SEE_THE_LINE_ABOVE
 fi
 step "wireless CarPlay: trial start"
 owl arm || fail WIRELESS_ARM_FAILED
 restart WIRELESS_TRIAL "restart the unit, connect the phone; if wireless CarPlay works, run INSTALL once more to keep it"
 exit 0
fi
idle
if test_layer;then test_layer_remove "restart the unit with the phones off, then run INSTALL again";exit 0;fi
if v16;then
 step "take the v1.6.x wireless layer off ($FOUND); this can take several restarts"
 run /bin/ksh "$V16/actions.sh" base-uninstall "$V16" || fail V16_REMOVAL_FAILED_KEEP_THIS_SD_AND_ITS_LOGS
 restart V16_LAYER_REMOVED "restart the unit with the phones off, then run INSTALL again";exit 0
fi
if ! v155_done;then
 tiles_before_v155 install
 step "CarPlay Maps v1.5.5, several layers"
 run /bin/ksh "$V155/actions.sh" install "$V155" || fail CARPLAY_MAPS_INSTALL_FAILED_KEEP_THIS_SD_AND_ITS_LOGS
 restart CARPLAY_MAPS_STEP_DONE "restart the unit with the phones off, then run INSTALL again";exit 0
fi
step "wireless CarPlay: install"
merge_ok || { boot_files refused;fail WIRELESS_CANNOT_READ_THIS_BOOT_FILE_NOTHING_CHANGED_SEND_THE_LOG_FOLDER; }
owl install || { boot_files failed;fail WIRELESS_INSTALL_FAILED; }
restart WIRELESS_INSTALLED "restart the unit with the phones off, then run INSTALL again"
