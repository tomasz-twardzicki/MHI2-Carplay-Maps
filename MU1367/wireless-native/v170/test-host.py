#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Host test of the v1.7.0-e step runner: test-host.py V170_OUT_DIR OPENWL_BUILD_DIR BASE_TEST5_R3_ZIP FIRMWARE_FIXTURE_DIR
The real wireless layer runs on a fake unit; the v1.5.5 and v1.6.7-e installers are stand-ins that record their calls
(their own tests cover them, and the card holds them byte-identical)."""
import importlib.util, shutil, subprocess, sys, unittest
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
for D in $M/mnt/app/carplay-mu1367-profile-790-v167 $M/mnt/app/carplay-mu1367-wireless-native-v165t2;do
 if [ "$(cat $D/STATE 2>/dev/null)" = installed ];then echo removed > $D/STATE;echo "V167_RESTORED=${D##*/}";exit 0;fi
done
echo MU1367_OEM_RESET_ALREADY_COMPLETE_REBOOT_IF_NEEDED
'''
TILE = '#!/bin/ksh\nS=$(cat $CPMAP_TEST_ROOT/tiles 2>/dev/null || echo not-installed);echo "UITUNE_%s_STATE=$S"\n'
P1A_UNINSTALL = ('[ "$2" != uninstall ] || { M=$CPMAP_TEST_ROOT;echo "p1a uninstall" >> $M/calls;echo removed > $M/mnt/app/ui-tuning/01-audio-tile/STATE;'
                 'rm -f $M/mnt/app/eso/hmi/lsd/jars/UITuning.jar;echo UITUNE_P1A_REMOVED_REBOOT_REQUIRED;exit 0; }\n')
P1A_JAR = b"p1a-7 jar stand-in"


class T(unittest.TestCase):
    tool, put, snap, flags = host.T.tool, host.T.put, host.T.snap, host.T.flags
    seed = host.T.base

    def setUp(self):
        host.T.setUp(self)   # fake tools, the SD with the real wireless layer (its verify swapped for the host's)
        c = self.sd / "Custom"
        shutil.copytree(CARD / "sd-card/Custom/carplay_mu1367_v170", c / "carplay_mu1367_v170")
        self.o = c / "carplay_mu1367_v170"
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

    def restarted(self): return (self.r / "ramdisk/.cpmap-v170-reboot").exists()

    def start(self, probe=True):
        """a restart, and what the unit's boot does with the one-shot flags (the wrapper and the lsd.sh gate)"""
        shutil.rmtree(self.r / "ramdisk"); (self.r / "ramdisk/wlcp").mkdir(parents=True)
        W = self.r / "mnt/persist/wlcp"
        if not W.exists() or not probe: return
        hmi = False
        if (W / "BT_PROBE").exists(): (W / "BT_PROBE").unlink(); self.put("ramdisk/wlcp/bt-probe-ok")
        if (W / "BT_TRIAL").exists() and (W / "ENABLED").exists(): (W / "BT_TRIAL").unlink(); self.put("ramdisk/wlcp/bt-trial", b"trial\n")
        if (W / "KEEP").exists(): hmi = True
        elif (W / "HMI_TRIAL").exists(): (W / "HMI_TRIAL").unlink(); hmi = True
        self.put("ramdisk/openwl-hmi", b"hmi=/x/%s:\n" % host.JAR.encode() if hmi else b"hmi=off\n")

    def to_complete(self):
        out = self.run_("install"); self.assertIn("V170_RESTART_REQUIRED=WIRELESS_INSTALLED", out); self.start()
        out = self.run_("install")
        for s in ("PASS bluetooth-probe", "OPENWL_radio-test=OK", "OPENWL_arm=OK", "V170_RESTART_REQUIRED=WIRELESS_TRIAL"): self.assertIn(s, out)
        self.start(); out = self.run_("install"); self.assertIn("OPENWL_keep=OK", out); self.assertIn("V170_COMPLETE", out)

    def test_from_v154_to_complete_with_a_restart_between_steps(self):
        self.base("car")
        out = self.run_("install"); self.assertEqual(self.calls(), ["v155 install"]); self.assertIn("CARPLAY_MAPS_STEP_DONE", out)
        self.assertIn("RESTART_THE_UNIT_FIRST", self.run_("install", False)); self.assertEqual(self.calls(), ["v155 install"])
        self.start(); self.to_complete()
        self.assertEqual(self.calls(), ["v155 install"])
        self.assertIn("KEEP", self.flags()); self.assertFalse(self.restarted())
        self.assertIn("V170_COMPLETE", self.run_("install"))
        self.assertTrue((self.sd / "Log/cpmap-v170/install.log").is_file())
        st = self.run_("status"); self.assertIn("V170_CARPLAY_MAPS=v1.5.5", st); self.assertIn("STATE=installed", st)

    def test_v16_layers_go_first_one_restart_each_archives_ignored(self):
        self.base("test5")
        for d in ("carplay-mu1367-wireless-native-v165t2", "carplay-mu1367-profile-790-v167", "carplay-mu1367-wireless-native-v161.removed-3"):
            self.put("mnt/app/%s/STATE" % d, b"installed\n")
        for _ in range(2):
            self.assertIn("V16_LAYER_REMOVED", self.run_("install")); self.start()
        self.assertIn("CARPLAY_MAPS_STEP_DONE", self.run_("install")); self.start()
        self.to_complete()
        self.assertEqual(self.calls(), ["v16 base-uninstall", "v16 base-uninstall", "v155 install"])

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
        self.assertIn("V170_TEST_LAYER=carplay-mu1367-health-v168t5", self.run_("status"))
        out = self.run_("install")
        for x in ("SNAPSHOT_RESTORED", "V170_RESTART_REQUIRED=TEST_LAYER_REMOVED"): self.assertIn(x, out)
        self.assertEqual([(self.r / t).read_bytes() for t in tg], [b"before k00", b"before k01"])
        self.assertEqual((self.r / "mnt/app/carplay-mu1367-health-v168t5/STATE").read_text(), "removed\n"); self.assertEqual(self.calls(), [])
        self.start(); self.assertIn("V16_LAYER_REMOVED", self.run_("install")); self.start()
        self.assertIn("CARPLAY_MAPS_STEP_DONE", self.run_("install")); self.start(); self.to_complete()
        self.assertEqual(self.calls(), ["v16 base-uninstall", "v155 install"])

    def test_restore_oem_takes_a_test5_layer_off_too(self):
        self.base("test5"); self.put("mnt/app/carplay-mu1367-wireless-native-v165t2/STATE", b"installed\n"); self.seed_test5()
        self.assertIn("TEST_LAYER_REMOVED", self.run_("restore-oem")); self.start()
        self.assertIn("V167_RESTORED", self.run_("restore-oem")); self.assertEqual(self.calls(), ["v16 base-restore-oem"])

    def test_an_earlier_wireless_build_is_removed_from_its_own_snapshot_first(self):
        self.base("car", v155=True); self.to_complete()
        R = self.r / "mnt/app/carplay-mu1367-openwl-s2"; old = "MU1367-openwl-s3-r4-d33d756b8867"
        c = (R / "control.sh").read_text(); build = (R / "VERSION").read_text().strip()
        (R / "control.sh").write_text(c.replace("BUILD=" + build, "BUILD=" + old)); (R / "VERSION").write_text(old + "\n")
        out = self.run_("install"); self.assertIn("V170_EARLIER_WIRELESS_BUILD=" + old, out); self.assertIn("OPENWL_uninstall=OK", out)
        self.assertEqual(self.snap(), self.before); self.start()
        self.to_complete(); self.assertTrue((R.parent / (R.name + ".removed-0")).is_dir()); self.assertEqual(self.calls(), [])

    def test_a_missed_check_start_is_repeated_once(self):
        self.base("car", v155=True); self.run_("install"); self.start(); self.start(probe=False)
        self.assertIn("WIRELESS_TEST_START_REPEATED", self.run_("install")); self.start(probe=False)
        self.assertIn("WIRELESS_CHECK_FAILED", self.run_("install", False))
        self.base("car", v155=True); self.run_("install"); self.start(); self.start(probe=False); self.run_("install"); self.start()
        self.assertIn("WIRELESS_TRIAL", self.run_("install"))

    def test_trial_without_keep_is_rearmed_and_hotspot_off_stops_before_arming(self):
        self.base("car", v155=True); self.run_("install"); self.start()
        self.tool("ifconfig", 'echo "uap0: flags=8802<BROADCAST>"')
        self.assertIn("SWITCH_THE_CAR_HOTSPOT_ON_FIRST", self.run_("install", False)); self.assertNotIn("ENABLED", self.flags())
        self.tool("ifconfig", 'echo "uap0: flags=8843<UP,BROADCAST,RUNNING>"')
        self.assertIn("WIRELESS_TRIAL", self.run_("install")); self.start(); self.start(probe=False)
        self.assertIn("ended without keep", self.run_("install")); self.start()
        self.assertIn("V170_COMPLETE", self.run_("install"))

    def test_fall_back_and_retry(self):
        self.base("car", v155=True); self.to_complete()
        W = self.r / "mnt/persist/wlcp"; (W / "KEEP").unlink(); (W / "FELL_BACK").write_text("1\n")
        self.assertIn("WIRELESS_FELL_BACK", self.run_("install", False))
        self.assertIn("WIRELESS_TRIAL", self.run_("wireless-retry")); self.assertNotIn("FELL_BACK", self.flags())
        self.start(); self.assertIn("V170_COMPLETE", self.run_("install"))

    def test_removal_paths_take_wireless_off_first(self):
        self.base("car", v155=True); self.to_complete()
        self.assertIn("OPENWL_uninstall=OK", self.run_("uninstall")); self.assertEqual(self.snap(), self.before); self.start()
        self.assertIn("MU1367_V3_UNINSTALLED", self.run_("uninstall")); self.start()
        self.assertIn("MU1367_OEM_RESTORED", self.run_("restore-oem")); self.start()
        self.assertIn("V170_NOTHING_LEFT_TO_DO", self.run_("restore-oem")); self.assertFalse(self.restarted())
        self.assertEqual(self.calls(), ["v155 uninstall", "v155 restore-oem", "v155 restore-oem"])
        self.assertIn("V170_WIRELESS_NOT_INSTALLED", self.run_("remove-wireless"))
        self.base("car", v155=True); self.to_complete(); self.assertIn("OPENWL_uninstall=OK", self.run_("remove-wireless"))
        self.assertEqual(self.snap(), self.before)

    def test_v16_unit_restore_oem_uses_the_v167_restore_and_uninstall_is_refused(self):
        self.base("test5"); self.put("mnt/app/carplay-mu1367-wireless-native-v165t2/STATE", b"installed\n")
        self.assertIn("V16_LAYER_INSTALLED_USE_RESTORE_OEM_OR_INSTALL", self.run_("uninstall", False))
        self.assertIn("V167_RESTORED", self.run_("restore-oem")); self.start()
        self.assertIn("MU1367_OEM_RESTORED", self.run_("restore-oem")); self.start()
        self.assertIn("V170_NOTHING_LEFT_TO_DO", self.run_("restore-oem"))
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
        out = self.run_("install"); self.assertIn("V170_MEDIA_TILE_RECORD_CLOSED", out); self.assertIn("CARPLAY_MAPS_STEP_DONE", out)
        self.assertEqual(st.read_text(), "removed\n"); self.assertFalse(jar.exists()); self.assertEqual(self.calls(), ["v155 install"])
        self.start(); self.to_complete(); self.assertEqual(self.calls(), ["v155 install"])

    def test_a_stuck_media_tile_no_longer_blocks_restore_oem_or_uninstall(self):
        for action in ("restore-oem", "uninstall"):
            with self.subTest(action):
                self.base("car", v155=True); st, jar = self.tile(False)
                self.assertIn("V170_MEDIA_TILE_RECORD_CLOSED", self.run_(action)); self.assertEqual(st.read_text(), "removed\n")
                self.assertEqual(self.calls()[-1], "v155 " + action); self.start()

    def test_a_stuck_tile_with_an_unknown_jar_is_refused_and_kept(self):
        self.base("car", v155=True); st, jar = self.tile(False); jar.write_bytes(b"someone else's"); s = self.snap()
        self.assertIn("UNKNOWN_UITUNING_JAR_PRESERVED", self.run_("install", False)); self.assertEqual(self.snap(), s); self.assertEqual(self.calls(), [])

    def test_an_installed_media_tile_is_taken_off_before_the_v155_layers(self):
        self.base("car", v155=True); st, jar = self.tile(True)
        out = self.run_("install"); self.assertIn("UITUNE_P1A_REMOVED", out); self.assertNotIn("RECORD_CLOSED", out)
        self.assertEqual(self.calls(), ["p1a uninstall", "v155 install"])
        self.base("car", v155=True); self.tile(True)[1].unlink(); self.put("tiles", b"installed\n")   # v1.5.5 complete: nothing to take off (stand-in JAR: unknown to the wireless check)
        self.assertIn("V170_RESTART_REQUIRED=WIRELESS_INSTALLED", self.run_("install")); self.assertEqual(self.calls(), [])

    def test_recover_wireless_on_a_removed_record_has_nothing_to_do(self):
        self.base("car", v155=True); self.to_complete(); self.run_("remove-wireless"); self.start(); s = self.snap()
        self.assertIn("V170_WIRELESS_NOT_INSTALLED", self.run_("recover-wireless")); self.assertEqual(self.snap(), s); self.assertFalse(self.restarted())

    def test_a_boot_file_the_wireless_merge_refuses_stops_before_any_record(self):
        self.base("car", v155=True); lsd = self.r / host.LSD; t = lsd.read_text()
        boot = [l for l in t.splitlines(True) if "-Xbootclasspath/p:" in l][0]; lsd.write_text(t.replace(boot, boot + boot)); s = self.snap()
        out = self.run_("install", False); self.assertIn("V170_WIRELESS_CANNOT_MERGE=lsd", out); self.assertIn("NOTHING_CHANGED", out)
        self.assertEqual(self.snap(), s); self.assertFalse((self.r / "mnt/app/carplay-mu1367-openwl-s2").exists())
        self.assertEqual((self.sd / "Log/cpmap-v170/lsd-refused.sh").read_text(), lsd.read_text())

    def test_status_and_logs_change_nothing(self):
        self.base("car"); s = self.snap(); self.run_("status"); self.run_("logs"); self.assertEqual(self.snap(), s); self.assertFalse(self.restarted())


if __name__ == "__main__":
    unittest.main(verbosity=1)
