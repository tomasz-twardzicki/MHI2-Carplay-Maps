#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Host test of the assembled SD folder: test-host.py BUILD_DIR BASE_TEST5_R3_ZIP FIRMWARE_FIXTURE_DIR"""
import hashlib, os, re, shutil, subprocess, sys, tempfile, time, unittest, zipfile
from pathlib import Path

BUILD, BASE, FW = (Path(x).resolve() for x in sys.argv[1:4])
sys.argv[1:4] = []
sha = lambda b: hashlib.sha256(b).hexdigest()
JXE = "09167f1d0ae5340e992821bf92a56bcc5d45965b1dc24af3e4cc9d096a07507a"
JAR = "pmcp-wl-c5331c35.jar"
JARS = [JAR, "CarPlayMU1367Guidance-98b42bf4.jar", "CarPlayMU1367Audio-a01467e3.jar", "UITuningWireless-3671a0d9.jar"]
CAR_JARS = ["UITuning", "VCMenu", "CarPlayMU1367Guidance", "CarPlayMU1367Audio", "CarPlayMU1367NavIgnore", "CarPlayClusterControls"]
LSD, BUN = "mnt/app/eso/hmi/lsd/lsd.sh", "mnt/app/eso/hmi/lsd/config/bundles.properties"
CONN, WRAP = "mnt/system/etc/eso/production/connectivity.json", "mnt/ota/btstack_wrap.sh"
OLD = "Custom/carplay_mu1367_wireless_native/"
BRIDGE = "mnt/app/carplaymaps/altscreen-most-bridge"   # the layer puts the steady-PTS bridge here


def car_lsd():
    line = 'BOOTCLASSPATH="$BOOTCLASSPATH -Xbootclasspath/p:' + ":".join("$BASE_DIR/lsd/jars/%s.jar" % j for j in CAR_JARS) + '"\n'
    s = (FW / "stock-boot").read_text()
    return s.replace("$J9 $VMOPTIONS $BOOTCLASSPATH", line + "$J9 $VMOPTIONS $BOOTCLASSPATH").encode()


def old_merge(kind, data):
    with tempfile.TemporaryDirectory() as d, zipfile.ZipFile(BASE) as z:
        d = Path(d); (d / "m").write_bytes(z.read(OLD + "merge-wireless.sh")); (d / "i").write_bytes(data)
        subprocess.run(["/bin/sh", d / "m", kind, d / "i", d / "o"], check=True)
        return (d / "o").read_bytes()


def bases():
    stock = (FW / "stock-bundles").read_bytes(); conn = (FW / "connectivity.json").read_bytes()
    with zipfile.ZipFile(BASE) as z: wrap = z.read(OLD + "payload/btstack_wrap.sh")
    patched = conn.replace(b'"exec":"/eso/bin/apps/btstack"', b'"exec":"/mnt/ota/btstack_wrap.sh"')
    return {"car": {LSD: car_lsd(), BUN: stock, CONN: conn, BRIDGE: b"v1.5.5 bridge stand-in\n"},
            "test5": {LSD: old_merge("lsd", car_lsd()), BUN: old_merge("bundles", stock), CONN: patched, WRAP: wrap, BRIDGE: b"test5 bridge stand-in\n"}}


BASES = bases()


# the exact output lines of the unit's uaputl (strings in the binary)
UAPUTL = b"""#!/bin/ksh
case "$1" in
sys_info) echo 'System information = w8787-Ax, RF878X';;
sta_list) echo 'Number of STA = 0';;
sys_cfg_ssid) echo 'SSID = SECRETNAME';;
sys_cfg_protocol) echo 'PROTOCOL = WPA2 ';;
sys_cfg_wpa_passphrase) echo 'WPA passphrase = SECRETPASS';;
sys_cfg_channel) echo 'Mode    = Manual';echo 'Channel = 11';;
esac
"""


