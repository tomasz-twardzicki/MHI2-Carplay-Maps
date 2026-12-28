#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Host test of the steady-PTS bridge (openwl-s3-r5): test-bridge.py V155E_INTEGRATION_DIR OUT_DIR (fresh, under $HOME)
Builds the v1.5.5 bridge and the steady one for the host (file output) in the v1.5.5 test image, feeds both the same
wireless-like frames through the shared ring (phone timestamps every 66.7 ms, arrival every 60 ms with a 400 ms Wi-Fi
stall and a burst of 4 every 25 frames; v1.7.1-e: the burst after every second stall is three 110 KB frames) and reads the PTS
of every frame against the transport clock of its first packet, and of its last one (the frame must be complete by its PTS)."""
import importlib.util, json, os, re, subprocess, sys
from pathlib import Path

H = Path(__file__).resolve().parent
LEAD, MIN_LEAD, STEP = 18000, 4500, 2250


def inside(o, syn):
    import mmap, random, struct, time
    sys.path.insert(0, syn); import h264synth as hs
    RING = "/ramdisk/carplay-alt-ring.bin"; SIZE, HDR, SLOT, MAGIC = 0x1000710, 0x10, 0x4001c, 0x43505247
    os.makedirs("/ramdisk", exist_ok=True); open("/ramdisk/carplay-v725-intro-played", "w").close()   # no startup clip

    def run(binary, name):
        for f in (RING, "/ramdisk/carplay-alt-force-idr.request"):
            if os.path.exists(f): os.unlink(f)
        out = "/tmp/%s.ts" % name; log = open("/tmp/%s.log" % name, "w")
        b = subprocess.Popen([binary, out], stdout=log, stderr=subprocess.STDOUT); t = time.time()
        while time.time() - t < 5:
            if os.path.exists(RING) and os.path.getsize(RING) == SIZE:
                with open(RING, "r+b") as f: m = mmap.mmap(f.fileno(), SIZE)
                if struct.unpack_from("<I", m, 0)[0] == MAGIC: break
            time.sleep(0.02)
        time.sleep(0.3); seq = [0]

        def put(typ, data, frame_no, ntp):
            seq[0] += 1; off = HDR + ((seq[0] - 1) & 63) * SLOT
            struct.pack_into("<I", m, off, 0)
            struct.pack_into("<IIIIII", m, off + 4, typ, len(data), 0, frame_no, ntp & 0xffffffff, ntp >> 32)
            m[off + 0x1c:off + 0x1c + len(data)] = data
            struct.pack_into("<I", m, off, seq[0]); struct.pack_into("<I", m, 0x0c, seq[0])
        s, p = hs.sps(), hs.pps()
        put(1, bytes([1, s[1], s[2], s[3], 0xff, 0xe1]) + struct.pack(">H", len(s)) + s + bytes([1]) + struct.pack(">H", len(p)) + p, 0, 0)
        rng = random.Random(5); base = 1000 << 32; sent = 0
        for n in range(1, 151):
            idr = n % 13 == 1
            big = n % 50 in (1, 2, 3)                                # a 116 KB P frame behind a full queue (cable drive 2026-12-19)
            _, vcl = hs.access_unit(idr, 110000 if big else 3000 if idr else 900, rng, with_ps=False)
            ntp = base + (n * (1 << 32)) // 15                       # the phone renders every 66.7 ms
            put(2, b"".join(struct.pack(">I", len(x)) + x for x in [hs.AUD] + vcl), n, ntp); sent += 1
            k = n % 25
            time.sleep(0.4 if k == 0 else 0 if k in (1, 2, 3) else 0.06)   # a Wi-Fi stall, then the frames it held back
        time.sleep(1.5); b.terminate(); b.wait(timeout=10); log.close()
        ts = open(out, "rb").read(); frames = []; ends = []; last = None
        for i in range(0, len(ts) - 187, 188):
            q = ts[i:i + 188]
            if q[0] != 0x47 or ((q[1] & 0x1f) << 8 | q[2]) != 0x11: continue
            if not q[1] & 0x40:
                last = i; continue
            if frames and last is not None: ends.append(frames[-1][0] - (45000 + (last // 188) * 705 // 64))
            afc = (q[3] >> 4) & 3; off = 4 + (1 + q[4] if afc & 2 else 0); d = q[off:]
            if d[:3] != b"\0\0\1" or not d[7] & 0x80: continue
            pts = ((d[9] >> 1) & 7) << 30 | d[10] << 22 | (d[11] >> 1) << 15 | d[12] << 7 | d[13] >> 1
            frames.append((pts, pts - (45000 + (i // 188) * 705 // 64)))
            last = i
        if frames and last is not None: ends.append(frames[-1][0] - (45000 + (last // 188) * 705 // 64))
        return {"sent": sent, "frames": frames, "ends": ends, "log": open("/tmp/%s.log" % name).read()}

    r = {n: run("%s/%s" % (o, n), n) for n in ("stock", "steady")}
    json.dump(r, open("%s/result.json" % o, "w"))


def main():
    I, O = (Path(x).resolve() for x in sys.argv[1:3])
    assert not O.exists(); O.mkdir(parents=True)
    spec = importlib.util.spec_from_file_location("bb", H / "build-bridge.py"); bb = importlib.util.module_from_spec(spec); spec.loader.exec_module(bb)
    (O / "steady.c").write_text(bb.steady_source((I / "src/runtime/vc-runtime/runtime/altscreen_most_bridge.c").read_text()))
    R = "/i/src/runtime/vc-runtime/runtime"
    cc = "cc -O2 -Wall -Wextra -Werror -Wno-unused-function -Wno-unused-parameter -Wno-sign-compare -Wno-format-truncation -std=gnu99 -pthread -D_GNU_SOURCE -DALTSCREEN_BRIDGE_FILE_OUTPUT -I/i/tests/android-auto/e2e/stub -I%s" % R
    script = "set -e\n%s %s/altscreen_most_bridge.c -o /o/stock\n%s -DALTSCREEN_STEADY_PTS /o/steady.c -o /o/steady\npython3 -I /h/test-bridge.py --inside /o /i/tests/android-auto/feeder\n" % (cc, R, cc)
    subprocess.run(["docker", "--context", "colima-cpmap-rgi", "run", "--rm", "--pull=never", "--network=none", "-v", "%s:/i:ro" % I, "-v", "%s:/h:ro" % H,
                    "-v", "%s:/o" % O, "cpmap143e-host-tests", "sh", "-c", script], check=True)
    r = json.loads((O / "result.json").read_text()); fails = []

    def check(c, m):
        print(("ok     " if c else "FAILED ") + m)
        if not c: fails.append(m)
    for n in ("stock", "steady"):
        f = r[n]["frames"]; leads = [x[1] for x in f]
        print("%s: %d/%d frames, lead %d..%d ticks, %d pts-rebase" % (n, len(f), r[n]["sent"], min(leads), max(leads), r[n]["log"].count("pts-rebase")))
    s = r["steady"]; f = s["frames"]; leads = [x[1] for x in f]; steps = [b[0] - a[0] for a, b in zip(f, f[1:])]
    check("pts-mode=steady lead=18000 min-step=2250" in s["log"] and "pts-mode" not in r["stock"]["log"], "only the steady build says so in its log")
    check(len(f) == s["sent"], "every frame reaches the output")
    check(min(steps) >= STEP, "PTS rises by at least 1/40 s per frame (min %d)" % min(steps))
    small = [x[1] for k, x in enumerate(f) if (k + 1) % 50 not in (1, 2, 3, 4, 5, 6, 7, 8)]   # past the big burst
    # behind a full queue a frame starts later than its lead; there the end check below is what counts
    check(min(small) >= MIN_LEAD, "no frame outside the big burst is late against the PCR (min lead %d)" % min(small))
    check(max(small) <= LEAD + 4 * STEP + 2000, "latency stays bounded after a burst (max lead %d)" % max(small))
    check(min(s["ends"]) >= 0, "every frame is complete on the link by its PTS (min end lead %d)" % min(s["ends"]))
    late = [int(x) for x in re.findall(r"link_late=(\d+)", s["log"])]
    check(late and max(late) > 0,
          "the big frames were stamped after their link time (link_late > 0)")
    print("stock: min end lead %d" % min(r["stock"]["ends"]))
    check("pts-rebase" not in s["log"], "no pts-rebase")
    st = [x[1] for x in r["stock"]["frames"]]
    check(max(st) - min(st) > max(leads) - min(leads), "the v1.5.5 bridge follows the phone clock (lead range %d against %d)" % (max(st) - min(st), max(leads) - min(leads)))
    print("BRIDGE_STEADY_PASS" if not fails else "BRIDGE_STEADY_FAIL %d" % len(fails))
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    if sys.argv[1:2] == ["--inside"]: inside(*sys.argv[2:4])
    else: main()
