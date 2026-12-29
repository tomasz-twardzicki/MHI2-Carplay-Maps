#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Host test of the assembled SD folder: test-host.py BUILD_DIR BASE_TEST5_R3_ZIP FIRMWARE_FIXTURE_DIR"""
import hashlib, os, re, shutil, subprocess, sys, tempfile, unittest, zipfile
from pathlib import Path

BUILD, BASE, FW = (Path(x).resolve() for x in sys.argv[1:4])
sys.argv[1:4] = []
sha = lambda b: hashlib.sha256(b).hexdigest()
JXE = "09167f1d0ae5340e992821bf92a56bcc5d45965b1dc24af3e4cc9d096a07507a"
JAR = "pmcp-wl-f5ae0688.jar"
JARS = [JAR, "CarPlayMU1367Guidance-53674a91.jar", "CarPlayMU1367Audio-a01467e3.jar", "UITuningWireless-3671a0d9.jar"]
ON = ["BT_CLIENT_ON", "BT_RELEASE_ON", "ENABLED", "HFP_DROP_ON"]   # install: on from the next start
CAR_JARS = ["UITuning", "VCMenu", "CarPlayMU1367Guidance", "CarPlayMU1367Audio", "CarPlayMU1367NavIgnore", "CarPlayClusterControls"]
LSD, BUN = "mnt/app/eso/hmi/lsd/lsd.sh", "mnt/app/eso/hmi/lsd/config/bundles.properties"
CONN, WRAP = "mnt/system/etc/eso/production/connectivity.json", "mnt/ota/btstack_wrap.sh"
OLD = "Custom/carplay_mu1367_wireless_native/"
BRIDGE = "mnt/app/carplaymaps/altscreen-most-bridge"   # the layer puts the steady-PTS bridge here (790: the omonob 790 bridge)
CORE, PROF, SUP = "mnt/app/carplaymaps/core.so", "mnt/app/carplaymaps/PROFILE", "mnt/app/carplaymaps/carplay-cluster-supervisor"
P790 = "-790-" in (BUILD / "sd-card/Custom/carplay_mu1367_openwl/VERSION").read_text()   # the AID 790 build also swaps core.so and PROFILE
# v1.5.5's own core, and the layer's (cable keyframe interval 4, dash thread priority 13)
CORE4 = (BUILD / "sd-card/Custom/carplay_mu1367_openwl/payload/core.so").read_bytes()
with zipfile.ZipFile(BASE) as _z: CORE155, SUP155 = _z.read("Custom/carplay_mu1367_guidance_v3/7/core.so"), _z.read("Custom/carplay_mu1367_settings/carplay-cluster-supervisor")
assert sha(SUP155) == "350f617c5618046cef806d38c66a422fe5ac7d34ded50b70393d72f8582c4794"
assert sha(CORE155) == "8a5dc031692235ac6f12ad29aec03199f916db7ce0ed2de93e351be931b9e05f"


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
        self.put("ifs/lsd.jxe", b"x"); self.put(PROF, b"MU1367/791\n"); self.put(CORE, CORE155); self.put(SUP, SUP155).chmod(0o755); self.put("btname", b"other"); self.put("btpid", b"100\n")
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
                self.assertEqual(self.flags(), ON)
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

    def stop_before_prepared(self, keep_pairing=False):
        self.base("car")
        if keep_pairing:
            self.put("mnt/persist/wlcp/KEPT_FOR_UPGRADE")
            self.put("mnt/persist/wlcp/pairing/keys", b"pairing")
            self.before = self.snap()
        root = self.r / "mnt/app/carplay-mu1367-openwl-s2"
        (self.sd / "failed-once").unlink(missing_ok=True)
        self.tool("mv", '''state=$CPMAP_TEST_ROOT/mnt/app/carplay-mu1367-openwl-s2/STATE
if [ "$2" = "$state" ] && [ "$1" = "$state.new" ] && [ "$(cat "$1")" = prepared ] &&
   [ ! -e "$CPMAP_TEST_SD/failed-once" ];then
    : > "$CPMAP_TEST_SD/failed-once"
    exit 1
fi
exec /bin/mv "$@"''')
        self.assertIn("PREPARE_TRANSACTION", self.act("install", False))
        self.assertTrue((root / "BACKUPS_READY").is_file())
        self.assertEqual((root / "STATE").read_text(), "collecting\n")
        self.assertEqual((root / "STATE.new").read_text(), "prepared\n")
        for name in ("stage", "installed.index", "installed.index.sha256"):
            self.assertFalse((root / name).exists())
        self.original()
        self.reboot()
        return root

    def test_recover_when_prepared_rename_fails_after_sealing(self):
        for keep in (False, True):
            with self.subTest(keep_pairing=keep):
                root = self.stop_before_prepared(keep)
                self.assertIn("PREPARED_SNAPSHOT_RETAINED", self.act("recover"))
                self.assertEqual((root / "STATE").read_text(), "removed\n")
                self.original()
                self.reboot()
                self.act("install")
                self.assertEqual((root / "STATE").read_text(), "installed\n")

    def test_recover_when_sealed_collector_is_not_pristine(self):
        saved = "mnt/app/carplay-mu1367-openwl-s2/"
        for path in (BRIDGE, "mnt/app/wlcp/unknown", saved + "backup.index", saved + "installed.index", saved + "STATE.new"):
            with self.subTest(path=path):
                root = self.stop_before_prepared()
                changed = self.put(path, b"foreign")
                self.act("recover", False)
                self.assertEqual((root / "STATE").read_text(), "collecting\n")
                self.assertEqual(changed.read_bytes(), b"foreign")

    def test_refusals_change_nothing(self):
        def no(reason): s = self.snap(); self.assertIn(reason, self.act("install", False)); self.assertEqual(s, self.snap())
        self.base("car"); (self.r / "mnt/app/eso/bin/apps/btstack").write_bytes(b"x"); no("UNSUPPORTED_BLUETOOTH_BASE")
        self.base("car"); self.put(WRAP, BASES["test5"][WRAP]); no("UNSUPPORTED_BLUETOOTH_BASE")
        self.base("test5"); self.put(WRAP, b"edited"); no("UNSUPPORTED_BLUETOOTH_BASE")
        self.base("car"); self.put(PROF, b"MU1367/790\n"); no("UNEXPECTED_PREIMAGE" if P790 else "MU1367_PROFILE_REQUIRED")
        self.base("car"); self.put(PROF, b"MU1367/790 \n"); no("MU1367_PROFILE_REQUIRED")
        self.base("car"); self.put("mnt/persist/wlcp/x"); no("UNKNOWN_EARLIER_FILES")
        self.base("car"); self.put("mnt/ota/wlcp/x"); no("UNKNOWN_EARLIER_FILES")
        self.base("car"); self.put("mnt/app/eso/hmi/lsd/jars/UITuning.jar", b"other version"); no("UNSUPPORTED_UI_TUNING_VERSION")
        self.base("car"); self.put("dev/ipod0"); no("DISCONNECT_PHONES")
        self.base("car"); self.put(LSD, (FW / "stock-boot").read_bytes()); self.before = self.snap(); self.act("install", False); self.original()

    def hmi(self, mode="normal"):
        s = (self.r / LSD).read_text(); s = s[s.index("# OPENWL_BEGIN"):s.index("# OPENWL_END")]
        s = re.sub(r"(?<![\w$])/(mnt|ramdisk)/", lambda m: "%s/%s/" % (self.r, m.group(1)), s)
        x = subprocess.run(["/bin/ksh", "-c", "BOOTCLASSPATH=a;BASE_DIR=%s/mnt/app/eso/hmi\n%s\necho \"$BOOTCLASSPATH\"" % (self.r, s)], env=dict(self.env, RUN_MODE=mode), capture_output=True, text=True, check=True)
        self.assertEqual(x.stderr, ""); got = x.stdout.split("/p:", 1)[1].split(":")
        on = [g.rsplit("/", 1)[1] for g in got[:4]] == JARS
        self.assertEqual(sum("pmcp-wl" in g or "-53674a91" in g or "-a01467e3" in g or "UITuningWireless" in g for g in got), 4 if on else 0); return on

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

    def test_wireless_starts_every_time_while_enabled(self):
        self.base("car"); self.act("install")
        P = "mnt/persist/wlcp/"
        self.assertFalse(self.hmi("swdl"))
        for _ in range(4): self.reboot(); self.assertTrue(self.hmi()); self.assertEqual(self.bt()[:2], ["bridge", "libwlcp_bthook_bridge.so"])
        self.assertEqual(self.flags(), ON)   # nothing is used up by a start
        g = self.r / "mnt/app/eso/hmi/lsd/jars" / JARS[1]; g.rename(str(g) + "x"); self.assertFalse(self.hmi()); Path(str(g) + "x").rename(g); self.assertTrue(self.hmi())
        # upstream's crash guard: a btstack restart while the guard runs falls back to the factory stack for this start
        self.put("ramdisk/wlcp/wlcp-guard.pid", b"999999\n")
        self.assertEqual(self.bt()[0], "plain"); self.assertTrue((self.r / "ramdisk/wlcp/bt-off").exists()); self.assertTrue((self.r / "ramdisk/wlcp/wlcp-guard.stop").exists())
        self.reboot(); self.assertEqual(self.bt()[0], "bridge")
        self.put(P + "BT_DISABLED"); self.reboot(); self.assertEqual(self.bt()[0], "plain"); (self.r / P / "BT_DISABLED").unlink()
        (self.r / P / "ENABLED").unlink(); self.reboot(); self.assertEqual(self.bt()[0], "plain"); self.assertFalse(self.hmi())

    def test_upgrade_keeps_the_pairing_for_the_next_install(self):
        for base in BASES:
            with self.subTest(base=base):
                self.base(base); self.act("install")
                w = self.r / "mnt/persist/wlcp"
                self.put("mnt/persist/wlcp/identity/airplayd.conf", b"name = MHI2 CarPlay\n"); self.put("mnt/persist/wlcp/pairing/keys", b"KEYS")
                for f in ("KEEP", "STARTS", "VIDEO_ON", "FELL_BACK", "DNSMASQ_AUTH_OFF"): self.put("mnt/persist/wlcp/" + f)   # v1.7.0-e and retired switches; DNSMASQ_AUTH_OFF: up to v1.7.2-e
                self.act("gps-off")   # the user's choice: kept
                self.put("mnt/ota/wlcp/logs/x.log", b"log")
                self.act("upgrade")
                root = self.r / "mnt/app/carplay-mu1367-openwl-s2"; self.assertEqual((root / "STATE").read_text(), "removed\n")
                self.assertFalse((self.r / "mnt/app/wlcp").exists()); self.assertFalse((self.r / "mnt/ota/wlcp").exists())
                self.assertEqual(sorted(str(f.relative_to(w)) for f in w.rglob("*") if f.is_file()),
                                 ["BT_CLIENT_ON", "BT_RELEASE_ON", "CAR_GPS_OFF", "HFP_DROP_ON", "KEPT_FOR_UPGRADE", "identity/airplayd.conf", "pairing/keys"])
                self.assertEqual({k: v for k, v in self.snap().items() if "mnt/persist/wlcp" not in k}, self.before)
                self.reboot(); self.act("install")
                self.assertEqual(self.flags(), sorted(ON + ["CAR_GPS_OFF", "identity", "pairing"])); self.assertEqual((w / "pairing/keys").read_bytes(), b"KEYS")
                self.act("uninstall"); self.original()

    def test_car_gps_and_address_switches(self):
        self.base("car")
        for a in ("gps-off", "address-on"): self.assertIn("NOT_INSTALLED", self.act(a, False))
        self.original(); self.act("install"); out = self.act("status"); self.assertIn("CAR_GPS=on\n", out); self.assertIn("ADDRESS_FIX=on\n", out)
        for a, f, s in (("gps", "CAR_GPS_OFF", "CAR_GPS"), ("address", "DNSMASQ_AUTH_OFF", "ADDRESS_FIX")):
            self.act(a + "-off"); self.assertEqual(self.flags(), sorted(ON + [f])); self.assertIn(s + "=off (menu)", self.act("status"))
            self.act(a + "-on"); self.act(a + "-on"); self.assertEqual(self.flags(), ON)
        self.assertIn('DA_OFF=$P/DNSMASQ_AUTH_OFF\n', (self.p / "payload/wlcp-guard.sh").read_text())   # the names the guard and wlcpd read
        self.assertIn(b"/mnt/persist/wlcp/CAR_GPS_OFF\0", (self.p / "payload/wlcpd").read_bytes())
        self.act("gps-off"); self.act("uninstall"); self.original()

    def test_guard_adds_the_units_name_icon_and_driver_side(self):
        s = (self.p / "payload/wlcp-guard.sh").read_text(); s = s[s.index("g_unit() {"):s.index("g_compose() {")]
        s = re.sub(r"(?<![\w$])/(etc|ramdisk|mnt)/", lambda m: "%s/%s/" % (self.r, m.group(1)), s)
        go = lambda c: dict(l.split(" = ", 1) for l in subprocess.run(["/bin/ksh", "-c", s + "g_unit " + c], env=self.env, capture_output=True, text=True, check=True).stdout.splitlines())
        icon = "etc/eso/media/carplay_oemicon.png"
        self.assertEqual(go("wd"), {"name": "Volkswagen"}); self.assertEqual(go("bj"), {"name": "Volkswagen"}); self.assertEqual(go("ap"), {"name": "Volkswagen"})
        self.put(icon, b"\x89PNG" + b"x" * 5262); self.put("mnt/persist/cpmap-driver-side.state", b"CPDS1\n2\n")
        self.assertEqual(go("ap"), {"name": "Volkswagen", "oem_icon_file": "%s/%s" % (self.r, icon), "oem_icon_label": "Volkswagen", "right_hand_drive": "yes"})
        self.assertEqual(go("wd"), {"name": "Volkswagen"})
        self.put("ramdisk/cpmap-driver-side.state", b"CPDS1\n1\n"); self.assertEqual(go("ap")["right_hand_drive"], "no")   # RAM copy first
        self.put("ramdisk/cpmap-driver-side.state", b"junk\n"); self.assertEqual(go("ap")["right_hand_drive"], "yes")   # a bad one is skipped
        self.put(icon, b"x" * 8193); self.assertNotIn("oem_icon_file", go("ap"))   # too big for /info: the card's own icon stays
        # the compose line puts these after the identity, so they win (each daemon takes the last value of a key)
        self.assertIn("{ cat $_c_t $IDD/$_c_n.conf && g_unit $1; } > $_c_r.new", (self.p / "payload/wlcp-guard.sh").read_text())

    def test_menu_buttons_reach_the_same_actions_from_both_processors(self):
        menu = (self.sd / "Toolbox/GEM/openwl-wireless.esd").read_text()
        names = re.findall(r"scripts/mqb/(\S+)\"", menu); self.assertEqual(sorted(names), sorted(f.name for f in (self.sd / "Toolbox/scripts").iterdir())); self.assertEqual(len(names), 5)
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
        self.assertIn("not installed", go()); sup.chmod(0o755); self.assertIn("pid", go()); self.assertEqual((self.r / "ran").read_text(), "none none %s\n" % ("790" if P790 else "791"))
        conf = lambda n: dict(l.split(" = ", 1) for l in (self.p / "payload" / n).read_text().splitlines() if l[:1] != "#" and " = " in l)
        a, w = conf("airplayd.conf"), conf("wlcpd.conf")
        self.assertEqual((a["cluster_enable"], a["cluster_map"], w["now_playing"], w["wcp_dir"], w["rg_mailbox_path"]), ("yes", "yes", "yes", "/ramdisk/wcp-rg", "/ramdisk/wcp-rg/latest.bin"))
        self.assertEqual((w["rg_mailbox_component"], a["alt_keyframe_frames"], a["prio_main"], a["keyframe_min_ms"], w["car_gps"]), ("1", "3", "13", "100", "yes"))   # 3: Karan's drives, v1.7.2-e
        self.assertEqual((a["map_control_port"], a["tap_guard_ms"]), ("7032", "150"))   # v1.7.1-e: dash zoom, tap guard
        self.assertEqual(a["wired_quiet_s"], "16")   # v1.7.3: past the MFi chip's gap after the cable
        geo = ("1010", "376", "202", "75", "202", "16", "606", "344") if P790 else ("800", "480", "160", "96", "160", "20", "480", "440")   # 791: the cable core's own, v1.7.2-e
        self.assertEqual(tuple(a.get(k, d) for k, d in zip(("alt_width", "alt_height", "alt_width_mm", "alt_height_mm", "alt_safe_x", "alt_safe_y", "alt_safe_w", "alt_safe_h"), geo)), geo)
        self.assertEqual(a["alt_fps"], "30" if P790 else "40")
        if not P790: self.assertEqual(a["alt_url"], "maps:/car/instrumentcluster/map?showETA=no&maneuverLayout=no&showSpeedLimit=no")
        self.base("car"); self.put(SUP, b"another supervisor").chmod(0o755); self.before = self.snap()   # not v1.5.5's: kept
        self.assertIn("OPENWL_CLUSTER_SUPERVISOR_IS_NOT_V155_KEPT_AS_IT_IS", self.act("install")); self.assertEqual((self.r / SUP).read_bytes(), b"another supervisor"); self.act("uninstall"); self.original()
        self.base("car"); self.act("install"); self.assertEqual(sha((self.r / SUP).read_bytes())[:8], "e04a6c54"); self.assertTrue(os.access(self.r / SUP, os.X_OK))
        self.assertEqual((self.r / BRIDGE).read_bytes(), (self.p / "payload/altscreen-most-bridge").read_bytes())
        if P790:
            self.assertEqual(sha((self.r / BRIDGE).read_bytes())[:8], "6c5210ca"); self.assertEqual(sha((self.r / CORE).read_bytes())[:8], "97ccb829")
            self.assertEqual((self.r / PROF).read_bytes(), b"MU1367/790\n")
        else:
            self.assertEqual((self.r / CORE).read_bytes(), CORE4); self.act("uninstall"); self.original()
            self.reboot(); self.put(CORE, b"another core"); self.before = self.snap()   # not v1.5.5's: installed over, the core kept
            self.assertIn("OPENWL_CABLE_CORE_IS_NOT_V155_KEPT_AS_IT_IS", self.act("install")); self.assertEqual((self.r / CORE).read_bytes(), b"another core")
        self.assertTrue(os.access(self.r / BRIDGE, os.X_OK)); self.act("uninstall"); self.original()   # 150 froze the AID map (s3-r2), 10 smudged it (s3-r3)   # the wireless reader ignores every other component

    def test_logs_never_hold_secrets_and_removal_waits_for_the_phone(self):
        self.base("car"); self.act("install")
        self.put("ramdisk/wlcp/run/x", b"IDENTITY"); self.put("ramdisk/wcp-rg/nowplaying.bin", b"SECRETNAME"); self.put("ramdisk/wcp-rg/car-position", b"SECRETNAME"); self.put("ramdisk/uitune-p1a.status", b"method=4\napp=SECRETNAME\nmedia_cover=/x/SECRETNAME.png\nerrors=0\n"); self.put("ramdisk/altscreen-most-bridge.log", b"bridge"); self.put("ramdisk/carplay-altstream.ready", b"openwl")
        self.put("mnt/persist/wlcp/pairing/keys", b"SECRETPASS")
        for a in ("check", "radio-test", "arm", "keep"): self.assertIn("UNKNOWN_ACTION", self.act(a, False))   # v1.7.0-e steps are gone
        self.assertIn("FLAG=HFP_DROP_ON", self.act("status")); self.act("logs")
        self.act("uninstall", False); self.act("upgrade", False); (self.r / "ramdisk/carplay-altstream.ready").unlink(); self.act("uninstall"); self.original()
        self.assertTrue(list((self.sd / "Log").rglob("altscreen-most-bridge.log")))
        self.assertEqual({f.read_text() for f in (self.sd / "Log").rglob("uitune-p1a.status") if f.stat().st_size}, {"method=4\nerrors=0\n"})
        for f in (self.sd / "Log").rglob("*"):
            if f.is_file(): self.assertNotRegex(f.read_bytes(), b"SECRETPASS|SECRETNAME|IDENTITY")

if __name__ == "__main__": unittest.main()
