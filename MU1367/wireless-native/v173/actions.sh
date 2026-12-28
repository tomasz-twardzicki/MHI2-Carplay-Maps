#!/bin/ksh
# SPDX-License-Identifier: GPL-3.0-or-later
# CarPlay Maps v1.7.3-e for MU1367/791: one INSTALL for CarPlay Maps v1.5.5 and native wireless CarPlay.
# Every run does the next step and says when to restart; run INSTALL again after each restart until V173_COMPLETE.
# Wireless CarPlay is on from the first start after its install (no trial start, no KEEP). An earlier wireless build is
# taken off with the phone pairing kept, so the phone reconnects without pairing again.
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
REL=$CUSTOM/carplay_mu1367_v16_removal/Custom/carplay_mu1367_release
OWR=$APP/carplay-mu1367-openwl-s2
W=$M/mnt/persist/wlcp
R=$M/ramdisk/wlcp
B=$M/ramdisk/.cpmap-v173-reboot
TMP=$M/ramdisk/cpmap-v173.out
# the v1.6.x layers the v1.6.7-e removal knows (its compatibility table and profile wrapper); any other one is refused
V16_KNOWN=" carplay-mu1367-wireless-native carplay-mu1367-wireless-native-v161 carplay-mu1367-wireless-native-v161t2 carplay-mu1367-wireless-native-v162 carplay-mu1367-wireless-native-v163t2 carplay-mu1367-wireless-native-v163t3 carplay-mu1367-wireless-native-v164t1 carplay-mu1367-wireless-native-v165t1 carplay-mu1367-wireless-native-v165t2 carplay-mu1367-wireless-native-v166 carplay-mu1367-profile-790-test carplay-mu1367-profile-790-test2 carplay-mu1367-profile-790-test3 carplay-mu1367-profile-790-v166 carplay-mu1367-profile-790-v167 carplay-mu1367-overlay-touch-test carplay-mu1367-overlay-touch-v166 "
SD=${CPMAP_TEST_SD:-}
[ -n "$M" ] || SD=${CUSTOM%/Custom}
OUT=
if [ -n "$SD" ];then
 [ -n "$M" ] || mount -uw "$SD" 2>/dev/null
 mkdir -p "$SD/Log/cpmap-v173" 2>/dev/null && OUT=$SD/Log/cpmap-v173/$ACTION.log
