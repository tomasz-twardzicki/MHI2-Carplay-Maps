#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""openwl-s3-r5 test: the CarPlay Maps v1.5.5 AID bridge with steady timestamps.
Usage: build-bridge.py V155E_INTEGRATION_DIR FIRMWARE_DIR OUT_DIR (fresh)
Builds the pinned v1.5.5 source as released (must give the car's bridge byte for byte: proves the recipe), then the
same source with steady_source() applied and -DALTSCREEN_STEADY_PTS. Recipe: tools/build-aa-feeder.py of v1.5.5
(Apple clang + the pinned QNX 6.5 SDK binutils in the colima VM cpmap-rgi)."""
import hashlib, importlib.util, json, re, subprocess, sys
from pathlib import Path

SOURCE_SHA = "97bd75fe5532955973af87a3739a370740de1294da2eec25ec32260c848ca55a"   # v1.5.3 to v1.5.5
V155_BRIDGE = "6007a385175e28b67201c8f0096abffabfb45942473f66149734b117297a211f"   # /mnt/app/carplaymaps/altscreen-most-bridge of v1.5.5
# the same bridge with its embedded compiler name masked: Xcode updates change only "(clang-2100.4.1.1)"
V155_BRIDGE_MASKED = "77d9dd0e241c88ee33868801a7936fe214a770191a2ebed87a93395c6de7808c"
mask = lambda b: re.sub(rb"Apple clang version [0-9.]+ \(clang-[0-9.]+\)", b"Apple clang", b)
sha = lambda b: hashlib.sha256(b).hexdigest()


def once(text, old, new):
    assert text.count(old) == 1, "expected exactly once: " + old[:70]
    return text.replace(old, new)


def steady_source(s):
    """PTS from the bridge's own MOST clock, as the factory encoder stamps from its own 90 kHz clock: each frame a fixed
    lead (PTS_TARGET_LEAD_90K) ahead of the PCR when it is queued, at least 1/40 s after the previous one (alt_fps 40).
    The phone's timestamps are no longer used, so its clock cannot drift against the MOST clock (pts-rebase).
    v1.7.1-e: never earlier than the time the queued packets and this frame take on the 12.288 Mbit/s link, plus 25 ms
    (cable drive 2026-12-19: a 116 KB frame behind a queue of 1135 packets, 139 ms, came after its 100 ms PTS: a cut frame)."""
    assert sha(s.encode()) == SOURCE_SHA
    s = once(s, "#define PTS_MIN_LEAD_90K 4500ULL\n", "#define PTS_MIN_LEAD_90K 4500ULL\n#define STEADY_PTS_MIN_STEP_90K 2250ULL\n#define STEADY_PTS_LINK_MARGIN_90K 2250ULL\n")
    s = once(s, "    if (media_timestamp_ntp) {\n        if (g_media_origin_ntp == 0) {",
             "#ifdef ALTSCREEN_STEADY_PTS\n    pts = next_transport_pts_origin();\n"
             "    {\n        uint64_t link = ((uint64_t)queue_count(&g_queue) + annexb_size / 184U + 2U) * TRANSPORT_TICKS_NUMERATOR /\n"
             "                        TRANSPORT_TICKS_DENOMINATOR + STEADY_PTS_LINK_MARGIN_90K;\n"
             "        if (pts < (uint64_t)g_transport_clock_90k + link) { pts = (uint64_t)g_transport_clock_90k + link; ++g_steady_link_late; }\n"
             "    }\n"
             "    if (g_last_pts && pts < g_last_pts + STEADY_PTS_MIN_STEP_90K) pts = g_last_pts + STEADY_PTS_MIN_STEP_90K;\n"
             "#else\n    if (media_timestamp_ntp) {\n        if (g_media_origin_ntp == 0) {")
    s = once(s, "              ((now_us - g_local_origin_us) * 90ULL) / 1000ULL;\n    }\n",
             "              ((now_us - g_local_origin_us) * 90ULL) / 1000ULL;\n    }\n#endif\n")
    s = once(s, '#ifndef ALTSCREEN_AA_SINGLE_IDR\n    cpmap_log_fprintf(stderr, CPMAP_BRIDGE_LOG_LIMIT, "bridge: intro-policy=%s\\n",',
             '#ifdef ALTSCREEN_STEADY_PTS\n    cpmap_log_fprintf(stderr, CPMAP_BRIDGE_LOG_LIMIT, "bridge: pts-mode=steady lead=%llu min-step=%llu link-margin=%llu\\n",\n'
             '            (unsigned long long)PTS_TARGET_LEAD_90K, (unsigned long long)STEADY_PTS_MIN_STEP_90K,\n'
             '            (unsigned long long)STEADY_PTS_LINK_MARGIN_90K);\n#endif\n'
             '#ifndef ALTSCREEN_AA_SINGLE_IDR\n    cpmap_log_fprintf(stderr, CPMAP_BRIDGE_LOG_LIMIT, "bridge: intro-policy=%s\\n",')
    s = once(s, "static uint64_t g_last_pts;\n", "static uint64_t g_last_pts;\nstatic unsigned long g_steady_link_late;\n")
    s = once(s, '"queue_hi_total=%lu pts_step_max=%llu\\n",', '"queue_hi_total=%lu pts_step_max=%llu link_late=%lu\\n",')
    s = once(s, "            (unsigned long long)g_diag_max_pts_step);\n", "            (unsigned long long)g_diag_max_pts_step, g_steady_link_late);\n")
    return s


def main():
    I, FWD, OUT = (Path(x).resolve() for x in sys.argv[1:4])
    assert not OUT.exists(), "use a fresh output directory"
    spec = importlib.util.spec_from_file_location("fx", I / "tools/build-aa-feeder.py"); fx = importlib.util.module_from_spec(spec); spec.loader.exec_module(fx)
    rt = I / "src/runtime/vc-runtime/runtime"; conv = I / "src/android-auto/feeder/aeabi_conv.c"
    OUT.mkdir(parents=True); (OUT / "src").mkdir()
    (OUT / "src/altscreen_most_bridge.c").write_text(steady_source((rt / "altscreen_most_bridge.c").read_text()))
    files = fx.image_files(fx.stage1(FWD / "MMX2/mifs-stage1/50/default/mifs-stage1.img"))
    libs = {n: files[n] for n in fx.LIBS}
    assert all(sha(libs[n]) == h for n, h in fx.LIBS.items())
    docker = ["docker", "--context", "colima-cpmap-rgi"]
    image = subprocess.check_output(docker + ["image", "inspect", "cpmap-qnx65-sdp", "--format", "{{.Id}}"], text=True).strip()
    assert image == fx.IMAGE_ID, "pinned QNX image required"
    subprocess.run(docker + ["run", "--rm", "--pull=never", "--network=none", "-v", str(OUT) + ":/w", image, "sh", "-c",
                             "cp -R /opt/qnx650/target/qnx6/usr/include /w/sdk-include"], check=True)
    # the v1.5.5 flags; -I and the prefix map point at the v1.5.5 tree for both builds, so the stock one reproduces
    flags = ["--target=armv7-none-eabi", "-D__QNXNTO__", "-D__QNX__", "-D__ARM__", "-D__LITTLEENDIAN__", "--sysroot=" + str(OUT),
             "-isystem", str(OUT / "sdk-include"), "-I", str(rt), "-march=armv7-a", "-mfloat-abi=softfp", "-mfpu=vfpv3-d16",
             "-mno-unaligned-access", "-fno-short-enums", "-fno-builtin", "-fno-stack-protector", "-std=gnu99", "-O2", "-Wall", "-Wextra",
             "-Werror", "-Wno-unused-function", "-ffile-prefix-map=" + str(I) + "=.", "-ffile-prefix-map=" + str(OUT) + "=."]
    lib = "/opt/qnx650/target/qnx6/armle-v7/lib"

    def build(name, src, extra):
        got = []
        for n in (1, 2):
            subprocess.run(["clang", *flags, *extra, "-c", str(src), "-o", str(OUT / ("%s%d.o" % (name, n)))], check=True)
            subprocess.run(["clang", *flags, "-c", str(conv), "-o", str(OUT / ("%s-conv%d.o" % (name, n)))], check=True)
            subprocess.run(docker + ["run", "--rm", "--pull=never", "--network=none", "-v", str(OUT) + ":/w", image, "sh", "-c",
                           "arm-unknown-nto-qnx6.5.0eabi-ld -m armnto -Qy --dynamic-linker /usr/lib/ldqnx.so.2 -L%s %s/crt1.o "
                           "%s/crti.o %s/crtbegin.o /w/%s%d.o /w/%s-conv%d.o -lsocket -lc %s/crtend.o %s/crtn.o -o /w/%s.%d && "
                           "arm-unknown-nto-qnx6.5.0eabi-strip /w/%s.%d" % (lib, lib, lib, lib, name, n, name, n, lib, lib, name, n, name, n)], check=True)
            got.append((OUT / ("%s.%d" % (name, n))).read_bytes())
        assert got[0] == got[1], "two %s builds differ" % name
        (OUT / name).write_bytes(got[0]); (OUT / name).chmod(0o755)
        fx.check(got[0], libs)
        return got[0]

    stock = build("altscreen-most-bridge-v155", rt / "altscreen_most_bridge.c", [])
    assert sha(mask(stock)) == V155_BRIDGE_MASKED, "the recipe no longer gives the v1.5.5 bridge (%s): toolchain changed" % sha(stock)
    steady = build("altscreen-most-bridge", OUT / "src/altscreen_most_bridge.c", ["-DALTSCREEN_STEADY_PTS"])
    r = {"stock_reproduced": V155_BRIDGE, "stock_rebuild_sha256": sha(stock), "compared_with_compiler_name_masked": True, "steady_sha256": sha(steady), "source_sha256": SOURCE_SHA,
         "patched_source_sha256": sha((OUT / "src/altscreen_most_bridge.c").read_bytes()), "flags": ["-DALTSCREEN_STEADY_PTS"],
         "clang": subprocess.check_output(["clang", "--version"], text=True).splitlines()[0], "image_id": image}
    (OUT / "manifest.json").write_text(json.dumps(r, indent=1) + "\n")
    print(json.dumps(r))


if __name__ == "__main__":
    main()
