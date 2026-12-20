#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The v1.7.0-e step runner under the firmware's own ksh, grep and cat in QNX QEMU, with stand-ins for every child
installer (the wireless layer has its own QEMU test). test-qnx.py V170_OUT_DIR --setup FIRMWARE_FIXTURE_DIR
--toolchain DIR --output FRESH_DIR"""
import importlib.util, sys
from pathlib import Path

H = Path(__file__).resolve().parent
CARD = Path(sys.argv[1]).resolve(); rest = sys.argv[2:]
out = Path(rest[rest.index("--output") + 1]).resolve()
inputs = out.with_name(out.name + "-inputs"); inputs.mkdir(parents=True)
C = CARD / "sd-card/Custom"
extra, ifs = {}, ""
def add(where, data, mode="0755"):
    global ifs
    n = "v170f%d" % len(extra); f = inputs / n; f.write_bytes(data); extra[n] = f; ifs += "[perms=%s] %s=%s\n" % (mode, where, n)
add("/test/c/Custom/carplay_mu1367_v170/actions.sh", (C / "carplay_mu1367_v170/actions.sh").read_bytes())
add("/test/c/Custom/carplay_mu1367_openwl/VERSION", (C / "carplay_mu1367_openwl/VERSION").read_bytes())
add("/test/c/Custom/carplay_mu1367_openwl/merge-openwl.sh", (C / "carplay_mu1367_openwl/merge-openwl.sh").read_bytes())   # the dry run before install
add("/test/c/Custom/carplay_mu1367_guidance_v3/release-versions.sh", (C / "carplay_mu1367_guidance_v3/release-versions.sh").read_bytes())
add("/test/c/Custom/carplay_mu1367_guidance_v3/actions.sh", b'''#!/bin/ksh
M=$CPMAP_TEST_ROOT;echo "v155 $1" >> $M/calls
mkdir -p $M/mnt/app/carplay-mu1367-guidance-v3 $M/mnt/app/carplay-mu1367-map-only
echo installed > $M/mnt/app/carplay-mu1367-guidance-v3/STATE;echo mu1367-guidance-v3-3f0f39042cb0 > $M/mnt/app/carplay-mu1367-guidance-v3/VERSION
echo installed > $M/mnt/app/carplay-mu1367-map-only/STATE;echo installed > $M/tiles
echo MU1367_RELEASE_1_5_5_INSTALLED_FULL_REBOOT_REQUIRED
''')
for n, k in (("01-audio-tile", "P1A"), ("02-map-tile", "MAP")):
    add("/test/c/Custom/ui_tuning/%s/control.sh" % n, b'#!/bin/ksh\nS=not-installed;[ -f $CPMAP_TEST_ROOT/tiles ] && S=$(cat $CPMAP_TEST_ROOT/tiles);echo "UITUNE_%s_RUNTIME=none";echo "UITUNE_%s_STATE=$S"\n' % (k.encode(), k.encode()))
add("/test/c/Custom/carplay_mu1367_v16_removal/Custom/carplay_mu1367_input_profile/actions.sh", b'''#!/bin/ksh
M=$CPMAP_TEST_ROOT;echo "v16 $1" >> $M/calls
echo removed > $M/mnt/app/carplay-mu1367-wireless-native-v165t2/STATE;echo V167_RESTORED
''')
# the wireless layer's actions with the flags and states its real steps leave behind
add("/test/c/Custom/carplay_mu1367_openwl/actions.sh", b'''#!/bin/ksh
M=$CPMAP_TEST_ROOT;W=$M/mnt/persist/wlcp;R=$M/mnt/app/carplay-mu1367-openwl-s2;echo "owl $1" >> $M/calls
case $1 in
install) mkdir -p $R $W;echo installed > $R/STATE;cp $2/VERSION $R/VERSION;: > $W/BT_PROBE;: > $W/HMI_TRIAL;echo OPENWL_install=OK;;
check) [ -e $M/ramdisk/wlcp/bt-probe-ok ] || { echo OPENWL_check=FAIL;exit 1; };: > $W/CHECK_OK;echo OPENWL_check=OK;;
radio-test) : > $W/RADIO_OK;echo OPENWL_radio-test=OK;;
arm) : > $W/ENABLED;: > $W/BT_TRIAL;echo OPENWL_arm=OK;;
keep) : > $W/KEEP;echo OPENWL_keep=OK;;
*) echo "OPENWL_$1=OK";;
esac
''')
script = '''#!/bin/ksh
set -u
export PATH=/proc/boot:/bin LD_LIBRARY_PATH=/proc/boot CPMAP_TEST_ROOT=/ramdisk/unit CPMAP_TEST_SD=/ramdisk/sd
M=$CPMAP_TEST_ROOT;P=/test/c/Custom/carplay_mu1367_v170
die(){ echo "V170Q_FAIL $1";exit 1; }
rm -rf $M /ramdisk/sd;mkdir -p $M/ramdisk/wlcp $M/mnt/app $M/mnt/persist /ramdisk/sd
# boot files the wireless merge accepts, and a media tile record a v1.5.5 reinstall left installed without its lsd.sh entry
B=$M/mnt/app/eso/hmi/lsd;T=$M/mnt/app/ui-tuning/01-audio-tile;mkdir -p $B/config $T
echo '#!/bin/ksh' > $B/lsd.sh;echo 'BOOTCLASSPATH="$BOOTCLASSPATH -Xbootclasspath/p:$BASE_DIR/lsd/jars/VCMenu.jar"' >> $B/lsd.sh
echo '$J9 $VMOPTIONS $BOOTCLASSPATH -jxe:lsd.jxe' >> $B/lsd.sh;echo 'Bundle.Startup.Lateload = 1,2' > $B/config/bundles.properties
echo installed > $T/STATE;echo JAR_SHA=9817fa33dc6f92cb2653f08d95c3ce741825b7f04372b08dae244f4b32f21964 > $T/control.sh
go(){ /bin/ksh $P/actions.sh "$@" > /ramdisk/o 2>&1;RC=$?;cat /ramdisk/o;return $RC; }
has(){ grep -q "$1" /ramdisk/o || die "missing $1"; }
start(){ rm -rf $M/ramdisk;mkdir -p $M/ramdisk/wlcp;[ ! -e $M/mnt/persist/wlcp/BT_PROBE ] || { rm $M/mnt/persist/wlcp/BT_PROBE;: > $M/ramdisk/wlcp/bt-probe-ok; }
 [ ! -e $M/mnt/persist/wlcp/BT_TRIAL ] || { rm $M/mnt/persist/wlcp/BT_TRIAL;: > $M/ramdisk/wlcp/bt-trial; }; }
for L in carplay-mu1367-wireless-native-v165t2 carplay-mu1367-wireless-native-v161.removed-3 carplay-mu1367-profile-790-v167;do mkdir -p $M/mnt/app/$L;done
echo installed > $M/mnt/app/carplay-mu1367-wireless-native-v165t2/STATE;echo installed > $M/mnt/app/carplay-mu1367-wireless-native-v161.removed-3/STATE
echo removed > $M/mnt/app/carplay-mu1367-profile-790-v167/STATE
go status || die status;has V170_V16_LAYER=carplay-mu1367-wireless-native-v165t2;has V170_CARPLAY_MAPS=not-complete
: > $M/dev-ipod;mkdir -p $M/dev;: > $M/dev/ipod0;go install && die phone;has DISCONNECT_PHONES;rm $M/dev/ipod0
go install || die v16;has V16_LAYER_REMOVED;has "  V167_RESTORED"
go install && die marker;has RESTART_THE_UNIT_FIRST
start;go install || die v155;has CARPLAY_MAPS_STEP_DONE;has V170_MEDIA_TILE_RECORD_CLOSED;[ "$(cat $T/STATE)" = removed ] || die tile-record
start;go install || die owl-install;has WIRELESS_INSTALLED
start;go install || die arm;has OPENWL_check=OK;has OPENWL_radio-test=OK;has WIRELESS_TRIAL
start;go install || die keep;has V170_COMPLETE
go install || die again;has V170_COMPLETE
go status || die status2;has V170_CARPLAY_MAPS=v1.5.5
mkdir -p $M/mnt/app/carplay-mu1367-wireless-native-v999;echo installed > $M/mnt/app/carplay-mu1367-wireless-native-v999/STATE
go status && die unknown;has UNKNOWN_WIRELESS_LAYER_carplay-mu1367-wireless-native-v999
[ "$(cat $M/calls | grep -c .)" = 9 ] || { cat $M/calls;die calls; }
[ -s /ramdisk/sd/Log/cpmap-v170/install.log ] || die sd-log
echo "V170_QNX_CALLS $(cat $M/calls | awk '{printf "%s:%s ", $1, $2}')"
echo V170_QNX_PASS
'''
spec = importlib.util.spec_from_file_location("fixture", H.parent / "tests/receiver-alt-gate.py"); fx = importlib.util.module_from_spec(spec); spec.loader.exec_module(fx)
fx.SOURCE = "int fixture_no_receiver_execution;\n"; fx.EXTRA_FILES = extra; fx.IFS_EXTRA = ifs; fx.RUN_SCRIPT = script; fx.PASS_MARKER = "V170_QNX_PASS"
fx.EVIDENCE = dict(package="v1.7.0-e", scope="step runner only, stand-in child installers, real merge-openwl.sh dry run; firmware ksh/grep/cat/awk")
sys.argv = [sys.argv[0], *rest]; fx.main()