class T(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp()).resolve(); self.r = self.d / "unit"; self.sd = self.d / "sd"; self.t = self.d / "tools"
        self.t.mkdir(); shutil.copytree(BUILD / "sd-card", self.sd); self.p = self.sd / "Custom/carplay_mu1367_openwl"
        v = "#!/bin/ksh\ncase \"$1\" in */ifs/lsd.jxe) H=%s;; *) [ -f \"$1\" ] || exit 1;H=$(/usr/bin/openssl dgst -sha256 -r \"$1\") || exit 1;H=${H%%%% *};;esac\nif [ $# = 1 ];then echo $H;else [ \"$H\" = \"$2\" ];fi\n" % JXE
        pin = sha((self.p / "verify").read_bytes()); (self.p / "verify").write_text(v); (self.p / "verify").chmod(0o755)
        c = self.p / "payload-check.sh"; c.write_text(c.read_text().replace(pin, sha(v.encode())))
        self.tool("pidin", 'echo "777 mnt/app/eso/bin/apps/$(cat $CPMAP_TEST_ROOT/btname)"; echo "$(cat $CPMAP_TEST_ROOT/btpid) /x/btstack"')
        self.tool("ifconfig", 'echo "uap0: flags=8843<UP,BROADCAST,RUNNING>"')
        for n in ("sysctl", "slay", "on", "sync"): self.tool(n, "exit 0")
        self.env = dict(os.environ, PATH=str(self.t) + ":/bin:/usr/bin:/sbin:/usr/sbin", CPMAP_TEST_ROOT=str(self.r), CPMAP_TEST_SD=str(self.sd), CPMAP_TEST_TICK="0.1")

    def tearDown(self): shutil.rmtree(self.d)
    def tool(self, n, body): (self.t / n).write_text("#!/bin/ksh\n" + body + "\n"); (self.t / n).chmod(0o755)
    def put(self, path, data=b""): f = self.r / path; f.parent.mkdir(parents=True, exist_ok=True); f.write_bytes(data); return f

    def base(self, name):
        shutil.rmtree(self.r, ignore_errors=True)
        for path, data in BASES[name].items(): self.put(path, data).chmod(0o755 if path in (LSD, WRAP, BRIDGE) else 0o644)
        self.put("ifs/lsd.jxe", b"x"); self.put("mnt/app/carplaymaps/PROFILE", b"MU1367/791\n"); self.put("btname", b"other"); self.put("btpid", b"100\n")
        self.put("mnt/app/eso/bin/apps/btstack", (FW / "stock-btstack").read_bytes())
        u = self.put("mnt/app/armle/sbin/uaputl", UAPUTL); u.chmod(0o755)
        for d in ("ramdisk", "mnt/persist", "mnt/ota", "dev/shmem", "mnt/app/eso/hmi/lsd/jars"): (self.r / d).mkdir(parents=True, exist_ok=True)
        self.before = self.snap()

    def snap(self): return {str(f.relative_to(self.r)): (f.read_bytes(), f.stat().st_mode) for f in self.r.rglob("*") if f.is_file() and "carplay-mu1367-openwl-s2" not in str(f) and "ramdisk" not in str(f)}
    def act(self, a, ok=True, **env):
        x = subprocess.run(["/bin/ksh", self.p / "actions.sh", a, self.p], env=dict(self.env, **env), capture_output=True, text=True)
        self.assertEqual(x.returncode == 0, ok, a + "\n" + x.stdout + x.stderr); return x.stdout
    def original(self): self.assertEqual(self.snap(), self.before)
    def reboot(self): shutil.rmtree(self.r / "ramdisk"); (self.r / "ramdisk").mkdir()
    def flags(self): return sorted(f.name for f in (self.r / "mnt/persist/wlcp").iterdir())

    def test_install_and_uninstall_give_back_every_byte_on_both_bases(self):
        merged = {}
        for b in BASES:
            with self.subTest(base=b):
                self.base(b); self.act("install")
                lsd = (self.r / LSD).read_text(); merged[b] = (lsd, (self.r / BUN).read_text())
                self.assertEqual(self.flags(), ["BT_PROBE", "HMI_TRIAL"])
                self.assertNotRegex(lsd + merged[b][1], "OMONOB|CarPlayWireless|WirelessMaps|MU1367WirelessPhone")
                self.assertEqual(re.findall(r"^BOOTCLASSPATH=.*/p:(.*)\"$", lsd, re.M), ["${OPENWL}" + ":".join("$BASE_DIR/lsd/jars/%s.jar" % j for j in CAR_JARS)])
                self.assertIn(b'"exec":"/mnt/ota/btstack_wrap.sh"', (self.r / CONN).read_bytes())
                self.act("install", False); self.act("uninstall"); self.original()
                self.act("install"); self.act("uninstall"); self.original()
        self.assertEqual(merged["car"][0], merged["test5"][0])
        norm = lambda s: [re.sub(r"\s", "", l) for l in s.splitlines()]
        self.assertEqual(norm(merged["car"][1]), norm(merged["test5"][1]))

    def test_every_write_failure_and_power_cut_restores(self):
        keys = re.search(r"KEYS='(.*)'", (self.p / "control.sh").read_text()).group(1).split()
        for b in BASES:
            for k in keys:
                with self.subTest(base=b, key=k):
                    self.base(b); self.act("install", False, CPMAP_TEST_FAIL_AFTER_KEY=k); self.original()
                    self.base(b); self.act("install", False, CPMAP_TEST_INTERRUPT_AFTER_KEY=k)
                    saved = self.r / "mnt/app/carplay-mu1367-openwl-s2"
                    self.act("recover"); self.original(); self.assertEqual((saved / "STATE").read_text(), "removed\n")

    def test_refusals_change_nothing(self):
        def no(reason): s = self.snap(); self.assertIn(reason, self.act("install", False)); self.assertEqual(s, self.snap())
        self.base("car"); (self.r / "mnt/app/eso/bin/apps/btstack").write_bytes(b"x"); no("UNSUPPORTED_BLUETOOTH_BASE")
        self.base("car"); self.put(WRAP, BASES["test5"][WRAP]); no("UNSUPPORTED_BLUETOOTH_BASE")
        self.base("test5"); self.put(WRAP, b"edited"); no("UNSUPPORTED_BLUETOOTH_BASE")
        self.base("car"); self.put("mnt/app/carplaymaps/PROFILE", b"MU1367/790\n"); no("MU1367_PROFILE_REQUIRED")
        self.base("car"); self.put("mnt/persist/wlcp/x"); no("UNKNOWN_EARLIER_FILES")
        self.base("car"); self.put("mnt/app/eso/hmi/lsd/jars/UITuning.jar", b"other version"); no("UNSUPPORTED_UI_TUNING_VERSION")
        self.base("car"); self.put("dev/ipod0"); no("DISCONNECT_PHONES")
        self.base("car"); self.put(LSD, (FW / "stock-boot").read_bytes()); self.before = self.snap(); self.act("install", False); self.original()

    def hmi(self, mode="normal", lives=False):
        s = (self.r / LSD).read_text(); s = s[s.index("# OPENWL_BEGIN"):s.index("# OPENWL_END")]
        self.assertIn("sleep 180 &&", s); s = s.replace("sleep 180 &&", "sleep 0 &&" if lives else "false &&")
        s = re.sub(r"(?<![\w$])/(mnt|ramdisk)/", lambda m: "%s/%s/" % (self.r, m.group(1)), s)
        x = subprocess.run(["/bin/ksh", "-c", "BOOTCLASSPATH=a;BASE_DIR=%s/mnt/app/eso/hmi\n%s\necho \"$BOOTCLASSPATH\"" % (self.r, s)], env=dict(self.env, RUN_MODE=mode), capture_output=True, text=True, check=True)
        self.assertEqual(x.stderr, ""); got = x.stdout.split("/p:", 1)[1].split(":")
        on = [g.rsplit("/", 1)[1] for g in got[:4]] == JARS
        self.assertEqual(sum("pmcp-wl" in g or "-98b42bf4" in g or "-a01467e3" in g or "UITuningWireless" in g for g in got), 4 if on else 0); return on

    def bt(self):
        s = (self.r / WRAP).read_text()
        s = s.replace("REAL=/eso/bin/apps/btstack", "REAL=%s/real" % self.r)
        s = re.sub(r"=/(mnt|ramdisk)/", lambda m: "=%s/%s/" % (self.r, m.group(1)), s)
        real = self.put("real", b'#!/bin/ksh\necho "${WLCP_BTHOOK:-plain} ${LD_PRELOAD##*/} $*"\n'); real.chmod(0o755)
        self.put("mnt/app/wlcp/bt/wlcp-guard.sh", b"exit 0\n")
        f = self.put("wrap-test", s.encode())
        # the 90 s survival timer is not under test; DYLD ignores LD_PRELOAD
        x = subprocess.run(["/bin/ksh", f, "-a", "b"], env=dict(self.env, PATH=self.env["PATH"]), capture_output=True, text=True, timeout=30)
        self.assertEqual(x.stderr, ""); return x.stdout.split()

    def test_trial_switches_clear_themselves(self):
        self.tool("sleep", "exit 1"); self.base("car"); self.act("install")
        P = "mnt/persist/wlcp/"
        self.assertFalse(self.hmi("swdl")); self.assertIn("HMI_TRIAL", self.flags())
        self.assertTrue(self.hmi()); self.assertFalse(self.hmi())
        g = self.r / "mnt/app/eso/hmi/lsd/jars" / JARS[1]; self.put("mnt/persist/wlcp/HMI_TRIAL"); g.rename(str(g) + "x"); self.assertFalse(self.hmi()); Path(str(g) + "x").rename(g); self.assertTrue(self.hmi())
        self.assertEqual(self.bt(), ["probe", "libwlcp_bthook_probe.so", "-a", "b"]); self.assertEqual(self.bt(), ["plain", "-a", "b"])
        self.assertEqual(self.flags(), [])
        self.reboot(); self.assertEqual(self.bt()[0], "plain"); self.assertFalse(self.hmi())
        for f in ("ENABLED", "BT_TRIAL", "HMI_TRIAL"): self.put(P + f)
        self.assertEqual(self.bt()[:2], ["bridge", "libwlcp_bthook_bridge.so"]); self.assertEqual(self.flags(), ["ENABLED", "HMI_TRIAL"])
        self.put("ramdisk/wlcp/wlcp-guard.pid", b"999999\n")
        self.assertEqual(self.bt()[0], "plain"); self.assertTrue((self.r / "ramdisk/wlcp/bt-off").exists()); self.assertTrue((self.r / "ramdisk/wlcp/wlcp-guard.stop").exists())
        self.reboot(); self.assertEqual(self.bt()[0], "plain")
        self.put(P + "KEEP")
        for _ in range(2): self.reboot(); self.assertEqual(self.bt()[0], "bridge"); self.assertTrue(self.hmi())
        self.put(P + "BT_DISABLED"); self.reboot(); self.assertEqual(self.bt()[0], "plain")

    def test_three_short_starts_switch_a_kept_install_off(self):
        self.base("car"); self.act("install"); self.act("status")
        w = self.r / "mnt/persist/wlcp"; (w / "HMI_TRIAL").unlink(); self.put("mnt/persist/wlcp/KEEP")
        self.assertEqual([self.hmi() for _ in range(5)], [True, True, True, False, False])
        self.assertFalse((w / "KEEP").exists()); self.assertIn("switched itself off", self.act("status"))
        # a start that lives on clears the count; a damaged count falls back
        (w / "FELL_BACK").unlink(); self.put("mnt/persist/wlcp/KEEP")
        for _ in range(6):
            self.assertTrue(self.hmi(lives=True)); n = 0
            while (w / "STARTS").exists() and n < 100: time.sleep(.05); n += 1
            self.assertFalse((w / "STARTS").exists())
        self.put("mnt/persist/wlcp/STARTS", b""); self.assertFalse(self.hmi()); self.assertFalse((w / "KEEP").exists())

    def test_menu_buttons_reach_the_same_actions_from_both_processors(self):
        menu = (self.sd / "Toolbox/GEM/openwl-wireless.esd").read_text()
        names = re.findall(r"scripts/mqb/(\S+)\"", menu); self.assertEqual(sorted(names), sorted(f.name for f in (self.sd / "Toolbox/scripts").iterdir())); self.assertEqual(len(names), 9)
        self.tool("on", 'echo "ON $*"'); self.d.joinpath("ifs").mkdir()
        for side in ("rcc", "mmx"):
            root = self.d / ("net/mmx" if side == "rcc" else "."); p = root / "fs/sdb0/Custom/carplay_mu1367_openwl"; p.mkdir(parents=True); (p / "actions.sh").write_text('echo "RAN $*"\n')
            if side == "mmx": (self.d / "ifs/lsd.jxe").write_text("x")
            for n in names:
                s = (self.sd / "Toolbox/scripts" / n).read_text(); act = n[7:-3].replace("_", "-")
                s = s.replace("/ifs/", "%s/ifs/" % self.d).replace("N=/net/mmx", "N=%s/net/mmx" % self.d)
                if side == "mmx": s = s.replace("/fs/sd", "%s/fs/sd" % self.d)
                f = self.d / "button"; f.write_text(s)
                x = subprocess.run(["/bin/ksh", f], env=self.env, capture_output=True, text=True); self.assertEqual(x.returncode, 0, x.stderr)
                path = "/fs/sdb0/Custom/carplay_mu1367_openwl"
                self.assertEqual(x.stdout.strip(), "ON -f mmx /bin/ksh %s/actions.sh %s %s" % (path, act, path) if side == "rcc" else "RAN %s %s%s" % (act, self.d, path))
        (p / "actions.sh").unlink(); self.assertIn("SD_NOT_FOUND", subprocess.run(["/bin/ksh", f], env=self.env, capture_output=True, text=True).stdout)

    def test_installs_after_an_uninstalled_earlier_build_and_keeps_its_snapshot(self):
        for base in BASES:
            self.base(base); self.act("install"); self.act("uninstall"); self.reboot()
            root = self.r / "mnt/app/carplay-mu1367-openwl-s2"; (root / "VERSION").write_text("MU1367-openwl-s2-r3-000000000000\n")
            self.act("install"); self.assertTrue((root.parent / (root.name + ".removed-0") / "BACKUPS_READY").is_file())
            self.act("uninstall"); self.original(); self.reboot(); self.act("install"); self.act("uninstall"); self.original()

    def test_reinstalls_this_build_after_its_removal_and_a_changed_base(self):
        # v1.7.0-e tester: wireless removed, OEM restore + v1.5.5 reinstall changed a file -> PREVIOUS_BASELINE_CHANGED
        for state in ("removed", "prepared"):   # prepared: an install stopped before its first file commit
            with self.subTest(state=state):
                self.base("car"); self.act("install"); self.act("uninstall"); self.reboot(); self.original()
                root = self.r / "mnt/app/carplay-mu1367-openwl-s2"; (root / "STATE").write_text(state + "\n")
                self.put(BRIDGE, b"reinstalled bridge\n").chmod(0o755); self.before = self.snap()
                self.act("install"); self.assertTrue((root.parent / (root.name + ".removed-0") / "BACKUPS_READY").is_file())
                self.act("uninstall"); self.original()

    def test_guard_starts_the_map_supervisor_clean_and_config_turns_the_features_on(self):
        s = (self.p / "payload/wlcp-guard.sh").read_text(); s = s[s.index("MAPS=/mnt"):]; s = s[:s.index("\nfi\n") + 4]
        sup = self.put("sup", b'#!/bin/ksh\necho "${WLCP_BTHOOK:-none} ${LD_PRELOAD:-none} $CPVC_CLUSTER_PROFILE" > "$CPMAP_TEST_ROOT/ran"\n')
        s = 'glog(){ echo "$1"; }\nWLCP_BTHOOK=bridge;export WLCP_BTHOOK\n' + s.replace("/mnt/app/carplaymaps/carplay-cluster-supervisor", str(sup)) + "wait\n"
        go = lambda: subprocess.run(["/bin/ksh", "-c", s], env=self.env, capture_output=True, text=True, check=True).stdout
        self.assertIn("not installed", go()); sup.chmod(0o755); self.assertIn("pid", go()); self.assertEqual((self.r / "ran").read_text(), "none none 791\n")
        conf = lambda n: dict(l.split(" = ", 1) for l in (self.p / "payload" / n).read_text().splitlines() if l[:1] != "#" and " = " in l)
        a, w = conf("airplayd.conf"), conf("wlcpd.conf")
        self.assertEqual((a["cluster_enable"], a["cluster_map"], w["now_playing"], w["wcp_dir"], w["rg_mailbox_path"]), ("yes", "yes", "yes", "/ramdisk/wcp-rg", "/ramdisk/wcp-rg/latest.bin"))
        self.assertEqual((w["rg_mailbox_component"], a["alt_keyframe_frames"], a["prio_main"], a["keyframe_min_ms"]), ("1", "5", "13", "100"))   # 5 with the steady bridge: s3-r5
        self.base("car"); self.act("install"); self.assertEqual((self.r / BRIDGE).read_bytes(), (self.p / "payload/altscreen-most-bridge").read_bytes())
        self.assertTrue(os.access(self.r / BRIDGE, os.X_OK)); self.act("uninstall"); self.original()   # 150 froze the AID map (s3-r2), 10 smudged it (s3-r3)   # the wireless reader ignores every other component

    def test_steps_are_gated_and_the_password_is_never_logged(self):
        self.base("car"); self.act("check", False); self.act("install"); self.act("check", False); self.act("radio-test", False); self.act("arm", False); self.act("keep", False)
        self.put("ramdisk/openwl-hmi", ("hmi=/x/%s:" % JAR).encode()); self.put("ramdisk/wlcp/bt-probe-ok"); self.act("check"); self.act("arm", False)
        u = self.r / "mnt/app/armle/sbin/uaputl"; good = u.read_bytes()
        u.write_bytes(good + b'[ "$1" != sys_cfg_protocol ] || echo 200 > "$CPMAP_TEST_ROOT/btpid"\n')
        self.assertIn("RADIO_RESET_AFTER_sys_cfg_protocol", self.act("radio-test", False)); self.act("arm", False)
        u.write_bytes(b"#!/bin/ksh\necho error\n"); self.assertIn("RADIO_UNEXPECTED_REPLY_sys_info", self.act("radio-test", False))
        u.write_bytes(good + b"exit 1\n"); self.assertIn("RADIO_UNEXPECTED_REPLY_sys_info", self.act("radio-test", False))
        u.write_bytes(b"#!/bin/ksh\nsleep 3\n"); self.assertIn("RADIO_NO_REPLY_sys_info", self.act("radio-test", False))
        u.write_bytes(good.replace(b"= WPA2 ", b"= WPA/WPA2 ")); self.assertIn("RADIO_UNSUPPORTED_SECURITY", self.act("radio-test", False)); self.act("arm", False)
        u.write_bytes(good); self.put("btpid", b"100\n"); x = self.act("radio-test"); self.assertIn("PROTOCOL = WPA2", x); self.assertIn("SSID = (hidden)", x); self.act("arm"); self.act("keep", False)
        self.assertEqual(set(self.flags()) - {"CHECK_OK", "RADIO_OK"}, {"ENABLED", "HMI_TRIAL", "BT_TRIAL", "VIDEO_ON", "AUDIO_ON", "MIC_ON", "BT_CLIENT_ON", "BT_RELEASE_ON"})
        self.put("ramdisk/wlcp/bt-trial"); self.put("ramdisk/wlcp/run/x", b"IDENTITY"); self.put("ramdisk/wcp-rg/nowplaying.bin", b"SECRETNAME"); self.put("ramdisk/uitune-p1a.status", b"method=4\napp=SECRETNAME\nmedia_cover=/x/SECRETNAME.png\nerrors=0\n"); self.put("ramdisk/altscreen-most-bridge.log", b"bridge"); self.put("ramdisk/carplay-altstream.ready", b"openwl"); self.act("keep"); self.act("arm", False); self.act("status"); self.act("logs"); self.act("uninstall", False); (self.r / "ramdisk/carplay-altstream.ready").unlink(); self.act("uninstall"); self.original()
        self.assertTrue(list((self.sd / "Log").rglob("altscreen-most-bridge.log")))
        self.assertEqual({f.read_text() for f in (self.sd / "Log").rglob("uitune-p1a.status") if f.stat().st_size}, {"method=4\nerrors=0\n"})
        for f in (self.sd / "Log").rglob("*"):
            if f.is_file(): self.assertNotRegex(f.read_bytes(), b"SECRETPASS|SECRETNAME|IDENTITY")


if __name__ == "__main__": unittest.main()
