#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Host test of the v1.7.3-e step runner: test-host.py V173_OUT_DIR OPENWL_BUILD_DIR BASE_TEST5_R3_ZIP FIRMWARE_FIXTURE_DIR
The real wireless layer runs on a fake unit; the v1.5.5 and v1.6.7-e installers are stand-ins that record their calls
(their own tests cover them, and the card holds them byte-identical)."""
import importlib.util, os, shutil, subprocess, sys, unittest, zipfile
from pathlib import Path

H = Path(__file__).resolve().parent
CARD, OWLB = (Path(x).resolve() for x in sys.argv[1:3])
sys.argv[1:3] = [str(OWLB)]   # the wireless layer's own host test takes BUILD BASE FW from argv and removes them
spec = importlib.util.spec_from_file_location("owlhost", H.parent / "openwl-s2/test-host.py"); host = importlib.util.module_from_spec(spec); spec.loader.exec_module(host)

V155 = '''#!/bin/ksh
M=$CPMAP_TEST_ROOT;echo "v155 $1" >> $M/calls
case $1 in
install) mkdir -p $M/mnt/app/carplay-mu1367-guidance-v3 $M/mnt/app/carplay-mu1367-map-only
 echo installed > $M/mnt/app/carplay-mu1367-guidance-v3/STATE;echo mu1367-guidance-v3-3f0f39042cb0 > $M/mnt/app/carplay-mu1367-guidance-v3/VERSION
 echo installed > $M/mnt/app/carplay-mu1367-map-only/STATE;echo installed > $M/tiles
 echo MU1367_RELEASE_1_5_5_INSTALLED_FULL_REBOOT_REQUIRED;;
uninstall) echo MU1367_V3_UNINSTALLED_FULL_REBOOT_REQUIRED;;
restore-oem) if [ -e $M/oem ];then echo MU1367_OEM_RESET_ALREADY_COMPLETE_REBOOT_IF_NEEDED;else : > $M/oem;echo MU1367_OEM_RESTORED_FULL_REBOOT_REQUIRED;fi;;
esac
'''
V16 = '''#!/bin/ksh
M=$CPMAP_TEST_ROOT;echo "v16 $1" >> $M/calls
if [ -e $M/v16changed ] && [ "$1" != base-recover ];then echo MU1367_WIRELESS_FAIL=INSTALLED_FILES_CHANGED_USE_RECOVER;echo MU1367_RELEASE_1_6_5_E_TEST2_FAIL=WIRELESS_RESTORE_FAILED_KEEP_SNAPSHOT;exit 1;fi
for D in $M/mnt/app/carplay-mu1367-profile-790-v167 $M/mnt/app/carplay-mu1367-wireless-native-v165t2;do
 if [ "$(cat $D/STATE 2>/dev/null)" = installed ];then echo removed > $D/STATE;echo "V167_RESTORED=${D##*/}";exit 0;fi
done
echo MU1367_OEM_RESET_ALREADY_COMPLETE_REBOOT_IF_NEEDED
'''
TILE = '#!/bin/ksh\nS=$(cat $CPMAP_TEST_ROOT/tiles 2>/dev/null || echo not-installed);echo "UITUNE_%s_STATE=$S"\n'
P1A_UNINSTALL = ('[ "$2" != uninstall ] || { M=$CPMAP_TEST_ROOT;echo "p1a uninstall" >> $M/calls;echo removed > $M/mnt/app/ui-tuning/01-audio-tile/STATE;'
                 'rm -f $M/mnt/app/eso/hmi/lsd/jars/UITuning.jar;echo UITUNE_P1A_REMOVED_REBOOT_REQUIRED;exit 0; }\n')
P1A_JAR = b"p1a-7 jar stand-in"


TPMS = (b'# TPMS K4525 BEGIN\ncase "$BOOTCLASSPATH" in\n  *-Xbootclasspath/p:*) BOOTCLASSPATH="$BOOTCLASSPATH:$BASE_DIR/lsd/jars/MHI2TpmsTemperature.jar" ;;\n'
        b'  *) BOOTCLASSPATH="$BOOTCLASSPATH -Xbootclasspath/p:$BASE_DIR/lsd/jars/MHI2TpmsTemperature.jar" ;;\nesac\n# TPMS K4525 END\n')
assert host.sha(TPMS) == "cc9ac6530504809b213690c715aeef8e7e52c6cf28f9bb2a4a05a50a68acab38"
# the published cards an upgrade starts from; EXTRA_OLD_ZIP adds local test builds (separated by ":")
OLD_CARDS = {"v1.7.0-e": "269b282b", "v1.7.1-e": "8ea30c4a", "v1.7.2-e": "ae400ca0"}
OLD_ZIPS = {v: H.parent / ("dist/%s/CarPlay_Maps_VC_MU1367_791_%s.zip" % (v, v)) for v in OLD_CARDS}
for v, z in OLD_ZIPS.items(): assert host.sha(z.read_bytes()).startswith(OLD_CARDS[v]), z
for z in filter(None, os.environ.get("EXTRA_OLD_ZIP", "").split(":")): OLD_ZIPS[Path(z).name] = Path(z)


class T(unittest.TestCase):
    tool, put, snap, flags = host.T.tool, host.T.put, host.T.snap, host.T.flags
    seed = host.T.base

    def setUp(self):
        host.T.setUp(self)   # fake tools, the SD with the real wireless layer (its verify swapped for the host's)
        c = self.sd / "Custom"
        shutil.copytree(CARD / "sd-card/Custom/carplay_mu1367_v173", c / "carplay_mu1367_v173")
        self.o = c / "carplay_mu1367_v173"
        g = c / "carplay_mu1367_guidance_v3"; g.mkdir()
        (g / "actions.sh").write_text(V155)
        shutil.copy2(CARD / "sd-card/Custom/carplay_mu1367_guidance_v3/release-versions.sh", g)
        for n, k in (("01-audio-tile", "P1A"), ("02-map-tile", "MAP")):
            (c / "ui_tuning" / n).mkdir(parents=True); (c / "ui_tuning" / n / "control.sh").write_text(TILE.replace("\nS=", "\n" + (P1A_UNINSTALL if k == "P1A" else "") + "S=", 1) % k)
        v = c / "carplay_mu1367_v16_removal/Custom/carplay_mu1367_input_profile"; v.mkdir(parents=True); (v / "actions.sh").write_text(V16)

    def tearDown(self): host.T.tearDown(self)

    def base(self, name="car", v155=False):
        self.seed(name)
        if v155:
            for d, s in (("carplay-mu1367-guidance-v3", "installed"), ("carplay-mu1367-map-only", "installed")):
                self.put("mnt/app/%s/STATE" % d, (s + "\n").encode())
            self.put("mnt/app/carplay-mu1367-guidance-v3/VERSION", b"mu1367-guidance-v3-3f0f39042cb0\n"); self.put("tiles", b"installed\n")
        self.before = self.snap()

    def run_(self, a, ok=True):
        x = subprocess.run(["/bin/ksh", self.o / "actions.sh", a, self.o], env=self.env, capture_output=True, text=True)
        self.assertEqual(x.returncode == 0, ok, a + "\n" + x.stdout + x.stderr); return x.stdout

    def calls(self):
        f = self.r / "calls"; return f.read_text().splitlines() if f.exists() else []

    def restarted(self): return (self.r / "ramdisk/.cpmap-v173-reboot").exists()

    def start(self):
        """a restart: the lsd.sh gate loads the HMI package while ENABLED exists"""
        shutil.rmtree(self.r / "ramdisk"); (self.r / "ramdisk/wlcp").mkdir(parents=True)
        on = (self.r / "mnt/persist/wlcp/ENABLED").exists()
        self.put("ramdisk/openwl-hmi", b"hmi=/x/%s:\n" % host.JAR.encode() if on else b"hmi=off\n")

    def to_complete(self):
        out = self.run_("install"); self.assertIn("V173_RESTART_REQUIRED=WIRELESS_INSTALLED", out); self.assertLessEqual(set(host.ON), set(self.flags())); self.assertLessEqual(set(self.flags()) - set(host.ON), {"pairing", "airplayd-tune.conf"}); self.start()
        out = self.run_("install"); self.assertIn("V173_COMPLETE", out); self.assertFalse(self.restarted())

    def test_from_v154_to_complete_with_a_restart_between_steps(self):
        self.base("car")
        out = self.run_("install"); self.assertEqual(self.calls(), ["v155 install"]); self.assertIn("CARPLAY_MAPS_STEP_DONE", out)
        self.assertIn("RESTART_THE_UNIT_FIRST", self.run_("install", False)); self.assertEqual(self.calls(), ["v155 install"])
        self.start(); self.to_complete()
        self.assertEqual(self.calls(), ["v155 install"])
        self.assertIn("ENABLED", self.flags()); self.assertFalse(self.restarted())
        self.assertIn("V173_COMPLETE", self.run_("install"))
        self.assertTrue((self.sd / "Log/cpmap-v173/install.log").is_file())
        st = self.run_("status"); self.assertIn("V173_CARPLAY_MAPS=v1.5.5", st); self.assertIn("STATE=installed", st)

    def test_v16_layers_go_first_one_restart_each_archives_ignored(self):
        self.base("test5")
        for d in ("carplay-mu1367-wireless-native-v165t2", "carplay-mu1367-profile-790-v167", "carplay-mu1367-wireless-native-v161.removed-3"):
            self.put("mnt/app/%s/STATE" % d, b"installed\n")
        for _ in range(2):
            self.assertIn("V16_LAYER_REMOVED", self.run_("install")); self.start()
        self.assertIn("CARPLAY_MAPS_STEP_DONE", self.run_("install")); self.start()
        self.to_complete()
        self.assertEqual(self.calls(), ["v16 base-uninstall", "v16 base-uninstall", "v155 install"])

    def test_two_v16_wireless_layers_the_top_one_goes_first(self):
        """the AID 790 overlay test 3 tester (2026-12-22): v163t2 and v165t2 both installed; the v1.6.7-e removal refuses that"""
        TG = ' k00) echo "$M/mnt/app/carplaymaps/a";;\n k01) echo "$M/mnt/app/carplaymaps/b";;\n k02) echo "$M/mnt/app/eso/hmi/lsd/lsd.sh";;\n'
        def ctl(n, u, r): return '#!/bin/ksh\necho "%s $1" >> $CPMAP_TEST_ROOT/calls\ntarget(){ case "$1" in\n%s *) return 1;;esac; }\nif [ "$1" = uninstall ];then\n%s\nelse\n%s\nfi\n' % (n, TG, u, r)
        refuse = "echo MU1367_WIRELESS_FAIL=INSTALLED_FILES_CHANGED_USE_RECOVER;exit 1"
        unknown = "echo MU1367_WIRELESS_FAIL=UNKNOWN_CHANGED_TARGET_PRESERVED;exit 1"
        ok = "echo removed > $2/STATE;echo MU1367_WIRELESS_UNINSTALLED"
        def seed(a, b, ra=unknown, rb=unknown):
            c = {"v163t2": ctl("v163t2", a, ra), "v165t2": ctl("v165t2", b, rb)}
            rel = self.sd / "Custom/carplay_mu1367_v16_removal/Custom/carplay_mu1367_release"; rel.mkdir(parents=True, exist_ok=True)
            (rel / "compatibility.sh").write_text("KEYS=x\nwireless_controller(){ case \"$1\" in\n" + "".join(
                " carplay-mu1367-wireless-native-%s) echo %s;;\n" % (n, host.sha(x.encode())) for n, x in c.items()) + " *) return 1;;esac; }\n")
            self.base("test5")
            for n, x in c.items():
                R = "mnt/app/carplay-mu1367-wireless-native-%s/" % n
                self.put(R + "STATE", b"installed\n"); self.put(R + "control.sh", x.encode()); shutil.copy2(self.p / "verify", self.put(R + "verify"))
                self.put(R + "backup.index", ("k00 %s\nk01 %s\nk02 MISSING\n" % (host.sha(b"orig a"), host.sha(b"orig b"))).encode())
                self.put(R + "backup/k02", b"saved lsd " + n.encode())
                self.put(R + "installed.index", ("k00 %s\nk01 %s\nk02 %s\n" % (host.sha(n.encode()), host.sha(n.encode()), host.sha(n.encode()))).encode())
            self.put("mnt/app/carplaymaps/a", b"v163t2"); self.put("mnt/app/carplaymaps/b", b"v165t2"); self.put("mnt/app/eso/hmi/lsd/lsd.sh", b"edited lsd")
            (self.r / "calls").unlink(missing_ok=True)
        seed(refuse, ok)
        out = self.run_("install"); self.assertIn("V173_NOT_THE_TOP_LAYER=carplay-mu1367-wireless-native-v163t2", out); self.assertIn("V16_LAYER_REMOVED", out)
        self.assertEqual(self.calls(), ["v163t2 uninstall", "v165t2 uninstall"]); self.start()
        self.assertIn("V16_LAYER_REMOVED", self.run_("install")); self.assertEqual(self.calls()[-1], "v16 base-uninstall")   # one left: the v1.6.7-e path
        seed(refuse, refuse, ok)   # attempt 1 on that unit: both refuse uninstall; recover takes a mix of originals and own files
        out = self.run_("install"); self.assertIn("V16_LAYER_REMOVED", out); self.assertIn("v165t2 (uninstall refused, nothing changed)", out)
        self.assertEqual(self.calls(), ["v163t2 uninstall", "v165t2 uninstall", "v163t2 recover"])
        seed(refuse, refuse); self.put("mnt/app/carplay-mu1367-profile-790-test3/STATE", b"installed\n")   # a 790 overlay layer goes first
        out = self.run_("install"); self.assertNotIn("V173_V16_WIRELESS_LAYERS", out); self.assertEqual(self.calls(), ["v16 base-uninstall"])
        seed(refuse, ok); self.put("mnt/app/carplay-mu1367-wireless-native-v165t2/control.sh", b"edited"); s = self.snap()
        self.assertIn("CHANGED_WIRELESS_CONTROLLER_PRESERVED_carplay-mu1367-wireless-native-v165t2", self.run_("install", False))
        self.assertEqual((self.snap(), self.calls(), self.restarted()), (s, [], False))
        seed("echo MU1367_WIRELESS_FAIL=RESTORE_INCOMPLETE_RETRY_SAVED_RECOVER;exit 1", ok)   # a failure after writing: never try the next one
        self.assertIn("V16_LAYER_REMOVAL_FAILED_KEEP_THIS_SD_AND_ITS_LOGS_carplay-mu1367-wireless-native-v163t2", self.run_("restore-oem", False))
        self.assertEqual(self.calls(), ["v163t2 uninstall"])
        seed(refuse, refuse); s = self.snap()
        out = self.run_("uninstall", False); self.assertIn("MULTIPLE_V16_WIRELESS_LAYERS_NONE_ON_TOP", out); self.assertFalse(self.restarted())
        self.assertEqual(self.calls(), ["v163t2 uninstall", "v165t2 uninstall", "v163t2 recover", "v165t2 recover"])
        for x in ("V173_LAYER_FILES=carplay-mu1367-wireless-native-v163t2 STATE=installed installed=1 original=0 other=2",
                  "V173_LAYER_FILES=carplay-mu1367-wireless-native-v165t2 STATE=installed installed=1 original=0 other=2"): self.assertIn(x, out)
        log = (self.sd / "Log/cpmap-v173/uninstall.log").read_text()
        self.assertIn("V173_FILE=carplay-mu1367-wireless-native-v163t2 k00 installed %s /mnt/app/carplaymaps/a" % host.sha(b"v163t2"), log)
        self.assertIn("V173_FILE=carplay-mu1367-wireless-native-v165t2 k02 other %s /mnt/app/eso/hmi/lsd/lsd.sh" % host.sha(b"edited lsd"), log)
        self.assertIn("V173_RECORD=carplay-mu1367-wireless-native-v163t2/STATE installed", log)
        L = self.sd / "Log/cpmap-v173"
        self.assertEqual(((L / "lsd-multi.sh").read_bytes(), (L / "original-carplay-mu1367-wireless-native-v163t2-lsd.sh").read_bytes()), (b"edited lsd", b"saved lsd v163t2"))
        self.assertNotIn("V173_FILE", out); keep = lambda d: {k: v for k, v in d.items() if not any(x in k for x in ("Log/", "calls", "ramdisk/cpmap-v173"))}
        self.assertEqual(keep(self.snap()), keep(s))

    def test_a_tpms_mod_lsd_entry_comes_out_only_when_the_rest_is_a_layers_own_lsd(self):
        """attempt 3 on the tester's unit (2026-12-22): lsd.sh = v163t2's merge + the TPMS mod's block, the only changed file"""
        TG = ' k00) echo "$M/mnt/app/eso/hmi/lsd/lsd.sh";;\n'
        lsd = "mnt/app/eso/hmi/lsd/lsd.sh"; R = "mnt/app/carplay-mu1367-wireless-native-%s/"
        def seed(head, block):
            u = 'grep -q "TPMS K4525" $CPMAP_TEST_ROOT/%s && { echo MU1367_WIRELESS_FAIL=INSTALLED_FILES_CHANGED_USE_RECOVER;exit 1; };echo removed > $2/STATE' % lsd
            r = "echo MU1367_WIRELESS_FAIL=UNKNOWN_CHANGED_TARGET_PRESERVED;exit 1"
            c = {n: '#!/bin/ksh\necho "%s $1" >> $CPMAP_TEST_ROOT/calls\ntarget(){ case "$1" in\n%s *) return 1;;esac; }\nif [ "$1" = uninstall ];then\n%s\nelse\n%s\nfi\n' % (n, TG, u, r) for n in ("v163t2", "v165t2")}
            rel = self.sd / "Custom/carplay_mu1367_v16_removal/Custom/carplay_mu1367_release"; rel.mkdir(parents=True, exist_ok=True)
            (rel / "compatibility.sh").write_text("KEYS=x\nwireless_controller(){ case \"$1\" in\n" + "".join(
                " carplay-mu1367-wireless-native-%s) echo %s;;\n" % (n, host.sha(x.encode())) for n, x in c.items()) + " *) return 1;;esac; }\n")
            self.base("test5")
            for n, x in c.items():
                self.put(R % n + "STATE", b"installed\n"); self.put(R % n + "control.sh", x.encode())
                self.put(R % n + "installed.index", ("k00 %s\n" % host.sha(b"#!/bin/ksh\nmerged " + n.encode() + b"\n")).encode())
            self.put(lsd, head + block + b"tail\n"); (self.r / "calls").unlink(missing_ok=True); return head + block + b"tail\n"
        before = seed(b"#!/bin/ksh\nmerged v165t2\n", TPMS.replace(b"tail", b""))
        (self.r / lsd).write_bytes(b"#!/bin/ksh\nmerged v165t2\n" + TPMS); before = (self.r / lsd).read_bytes()
        out = self.run_("install"); self.assertIn("V173_TPMS_ENTRY_REMOVED=", out); self.assertIn("NEXT: restart the unit with the phones off, then run INSTALL again", out)
        self.assertEqual(self.calls(), ["v163t2 uninstall"]); self.assertEqual((self.r / lsd).read_bytes(), b"#!/bin/ksh\nmerged v165t2\n")
        self.assertEqual((self.r / "mnt/app/carplay-mu1367-v173-saved/lsd-with-tpms.sh").read_bytes(), before)
        self.assertEqual((self.sd / "Log/cpmap-v173/lsd-with-tpms.sh").read_bytes(), before); self.assertFalse((self.r / (lsd + ".v173-new")).exists())
        for block, why in ((TPMS, None), (TPMS.replace(b"MHI2Tpms", b"MHI2Tqms"), "V173_UNKNOWN_TPMS_BLOCK_KEPT")):
            body = seed(b"#!/bin/ksh\nsomething else\n", block)   # the rest is no layer's lsd.sh: nothing changes
            out = self.run_("install", False); self.assertIn("NONE_ON_TOP", out); self.assertEqual((self.r / lsd).read_bytes(), body)
            self.assertNotIn("V173_TPMS_ENTRY_REMOVED", out); self.assertFalse((self.r / "mnt/app/carplay-mu1367-v173-saved").exists())
            if why: self.assertIn(why, out)

    def test_one_v16_layer_with_changed_files_is_recovered_by_the_v167_removal(self):
        self.base("test5"); self.put("mnt/app/carplay-mu1367-wireless-native-v165t2/STATE", b"installed\n"); self.put("v16changed")
        out = self.run_("install"); self.assertIn("V16_LAYER_REMOVED", out); self.assertEqual(self.calls(), ["v16 base-uninstall", "v16 base-recover"])
        self.start(); self.put("v16changed"); self.put("mnt/app/carplay-mu1367-wireless-native-v165t2/STATE", b"installed\n"); (self.r / "calls").unlink()
        self.assertIn("V173_RESTART_REQUIRED=DONE_STEP", self.run_("restore-oem")); self.assertEqual(self.calls(), ["v16 base-restore-oem", "v16 base-recover"])

    def test_refusals_change_nothing(self):
        for layer, why in (("carplay-mu1367-wireless-native-v168", "UNKNOWN_WIRELESS_LAYER_carplay-mu1367-wireless-native-v168"),
                           ("carplay-mu1367-health-v168t9", "UNKNOWN_TEST_LAYER_carplay-mu1367-health-v168t9"),
                           ("carplay-mu1367-health-v168t5", "CHANGED_TEST_LAYER_CONTROLLER_PRESERVED")):
            self.base("car"); self.put("mnt/app/%s/STATE" % layer, b"installed\n"); self.put("mnt/app/%s/control.sh" % layer, b"edited"); s = self.snap()
            self.assertIn(why, self.run_("install", False)); self.assertEqual(self.snap(), s); self.assertFalse(self.restarted())
        self.base("car"); self.put("dev/ipod0"); self.assertIn("DISCONNECT_PHONES", self.run_("install", False))
        self.assertEqual(self.calls(), []); self.assertFalse(self.restarted())
        shutil.rmtree(self.sd / "Custom/carplay_mu1367_v16_removal"); self.assertIn("INCOMPLETE_SD", self.run_("install", False))

    def seed_test5(self):
        """a test5-r3 health layer as its own install leaves it: the real saved controller, a sealed snapshot, its files in place"""
        R = "mnt/app/carplay-mu1367-health-v168t5"; keys = ["k%02d" % i for i in range(9)]
        with host.zipfile.ZipFile(host.BASE) as z: self.put(R + "/control.sh", z.read("Custom/carplay_mu1367_health/control.sh"))
        shutil.copy2(self.p / "verify", self.put(R + "/verify"))
        self.put(R + "/VERSION", b"MU1367-health-v168t5-b2a829e02bb7\n"); self.put(R + "/BACKUPS_READY")
        tg = {"k00": "mnt/app/carplaymaps/libcpmap-wcp-tap.so", "k01": "mnt/app/carplaymaps/wireless-receiver-exec", "k07": host.BRIDGE}
        before, after = {}, {}
        for k, t in tg.items():
            before[k] = b"before " + k.encode(); self.put(R + "/backup/" + k, before[k])
            after[k] = (self.r / t).read_bytes() if k == "k07" else b"after " + k.encode()   # k07: the bridge the base already holds
            self.put(t, after[k])
        idx = lambda d: "".join("%s %s\n" % (k, host.sha(d[k]) if k in d else "MISSING") for k in keys).encode()
        for n, d in (("backup", before), ("installed", after)):
            self.put(R + "/%s.index" % n, idx(d)); self.put(R + "/%s.index.sha256" % n, host.sha(idx(d)).encode() + b"\n")
        self.put(R + "/STATE", b"installed\n"); return [tg["k00"], tg["k01"]]

    def test_a_test5_layer_is_taken_off_by_its_own_controller_then_v16_goes(self):
        self.base("test5"); self.put("mnt/app/carplay-mu1367-wireless-native-v165t2/STATE", b"installed\n"); tg = self.seed_test5()
        self.put("mnt/app/carplay-mu1367-health-v168t4.removed-7/STATE", b"installed\n")   # archives are ignored
        self.assertIn("V173_TEST_LAYER=carplay-mu1367-health-v168t5", self.run_("status"))
        out = self.run_("install")
        for x in ("SNAPSHOT_RESTORED", "V173_RESTART_REQUIRED=TEST_LAYER_REMOVED"): self.assertIn(x, out)
        self.assertEqual([(self.r / t).read_bytes() for t in tg], [b"before k00", b"before k01"])
        self.assertEqual((self.r / "mnt/app/carplay-mu1367-health-v168t5/STATE").read_text(), "removed\n"); self.assertEqual(self.calls(), [])
        self.start(); self.assertIn("V16_LAYER_REMOVED", self.run_("install")); self.start()
        self.assertIn("CARPLAY_MAPS_STEP_DONE", self.run_("install")); self.start(); self.to_complete()
        self.assertEqual(self.calls(), ["v16 base-uninstall", "v155 install"])

    def test_restore_oem_takes_a_test5_layer_off_too(self):
        self.base("test5"); self.put("mnt/app/carplay-mu1367-wireless-native-v165t2/STATE", b"installed\n"); self.seed_test5()
        self.assertIn("TEST_LAYER_REMOVED", self.run_("restore-oem")); self.start()
        self.assertIn("V167_RESTORED", self.run_("restore-oem")); self.assertEqual(self.calls(), ["v16 base-restore-oem"])

    def test_an_earlier_wireless_build_is_removed_from_its_own_snapshot_first_and_the_pairing_stays(self):
        self.base("car", v155=True); self.to_complete()
        R = self.r / "mnt/app/carplay-mu1367-openwl-s2"; old = "MU1367-v1.7.0-e-59f3a8e4d2c1"
        c = (R / "control.sh").read_text(); build = (R / "VERSION").read_text().strip()
        (R / "control.sh").write_text(c.replace("BUILD=" + build, "BUILD=" + old)); (R / "VERSION").write_text(old + "\n")
        W = self.r / "mnt/persist/wlcp"; self.put("mnt/persist/wlcp/pairing/keys", b"KEYS")
        for f in ("KEEP", "CHECK_OK", "RADIO_OK", "VIDEO_ON"): self.put("mnt/persist/wlcp/" + f)   # as v1.7.0-e leaves them
        out = self.run_("install"); self.assertIn("V173_EARLIER_WIRELESS_BUILD=" + old, out); self.assertIn("OPENWL_upgrade=OK", out)
        self.assertEqual({k: v for k, v in self.snap().items() if "mnt/persist/wlcp" not in k}, self.before)
        self.assertTrue((W / "KEPT_FOR_UPGRADE").exists()); self.assertFalse((W / "KEEP").exists()); self.start()
        self.assertIn("V173_RESTART_REQUIRED=WIRELESS_INSTALLED", self.run_("install")); self.start()
        self.assertIn("V173_COMPLETE", self.run_("install")); self.assertEqual((W / "pairing/keys").read_bytes(), b"KEYS")
        self.assertEqual(self.flags(), sorted(host.ON + ["pairing"]))
        self.assertTrue((R.parent / (R.name + ".removed-0")).is_dir()); self.assertEqual(self.calls(), [])

    def old_layer(self, zip_path):
        """the published card's own wireless layer, its ARM verifier swapped for the host's"""
        d = self.d / "old"; shutil.rmtree(d, ignore_errors=True); P = "Custom/carplay_mu1367_openwl/"
        with zipfile.ZipFile(zip_path) as z: z.extractall(d, [n for n in z.namelist() if n.startswith(P)])
        o = d / P; v = (self.p / "verify").read_bytes(); pin = host.sha((o / "verify").read_bytes()); (o / "verify").write_bytes(v); (o / "verify").chmod(0o755)
        c = o / "payload-check.sh"; self.assertIn(pin, c.read_text()); c.write_text(c.read_text().replace(pin, host.sha(v))); return o

    def test_the_published_v170_to_v172_layers_upgrade_with_the_pairing_kept(self):
        for name, z in OLD_ZIPS.items():
            with self.subTest(name):
                self.base("car", v155=True); o = self.old_layer(z); old = (o / "VERSION").read_text().strip()
                x = subprocess.run(["/bin/ksh", o / "actions.sh", "install", o], env=self.env, capture_output=True, text=True); self.assertEqual(x.returncode, 0, x.stdout + x.stderr)
                self.start(); self.put("mnt/persist/wlcp/pairing/keys", b"KEYS")
                for f in ("ENABLED", "KEEP", "CHECK_OK", "RADIO_OK") if name == "v1.7.0-e" else (): self.put("mnt/persist/wlcp/" + f)
                m = ".cpmap-%s-reboot" % {"v1.7.0-e": "v170", "v1.7.1-e": "v171"}.get(name, "v172")   # the old card's restart was not done yet
                self.put("ramdisk/" + m); self.assertIn("RESTART_THE_UNIT_FIRST", self.run_("install", False)); self.start()
                self.put("mnt/persist/wlcp/airplayd-tune.conf", b"alt_keyframe_frames = 20\n")
                if name != "v1.7.0-e" and name in OLD_CARDS: self.assertIn("DNSMASQ_AUTH_OFF", self.flags())   # off in every earlier build, on after the update
                out = self.run_("install"); self.assertIn("V173_EARLIER_WIRELESS_BUILD=" + old, out); self.assertIn("V173_RESTART_REQUIRED=WIRELESS_REMOVED", out)
                self.assertEqual({k: v for k, v in self.snap().items() if "mnt/persist/wlcp" not in k}, self.before)   # every v1.5.5 file back
                self.start(); self.to_complete()
                self.assertIn("V173_NOTE=/mnt/persist/wlcp/airplayd-tune.conf", self.run_("install")); (self.r / "mnt/persist/wlcp/airplayd-tune.conf").unlink()
                self.assertNotIn("V173_NOTE", self.run_("install"))
                self.assertEqual((self.r / "mnt/persist/wlcp/pairing/keys").read_bytes(), b"KEYS"); self.assertEqual(self.flags(), sorted(host.ON + ["pairing"]))
                for t, f in ((host.BRIDGE, "altscreen-most-bridge"), (host.CORE, "core.so"), ("mnt/app/wlcp/bt/airplayd", "airplayd"), ("mnt/app/wlcp/bt/airplayd.conf", "airplayd.conf"),
                             (host.SUP, "carplay-cluster-supervisor"), ("mnt/app/wlcp/bt/wlcpd", "wlcpd"), ("mnt/app/wlcp/bt/wlcpd.conf", "wlcpd.conf"), ("mnt/app/wlcp/bt/wlcp-guard.sh", "wlcp-guard.sh")):
                    self.assertEqual((self.r / t).read_bytes(), (self.p / "payload" / f).read_bytes(), t)
                self.assertEqual(self.calls(), []); self.assertIn("OPENWL_uninstall=OK", self.run_("remove-wireless")); self.assertEqual(self.snap(), self.before)

    def test_menu_switches_reach_the_layer(self):
        self.base("car", v155=True); self.assertIn("NOT_INSTALLED", self.run_("gps-off", False)); self.to_complete()
        self.assertIn("OPENWL_gps-off=OK", self.run_("gps-off")); self.assertIn("CAR_GPS=off (menu)", self.run_("status"))
        self.assertIn("OPENWL_address-off=OK", self.run_("address-off")); self.assertIn("ADDRESS_FIX=off (menu)", self.run_("status"))
        self.run_("gps-on"); self.run_("address-on"); self.assertEqual(self.flags(), host.ON); self.assertFalse(self.restarted())
        menu = (CARD / "sd-card/Toolbox/GEM/carplay-maps-vc-wireless.esd").read_text()
        for a in ("gps-off", "gps-on", "address-off", "address-on"):
            self.assertIn("mqb/cpmap_v173_%s.sh" % a, menu); self.assertIn('actions.sh" %s "$P"' % a, (CARD / ("sd-card/Toolbox/scripts/cpmap_v173_%s.sh" % a)).read_text())

    def test_a_kept_pairing_without_an_install_goes_with_removal(self):
        for action in ("remove-wireless", "uninstall"):
            with self.subTest(action):
                self.base("car", v155=True); self.put("mnt/persist/wlcp/KEPT_FOR_UPGRADE"); self.put("mnt/persist/wlcp/pairing/keys", b"KEYS")
                self.assertIn("V173_KEPT_PAIRING_REMOVED", self.run_(action)); self.assertFalse((self.r / "mnt/persist/wlcp").exists())

    def test_trial_steps_are_gone_and_a_switched_off_install_is_reported(self):
        self.base("car", v155=True); self.assertIn("INVALID_ACTION", self.run_("wireless-retry", False))
        self.to_complete(); (self.r / "mnt/persist/wlcp/ENABLED").unlink()
        self.assertIn("WIRELESS_INSTALLED_BUT_SWITCHED_OFF", self.run_("install", False))

    def test_removal_paths_take_wireless_off_first(self):
        self.base("car", v155=True); self.to_complete()
        self.assertIn("OPENWL_uninstall=OK", self.run_("uninstall")); self.assertEqual(self.snap(), self.before); self.start()
        self.assertIn("MU1367_V3_UNINSTALLED", self.run_("uninstall")); self.start()
        self.assertIn("MU1367_OEM_RESTORED", self.run_("restore-oem")); self.start()
        self.assertIn("V173_NOTHING_LEFT_TO_DO", self.run_("restore-oem")); self.assertFalse(self.restarted())
        self.assertEqual(self.calls(), ["v155 uninstall", "v155 restore-oem", "v155 restore-oem"])
        self.assertIn("V173_WIRELESS_NOT_INSTALLED", self.run_("remove-wireless"))
        self.base("car", v155=True); self.to_complete(); self.assertIn("OPENWL_uninstall=OK", self.run_("remove-wireless"))
        self.assertEqual(self.snap(), self.before)

    def test_v16_unit_restore_oem_uses_the_v167_restore_and_uninstall_is_refused(self):
        self.base("test5"); self.put("mnt/app/carplay-mu1367-wireless-native-v165t2/STATE", b"installed\n")
        self.assertIn("V16_LAYER_INSTALLED_USE_RESTORE_OEM_OR_INSTALL", self.run_("uninstall", False))
        self.assertIn("V167_RESTORED", self.run_("restore-oem")); self.start()
        self.assertIn("MU1367_OEM_RESTORED", self.run_("restore-oem")); self.start()
        self.assertIn("V173_NOTHING_LEFT_TO_DO", self.run_("restore-oem"))
        self.assertEqual(self.calls(), ["v16 base-restore-oem", "v155 restore-oem", "v155 restore-oem"])

    def tile(self, entry):
        """a media tile whose record says installed; entry=False: a v1.5.5 install already wrote lsd.sh back without it"""
        self.put("mnt/app/ui-tuning/01-audio-tile/STATE", b"installed\n"); self.put("mnt/app/eso/hmi/lsd/jars/UITuning.jar", P1A_JAR)
        self.put("mnt/app/ui-tuning/01-audio-tile/control.sh", b"JAR_SHA=%s\n" % host.sha(P1A_JAR).encode()); self.put("tiles", b"drift\n")
        if not entry:
            lsd = self.r / host.LSD; lsd.write_text(lsd.read_text().replace("$BASE_DIR/lsd/jars/UITuning.jar:", ""))
        return self.r / "mnt/app/ui-tuning/01-audio-tile/STATE", self.r / "mnt/app/eso/hmi/lsd/jars/UITuning.jar"

    def test_a_stuck_media_tile_record_is_closed_then_v155_and_wireless_install(self):
        self.base("car", v155=True); st, jar = self.tile(False)
        out = self.run_("install"); self.assertIn("V173_MEDIA_TILE_RECORD_CLOSED", out); self.assertIn("CARPLAY_MAPS_STEP_DONE", out)
        self.assertEqual(st.read_text(), "removed\n"); self.assertFalse(jar.exists()); self.assertEqual(self.calls(), ["v155 install"])
        self.start(); self.to_complete(); self.assertEqual(self.calls(), ["v155 install"])

    def test_a_stuck_media_tile_no_longer_blocks_restore_oem_or_uninstall(self):
        for action in ("restore-oem", "uninstall"):
            with self.subTest(action):
                self.base("car", v155=True); st, jar = self.tile(False)
                self.assertIn("V173_MEDIA_TILE_RECORD_CLOSED", self.run_(action)); self.assertEqual(st.read_text(), "removed\n")
                self.assertEqual(self.calls()[-1], "v155 " + action); self.start()

    def test_a_stuck_tile_with_an_unknown_jar_is_refused_and_kept(self):
        self.base("car", v155=True); st, jar = self.tile(False); jar.write_bytes(b"someone else's"); s = self.snap()
        self.assertIn("UNKNOWN_UITUNING_JAR_PRESERVED", self.run_("install", False)); self.assertEqual(self.snap(), s); self.assertEqual(self.calls(), [])

    def test_an_installed_media_tile_is_taken_off_before_the_v155_layers(self):
        self.base("car", v155=True); st, jar = self.tile(True)
        out = self.run_("install"); self.assertIn("UITUNE_P1A_REMOVED", out); self.assertNotIn("RECORD_CLOSED", out)
        self.assertEqual(self.calls(), ["p1a uninstall", "v155 install"])
        self.base("car", v155=True); self.tile(True)[1].unlink(); self.put("tiles", b"installed\n")   # v1.5.5 complete: nothing to take off (stand-in JAR: unknown to the wireless check)
        self.assertIn("V173_RESTART_REQUIRED=WIRELESS_INSTALLED", self.run_("install")); self.assertEqual(self.calls(), [])

    def test_recover_wireless_on_a_removed_record_has_nothing_to_do(self):
        self.base("car", v155=True); self.to_complete(); self.run_("remove-wireless"); self.start(); s = self.snap()
        self.assertIn("V173_WIRELESS_NOT_INSTALLED", self.run_("recover-wireless")); self.assertEqual(self.snap(), s); self.assertFalse(self.restarted())

    def test_a_boot_file_the_wireless_merge_refuses_stops_before_any_record(self):
        self.base("car", v155=True); lsd = self.r / host.LSD; t = lsd.read_text()
        boot = [l for l in t.splitlines(True) if "-Xbootclasspath/p:" in l][0]; lsd.write_text(t.replace(boot, boot + boot)); s = self.snap()
        out = self.run_("install", False); self.assertIn("V173_WIRELESS_CANNOT_MERGE=lsd", out); self.assertIn("NOTHING_CHANGED", out)
        self.assertEqual(self.snap(), s); self.assertFalse((self.r / "mnt/app/carplay-mu1367-openwl-s2").exists())
        self.assertEqual((self.sd / "Log/cpmap-v173/lsd-refused.sh").read_text(), lsd.read_text())

    def test_status_and_logs_change_nothing(self):
        self.base("car"); s = self.snap(); self.run_("status"); self.run_("logs"); self.assertEqual(self.snap(), s); self.assertFalse(self.restarted())


if __name__ == "__main__":
    unittest.main(verbosity=1)
