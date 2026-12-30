#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The same package under the firmware's own ksh/awk and the ARM verifier in QNX QEMU.
test-qnx.py BUILD_DIR BASE_TEST5_R3_ZIP --setup FIRMWARE_FIXTURE_DIR --toolchain DIR --output FRESH_DIR"""
import hashlib, importlib.util, re, sys, zipfile
from pathlib import Path

H = Path(__file__).resolve().parent
BUILD, BASE = (Path(x).resolve() for x in sys.argv[1:3]); rest = sys.argv[3:]
FW = Path(rest[rest.index("--setup") + 1]).resolve(); out = Path(rest[rest.index("--output") + 1]).resolve()
inputs = out.with_name(out.name + "-inputs"); inputs.mkdir(parents=True)
sha = lambda b: hashlib.sha256(b).hexdigest()
sys.argv = ["x", str(BUILD), str(BASE), str(FW)]
spec = importlib.util.spec_from_file_location("host", H / "test-host.py"); host = importlib.util.module_from_spec(spec); spec.loader.exec_module(host)
p = BUILD / "sd-card/Custom/carplay_mu1367_openwl"
extra, ifs = {}, ""
def add(where, data, mode="0755"):
    global ifs
    n = "s2f%d" % len(extra); f = inputs / n; f.write_bytes(data); extra[n] = f; ifs += "[perms=%s] %s=%s\n" % (mode, where, n)
fake = b"firmware fixture\n"
verify = ('#!/bin/ksh\ncase "$1" in */ifs/lsd.jxe) [ "${2:-}" = %s ];exit;;esac\nexec /proc/boot/verify "$@"\n' % host.JXE).encode()
pin = sha((p / "verify").read_bytes())
for f in sorted(p.rglob("*")):
    if not f.is_file(): continue
    d = f.read_bytes()
    if f.name == "verify": d = verify
    if f.name == "payload-check.sh": d = d.decode().replace(pin, sha(verify)).encode()
    add("/test/openwl/" + f.relative_to(p).as_posix(), d)
# the unmodified wrapper runs at its real paths; only the factory btstack and the supervisor are stand-ins
add("/eso/bin/apps/btstack", b'#!/bin/ksh\nL=${LD_PRELOAD:-none};unset LD_PRELOAD\necho "BT ${WLCP_BTHOOK:-plain} ${L##*/} $*"\n')
with zipfile.ZipFile(BASE) as z: add("/test/config-patch", z.read(host.OLD + "config-patch"))
for n in ("pf.conf", "pf.mlan0.conf", "pf.ecm0.conf", "pf.ppp0.conf"): add("/test/" + n, (FW / n).read_bytes())
defs = (p / "payload/wlcp-fw.sh").read_text(); defs = defs[defs.index("# >>> fw definitions"):defs.index("# <<< fw definitions")]
add("/test/uaputl", host.UAPUTL)
add("/test/fwdefs.sh", defs.encode())
add("/test/stock-connectivity", host.BASES["car"][host.CONN]); add("/test/factory-btstack", (FW / "stock-btstack").read_bytes())
add("/test/core", host.CORE155, "0644"); add("/test/supervisor", host.SUP155)
# the wireless layers of the published cards, as they are, for the upgrade from them (791 only)
OLD = {} if host.P790 else {"v1.7.0-e": "269b282b", "v1.7.1-e": "8ea30c4a", "v1.7.2-e": "ae400ca0"}
for v, h in OLD.items():
    z = H.parent / ("dist/%s/CarPlay_Maps_VC_MU1367_791_%s.zip" % (v, v)); assert sha(z.read_bytes()).startswith(h), z
    with zipfile.ZipFile(z) as z:
        for n in z.namelist():
            r = n.removeprefix("Custom/carplay_mu1367_openwl/")
            if r == n or r.startswith("source/"): continue
            d = z.read(n)
            if r == "verify": d = verify
            if r == "payload-check.sh":   # its lines for source/ go: those files are not in this image
                d = "".join(l for l in d.decode().replace(sha(z.read(n[:-len(r)] + "verify")), sha(verify)).splitlines(True) if '"$P/source/' not in l).encode()
            add("/test/%s/%s" % (v, r), d)
seeds = {}
for b, files in host.BASES.items():
    for path, data in files.items():
        n = "%s-%d" % (b, len(seeds)); seeds[(b, path)] = (n, sha(data)); add("/test/seed/" + n, data)
script = '''#!/bin/ksh
set -eu
export PATH=/ramdisk/tools:/proc/boot:/bin LD_LIBRARY_PATH=/proc/boot CPMAP_TEST_ROOT=/ramdisk/unit
M=$CPMAP_TEST_ROOT
P=/test/openwl
die(){ echo "S2_FAIL $1";exit 1; }
mkdir -p /ramdisk/tools
# presence only: these exist on the unit and are not used by the transaction
for T in sysctl df slay on touch;do echo '#!/bin/ksh' > /ramdisk/tools/$T;chmod 755 /ramdisk/tools/$T;done
echo "echo 'uap0: flags=8843<UP,BROADCAST>'" > /ramdisk/tools/ifconfig;echo "echo '100 /x/btstack'" > /ramdisk/tools/pidin
chmod 755 /ramdisk/tools/ifconfig /ramdisk/tools/pidin
ln -s /proc/boot/ls /ramdisk/tools/lsx 2>/dev/null || :
sum(){ /proc/boot/verify "$1"; }
# the emulated unit has 256 MB and gives the memory of ended programs back only when idle: wait for it, or a busy machine runs out.
# QNX: the size of /proc is the free memory
free(){ N=0;while F=$(ls -ld /proc | awk '{print int($5/1048576)}');[ "$F" -lt 150 ] && [ $N -lt 15 ];do sleep 2;N=$((N+1));done;echo "S2_FREE $1 $F MB"; }
seed(){
 rm -rf "$M";mkdir -p "$M/ifs" "$M/ramdisk" "$M/mnt/ota" "$M/mnt/persist" "$M/mnt/app/carplaymaps" "$M/mnt/app/eso/bin/apps" "$M/mnt/app/eso/hmi/lsd/jars" "$M/mnt/app/eso/hmi/lsd/config" "$M/mnt/system/etc/eso/production" "$M/mnt/app/armle/sbin"
 echo x > "$M/ifs/lsd.jxe";echo MU1367/791 > "$M/mnt/app/carplaymaps/PROFILE";cp /test/core "$M/mnt/app/carplaymaps/core.so";cp /test/supervisor "$M/mnt/app/carplaymaps/carplay-cluster-supervisor"
 cp /test/factory-btstack "$M/mnt/app/eso/bin/apps/btstack";cp /test/uaputl "$M/mnt/app/armle/sbin/uaputl";chmod 755 "$M/mnt/app/armle/sbin/uaputl"
 case $1 in
'''
for b in host.BASES:
    script += " %s)\n" % b + "".join('  cp /test/seed/%s "$M/%s"\n' % (n, path) for (bb, path), (n, _) in seeds.items() if bb == b) + "  ;;\n"
script += " esac\n}\noriginals(){\n case $1 in\n"
for b in host.BASES:
    script += " %s)\n" % b + "".join('  [ "$(sum "$M/%s")" = %s ] || die "original-%s-%s"\n' % (path, h, b, n) for (bb, path), (n, h) in seeds.items() if bb == b)
    if b == "car": script += '  [ ! -e "$M/%s" ] || die wrapper-left\n' % host.WRAP
    script += "  ;;\n"
script += ''' esac
 [ "$(cat "$M/mnt/app/carplaymaps/PROFILE")" = MU1367/791 ] && [ "$(sum "$M/mnt/app/carplaymaps/core.so")" = "$(sum /test/core)" ] || die original-profile-core
 [ "$(sum "$M/mnt/app/carplaymaps/carplay-cluster-supervisor")" = "$(sum /test/supervisor)" ] || die original-supervisor
 [ ! -e "$M/mnt/app/eso/hmi/lsd/jars/%s" ] || die jar-left
}
echo "S2_EMPTY_GREP $(echo x | grep -c "" 2>&1)"
/test/config-patch connectivity /test/stock-connectivity /ramdisk/cp1
/bin/sh $P/merge-openwl.sh connectivity /test/stock-connectivity /ramdisk/cp2
[ "$(sum /ramdisk/cp1)" = "$(sum /ramdisk/cp2)" ] || die connectivity-differs-from-proven-patcher
for B in car test5;do
 free seed-$B;seed $B
 /bin/ksh $P/actions.sh install $P || die install-$B
 sum "$M/%s" > /ramdisk/lsd-$B
 /bin/ksh -n "$M/%s" || die lsd-syntax
 cp "$M/%s" /ramdisk/lsd-merged
 [ -e "$M/mnt/persist/wlcp/ENABLED" ] && [ -e "$M/mnt/persist/wlcp/HFP_DROP_ON" ] || die install-flags
 # upgrade: off like uninstall, the pairing stays for the next install
 mkdir -p "$M/mnt/persist/wlcp/pairing";echo KEYS > "$M/mnt/persist/wlcp/pairing/keys";: > "$M/mnt/persist/wlcp/KEEP"
 free installed-$B
 /bin/ksh $P/actions.sh upgrade $P || die upgrade-$B
 free upgraded-$B
 [ -e "$M/mnt/persist/wlcp/KEPT_FOR_UPGRADE" ] && [ -e "$M/mnt/persist/wlcp/pairing/keys" ] && [ ! -e "$M/mnt/persist/wlcp/ENABLED" ] && [ ! -e "$M/mnt/app/wlcp" ] || die upgrade-kept-$B
 originals $B
 /bin/ksh $P/actions.sh install $P || die install-after-upgrade-$B
 [ "$(cat "$M/mnt/persist/wlcp/pairing/keys")" = KEYS ] && [ ! -e "$M/mnt/persist/wlcp/KEPT_FOR_UPGRADE" ] && [ ! -e "$M/mnt/persist/wlcp/KEEP" ] || die pairing-after-upgrade-$B
 /bin/ksh $P/actions.sh uninstall $P || die uninstall-$B
 originals $B
 free uninstalled-$B
 V=$M/mnt/app/carplay-mu1367-openwl-s2/VERSION;echo MU1367-openwl-s2-r3-000000000000 > $V
 /bin/ksh $P/actions.sh install $P || die "install-after-r2-$B"
 /bin/ksh $P/actions.sh uninstall $P || die "uninstall-after-r2-$B"
 originals $B
 [ ! -e "$M/mnt/app/wlcp" ] && [ ! -e "$M/mnt/persist/wlcp" ] || die leftovers-$B
 free r2-$B
 if CPMAP_TEST_FAIL_AFTER_KEY=k17 /bin/ksh $P/control.sh install $P;then die fault;fi
 originals $B
 [ ! -e "$M/mnt/app/wlcp" ] && [ ! -L "$M/mnt/app/wlcp" ] || die rollback-dirs-$B
 free fault-$B
 if CPMAP_TEST_INTERRUPT_AFTER_KEY=k18 /bin/ksh $P/control.sh install $P;then die interrupt;fi
 R=$M/mnt/app/carplay-mu1367-openwl-s2
 /bin/ksh $R/control.sh recover $R || die recover-$B
 originals $B
 echo "S2_BASE_OK $B"
done
for V in %s;do
 free old-$V;seed car
 /bin/ksh /test/$V/actions.sh install /test/$V || die old-install-$V
 mkdir -p "$M/mnt/persist/wlcp/pairing";echo KEYS > "$M/mnt/persist/wlcp/pairing/keys";OLDB=$(cat "$M/mnt/app/carplay-mu1367-openwl-s2/VERSION")
 [ "$OLDB" = "$(cat /test/$V/VERSION)" ] || die old-version-$V
 /bin/ksh $P/actions.sh upgrade $P || die upgrade-from-$V
 originals car
 /bin/ksh $P/actions.sh install $P || die install-over-$V
 [ "$(cat "$M/mnt/persist/wlcp/pairing/keys")" = KEYS ] && [ -e "$M/mnt/persist/wlcp/ENABLED" ] && [ ! -e "$M/mnt/persist/wlcp/KEEP" ] && [ ! -e "$M/mnt/persist/wlcp/DNSMASQ_AUTH_OFF" ] || die pairing-from-$V
 for F in altscreen-most-bridge core.so carplay-cluster-supervisor;do [ "$(sum "$M/mnt/app/carplaymaps/$F")" = "$(sum $P/payload/$F)" ] || die "new-$F-$V";done
 for F in airplayd airplayd.conf wlcpd wlcpd.conf wlcp-guard.sh;do [ "$(sum "$M/mnt/app/wlcp/bt/$F")" = "$(sum $P/payload/$F)" ] || die "new-$F-$V";done
 /bin/ksh $P/actions.sh uninstall $P || die uninstall-over-$V
 originals car
 echo "S2_UPGRADE_OK $OLDB"
done
[ "$(cat /ramdisk/lsd-car)" = "$(cat /ramdisk/lsd-test5)" ] || die lsd-bases-differ
for F in wlcp-guard.sh wlcp-fw.sh btstack_wrap.sh;do /bin/ksh -n $P/payload/$F || die "syntax-$F";done
. /test/fwdefs.sh
echo "$FW_RULES" > /ramdisk/rules
for F in pf.conf pf.mlan0.conf pf.ecm0.conf pf.ppp0.conf;do
 [ "$(awk -v re="$FW_RE" "$FW_INS" /ramdisk/rules /test/$F | grep -c 'wlcp: wireless')" = 1 ] || die "firewall-$F"
done
glog(){ echo "S3_GUARD $1"; }
echo '#!/bin/ksh' > /ramdisk/sup;echo 'echo "S3_SUP ${WLCP_BTHOOK:-none} $CPVC_CLUSTER_PROFILE" > /ramdisk/sup-out' >> /ramdisk/sup;chmod 755 /ramdisk/sup
awk '/^MAPS=/{p=1;print "MAPS=/ramdisk/sup";next} p{print} p&&/^fi/{exit}' $P/payload/wlcp-guard.sh > /ramdisk/sup-part
WLCP_BTHOOK=bridge;export WLCP_BTHOOK
. /ramdisk/sup-part
wait;cat /ramdisk/sup-out;[ "$(cat /ramdisk/sup-out)" = "S3_SUP none 791" ] || die supervisor-start
unset WLCP_BTHOOK
W=/mnt/persist/wlcp
mkdir -p /ramdisk/gate-persist/wlcp /ramdisk/app/jars/lsd/jars
awk '/# OPENWL_BEGIN/{p=1} p{print} /# OPENWL_END/{p=0}' /ramdisk/lsd-merged > /ramdisk/block
echo 'echo "HMI $BOOTCLASSPATH"' >> /ramdisk/block
for J in %s;do : > /ramdisk/app/jars/lsd/jars/$J;done
hmi(){ RUN_MODE=normal BOOTCLASSPATH=a BASE_DIR=/mnt/app/jars /bin/ksh /ramdisk/block > /ramdisk/hmi-out 2>&1
 if grep -q pmcp-wl /ramdisk/hmi-out;then GOT=on;else GOT=off;fi;echo "S2_HMI $GOT"
 [ $GOT = $1 ] || { cat /ramdisk/hmi-out;die hmi-trial; }; }
hmi off;: > $W/ENABLED;hmi on;hmi on;hmi on;rm -f $W/ENABLED;hmi off
# the unit's name, icon and driver side after the identity lines (icon path moved to RAM: the image's /etc is read only)
awk '/^g_unit\\(\\) \\{/{p=1} p{gsub("/etc/eso/media/","/ramdisk/");print} p&&/^}/{exit}' $P/payload/wlcp-guard.sh > /ramdisk/unit-part
. /ramdisk/unit-part
u(){ g_unit $1 > /ramdisk/unit-out;GOT=$(awk '{printf "%%s;", $0}' /ramdisk/unit-out);echo "S3_UNIT $1 $GOT";[ "$GOT" = "$2" ] || die "unit-$1"; }
u wd "name = Volkswagen;"
u ap "name = Volkswagen;"
icon(){ awk -v n=$1 'BEGIN{for(i=0;i<n;i++)printf "x"}' > /ramdisk/carplay_oemicon.png; }
icon 5266;echo CPDS1 > /ramdisk/cpmap-driver-side.state;echo 2 >> /ramdisk/cpmap-driver-side.state
u ap "name = Volkswagen;oem_icon_file = /ramdisk/carplay_oemicon.png;oem_icon_label = Volkswagen;right_hand_drive = yes;"
icon 8193
u ap "name = Volkswagen;right_hand_drive = yes;"
mkdir -p /ramdisk/gate-persist/wlcp /ramdisk/app/wlcp/bt
# a neutral library: the real one clears the variables that the stand-in prints
cp /proc/boot/gate.so /mnt/app/wlcp/bt/libwlcp_bthook_bridge.so
echo 'exit 0' > /mnt/app/wlcp/bt/wlcp-guard.sh
bt(){ /bin/ksh $P/payload/btstack_wrap.sh -x 1 > /ramdisk/bt-out 2>/dev/null; }
# a file, not $(): the 90 s survival timer would keep a pipe open
want(){ bt;GOT=$(cat /ramdisk/bt-out);echo "S2_WRAPPER $GOT";[ "$GOT" = "$1" ] || die "wrapper want=$1 got=$GOT"; }
boot(){ rm -rf /ramdisk/wlcp; }
BR="BT bridge libwlcp_bthook_bridge.so -x 1"
want "BT plain none -x 1"
: > $W/ENABLED
want "$BR"
want "BT plain none -x 1"
[ -e /ramdisk/wlcp/bt-off ] || die crash-guard
boot;want "$BR"
boot;want "$BR"
rm -f $W/ENABLED;boot;want "BT plain none -x 1"
echo OPENWL_S2_QNX_PASS
''' % (host.JAR, host.LSD, host.LSD, host.LSD, " ".join(OLD), " ".join(host.JARS))
if host.P790: script = script.replace('"S3_SUP none 791"', '"S3_SUP none 790"')   # the AID 790 build
spec = importlib.util.spec_from_file_location("fixture", H.parent / "tests/receiver-alt-gate.py"); fx = importlib.util.module_from_spec(spec); spec.loader.exec_module(fx)
fx.SOURCE = "int fixture_no_receiver_execution;\n"; fx.EXTRA_FILES = extra; fx.IFS_EXTRA = ifs; fx.RUN_SCRIPT = script; fx.PASS_MARKER = "OPENWL_S2_QNX_PASS"
fx.QEMU_TIMEOUT = 480   # v1.7.1-e: the upgrade round per base made the run longer than the default 120 s
fx.EVIDENCE = dict(build=(p / "VERSION").read_text().strip(), scope="install/upgrade/uninstall/fault/interruption on both bases, upgrade from the published " + " and ".join(OLD) + ", guard unit lines, firewall rule insertion, real wrapper with a stand-in btstack; no daemon, radio or HMI ran")
sys.argv = [sys.argv[0], *rest]; fx.main()