fi
say(){ echo "$1";if [ -n "$OUT" ];then echo "$1" >> "$OUT" 2>/dev/null;fi; }
fail(){ say "V173_FAIL=$1";if [ -n "$OUT" ];then sync;fi;exit 1; }
st(){ if [ -f "$1/STATE" ];then cat "$1/STATE";else echo absent;fi; }
# a child installer: its lines go to the screen and to the SD log, its exit status is kept
run(){
 "$@" > "$TMP" 2>&1;RC=$?
 while IFS= read -r L;do say "  $L";done < "$TMP"
 return $RC
}
step(){ say "V173_STEP=$1 (do not restart, wait for the last line)"; }
restart(){
 echo "$ACTION" > "$B" && sync || fail REBOOT_MARKER
 say "V173_RESTART_REQUIRED=$1"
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
# More than one v1.6.x wireless layer not removed: a card that did not know the other one installed over it (a tester on the
# AID 790 overlay test 3 card, 2026-12-22); the v1.6.7-e removal stops at that. Each layer's own saved controller (pinned by
# the v1.6.7-e table) is asked to take itself off: uninstall (recover when not installed) first checks that the unit's files
# are its own and refuses with nothing changed otherwise, so only the top layer comes off. One layer per run and restart.
v16_multi(){
 NEXT=$1
 # a 790 overlay or touch layer goes first, by the v1.6.7-e removal's own child path
 for D in "$APP"/carplay-mu1367-profile-790* "$APP"/carplay-mu1367-overlay-touch*;do
  N=${D##*/}
  case "$N" in *.*) continue;;esac
  [ -d "$D" ] && [ "$(st "$D")" != removed ] && return 0
 done
 LIST=
 for D in "$APP"/carplay-mu1367-wireless-native*;do
  N=${D##*/}
  case "$N" in *.*) continue;;esac
  [ -d "$D" ] && [ "$(st "$D")" != removed ] && LIST="$LIST $N"
 done
 set -- $LIST
 [ $# -gt 1 ] || return 0
 say "V173_V16_WIRELESS_LAYERS=$* PROFILE=$(cat "$APP/carplaymaps/PROFILE" 2>/dev/null)"
 idle
 for N in "$@";do
  H=$( . "$REL/compatibility.sh" >/dev/null 2>&1 && wireless_controller "$N" ) || fail "UNKNOWN_WIRELESS_LAYER_$N"
  [ -f "$APP/$N/control.sh" ] && "$OWL/verify" "$APP/$N/control.sh" "$H" || fail "CHANGED_WIRELESS_CONTROLLER_PRESERVED_$N"
 done
 tpms_off "$@"
 # Uninstall needs every file as the layer installed it. Recover (a tester's unit, 2026-12-22: both layers refused
 # uninstall) takes any mix of the layer's originals and its own files; both were installed over the same v1.5.4 files.
 for C in uninstall recover;do
  for N in "$@";do
   D=$APP/$N
   [ "$C" = uninstall ] && [ "$(st "$D")" != installed ] && continue
   step "more than one v1.6.x wireless layer: try $N ($C)"
   if run /bin/ksh "$D/control.sh" "$C" "$D";then restart V16_LAYER_REMOVED "$NEXT";exit 0;fi
   # only the controller's own check before any write lets the next layer be tried
   grep -q 'FAIL=INSTALLED_FILES_CHANGED_USE_RECOVER$' "$TMP" || grep -q 'FAIL=UNKNOWN_CHANGED_TARGET_PRESERVED$' "$TMP" || fail "V16_LAYER_REMOVAL_FAILED_KEEP_THIS_SD_AND_ITS_LOGS_$N"
   say "V173_NOT_THE_TOP_LAYER=$N ($C refused, nothing changed)"
  done
 done
 v16_report "$@"
 fail MULTIPLE_V16_WIRELESS_LAYERS_NONE_ON_TOP_SEND_THE_LOG_FOLDER
}
# A TPMS temperature mod (MHI2TpmsTemperature.jar) adds this exact block to lsd.sh; on a tester's unit (2026-12-22) it was
# the one file that kept both layers from coming off, and the wireless merges refuse it. The block comes out only when
# what is left is exactly the lsd.sh a layer's receipt records; the file with the block is kept on the unit and the SD.
TPMS_SHA=cc9ac6530504809b213690c715aeef8e7e52c6cf28f9bb2a4a05a50a68acab38
TPMS_SAVED=$APP/carplay-mu1367-v173-saved
tpms_off(){
 [ -f "$LSD" ] || return 0
 [ "$(awk '$0=="# TPMS K4525 BEGIN"{n++} END{print n+0}' "$LSD")" = 1 ] || return 0
 awk '$0=="# TPMS K4525 BEGIN"{b=1} b{print} $0=="# TPMS K4525 END"{b=0}' "$LSD" > "$TMP.tpms" &&
  awk '$0=="# TPMS K4525 BEGIN"{b=1} !b{print} $0=="# TPMS K4525 END"{b=0}' "$LSD" > "$TMP.lsd" || fail TPMS_BLOCK_READ
 "$OWL/verify" "$TMP.tpms" "$TPMS_SHA" || { rm -f "$TMP.tpms" "$TMP.lsd";say V173_UNKNOWN_TPMS_BLOCK_KEPT;return 0; }
 for N in "$@";do
  K=$(awk -F'"' '/^ k[0-9][0-9]*\) echo "\$M\// && $3==";;" && $2=="$M/mnt/app/eso/hmi/lsd/lsd.sh"{k=substr($1,2);sub(/\).*/,"",k);print k}' "$APP/$N/control.sh")
  IH=$(awk -v k="$K" '$1==k{print $2}' "$APP/$N/installed.index" 2>/dev/null)
  [ -n "$K" ] && [ -n "$IH" ] && "$OWL/verify" "$TMP.lsd" "$IH" || continue
  step "the TPMS temperature mod's lsd.sh entry out, so that $N can come off (its JAR stays)"
  [ -n "$M" ] || mount -uw /mnt/app || fail APP_REMOUNT
  [ ! -e "$LSD.v173-new" ] || fail STALE_LSD_STAGE_PRESERVED
  mkdir -p "$TPMS_SAVED" && cp -p "$LSD" "$TPMS_SAVED/lsd-with-tpms.sh" && "$OWL/verify" "$TPMS_SAVED/lsd-with-tpms.sh" "$("$OWL/verify" "$LSD")" || fail TPMS_SAVE
  [ -z "$OUT" ] || cp "$LSD" "${OUT%/*}/lsd-with-tpms.sh" 2>/dev/null
  cp -p "$LSD" "$LSD.v173-new" && cat "$TMP.lsd" > "$LSD.v173-new" && "$OWL/verify" "$LSD.v173-new" "$IH" &&
   mv "$LSD.v173-new" "$LSD" && sync || { rm -f "$LSD.v173-new";fail TPMS_ENTRY_REMOVAL_FAILED_LSD_UNCHANGED; }
  rm -f "$TMP.tpms" "$TMP.lsd"
  say "V173_TPMS_ENTRY_REMOVED=$TPMS_SAVED/lsd-with-tpms.sh (put the TPMS mod back after V173_COMPLETE)"
  return 0
 done
 rm -f "$TMP.tpms" "$TMP.lsd"
}
# read only: each layer's files against its own snapshot and receipt; the per-file lines go to the SD log only
v16_report(){
 for N in "$@";do
  D=$APP/$N;O=0;I=0;X=0
  # the target table lines ' kNN) echo "$M/path";;' (the factory has no sed)
  awk -F'"' '/^ k[0-9][0-9]*\) echo "\$M\// && $3==";;"{k=substr($1,2);sub(/\).*/,"",k);print k" "substr($2,3)}' "$D/control.sh" > "$TMP.keys"
  while read K T;do
   H=MISSING;[ -f "$M$T" ] && H=$("$D/verify" "$M$T")
   BH=$(awk -v k="$K" '$1==k{print $2}' "$D/backup.index" 2>/dev/null)
   IH=$(awk -v k="$K" '$1==k{print $2}' "$D/installed.index" 2>/dev/null)
   if [ "$H" = "$IH" ];then R=installed;I=$((I+1));elif [ "$H" = "$BH" ];then R=original;O=$((O+1));else R=other;X=$((X+1));fi
   [ -z "$OUT" ] || echo "V173_FILE=$N $K $R $H $T" >> "$OUT"
   # a boot file another installer edited (a tester's lsd.sh, 2026-12-22): the layer's saved original goes to the log too
   case "$R:$T" in other:*/lsd.sh|other:*/bundles.properties) [ -z "$OUT" ] || cp "$D/backup/$K" "${OUT%/*}/original-$N-${T##*/}" 2>/dev/null;;esac
  done < "$TMP.keys"
  rm -f "$TMP.keys"
  say "V173_LAYER_FILES=$N STATE=$(st "$D") installed=$I original=$O other=$X"
 done
 if [ -n "$OUT" ];then
  for F in "$APP"/*/STATE "$APP"/ui-tuning/*/STATE;do [ -f "$F" ] && echo "V173_RECORD=${F#$APP/} $(cat "$F")" >> "$OUT";done
 fi
 boot_files multi
}
# The v1.6.7-e removal; a layer whose files changed since its install (the other of two layers recovered over it)
# refuses uninstall with nothing changed, then the same removal's recover takes any mix of its originals and its files.
v16_run(){
 run /bin/ksh "$V16/actions.sh" "$1" "$V16" && return 0
 grep -q 'FAIL=INSTALLED_FILES_CHANGED_USE_RECOVER$' "$TMP" || fail "$2"
 step "the v1.6.x layer's files changed since its install: recover"
 run /bin/ksh "$V16/actions.sh" base-recover "$V16" || fail "$2"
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
   say "V173_MEDIA_TILE_RECORD_CLOSED (its boot entry was already gone)";;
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
  /bin/sh "$OWL/merge-openwl.sh" "${K%%:*}" "${K#*:}" "$TMP.merge" >/dev/null 2>&1 || { rm -f "$TMP.merge";say "V173_WIRELESS_CANNOT_MERGE=${K%%:*}";return 1; }
 done
 rm -f "$TMP.merge"
}
owl(){ run /bin/ksh "$OWL/actions.sh" "$1" "$OWL"; }
# the pairing an upgrade kept, when no install followed: removal and restore take it away too
drop_kept(){ if [ -e "$W/KEPT_FOR_UPGRADE" ] && ! owl_present;then rm -rf "$W" || fail CANNOT_REMOVE_KEPT_PAIRING;say V173_KEPT_PAIRING_REMOVED;fi; }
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
  say "V173_PACKAGE=v1.7.3-e WIRELESS_BUILD=$BUILD"
  if [ -e "$B" ];then say V173_RESTART_PENDING=yes;fi
  if test_layer;then say "V173_TEST_LAYER=$FOUND";fi
  if v16;then say "V173_V16_LAYER=$FOUND";fi
  if v155_done;then say V173_CARPLAY_MAPS=v1.5.5;else say V173_CARPLAY_MAPS=not-complete;fi
  owl status;exit 0;;
 logs|gps-on|gps-off|address-on|address-off) owl "$ACTION";exit $?;;
 install|uninstall|restore-oem|remove-wireless|recover-wireless) ;;
 *) fail INVALID_ACTION;;
