#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Build the openwl stage 3 SD folder and ZIP. Usage: assemble.py TOOLCHAIN_DIR BASE_TEST5_R3_ZIP OUT_DIR (fresh) STEADY_BRIDGE [790]
STEADY_BRIDGE: the AID bridge from build-bridge.py; the layer puts it in place of CarPlay Maps' own (openwl-s3-r5, car test 2026-12-18).
790: the AID 790 build. It also swaps CarPlay Maps' 791 core.so, AID bridge and PROFILE for the omonob v3.2 790 core and bridge
that worked on a 790 car in v1.6.7-e (overlay-790 test 2, 2026-11-23), and gives the phone the 790 cluster (1010x376)."""
import hashlib, os, shlex, shutil, subprocess, sys, tempfile, zipfile
from pathlib import Path

H = Path(__file__).resolve().parent
TC, BASE, OUT = (Path(x).resolve() for x in sys.argv[1:4])
STEADY = Path(sys.argv[4]).resolve()
PROFILE = sys.argv[5] if len(sys.argv) > 5 else "791"
assert PROFILE in ("790", "791")
# AID 790, from BASE (its Custom/carplay_mu1367_input_profile/790/payload): the matched upstream pair
CORE790_SHA = "97ccb829f996b74305099ca54e6f4a693a17381b391d170c1227f44e49ff0769"
# v1.5.5's 791 core (all four variants of its main layer) and the same with cable keyframe interval 4 and dash thread priority 13
CORE155_SHA = "8a5dc031692235ac6f12ad29aec03199f916db7ce0ed2de93e351be931b9e05f"
CORE_CABLE_SHA = "7f1ed7ec79b44eeafa130aef44389b17b8f4760a7405e9f2e07daa20988013eb"
# Karan's code for passive_listener_thread, the cable's dash receiver, run once per dash connection. In C:
#   get = pthread_getschedparam(self = pthread_self(), &policy, &param); if (get) return;      /* each found with dlsym(RTLD_NEXT) */
#   before = param.sched_priority; if (before < 13) { param.sched_priority = 13; status = pthread_setschedparam(self, policy, &param); }
#   log_capture("alt-rx-prio", before, 13, status);
# It takes the room of write_capture_file (0x8f4c, 236 bytes: debug dumps to /ramdisk), whose first instruction becomes "bx lr".
CORE_PRIO = bytes.fromhex(
    "1eff2fe1f0402de954d04de290108fe2210000eb0040b0e11d00000a8d108fe21d0000eb0050b0e11900000a93108fe2190000eb0060b0e11500000a"
    "34ff2fe10040a0e10c108de210208de235ff2fe1000050e30e00001a10709de50d0057e3050000aa0d30a0e310308de50400a0e10c109de510208de2"
    "36ff2fe10010a0e3f000cde151008fe20710a0e10d20a0e359e1ffeb54d08de2f080bde80200e0e338e0ffea707468726561645f73656c6600707468"
    "726561645f6765747363686564706172616d00707468726561645f7365747363686564706172616d00616c742d72782d7072696f000000a0")
BRIDGE790_SHA = "6c5210cac43699caf027b1f217dc39f4fe87c8b2aee3fa6366c20856772f9c35"
PROFILE791_SHA = "cf6e2b536ff72d8fe339b4d3da708166211ee17f8bb7d92669e39380529c5e49"   # "MU1367/791\n", written by the v1.5.5 installer
VERSION = "v1.7.3"   # the wireless layer of CarPlay Maps v1.7.3 (MU1367/wireless-native/v173)
STEADY_SHA = "6d26a8fa4cf8a87d6e459e0c8fbb2d23a3e691df35c8d2b09e0759f7d30271a1"   # build-bridge.py, -DALTSCREEN_STEADY_PTS, lead 200 ms
ROOT = "carplay-mu1367-openwl-s2"   # kept from stage 2: the installer archives its uninstalled snapshot
UPSTREAM = "96de83c"   # WL 202612201429 (release v2.2.2), merged into the port in wlcp-v171; wlcp-v172 = that + the keyframe pause;
# wlcp-v173 = that + Karan's car position and silent-phone check, and upstream's dnsmasq guard block of a1b9937
WL = TC / "wlcp-v173"
sha = lambda b: hashlib.sha256(b).hexdigest()
HMI_SHA = "f5ae0688470dcf3b6f27dd96273a4578e8f604f0348a0c23e5d63e4a096db574"
BTSTACK = "dd80ce8f6d95589cc4db6674150a595b8412d132e2d9e689fbfe9f72e5789251"
JXE = "09167f1d0ae5340e992821bf92a56bcc5d45965b1dc24af3e4cc9d096a07507a"
CONN_STOCK = "b2641ce4e817c27c8db53aa25fa0de43083c06f7dcbba4c5966caf8b0d1692ef"
CONN_WRAP = "95bd36543e4ad2dbe72e72cdb95b2561f573a27ec2787bf0c4e0d27c1d9a2358"
OLD_WRAP = "8d94a49ef0b0a3d6d678897fb5cfad5cef73f6d74598bd945aff2782dd514608"
JAR = "pmcp-wl-%s.jar" % HMI_SHA[:8]
# the turn guidance reader of v1.6.8-e-test5-r3 + Karan's CarPosition (build-guidance.py); unchanged from there: song info reader, cover decoder
GUIDE_SHA = "53674a913ae21f41dff747609499d86c4adc2c83b27999287c532ef3c4bc0235"
# v1.5.5's cluster map supervisor, and the same with cluster-supervisor.patch (build-supervisor.sh)
SUP155_SHA = "350f617c5618046cef806d38c66a422fe5ac7d34ded50b70393d72f8582c4794"
SUP_SHA = "e04a6c54338352b1fca5421ffcbadf90b70f1a1b26291b98ba01a26be6860f15"
AUDIO_SHA = "a01467e323097a808141ffa5d9339191075e0f450e739d68483925d66c90e2a5"
FETCH_SHA = "22aa7618a12301bed0bc6ad532f40445a9e3847935065daf315779380e75923e"
GUIDE, AUDIO = ("CarPlayMU1367%s-%s.jar" % (n, h[:8]) for n, h in (("Guidance", GUIDE_SHA), ("Audio", AUDIO_SHA)))

# home tile: UI tuning's NowPlayingTile with the wireless song source (MHI2-UI-Tune source, its build.py, JDK 8); goes before UITuning.jar
TILE_SHA = "3671a0d9ee2c58d546369b5c04ed815054c0f3963663ff27e217d79d304ef4f0"
TILE = "UITuningWireless-%s.jar" % TILE_SHA[:8]
# the published UITuning.jar builds (v1.5.5, v1.5.5-e): both hold the same tile classes this one was built against
UITUNE = ("9817fa33dc6f92cb2653f08d95c3ce741825b7f04372b08dae244f4b32f21964", "ee27bb4dce2e9331cb882a737a5e86643b44177b778bb153feb484bc3e2a5f46")


def once(text, old, new):
    assert text.count(old) == 1, "expected exactly once: " + old[:70]
    return text.replace(old, new)


assert not OUT.exists(), "use a fresh output directory"
sys.path.insert(0, str(WL / "card"))
import wlcp_card as card  # noqa: E402  (the pinned upstream generator; it checks every binary's hash)

os.environ.setdefault("WLCP_STAMP", "202612282200")   # the clone holds our uncommitted port; the binaries are pinned by hash
tmp = Path(tempfile.mkdtemp()) / "gen"
card.generate(tmp)
bt = {f.name: f.read_bytes() for f in (tmp / "payload/bt").iterdir()}
shutil.rmtree(tmp.parent)
del bt["wlcp-wldrv.sh"]      # the Wi-Fi driver reload trial is not used
wrap = bt.pop("btstack.wrapper.sh").decode()
wrap = once(wrap, "REAL=$BT/real/btstack\n", "REAL=/eso/bin/apps/btstack   # MU1367: the factory file stays in place, connectivity.json starts this wrapper\n")
# v1.7.1-e: upstream's own switch, ENABLED (no one-shot probe, trial or KEEP); its crash guard (bt-off) stays
assert "if test ! -e $P/ENABLED || test -e $AID_OFF || test -e $P/BT_DISABLED; then\n" in wrap
guard = bt["wlcp-guard.sh"].decode()
guard = once(guard, "LC_ALL=C   # ${#var}", "PATH=$PATH:/proc/boot:/bin:/usr/bin:/usr/sbin:/sbin:/mnt/app/armle/bin:/mnt/app/armle/sbin:/mnt/app/armle/usr/bin:/mnt/app/armle/usr/sbin   # MU1367: awk is only in /mnt/app/armle/usr/bin\nLC_ALL=C   # ${#var}")
guard = once(guard, 'if (a[k] == "dio_manager") d++', 'if (a[k] == "dio_manager" || a[k] == "dio_manager.real") d++')
guard = once(guard, 'glog "auto firewall: $FW_NOTE"\n', '''glog "auto firewall: $FW_NOTE"
# MU1367: the cable's dio_manager starts the cluster map supervisor; on a wireless-only drive it never runs. A second copy exits by itself
MAPS=/mnt/app/carplaymaps/carplay-cluster-supervisor
if test -x $MAPS; then
    ( LD_PRELOAD=; unset LD_PRELOAD WLCP_BTHOOK; CPVC_CLUSTER_PROFILE=%s; export CPVC_CLUSTER_PROFILE; exec $MAPS ) </dev/null >/dev/null 2>&1 &
    glog "cluster map supervisor: pid $!"
else
    glog "cluster map supervisor: not installed"
fi
''' % PROFILE)
# v1.7.1-e: the unit's own name, VW icon (read from the firmware at run time, never in this package) and driver side, after
# the identity lines (each daemon takes the last value of a key). The icon travels inside /info: only up to OEM_ICON_MAX.
guard = once(guard, "cat $_c_t $IDD/$_c_n.conf > $_c_r.new", "{ cat $_c_t $IDD/$_c_n.conf && g_unit $1; } > $_c_r.new")
guard = once(guard, "g_compose() {\n", r'''g_unit() {
    echo "name = Volkswagen"
    test "$1" = ap || return 0
    _u_i=/etc/eso/media/carplay_oemicon.png
    _u_s=$(ls -lL $_u_i 2>/dev/null | awk '{print $5}')
    if test -r $_u_i && test -n "$_u_s" && test "$_u_s" -gt 0 && test "$_u_s" -le %d; then
        echo "oem_icon_file = $_u_i"
        echo "oem_icon_label = Volkswagen"
    fi
    for _u_f in /ramdisk/cpmap-driver-side.state /mnt/persist/cpmap-driver-side.state; do
        test -r $_u_f || continue
        _u_a= _u_d=
        { read _u_a; read _u_d; } < $_u_f 2>/dev/null
        test "$_u_a" = CPDS1 || continue
        case "$_u_d" in 2) echo "right_hand_drive = yes";; 1) echo "right_hand_drive = no";; *) continue;; esac
        break
    done
    return 0
}
g_compose() {
''' % card.OEM_ICON_MAX)
bt["wlcp-guard.sh"] = guard.encode()
assert {"cluster_enable", "cluster_map", "cluster_retake_ms"} <= set(card.conf_keys("airplayd/airplayd.conf.example"))
assert bt["airplayd.conf"].count(b"\nprio_main = 0\n") == 1
# s3-r3 logs: the loop that forwards touches ran at 10 with the HMI and stalled up to 2.6 s; 13 is the receiver's own default
bt["airplayd.conf"] = bt["airplayd.conf"].replace(b"\nprio_main = 0\n", b"\nprio_main = 13\n")
# a keyframe request after every 3 frames without one (one IDR in about 4): a slip of the AID's own decoder stays visible only until
# the next IDR. Karan's drives 2026-12-24 to 27, v1.7.1-e with 5 against 3: broken frames on zoom spam almost gone, same bitrate.
# Earlier values: 20 not perfect (s3-r4), 150 froze it (s3-r2), 10 with the old bridge smudged it (s3-r3), 5 = v1.7.0-e and v1.7.1-e
assert bt["airplayd.conf"].count(b"\nalt_keyframe_frames = 10\n") == 1
bt["airplayd.conf"] = bt["airplayd.conf"].replace(b"\nalt_keyframe_frames = 10\n", b"\nalt_keyframe_frames = 3\n")
# keyframe_min_ms 100 lets every 4th frame through up to 40 fps
assert bt["airplayd.conf"].count(b"\nkeyframe_min_ms = 100\n") == 1
bt["airplayd.conf"] += b"# MU1367 stage 3: the phone's map goes to the installed CarPlay Maps cluster path\ncluster_enable = yes\ncluster_map = yes\ncluster_retake_ms = 300\n"
# v1.7.1-e: steering-wheel zoom: the HMI sends zoom-in/zoom-out to the cable hook's port; airplayd takes it only during a wireless
# session (the cable's dio_manager binds it otherwise). A still tap is held up to 150 ms so a late up cannot turn it into a hold.
bt["airplayd.conf"] += b"# MU1367 v1.7.1-e: dash zoom from the HMI, tap guard\nmap_control_port = 7032\ntap_guard_ms = 150\n"
# cable -> wireless: the MFi chip stops answering about 8 to 15 s after the cable is out, while dio_manager shuts down. With the default 6 s the
# phone came back inside that gap and /auth-setup failed (4 of 7 switches in Karan's car). wlcpd waits for receiver-ready, without a limit.
bt["airplayd.conf"] += b"# MU1367 v1.7.3: back 16 s after the cable is gone, once the MFi chip answers again\nwired_quiet_s = 16\n"
bt["wlcpd.conf"] += b"# MU1367 stage 3: turn guidance, song info and cover for the CarPlay Maps HMI readers\nrg_mailbox_path = /ramdisk/wcp-rg/latest.bin\nrg_mailbox_component = 1\nwcp_dir = /ramdisk/wcp-rg\nnow_playing = yes\n"
# Karan's car position for the phone (36 min driven, 2026-12-28); off while /mnt/persist/wlcp/CAR_GPS_OFF exists (menu)
bt["wlcpd.conf"] += b"# MU1367 v1.7.3: the car's position for the phone, on the wireless session\ncar_gps = yes\n"
if PROFILE == "790":
    # the 790 cluster as its wired core declares it (790_AID10.5/tuning/README.md): 1010x376 at 5 px/mm, stock safe area;
    # 30 fps as omonob's 790 wireless receiver asked (v75-wireless-display.conf). Later lines win.
    bt["airplayd.conf"] += (b"# MU1367 AID 790\nalt_width = 1010\nalt_height = 376\nalt_width_mm = 202\nalt_height_mm = 75\nalt_fps = 30\n"
                            b"alt_safe_x = 202\nalt_safe_y = 16\nalt_safe_w = 606\nalt_safe_h = 344\n")
else:
    # v1.7.2-e, from Karan's car (AID 791): the cable core's own cluster (create_area(160, 20, 480, 440), 40 fps, no ETA, manoeuvre or
    # speed limit card), so the map sits in the same place on wireless and on cable
    assert bt["airplayd.conf"].count(b"\nalt_fps = 30\n") == 1
    bt["airplayd.conf"] = bt["airplayd.conf"].replace(b"\nalt_fps = 30\n", b"\nalt_fps = 40\n")
    bt["airplayd.conf"] += (b"# MU1367 v1.7.2-e: the cluster as on cable\nalt_safe_x = 160\nalt_safe_y = 20\nalt_safe_w = 480\nalt_safe_h = 440\n"
                            b"alt_width_mm = 160\nalt_height_mm = 96\n"
                            b"alt_url = maps:/car/instrumentcluster/map?showETA=no&maneuverLayout=no&showSpeedLimit=no\n")
jar = (WL / "out/v171-hmi/pmcp-wl.jar").read_bytes()
tile = (TC / "out/hmi/uitune-nowplaying-wl.jar").read_bytes()
assert sha(jar) == HMI_SHA and sha(tile) == TILE_SHA

sd = OUT / "sd-card"
L = sd / "Custom/carplay_mu1367_openwl"
(L / "payload").mkdir(parents=True)
with zipfile.ZipFile(BASE) as z:
    verify = z.read("Custom/carplay_mu1367_wireless_native/verify")
    assert sha(z.read("Custom/carplay_mu1367_wireless_native/payload/btstack_wrap.sh")) == OLD_WRAP
    audio = z.read("Custom/carplay_mu1367_health/payload/CarPlayMU1367Audio.jar")
    fetch = z.read("Custom/carplay_mu1367_wireless_native/payload/wireless-artwork-fetch")
    core155 = z.read("Custom/carplay_mu1367_guidance_v3/7/core.so")   # byte-identical to v1.5.5's
    core790, bridge790 = (z.read("Custom/carplay_mu1367_input_profile/790/payload/" + n) for n in ("core.so", "altscreen-most-bridge"))
guide = (WL / "out/v173-guidance/guidance.jar").read_bytes()
supervisor = (WL / "out/v173-supervisor/carplay-cluster-supervisor").read_bytes()
assert (sha(guide), sha(audio), sha(supervisor)) == (GUIDE_SHA, AUDIO_SHA, SUP_SHA)
assert (sha(core790), sha(bridge790), sha(core155)) == (CORE790_SHA, BRIDGE790_SHA, CORE155_SHA)
# Two patches, not a rebuild: the bytes of Karan's builds. cpvc_display_idr(): the fallback "movweq #5" of the frame producer (0x7cb0)
# and of the stream-settings log line (0x3c48) -> #4 (driven; a stream-test.conf, idr 5 to 15, still wins). The dash receiver thread ran
# at 10 with the HMI and the navigation; airplayd does the same job on wireless at 13: the call at 0x82f4 goes to CORE_PRIO.
core = bytearray(core155)
for at, old, new in ((0x7cb0, "05900003", "04900003"), (0x3c48, "05700003", "04700003"), (0x82f4, "140300eb", "150300eb")):
    assert core[at:at + 4].hex() == old; core[at:at + 4] = bytes.fromhex(new)
core[0x8f4c:0x8f4c + len(CORE_PRIO)] = CORE_PRIO
core = bytes(core); assert sha(core) == CORE_CABLE_SHA
(L / "verify").write_bytes(verify)
(L / "merge-openwl.sh").write_text(once(once(once((H / "merge-openwl.sh").read_text(), "@JAR@", JAR), "@GUIDE@", GUIDE), "@AUDIO@", AUDIO).replace("@TILE@", TILE))
(L / "actions.sh").write_text(once((H / "actions.sh").read_text(), "@ROOT@", ROOT))
q = shlex.quote

# commit order: new files, HMI, then the Bluetooth wrapper and last the line that starts it. Restore runs backwards.
rows = []
def copy(path, data, mode, before='absent "$2"'):
    name = path.rsplit("/", 1)[1]
    assert not (L / "payload" / name).exists(), name
    (L / "payload" / name).write_bytes(data)
    rows.append((path, mode, before, 'cp "$P/payload/%s" "$2" && check "$2" %s' % (name, sha(data))))
for name in sorted(bt):
    copy("/mnt/app/wlcp/bt/" + name, bt[name], 644 if name.endswith((".conf", ".so", ".png")) else 755)
copy("/mnt/app/eso/hmi/lsd/jars/" + JAR, jar, 644)
copy("/mnt/app/eso/hmi/lsd/jars/" + GUIDE, guide, 644)
copy("/mnt/app/eso/hmi/lsd/jars/" + AUDIO, audio, 644)
copy("/mnt/app/eso/hmi/lsd/jars/" + TILE, tile, 644)
copy("/mnt/app/carplay-mu1367-wireless-media/wireless-artwork-fetch", fetch, 755, 'absent "$2" || check "$2" ' + FETCH_SHA)
# the AID bridge of the installed CarPlay Maps, whichever build: the snapshot gives back its exact bytes (also used on cable)
steady = STEADY.read_bytes(); assert sha(steady) == STEADY_SHA
if PROFILE == "791":
    copy("/mnt/app/carplaymaps/altscreen-most-bridge", steady, 755, 'regular "$2"')
    # the cable's core with keyframe interval 4 and thread priority 13: only over v1.5.5's own; any other core stays as it is (v1.7.1-e installed over it too)
    copy("/mnt/app/carplaymaps/core.so", core, 644, 'regular "$2"')
    rows[-1] = rows[-1][:3] + ('if check "$(target "$1")" %s;then %s;else echo OPENWL_CABLE_CORE_IS_NOT_V155_KEPT_AS_IT_IS;cp "$(target "$1")" "$2";fi' % (CORE155_SHA, rows[-1][3]),)
else:
    # the 791 bridge left static noise on a 790 cluster (overlay-790 test 1); this one is the pair of the core below
    copy("/mnt/app/carplaymaps/altscreen-most-bridge", bridge790, 755, 'regular "$2"')
    copy("/mnt/app/carplaymaps/core.so", core790, 644, 'regular "$2"')
    # the cable's dio_manager wrapper (v1.5.5) reads it: CPVC_CLUSTER_PROFILE=790. Only over the v1.5.5 791 install
    copy("/mnt/app/carplaymaps/PROFILE", b"MU1367/790\n", 644, 'check "$2" ' + PROFILE791_SHA)
# Karan's supervisor (3 s limit per display command, the dash follows the ignition): only over v1.5.5's own
copy("/mnt/app/carplaymaps/carplay-cluster-supervisor", supervisor, 755, 'regular "$2"')
rows[-1] = rows[-1][:3] + ('if check "$(target "$1")" %s;then %s;else echo OPENWL_CLUSTER_SUPERVISOR_IS_NOT_V155_KEPT_AS_IT_IS;cp "$(target "$1")" "$2";fi' % (SUP155_SHA, rows[-1][3]),)
merge = '/bin/sh "$P/merge-openwl.sh" %s "$(target "$1")" "$2"'
rows.append(("/mnt/app/eso/hmi/lsd/config/bundles.properties", 644, 'regular "$2"', merge % "bundles"))
rows.append(("/mnt/app/eso/hmi/lsd/lsd.sh", 755, 'regular "$2" && /bin/ksh -n "$2"', merge % "lsd" + ' && /bin/ksh -n "$2"'))
copy("/mnt/ota/btstack_wrap.sh", wrap.encode(), 755, 'absent "$2" || check "$2" ' + OLD_WRAP)
rows.append(("/mnt/system/etc/eso/production/connectivity.json", 644, 'check "$2" %s || check "$2" %s' % (CONN_STOCK, CONN_WRAP),
             '{ if check "$(target "$1")" %s;then cp "$(target "$1")" "$2";else %s;fi; } && check "$2" %s' % (CONN_WRAP, merge % "connectivity", CONN_WRAP)))
keys = ["k%02d" % i for i in range(len(rows))]
conn, wrapkey = keys[-1], keys[-2]
def func(name, i, fmt):
    return name + '(){ case "$1" in\n' + "".join(" %s) %s;;\n" % (k, fmt % r[i]) for k, r in zip(keys, rows)) + " *) return 1;;esac; }\n"
table = "JXE_SHA=%s\nKEYS=%s\nREVERSE_KEYS=%s\n" % (JXE, q(" ".join(keys)), q(" ".join(reversed(keys))))
table += func("target", 0, 'echo "$M%s"') + func("mode", 1, "echo %s") + func("before_ok", 2, "%s") + func("stage_payload", 3, "%s")
table += '''baseline_ok(){
 check "$M/mnt/app/eso/bin/apps/btstack" %s || return 1
 # factory Bluetooth start without a wrapper, or the v1.6.x wireless start with its known wrapper; never a mix
 if check "$(target %s)" %s;then absent "$(target %s)"
 else check "$(target %s)" %s && check "$(target %s)" %s;fi
}
''' % (BTSTACK, conn, CONN_STOCK, wrapkey, conn, CONN_WRAP, wrapkey, OLD_WRAP)
table += 'uitune_ok(){ U=$M/mnt/app/eso/hmi/lsd/jars/UITuning.jar;absent "$U" || check "$U" %s || check "$U" %s; }\n' % UITUNE
control = once(once((H / "control.sh.in").read_text(), "@TABLE@", table), "@PROFILES@", "MU1367/791" if PROFILE == "791" else "MU1367/791|MU1367/790").replace("@ROOT@", ROOT)
build = "MU1367-%s-%s%s" % (VERSION, "" if PROFILE == "791" else "790-", sha((control + "".join(sha(f.read_bytes()) for f in sorted(L.rglob("*")) if f.is_file())).encode())[:12])
(L / "control.sh").write_text(once(control, "@BUILD@", build))
(L / "VERSION").write_text(build + "\n")
checks = ['check "$P/%s" %s || return 1' % (f.relative_to(L), sha(f.read_bytes())) for f in sorted(L.rglob("*")) if f.is_file()]
(L / "payload-check.sh").write_text("# SPDX-License-Identifier: GPL-3.0-or-later\n" + "\n".join(checks) + "\n")

runs = "INSTALL STATUS LOGS UNINSTALL RECOVER".split()
for n in runs:
    (sd / ("RUN_%s.sh" % n)).write_text((H / "RUN.sh.in").read_text().replace("@ACTION@", n.lower().replace("_", "-")))
# the same actions as Green Menu buttons, for an existing MQB Toolbox card
labels = [("install", "INSTALL (phones off; then reboot)"), ("logs", "LOGS to SD"), ("status", "Status (read only)"), ("uninstall", "UNINSTALL (phones off; then reboot)"), ("recover", "RECOVER, if uninstall or install failed")]
assert sorted(a for a, _ in labels) == sorted(n.lower().replace("_", "-") for n in runs)
(sd / "Toolbox/GEM").mkdir(parents=True)
(sd / "Toolbox/scripts").mkdir()
menu = "screen OpenWL-Wireless-Test Customization\n"
for text in ("MU1367/%s wireless CarPlay (%s)" % (PROFILE, VERSION), "Do not install, change or remove other CarPlay or UI layers meanwhile"):
    menu += '\nkeyValue\n    value String sys 0x00000000 0\n    label "%s"\n    poll 0\n' % text
for action, label in labels:
    script = "openwl_%s.sh" % action.replace("-", "_")
    (sd / "Toolbox/scripts" / script).write_text((H / "RUN.sh.in").read_text().replace("@ACTION@", action))
    menu += '\nscript\n    value sys 1 0x0100 "/eso/hmi/engdefs/scripts/mqb/%s"\n    label "%s"\n' % (script, label)
(sd / "Toolbox/GEM/openwl-wireless.esd").write_text(menu)
shutil.copy2(H / "START_HERE.md", sd / "OPENWL_START_HERE.md")
src = L / "source"     # inside our own folder: the card also holds the Toolbox
src.mkdir()
for f in H.iterdir():
    if f.is_file(): shutil.copy2(f, src)
(src / "mu1367-port.patch").write_bytes(subprocess.run(["git", "-C", str(WL), "diff", "--binary", UPSTREAM, "--", ".", ":!prebuilt"], check=True, capture_output=True).stdout)
assert b"wlcpd/wlcp_loc.c" in (src / "mu1367-port.patch").read_bytes(), "new source files need: git add -N"
shutil.copy2(TC.parents[1] / "MHI2-UI-Tune/patches/01-home-carplay/audio-tile/src/com/uitune/tile/NowPlayingTile.java", src)
shutil.copy2(STEADY.parent / "src/altscreen_most_bridge.c", src / "altscreen_most_bridge-steady.c")   # the bridge's full source
shutil.copy2(WL / "LICENSE", src)
shutil.copy2(WL / "NOTICE", src)
(L / "SHA256SUMS").write_text("".join("%s  %s\n" % (sha(f.read_bytes()), f.relative_to(sd)) for f in sorted(sd.rglob("*")) if f.is_file()))
name = "MU1367_%s_%s.zip" % (PROFILE, VERSION)
with zipfile.ZipFile(OUT / name, "w", zipfile.ZIP_DEFLATED) as z:
    for f in sorted(sd.rglob("*")):
        if f.is_file(): z.writestr(zipfile.ZipInfo(str(f.relative_to(sd)), (2026, 12, 28, 0, 0, 0)), f.read_bytes(), zipfile.ZIP_DEFLATED)
(OUT / (name + ".sha256")).write_text("%s  %s\n" % (sha((OUT / name).read_bytes()), name))
print(build, len(rows), "targets", OUT / name)
