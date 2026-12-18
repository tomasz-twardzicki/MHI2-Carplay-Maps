#!/bin/ksh
# SPDX-License-Identifier: GPL-3.0-or-later
# openwl stage 3: install -> restart -> check -> radio-test -> arm -> restart -> keep. See START_HERE.md.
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
bt_pid(){ pidin -f an 2>/dev/null | awk '{k=split($2,a,"/");if(a[k]=="btstack"){print $1;exit}}'; }
ap_up(){ [ "$(ifconfig uap0 2>/dev/null | grep -c '<UP')" = 1 ]; }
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
all_off(){
 rm -f "$W/ENABLED" "$W/KEEP" "$W/HMI_TRIAL" "$W/BT_TRIAL" "$W/BT_PROBE" "$W/CHECK_OK" "$W/RADIO_OK"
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
 for F in ENABLED KEEP HMI_TRIAL BT_TRIAL BT_PROBE CHECK_OK RADIO_OK FELL_BACK;do [ -e "$W/$F" ] && say "FLAG=$F";done
 [ -e "$W/FELL_BACK" ] && say "Wireless CarPlay switched itself off after three short starts. Run LOGS and UNINSTALL, or ARM for a new trial"
 [ -r "$M/ramdisk/openwl-hmi" ] && say "THIS_START_$(cat "$M/ramdisk/openwl-hmi")"
 [ -e "$R/bt-probe-ok" ] && say THIS_START_BT_PROBE=ok
 [ -r "$R/bt-last" ] && say "THIS_START_BT $(cat "$R/bt-last")"
 [ -e "$R/bt-off" ] && say THIS_START_BT_CRASH_GUARD=factory_bluetooth
 if [ -r "$R/status" ];then while read L;do say "WLCPD $L";done < "$R/status";fi
 exit 0;;
install)
 for C in awk pidin ifconfig sysctl df slay on grep sleep touch ls;do command -v "$C" >/dev/null 2>&1 || die "MISSING_$C";done
 [ -x "$UAP" ] || die MISSING_uaputl
 if [ "$(state)" = absent ] || [ "$(state)" = removed ];then
  for D in "$M/mnt/app/wlcp" "$W" "$M/mnt/ota/wlcp";do [ ! -e "$D" ] || die "UNKNOWN_EARLIER_FILES_$D";done
 fi
 [ "$(state)" != installed ] || die ALREADY_INSTALLED
 control "$P" install || die CONTROLLER
 cp "$P/actions.sh" "$SAVED/actions.sh" || die SAVED_ACTIONS_RUN_UNINSTALL
 mkdir -p "$W" "$LOGS" || die DIRECTORIES_RUN_UNINSTALL
 flag BT_PROBE;flag HMI_TRIAL;sync
 say "OPENWL_install=OK restart the unit, then run CHECK";;
check)
 need;BAD=0
 T(){ if [ "$2" = yes ];then say "PASS $1";else say "FAIL $1";BAD=1;fi; }
 A=no;grep -q 'hmi=.*pmcp-wl' "$M/ramdisk/openwl-hmi" 2>/dev/null && A=yes;T hmi-package-loaded $A
 A=no;[ -e "$R/bt-probe-ok" ] && A=yes;T bluetooth-probe $A
 A=no;[ -n "$(bt_pid)" ] && A=yes;T bluetooth-running $A
 copy_logs
 [ $BAD = 0 ] || die SEE_LOGS_DO_NOT_ARM
 flag CHECK_OK;sync;say "OPENWL_check=OK if the screen also looked normal, run RADIO TEST";;