esac
say "V173_ACTION=$ACTION PACKAGE=v1.7.3-e"
[ -n "$BUILD" ] && [ -s "$V155/actions.sh" ] && [ -s "$V16/actions.sh" ] || fail INCOMPLETE_SD_COPY_THE_WHOLE_ZIP
# also a restart that a v1.7.0-e, v1.7.1-e or v1.7.2-e card still waits for
if [ "$ACTION" != recover-wireless ];then for X in "$B" "$M/ramdisk/.cpmap-v172-reboot" "$M/ramdisk/.cpmap-v171-reboot" "$M/ramdisk/.cpmap-v170-reboot";do [ ! -e "$X" ] || fail RESTART_THE_UNIT_FIRST;done;fi
case "$ACTION" in
 remove-wireless)
  owl_present || { drop_kept;say V173_WIRELESS_NOT_INSTALLED;exit 0; }
  owl_remove uninstall "restart the unit. CarPlay Maps v1.5.5 stays; INSTALL puts wireless CarPlay back";exit 0;;
 recover-wireless)
  # a removed record (or one that never reached its receipt) has nothing to recover
  [ -d "$OWR" ] && [ "$(st "$OWR")" != removed ] || { say V173_WIRELESS_NOT_INSTALLED;exit 0; }
  owl_remove recover "restart the unit; INSTALL puts wireless CarPlay back";exit 0;;
 uninstall|restore-oem)
  # wireless first: it changed the same boot files as the home tiles
  if owl_present;then owl_remove uninstall "restart the unit with the phones off, then run the same action again";exit 0;fi
  drop_kept
  if test_layer;then test_layer_remove "restart the unit with the phones off, then run the same action again";exit 0;fi
  v16_multi "restart the unit with the phones off, then run the same action again"
  idle
  if [ "$ACTION" = restore-oem ] && v16;then
   step "complete OEM restore of the v1.6.x installation ($FOUND)"
   v16_run base-restore-oem V16_OEM_RESTORE_FAILED_KEEP_THIS_SD_AND_ITS_LOGS
  else
   [ "$ACTION" = uninstall ] && v16 && fail V16_LAYER_INSTALLED_USE_RESTORE_OEM_OR_INSTALL
   tiles_before_v155 "$ACTION"
   step "CarPlay Maps v1.5.5: $ACTION"
   run /bin/ksh "$V155/actions.sh" "$ACTION" "$V155" || fail "CARPLAY_MAPS_${ACTION}_FAILED_KEEP_THIS_SD_AND_ITS_LOGS"
  fi
  if grep -q ALREADY "$TMP";then say V173_NOTHING_LEFT_TO_DO;exit 0;fi
  restart DONE_STEP "restart the unit, then run the same action again until it reports that nothing is left to do";exit 0;;
