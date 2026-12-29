#!/bin/ksh
# SPDX-License-Identifier: GPL-3.0-or-later
# openwl layer (v1.7.3): install -> restart; wireless CarPlay is on from that start. See START_HERE.md.
# upgrade: takes an earlier build off like uninstall but keeps /mnt/persist/wlcp (identity and phone pairing) for the next install.
set -u
ACTION=${1:-status}
P=${2:-${0%/*}}
M=${CPMAP_TEST_ROOT:-}
[ -n "$M" ] || export PATH=/proc/boot:/bin:/usr/bin:/usr/sbin:/sbin:/mnt/app/armle/bin:/mnt/app/armle/sbin:/mnt/app/armle/usr/bin:/mnt/app/armle/usr/sbin
SAVED=$M/mnt/app/@ROOT@
W=$M/mnt/persist/wlcp
R=$M/ramdisk/wlcp
LOGS=$M/mnt/ota/wlcp/logs
UAP=$M/mnt/app/armle/sbin/uaputl
TICK=${CPMAP_TEST_TICK:-1}
SD=${CPMAP_TEST_SD:-}
if [ -z "$M" ];then for V in /fs/sda0 /fs/sdb0;do [ -f "$V/Custom/carplay_mu1367_openwl/VERSION" ] && { SD=$V;break; };done;fi
OUT=
if [ -n "$SD" ];then
 [ -n "$M" ] || mount -uw "$SD" 2>/dev/null
 mkdir -p "$SD/Log/openwl-s2" 2>/dev/null && OUT=$SD/Log/openwl-s2/$ACTION.log
fi
say(){ echo "$1";if [ -n "$OUT" ];then echo "$1" >> "$OUT" 2>/dev/null;fi; }
die(){ say "OPENWL_$ACTION=FAIL $1";[ -n "$OUT" ] && sync;exit 1; }
state(){ cat "$SAVED/STATE" 2>/dev/null || echo absent; }
need(){ [ "$(state)" = installed ] || die NOT_INSTALLED; }
idle(){ [ ! -e "$M/dev/ipod0" ] && [ ! -e "$M/ramdisk/carplay-altstream.ready" ] && [ ! -e "$M/dev/shmem/wcp_cp_session" ] || die DISCONNECT_PHONES_AND_REBOOT_FIRST; }
flag(){ : > "$W/$1" && [ -e "$W/$1" ] || die "CANNOT_WRITE_$1"; }
control(){ # run the transaction controller, keep its output and its exit status
 /bin/ksh "$1/control.sh" "$2" "$1" > "$M/ramdisk/openwl-control.log" 2>&1;RC=$?
 while read LINE;do say "$LINE";done < "$M/ramdisk/openwl-control.log"
 return $RC
}
copy_logs(){
 [ -n "$SD" ] || { say OPENWL_LOGS=NO_SD;return 0; }
 N=0;while [ -e "$SD/Log/openwl-s2/unit-$N" ];do N=$((N+1));done
 D=$SD/Log/openwl-s2/unit-$N;mkdir -p "$D" || return 1
 # never run/ (identity), never /mnt/persist/wlcp (pairing keys), never wcp-rg/ (song, cover and route) except the guidance counters
 X=$M/ramdisk
 for F in "$LOGS"/* "$R"/* "$X/openwl-hmi" "$X/carplay-cluster-supervisor.log" "$X/altscreen-most-bridge.log" "$X/carplaymaps-diagnostics"/* "$X/wcp-now-playing.status" "$X/cpmap-artwork.status" "$X/cpmap-artwork.log" "$X/wcp-rg/adapter-status.txt";do [ -f "$F" ] && cp "$F" "$D/" 2>/dev/null;done
 # home tile counters, without the app name and the cover file
 [ -f "$X/uitune-p1a.status" ] && awk '!/^app=/ && !/^media_cover=/' "$X/uitune-p1a.status" > "$D/uitune-p1a.status" 2>/dev/null
 sync;say "OPENWL_LOGS=$D"
}
# v1.7.0-e's one-shot trial, KEEP and fall-back files, and the switches upstream retired (picture, sound and mic are always on)
OLD_FLAGS="KEEP HMI_TRIAL BT_TRIAL BT_PROBE CHECK_OK RADIO_OK STARTS FELL_BACK PROBE_AGAIN VIDEO_ON AUDIO_ON MIC_ON DISPLAY_ON METADATA_TRIAL MEDIA_DEFAULTS_2 DNSMASQ_AUTH_OFF"
# DNSMASQ_AUTH_OFF: every build up to v1.7.2-e created it; since v1.7.3 the hotspot address fix is on, so an install removes it
# upstream's install defaults (BT_CLIENT_ON, BT_RELEASE_ON), plus HFP_DROP_ON: the phone's Bluetooth calls link is
# dropped during a wireless session (calls go through CarPlay); A2DP is dropped by the HMI package without a switch
ON_FLAGS="BT_CLIENT_ON BT_RELEASE_ON HFP_DROP_ON"
all_off(){
 for F in ENABLED $OLD_FLAGS;do rm -f "$W/$F";done
 for F in ENABLED KEEP HMI_TRIAL BT_TRIAL BT_PROBE;do [ ! -e "$W/$F" ] || die "CANNOT_REMOVE_$F";done
 sync
 if [ -r "$R/wlcp-guard.pid" ];then
  G=$(cat "$R/wlcp-guard.pid");: > "$R/wlcp-guard.stop"
  N=0;while [ "$N" -lt 60 ] && kill -0 "$G" 2>/dev/null;do sleep $TICK;N=$((N+1));done
  ! kill -0 "$G" 2>/dev/null || die SUPERVISOR_STILL_RUNNING_RESTART_THE_UNIT_AND_REPEAT
 fi
}
say "OPENWL_ACTION=$ACTION"
case "$ACTION" in
status)
 say "STATE=$(state)"
 for F in ENABLED $ON_FLAGS KEPT_FOR_UPGRADE $OLD_FLAGS;do [ -e "$W/$F" ] && say "FLAG=$F";done
 if [ -e "$W/CAR_GPS_OFF" ];then say "CAR_GPS=off (menu)";else say CAR_GPS=on;fi
 if [ -e "$W/DNSMASQ_AUTH_OFF" ];then say "ADDRESS_FIX=off (menu)";else say ADDRESS_FIX=on;fi
 [ -r "$M/ramdisk/openwl-hmi" ] && say "THIS_START_$(cat "$M/ramdisk/openwl-hmi")"
 [ -r "$R/bt-last" ] && say "THIS_START_BT $(cat "$R/bt-last")"
 [ -e "$R/bt-off" ] && say THIS_START_BT_CRASH_GUARD=factory_bluetooth
 if [ -r "$R/status" ];then while read L;do say "WLCPD $L";done < "$R/status";fi
 exit 0;;
install)
 for C in awk pidin ifconfig sysctl df slay on grep sleep touch ls;do command -v "$C" >/dev/null 2>&1 || die "MISSING_$C";done
 [ -x "$UAP" ] || die MISSING_uaputl
 if [ "$(state)" = absent ] || [ "$(state)" = removed ];then
  for D in "$M/mnt/app/wlcp" "$M/mnt/ota/wlcp";do [ ! -e "$D" ] || die "UNKNOWN_EARLIER_FILES_$D";done
  # pairing kept by upgrade is taken over; anything else there is not ours
  [ ! -e "$W" ] || [ -e "$W/KEPT_FOR_UPGRADE" ] || die "UNKNOWN_EARLIER_FILES_$W"
 fi
 [ "$(state)" != installed ] || die ALREADY_INSTALLED
 control "$P" install || die CONTROLLER
 cp "$P/actions.sh" "$SAVED/actions.sh" || die SAVED_ACTIONS_RUN_UNINSTALL
 mkdir -p "$W" "$LOGS" || die DIRECTORIES_RUN_UNINSTALL
 for F in $OLD_FLAGS KEPT_FOR_UPGRADE;do rm -f "$W/$F";done
 for F in $ON_FLAGS ENABLED;do flag $F;done
 sync;say "OPENWL_install=OK restart the unit; wireless CarPlay is on from that start";;
logs) copy_logs;;
# gps: the car's position for the phone, read at each new CarPlay connection; an upgrade keeps the choice
# address: the hotspot answers the phone's request for its old address after a restart of the unit (wlcp-guard.sh, g_dnsauth)
gps-on|gps-off|address-on|address-off)
 need
 [ -n "$M" ] || mount -uw /mnt/persist || die PERSIST_REMOUNT
 case "$ACTION" in gps-*) F=CAR_GPS_OFF;WHEN="CarPlay connection";;*) F=DNSMASQ_AUTH_OFF;WHEN="restart of the unit";;esac
 case "$ACTION" in *-off) flag $F;;*) rm -f "$W/$F";[ ! -e "$W/$F" ] || die "CANNOT_REMOVE_$F";;esac
 sync;say "OPENWL_$ACTION=OK from the next $WHEN";;
uninstall|recover|upgrade)
 idle
 # Before staging, no runtime belongs to this install. Leave existing pairing and files alone.
 OPENWL_SNAPSHOT_ONLY=no
 if [ "$(state)" = collecting ] && [ -f "$SAVED/BACKUPS_READY" ] && [ ! -e "$SAVED/installed.index" ];then
  export OPENWL_SNAPSHOT_ONLY=yes
 else all_off;fi
 copy_logs
 C=$SAVED;[ -r "$C/control.sh" ] || C=$P
 A=$ACTION;[ "$A" = upgrade ] && { A=uninstall;[ "$(state)" = installed ] || A=recover; }
 control "$C" "$A" || {
  [ "$OPENWL_SNAPSHOT_ONLY" = no ] || die "CONTROLLER restart, then run RECOVER"
  die "CONTROLLER everything is switched off; restart, then run RECOVER"
 }
 if [ "$OPENWL_SNAPSHOT_ONLY" = no ] && { [ "$(state)" = removed ] || [ "$(state)" = absent ]; };then
  rm -rf "$M/mnt/app/wlcp" "$M/mnt/ota/wlcp" || die LEFTOVER_FILES
  if [ "$ACTION" = upgrade ];then mkdir -p "$W" && : > "$W/KEPT_FOR_UPGRADE" || die CANNOT_KEEP_PAIRING
  else rm -rf "$W" || die LEFTOVER_FILES;fi
 fi
 sync;say "OPENWL_$ACTION=OK restart the unit";;
*) die UNKNOWN_ACTION;;
esac
[ -n "$OUT" ] && sync
exit 0