radio-test)
 need;idle;[ -e "$W/CHECK_OK" ] || die RUN_CHECK_FIRST
 [ -n "$OUT" ] || die SD_NOT_WRITABLE
 rm -f "$W/RADIO_OK"
 ap_up || die SWITCH_THE_CAR_HOTSPOT_ON_FIRST
 trap '' HUP   # an SSH link over this Wi-Fi may drop; the log on the SD still ends
 B=$(bt_pid);[ -n "$B" ] || die BLUETOOTH_NOT_RUNNING
 # the reads the new daemon uses, with its rules: the labelled line and exit status 0; values of the name and the password are never kept
 for X in 'sys_info:System information = ' 'sta_list:Number of STA = ' 'sys_cfg_ssid:SSID = ' 'sys_cfg_protocol:PROTOCOL = ' 'sys_cfg_wpa_passphrase:WPA passphrase = ' 'sys_cfg_channel:Channel = ';do
  C=${X%%:*};L=${X#*:};say "RADIO_BEGIN=$C";sync
  case "$C" in sys_cfg_ssid|sys_cfg_wpa_passphrase) HIDE=1;;*) HIDE=0;;esac
  rm -f "$M/ramdisk/openwl-radio"
  ( { "$UAP" "$C" 2>/dev/null;echo "OPENWL_EXIT $?"; } | awk -v l="$L" -v hide=$HIDE '/^OPENWL_EXIT /{e=$2;next} index($0,l){n++;v=hide?l "(hidden)":$0} END{print (n&&e=="0"?"OK":"BAD") " exit=" e " lines=" n+0 " " v}' > "$M/ramdisk/openwl-radio" ) &
  N=0;while [ "$N" -lt 5 ] && [ ! -s "$M/ramdisk/openwl-radio" ];do sleep $TICK;N=$((N+1));done
  GOT=$(cat "$M/ramdisk/openwl-radio" 2>/dev/null)
  sleep $TICK;sleep $TICK;sleep $TICK
  ap_up && [ "$(bt_pid)" = "$B" ] || die "RADIO_RESET_AFTER_$C"
  case "$GOT" in
   '') die "RADIO_NO_REPLY_$C";;
   OK*) ;;
   *) die "RADIO_UNEXPECTED_REPLY_$C $GOT";;
  esac
  # shortcut: the daemon has no name for mixed mode, add it to its map_protocol when a unit reports it
  case "$GOT" in *WPA/WPA2*|*'No security'*|*WEP*) die "RADIO_UNSUPPORTED_SECURITY $GOT";;esac
  say "RADIO_$GOT";sync
 done
 flag RADIO_OK;sync;say "OPENWL_radio-test=OK run ARM";;
arm)
 need;[ -e "$W/CHECK_OK" ] && [ -e "$W/RADIO_OK" ] || die CHECK_AND_RADIO_TEST_FIRST
 [ ! -e "$W/KEEP" ] || die ALREADY_PERMANENT
 rm -f "$W/BT_PROBE" "$W/FELL_BACK" "$W/STARTS"
 for F in VIDEO_ON AUDIO_ON MIC_ON BT_CLIENT_ON BT_RELEASE_ON HMI_TRIAL BT_TRIAL ENABLED;do flag $F;done
 sync;say "OPENWL_arm=OK restart the unit. Wireless CarPlay runs for that one start only";;
keep)
 need
 [ -e "$W/ENABLED" ] && [ -e "$R/bt-trial" ] || die ONLY_DURING_A_TRIAL_START
 grep -q 'hmi=.*pmcp-wl' "$M/ramdisk/openwl-hmi" 2>/dev/null && [ ! -e "$R/bt-off" ] || die THIS_START_WAS_NOT_CLEAN
 flag KEEP;sync;say "OPENWL_keep=OK wireless CarPlay now starts every time";;
logs) copy_logs;;
uninstall|recover)
 idle
 all_off
 copy_logs
 C=$SAVED;[ -r "$C/control.sh" ] || C=$P
 control "$C" "$ACTION" || die "CONTROLLER everything is switched off; restart, then run RECOVER"
 if [ "$(state)" = removed ] || [ "$(state)" = absent ];then rm -rf "$M/mnt/app/wlcp" "$W" "$M/mnt/ota/wlcp" || die LEFTOVER_FILES;fi
 sync;say "OPENWL_$ACTION=OK restart the unit";;
*) die UNKNOWN_ACTION;;
esac
[ -n "$OUT" ] && sync
exit 0
