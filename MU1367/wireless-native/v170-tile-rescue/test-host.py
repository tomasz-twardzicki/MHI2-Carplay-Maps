#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Host test of rescue.sh in a filesystem fixture (CPMAP_TEST_ROOT), with the real merge-openwl.sh from the v1.7.0-e card.
import hashlib, os, subprocess, tempfile, unittest, zipfile
from pathlib import Path

H = Path(__file__).resolve().parent
BASE = H.parent / "dist/v1.7.0-e-c07e6e6b/CarPlay_Maps_VC_MU1367_791_v1.7.0-e.zip"
JAR = b"uituning jar"
JAR_SHA = hashlib.sha256(JAR).hexdigest()
STOCK = '#!/bin/ksh\nBASE_DIR=/mnt/app/eso/hmi\nBOOTCLASSPATH="$BOOTCLASSPATH -Xbootclasspath/p:$BASE_DIR/lsd/jars/VCMenu.jar"\n$J9 $VMOPTIONS $BOOTCLASSPATH -jxe:lsd.jxe\n'
WITH = STOCK.replace("/p:", "/p:$BASE_DIR/lsd/jars/UITuning.jar:")
VERIFY = '#!/bin/sh\n[ -f "$1" ] || exit 1\nH=$(shasum -a 256 "$1");H=${H%% *}\nif [ $# = 1 ];then echo $H;else [ "$H" = "$2" ];fi\n'


class Rescue(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory(); t = Path(self.t.name)
        self.r, self.sd = t / "root", t / "sd"
        owl = self.sd / "Custom/carplay_mu1367_openwl"; owl.mkdir(parents=True)
        with zipfile.ZipFile(BASE) as z: (owl / "merge-openwl.sh").write_bytes(z.read("Custom/carplay_mu1367_openwl/merge-openwl.sh"))
        (owl / "verify").write_text(VERIFY); (owl / "verify").chmod(0o755)
        self.p = self.sd / "Custom/carplay_mu1367_v170_rescue"; self.p.mkdir()
        (self.p / "rescue.sh").write_bytes((H / "rescue.sh").read_bytes())
        for d in ("ramdisk", "dev/shmem", "mnt/app/eso/hmi/lsd/jars", "mnt/app/ui-tuning/01-audio-tile/backup"): (self.r / d).mkdir(parents=True)
        self.u = self.r / "mnt/app/ui-tuning/01-audio-tile"
        (self.u / "control.sh").write_text("BUILD=x\nJAR_SHA=%s\n" % JAR_SHA); (self.u / "STATE").write_text("installed\n")
        (self.u / "backup/boot").write_text(STOCK)
        self.lsd, self.jar = self.r / "mnt/app/eso/hmi/lsd/lsd.sh", self.r / "mnt/app/eso/hmi/lsd/jars/UITuning.jar"
        self.lsd.write_text(STOCK); self.jar.write_bytes(JAR)   # the broken unit: entry gone, record installed

    def tearDown(self): self.t.cleanup()

    def run_it(self, ok=True):
        env = dict(os.environ, CPMAP_TEST_ROOT=str(self.r), CPMAP_TEST_SD=str(self.sd))
        p = subprocess.run(["/bin/ksh", str(self.p / "rescue.sh"), str(self.p)], env=env, capture_output=True, text=True)
        self.assertEqual(p.returncode == 0, ok, p.stdout + p.stderr); return p.stdout

    def test_closes_the_stuck_record_and_keeps_the_boot_file(self):
        out = self.run_it()
        self.assertIn("RESCUE_MEDIA_TILE_RECORD_CLOSED", out); self.assertIn("RESCUE_WIRELESS_MERGE_NOW=OK", out)
        self.assertEqual((self.u / "STATE").read_text(), "removed\n"); self.assertFalse(self.jar.exists())
        self.assertEqual(self.lsd.read_text(), STOCK); self.assertFalse((self.r / "ramdisk/.carplay-guidance-install-lock").exists())
        d = self.sd / "Log/cpmap-v170/rescue-0"
        self.assertEqual((d / "lsd.sh").read_text(), STOCK); self.assertTrue((d / "media-tile.boot").is_file())
        self.assertIn("RESCUE_NOTHING_TO_FIX", self.run_it())   # a second run changes nothing and saves rescue-1
        self.assertTrue((self.sd / "Log/cpmap-v170/rescue-1/summary.txt").is_file())

    def test_a_healthy_tile_is_left_alone(self):
        self.lsd.write_text(WITH); self.assertIn("RESCUE_NOTHING_TO_FIX", self.run_it())
        self.assertEqual((self.u / "STATE").read_text(), "installed\n"); self.assertTrue(self.jar.exists())

    def test_refusals_change_nothing(self):
        cases = {"UNKNOWN_UITUNING_JAR": lambda: self.jar.write_bytes(b"other"),
                 "REMOVE_OR_RECOVER_WIRELESS_FIRST": lambda: (self.r / "mnt/app/carplay-mu1367-openwl-s2").mkdir() or (self.r / "mnt/app/carplay-mu1367-openwl-s2/STATE").write_text("installed\n"),
                 "DISCONNECT_PHONES": lambda: (self.r / "dev/ipod0").write_text(""),
                 "MORE_THAN_ONE_UITUNING_ENTRY": lambda: self.lsd.write_text(WITH + WITH),
                 "OPERATION_LOCKED": lambda: (self.r / "ramdisk/.carplay-guidance-install-lock").mkdir()}
        for name, spoil in cases.items():
            with self.subTest(name):
                self.tearDown(); self.setUp(); spoil(); jar = self.jar.read_bytes(); lsd = self.lsd.read_text()
                self.assertIn(name, self.run_it(False))
                self.assertEqual((self.u / "STATE").read_text(), "installed\n"); self.assertEqual(self.jar.read_bytes(), jar); self.assertEqual(self.lsd.read_text(), lsd)

    def test_reports_a_boot_file_the_wireless_merge_refuses(self):
        self.lsd.write_text(STOCK + STOCK.splitlines(True)[2]); self.assertIn("RESCUE_WIRELESS_MERGE_NOW=FAIL_9", self.run_it())


if __name__ == "__main__":
    unittest.main()
