#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The v1.7.3-e step runner under the firmware's own ksh, grep and cat in QNX QEMU, with stand-ins for every child
installer (the wireless layer has its own QEMU test). test-qnx.py V173_OUT_DIR --setup FIRMWARE_FIXTURE_DIR
--toolchain DIR --output FRESH_DIR"""
import hashlib, importlib.util, sys
from pathlib import Path

H = Path(__file__).resolve().parent
CARD = Path(sys.argv[1]).resolve(); rest = sys.argv[2:]
out = Path(rest[rest.index("--output") + 1]).resolve()
inputs = out.with_name(out.name + "-inputs"); inputs.mkdir(parents=True)
C = CARD / "sd-card/Custom"
extra, ifs = {}, ""
def add(where, data, mode="0755"):
    global ifs
    n = "v173f%d" % len(extra); f = inputs / n; f.write_bytes(data); extra[n] = f; ifs += "[perms=%s] %s=%s\n" % (mode, where, n)
add("/test/c/Custom/carplay_mu1367_v173/actions.sh", (C / "carplay_mu1367_v173/actions.sh").read_bytes())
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
# two v1.6.x wireless layers (a tester, 2026-12-22): stand-in saved controllers, pinned by a stand-in v1.6.7-e table
TG = b'target(){ case "$1" in\n k00) echo "$M/mnt/app/carplaymaps/a";;\n k01) echo "$M/mnt/app/carplaymaps/c";;\n k02) echo "$M/mnt/app/eso/hmi/lsd/lsd.sh";;\n *) return 1;;esac; }\n'
STUB = {"v163t2": b'#!/bin/ksh\n' + TG + b'M=$CPMAP_TEST_ROOT\nif [ $1 = recover ] && [ -e $M/recover_ok ];then echo removed > $2/STATE;exit 0;fi\n'
                  b'[ $1 = recover ] && { echo MU1367_WIRELESS_FAIL=UNKNOWN_CHANGED_TARGET_PRESERVED;exit 1; }\necho MU1367_WIRELESS_FAIL=INSTALLED_FILES_CHANGED_USE_RECOVER;exit 1\n',
        "v165t2": b'#!/bin/ksh\n' + TG + b'M=$CPMAP_TEST_ROOT\nif [ $1 = uninstall ] && [ -e $M/top165 ];then echo removed > $2/STATE;echo MU1367_WIRELESS_UNINSTALLED;exit 0;fi\n'
                  b'[ $1 = recover ] && { echo MU1367_WIRELESS_FAIL=UNKNOWN_CHANGED_TARGET_PRESERVED;exit 1; }\necho MU1367_WIRELESS_FAIL=INSTALLED_FILES_CHANGED_USE_RECOVER;exit 1\n'}
for n, b in STUB.items(): add("/test/stub/" + n, b)
add("/test/c/Custom/carplay_mu1367_v16_removal/Custom/carplay_mu1367_release/compatibility.sh", ("KEYS=x\nwireless_controller(){ case \"$1\" in\n" + "".join(
    " carplay-mu1367-wireless-native-%s) echo %s;;\n" % (n, hashlib.sha256(b).hexdigest()) for n, b in STUB.items()) + " *) return 1;;esac; }\n").encode())
TPMS = (b'# TPMS K4525 BEGIN\ncase "$BOOTCLASSPATH" in\n  *-Xbootclasspath/p:*) BOOTCLASSPATH="$BOOTCLASSPATH:$BASE_DIR/lsd/jars/MHI2TpmsTemperature.jar" ;;\n'
        b'  *) BOOTCLASSPATH="$BOOTCLASSPATH -Xbootclasspath/p:$BASE_DIR/lsd/jars/MHI2TpmsTemperature.jar" ;;\nesac\n# TPMS K4525 END\n')
assert hashlib.sha256(TPMS).hexdigest() == "cc9ac6530504809b213690c715aeef8e7e52c6cf28f9bb2a4a05a50a68acab38"
add("/test/tpms", TPMS, "0644")
add("/test/c/Custom/carplay_mu1367_openwl/verify", b'#!/bin/ksh\nexec /proc/boot/verify "$@"\n')
# the wireless layer's actions with the flags and states its real steps leave behind
add("/test/c/Custom/carplay_mu1367_openwl/actions.sh", b'''#!/bin/ksh
M=$CPMAP_TEST_ROOT;W=$M/mnt/persist/wlcp;R=$M/mnt/app/carplay-mu1367-openwl-s2;echo "owl $1" >> $M/calls
case $1 in
install) mkdir -p $R $W;echo installed > $R/STATE;cp $2/VERSION $R/VERSION;rm -f $W/KEPT_FOR_UPGRADE;: > $W/ENABLED;echo OPENWL_install=OK;;
upgrade) echo removed > $R/STATE;rm -f $W/ENABLED;: > $W/KEPT_FOR_UPGRADE;echo OPENWL_upgrade=OK;;
*) echo "OPENWL_$1=OK";;
esac
''')
script = '''#!/bin/ksh
set -u
export PATH=/proc/boot:/bin LD_LIBRARY_PATH=/proc/boot CPMAP_TEST_ROOT=/ramdisk/unit CPMAP_TEST_SD=/ramdisk/sd
M=$CPMAP_TEST_ROOT;P=/test/c/Custom/carplay_mu1367_v173
die(){ echo "V173Q_FAIL $1";exit 1; }
rm -rf $M /ramdisk/sd;mkdir -p $M/ramdisk/wlcp $M/mnt/app $M/mnt/persist /ramdisk/sd
# boot files the wireless merge accepts, and a media tile record a v1.5.5 reinstall left installed without its lsd.sh entry
B=$M/mnt/app/eso/hmi/lsd;T=$M/mnt/app/ui-tuning/01-audio-tile;mkdir -p $B/config $T
echo '#!/bin/ksh' > $B/lsd.sh;echo 'BOOTCLASSPATH="$BOOTCLASSPATH -Xbootclasspath/p:$BASE_DIR/lsd/jars/VCMenu.jar"' >> $B/lsd.sh
echo '$J9 $VMOPTIONS $BOOTCLASSPATH -jxe:lsd.jxe' >> $B/lsd.sh;echo 'Bundle.Startup.Lateload = 1,2' > $B/config/bundles.properties
echo installed > $T/STATE;echo JAR_SHA=9817fa33dc6f92cb2653f08d95c3ce741825b7f04372b08dae244f4b32f21964 > $T/control.sh
go(){ /bin/ksh $P/actions.sh "$@" > /ramdisk/o 2>&1;RC=$?;cat /ramdisk/o;return $RC; }
has(){ grep -q "$1" /ramdisk/o || die "missing $1"; }
start(){ rm -rf $M/ramdisk;mkdir -p $M/ramdisk/wlcp; }
for L in carplay-mu1367-wireless-native-v165t2 carplay-mu1367-wireless-native-v161.removed-3 carplay-mu1367-profile-790-v167;do mkdir -p $M/mnt/app/$L;done
echo installed > $M/mnt/app/carplay-mu1367-wireless-native-v165t2/STATE;echo installed > $M/mnt/app/carplay-mu1367-wireless-native-v161.removed-3/STATE
echo removed > $M/mnt/app/carplay-mu1367-profile-790-v167/STATE
mkdir -p $M/mnt/app/carplay-mu1367-wireless-native-v163t2;echo installed > $M/mnt/app/carplay-mu1367-wireless-native-v163t2/STATE
cp /test/stub/v163t2 $M/mnt/app/carplay-mu1367-wireless-native-v163t2/control.sh;cp /test/stub/v165t2 $M/mnt/app/carplay-mu1367-wireless-native-v165t2/control.sh
: > $M/top165;go install || die two-layers;has V173_NOT_THE_TOP_LAYER=carplay-mu1367-wireless-native-v163t2;has V16_LAYER_REMOVED
[ "$(cat $M/mnt/app/carplay-mu1367-wireless-native-v165t2/STATE)" = removed ] || die top-layer
# attempt 1 on that unit: both refuse uninstall and recover; a read-only report per file, then a recover that goes through
rm $M/top165;echo installed > $M/mnt/app/carplay-mu1367-wireless-native-v165t2/STATE;mkdir -p $M/mnt/app/carplaymaps
echo a163 > $M/mnt/app/carplaymaps/a;echo orig > $M/mnt/app/carplaymaps/c
for N in v163t2 v165t2;do D=$M/mnt/app/carplay-mu1367-wireless-native-$N;cp /proc/boot/verify $D/verify;mkdir -p $D/backup;echo "saved $N" > $D/backup/k02
 echo "k00 $(verify $M/mnt/app/carplaymaps/c)" > $D/backup.index;echo "k01 $(verify $M/mnt/app/carplaymaps/c)" >> $D/backup.index
 echo "k00 $(verify $M/mnt/app/carplaymaps/a)" > $D/installed.index;echo "k01 MISSING" >> $D/installed.index;done
start;go uninstall && die none-on-top;has MULTIPLE_V16_WIRELESS_LAYERS_NONE_ON_TOP;has "v165t2 (recover refused, nothing changed)"
has "V173_LAYER_FILES=carplay-mu1367-wireless-native-v163t2 STATE=installed installed=1 original=1 other=1"
L=/ramdisk/sd/Log/cpmap-v173;[ "$(verify $L/lsd-multi.sh)" = "$(verify $B/lsd.sh)" ] || die lsd-copy;[ "$(cat $L/original-carplay-mu1367-wireless-native-v165t2-lsd.sh)" = "saved v165t2" ] || die lsd-original
grep -q "^V173_RECORD=carplay-mu1367-wireless-native-v163t2/STATE installed$" $L/uninstall.log || die records
grep -q "^V173_FILE=carplay-mu1367-wireless-native-v165t2 k01 original $(verify $M/mnt/app/carplaymaps/c) /mnt/app/carplaymaps/c$" /ramdisk/sd/Log/cpmap-v173/uninstall.log || die report-line
grep -q V173_FILE /ramdisk/o && die report-on-screen;[ -e $M/ramdisk/.cpmap-v173-reboot ] && die none-on-top-restart
# attempt 3: lsd.sh = a layer's own lsd.sh + the TPMS mod's block; the block comes out, kept on the unit and the SD
cp $B/lsd.sh /ramdisk/lsd.keep;echo "k02 $(verify $B/lsd.sh)" >> $M/mnt/app/carplay-mu1367-wireless-native-v163t2/installed.index
cat /test/tpms >> $B/lsd.sh;cp $B/lsd.sh /ramdisk/lsd.tpms;: > $M/top165
start;go install || die tpms;has V173_TPMS_ENTRY_REMOVED;has V16_LAYER_REMOVED;has "NEXT: restart the unit with the phones off"
[ "$(verify $B/lsd.sh)" = "$(verify /ramdisk/lsd.keep)" ] || die tpms-lsd;[ -e $B/lsd.sh.v173-new ] && die tpms-stage
[ "$(verify $M/mnt/app/carplay-mu1367-v173-saved/lsd-with-tpms.sh)" = "$(verify /ramdisk/lsd.tpms)" ] || die tpms-saved
[ "$(verify /ramdisk/sd/Log/cpmap-v173/lsd-with-tpms.sh)" = "$(verify /ramdisk/lsd.tpms)" ] || die tpms-sd
rm $M/top165;echo installed > $M/mnt/app/carplay-mu1367-wireless-native-v165t2/STATE;start
: > $M/recover_ok;go install || die recover;has "v163t2 (recover)";has V16_LAYER_REMOVED
[ "$(cat $M/mnt/app/carplay-mu1367-wireless-native-v163t2/STATE)" = removed ] || die recovered;rm $M/recover_ok
echo installed > $M/mnt/app/carplay-mu1367-wireless-native-v163t2/STATE
echo installed > $M/mnt/app/carplay-mu1367-wireless-native-v165t2/STATE;echo edited > $M/mnt/app/carplay-mu1367-wireless-native-v165t2/control.sh
start;go install && die changed-controller;has CHANGED_WIRELESS_CONTROLLER_PRESERVED_carplay-mu1367-wireless-native-v165t2
echo removed > $M/mnt/app/carplay-mu1367-wireless-native-v163t2/STATE
go status || die status;has V173_V16_LAYER=carplay-mu1367-wireless-native-v165t2;has V173_CARPLAY_MAPS=not-complete
: > $M/dev-ipod;mkdir -p $M/dev;: > $M/dev/ipod0;go install && die phone;has DISCONNECT_PHONES;rm $M/dev/ipod0
go install || die v16;has V16_LAYER_REMOVED;has "  V167_RESTORED"
go install && die marker;has RESTART_THE_UNIT_FIRST
start;go install || die v155;has CARPLAY_MAPS_STEP_DONE;has V173_MEDIA_TILE_RECORD_CLOSED;[ "$(cat $T/STATE)" = removed ] || die tile-record
start;go install || die owl-install;has WIRELESS_INSTALLED
start;go install || die complete;has V173_COMPLETE
go install || die again;has V173_COMPLETE
# an earlier wireless build: off with the pairing kept, then this one
echo MU1367-v1.7.2-e-b17de5134f11 > $M/mnt/app/carplay-mu1367-openwl-s2/VERSION
go install || die upgrade;has V173_EARLIER_WIRELESS_BUILD=MU1367-v1.7.2-e;has OPENWL_upgrade=OK;has WIRELESS_REMOVED
start;: > $M/ramdisk/.cpmap-v172-reboot;go install && die old-marker;has RESTART_THE_UNIT_FIRST
start;go install || die owl-reinstall;has WIRELESS_INSTALLED
go gps-off || die gps;has OPENWL_gps-off=OK
start;go install || die complete2;has V173_COMPLETE
go status || die status2;has V173_CARPLAY_MAPS=v1.5.5
mkdir -p $M/mnt/app/carplay-mu1367-wireless-native-v999;echo installed > $M/mnt/app/carplay-mu1367-wireless-native-v999/STATE
go status && die unknown;has UNKNOWN_WIRELESS_LAYER_carplay-mu1367-wireless-native-v999
[ "$(cat $M/calls | grep -c .)" = 8 ] || { cat $M/calls;die calls; }
[ -s /ramdisk/sd/Log/cpmap-v173/install.log ] || die sd-log
echo "V173_QNX_CALLS $(cat $M/calls | awk '{printf "%s:%s ", $1, $2}')"
echo V173_QNX_PASS
'''
spec = importlib.util.spec_from_file_location("fixture", H.parent / "tests/receiver-alt-gate.py"); fx = importlib.util.module_from_spec(spec); spec.loader.exec_module(fx)
fx.SOURCE = "int fixture_no_receiver_execution;\n"; fx.EXTRA_FILES = extra; fx.IFS_EXTRA = ifs; fx.RUN_SCRIPT = script; fx.PASS_MARKER = "V173_QNX_PASS"
fx.EVIDENCE = dict(package="v1.7.3-e", scope="step runner only, stand-in child installers, real merge-openwl.sh dry run; firmware ksh/grep/cat/awk")
sys.argv = [sys.argv[0], *rest]; fx.main()