esac
# install
if owl_present && [ "$(cat "$OWR/VERSION" 2>/dev/null)" != "$BUILD" ];then
 say "V173_EARLIER_WIRELESS_BUILD=$(cat "$OWR/VERSION" 2>/dev/null)"
 idle;step "wireless CarPlay: the earlier build off, the phone pairing kept"
 owl upgrade || fail WIRELESS_REMOVAL_FAILED_RESTART_THEN_RUN_RECOVER_WIRELESS
 restart WIRELESS_REMOVED "restart the unit with the phones off, then run INSTALL again";exit 0
fi
if owl_present && [ "$(st "$OWR")" != installed ];then owl_remove recover "restart the unit with the phones off, then run INSTALL again";exit 0;fi
if [ "$(st "$OWR")" = installed ];then
 [ -e "$W/ENABLED" ] || fail WIRELESS_INSTALLED_BUT_SWITCHED_OFF_RUN_REMOVE_WIRELESS_THEN_INSTALL
 # a hand-made receiver tuning file survives upgrades and wins over the keyframe and frame rate settings of this build
 if [ -e "$W/airplayd-tune.conf" ];then say "V173_NOTE=/mnt/persist/wlcp/airplayd-tune.conf overrides this build's receiver settings; delete it to use them";fi
 say "V173_COMPLETE: CarPlay Maps v1.5.5 and wireless CarPlay ($BUILD) are installed and on"
 exit 0
fi
idle
if test_layer;then test_layer_remove "restart the unit with the phones off, then run INSTALL again";exit 0;fi
v16_multi "restart the unit with the phones off, then run INSTALL again"
if v16;then
 step "take the v1.6.x wireless layer off ($FOUND); this can take several restarts"
 v16_run base-uninstall V16_REMOVAL_FAILED_KEEP_THIS_SD_AND_ITS_LOGS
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
restart WIRELESS_INSTALLED "restart the unit; wireless CarPlay is on from that start. INSTALL once more reports V173_COMPLETE"
