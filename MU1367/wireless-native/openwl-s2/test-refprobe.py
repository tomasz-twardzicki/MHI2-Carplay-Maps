#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Host test of the v1.7.1-e ref-probe bridge: test-refprobe.py V155E_INTEGRATION_DIR OUT_DIR (fresh, under $HOME)
Builds the steady + ref-probe bridge for the host (file output) in the v1.5.5 test image and feeds it hand-made High
profile slice headers (CABAC, max_num_ref_frames 4, emulation prevention applied): plain P frames, more than one active
reference, a reorder to the previous picture, a reorder further back, long-term marking, weighted prediction (a second
avcC), a frame_num gap and a cut slice. Only the far reorder and the long-term marking may drop, each until the next IDR."""
import json, random, re, struct, subprocess, sys
from pathlib import Path

H = Path(__file__).resolve().parent


class Bits:
    def __init__(self): self.v = []
    def u(self, n, x): self.v += [(x >> (n - 1 - i)) & 1 for i in range(n)]
    def ue(self, x): x += 1; n = x.bit_length(); self.u(n - 1, 0); self.u(n, x)
    def se(self, x): self.ue(2 * x - 1 if x > 0 else -2 * x)
    def rbsp(self):
        v = self.v + [1]
        while len(v) % 8: v.append(0)
        return bytes(int("".join(map(str, v[i:i + 8])), 2) for i in range(0, len(v), 8))


def escape(b):
    out, z = bytearray(), 0
    for x in b:
        if z >= 2 and x <= 3: out.append(3); z = 0
        out.append(x); z = z + 1 if x == 0 else 0
    return bytes(out)


def sps():
    b = Bits(); b.u(8, 100); b.u(8, 0); b.u(8, 31); b.ue(0); b.ue(1); b.ue(0); b.ue(0); b.u(1, 0); b.u(1, 0)
    b.ue(0); b.ue(0); b.ue(2); b.ue(4); b.u(1, 0); b.ue(78); b.ue(39); b.u(1, 1); b.u(1, 1); b.u(1, 0); b.u(1, 0)
    return b"\x67" + escape(b.rbsp())


def pps(wpred):
    b = Bits(); b.ue(0); b.ue(0); b.u(1, 1); b.u(1, 0); b.ue(0); b.ue(0); b.ue(0); b.u(1, wpred); b.u(2, 0)
    b.se(0); b.se(0); b.se(0); b.u(1, 1); b.u(1, 0); b.u(1, 0)
    return b"\x68" + escape(b.rbsp())


def slice_(idr, fn, active=None, reorder=(), mmco=(), wpred=0, lt_idr=0, rng=None):
    b = Bits(); b.ue(0); b.ue(7 if idr else 5); b.ue(0); b.u(4, fn & 15)
    if idr: b.ue(0)
    b.u(6, (2 * fn) & 63)
    if not idr:
        b.u(1, active is not None)
        if active is not None: b.ue(active - 1)
        b.u(1, bool(reorder))
        for idc, v in reorder: b.ue(idc); b.ue(v)
        if reorder: b.ue(3)
        if wpred:
            b.ue(5); b.ue(5)
            for _ in range(active or 1): b.u(1, 0); b.u(1, 0)
    if idr: b.u(1, 0); b.u(1, lt_idr)
    else:
        b.u(1, bool(mmco))
        for op in mmco: b.ue(op[0]); [b.ue(a) for a in op[1:]]
        if mmco: b.ue(0)
    b.ue(0); b.se(0)                                   # cabac_init_idc, slice_qp_delta: past what the probe reads
    return (b"\x65" if idr else b"\x41") + escape(b.rbsp()) + bytes(rng.randrange(1, 256) for _ in range(600))


# (what, expected: S = sent, D = dropped, C = config)
def stream(rng):
    S = lambda **k: slice_(False, rng=rng, **k)
    I = lambda fn, **k: slice_(True, fn, rng=rng, **k)
    return [
        ("C", pps(0)), ("S", I(0)), ("S", S(fn=1, active=1)), ("S", S(fn=2)), ("S", S(fn=3, active=1)),
        ("S", S(fn=4, active=3)),                                       # more than one reference allowed: counted only
        ("S", S(fn=5, reorder=[(0, 0)])),                               # reorder to the previous picture: fine
        ("D", S(fn=6, reorder=[(0, 2)])),                               # reorder three pictures back: drop until IDR
        ("D", S(fn=7)), ("D", S(fn=8)),
        ("S", I(0)), ("S", S(fn=1)),
        ("D", S(fn=2, mmco=[(3, 0, 0)])),                               # short-term to long-term: drop
        ("D", S(fn=3)),
        ("S", I(0, lt_idr=1)),                                          # an IDR may be long-term: counted, kept
        ("S", S(fn=1)),
        ("C", pps(1)), ("S", I(0)),
        ("S", S(fn=1, active=2, wpred=1)),                              # weighted prediction, parsed past
        ("D", S(fn=2, active=2, wpred=1, mmco=[(6, 1)])),               # long-term index after the weight table: drop
        ("D", S(fn=3, wpred=1)),
        ("S", I(0)), ("S", S(fn=1, wpred=1)),
        ("S", S(fn=5, wpred=1)),                                        # frame_num gap: counted only
        ("S", S(fn=6, wpred=1, mmco=[(1, 0)])),                         # short-term unmark: counted only
        ("S", b"\x41\x9a"),                                             # a cut slice: not parsed, kept
        ("S", S(fn=7, wpred=1)),
        ("W", None), ("S", S(fn=8, wpred=1)),                           # a frame after 1.1 s: the metrics line with the totals
    ]


def inside(o):
    import mmap, os, time
    RING = "/ramdisk/carplay-alt-ring.bin"; IDRF = "/ramdisk/carplay-alt-force-idr.request"
    SIZE, HDR, SLOT, MAGIC = 0x1000710, 0x10, 0x4001c, 0x43505247
    os.makedirs("/ramdisk", exist_ok=True); open("/ramdisk/carplay-v725-intro-played", "w").close()
    for f in (RING, IDRF):
        if os.path.exists(f): os.unlink(f)
    out = "/tmp/probe.ts"; log = open("/tmp/probe.log", "w")
    b = subprocess.Popen([o + "/probe", out], stdout=log, stderr=subprocess.STDOUT); t = time.time()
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
    s = sps(); n = 0; sent = []; idr_requested = []
    for kind, nal in stream(random.Random(7)):
        if kind == "W":
            time.sleep(1.1); continue
        if kind == "C":
            put(1, bytes([1, s[1], s[2], s[3], 0xff, 0xe1]) + struct.pack(">H", len(s)) + s + bytes([1]) + struct.pack(">H", len(nal)) + nal, 0, 0)
            time.sleep(0.05); continue
        n += 1
        put(2, b"".join(struct.pack(">I", len(x)) + x for x in [b"\x09\xf0", nal]), n, (1000 << 32) + n * (1 << 32) // 15)
        sent.append(kind); time.sleep(0.07)
        idr_requested.append(os.path.exists(IDRF))
        if os.path.exists(IDRF): os.unlink(IDRF)
    time.sleep(1.0); b.terminate(); b.wait(timeout=10); log.close()
    ts = open(out, "rb").read(); pes = 0
    for i in range(0, len(ts) - 187, 188):
        q = ts[i:i + 188]
        if q[0] == 0x47 and ((q[1] & 0x1f) << 8 | q[2]) == 0x11 and q[1] & 0x40: pes += 1
    json.dump({"kinds": sent, "pes": pes, "idr_requested": idr_requested, "log": open("/tmp/probe.log").read()}, open(o + "/result.json", "w"))


def main():
    I, O = (Path(x).resolve() for x in sys.argv[1:3])
    assert not O.exists(); O.mkdir(parents=True)
    import importlib.util
    spec = importlib.util.spec_from_file_location("bb", H / "build-bridge.py"); bb = importlib.util.module_from_spec(spec); spec.loader.exec_module(bb)
    (O / "probe.c").write_text(bb.refprobe_source(bb.steady_source((I / "src/runtime/vc-runtime/runtime/altscreen_most_bridge.c").read_text())))
    R = "/i/src/runtime/vc-runtime/runtime"
    cc = ("cc -O2 -Wall -Wextra -Werror -Wno-unused-function -Wno-unused-parameter -Wno-sign-compare -Wno-format-truncation -std=gnu99 -pthread "
          "-D_GNU_SOURCE -DALTSCREEN_BRIDGE_FILE_OUTPUT -DALTSCREEN_STEADY_PTS -DALTSCREEN_REF_PROBE -I/i/tests/android-auto/e2e/stub -I%s" % R)
    script = "set -e\n%s /o/probe.c -o /o/probe\npython3 -I /h/test-refprobe.py --inside /o\n" % cc
    subprocess.run(["docker", "--context", "colima-cpmap-rgi", "run", "--rm", "--pull=never", "--network=none", "-v", "%s:/i:ro" % I, "-v", "%s:/h:ro" % H,
                    "-v", "%s:/o" % O, "cpmap143e-host-tests", "sh", "-c", script], check=True)
    r = json.loads((O / "result.json").read_text()); log = r["log"]; fails = []

    def check(c, m):
        print(("ok     " if c else "FAILED ") + m)
        if not c: fails.append(m)
    kinds = r["kinds"]
    check(r["pes"] == kinds.count("S"), "only the frames that must go reach the output (%d of %d, expected %d)" % (r["pes"], len(kinds), kinds.count("S")))
    first_drops = [i for i, k in enumerate(kinds) if k == "D" and (i == 0 or kinds[i - 1] != "D")]
    check([i for i, x in enumerate(r["idr_requested"]) if x] == first_drops, "an IDR is requested at the first dropped frame of each run, only there")
    check(len(re.findall(r"ref-probe sps=6764001f", log)) == 2 and "max_num_ref_frames=4" in log and "probe=on" in log,
          "SPS/PPS logged once per change, with max_num_ref_frames")
    check("avcC ready" not in log, "the per-IDR avcC line is gone")
    check(log.count("drop-until-idr") == 3 and log.count("resume-idr") == 3, "three drop runs, each ended by an IDR")
    tot = re.findall(r"ref-probe totals (.*)", log)
    last = dict(kv.split("=") for kv in tot[-1].split()) if tot else {}
    print("totals:", tot[-1] if tot else None)
    want = {"multi": "3", "max_active": "3", "reorder": "1", "long_term": "3", "mmco": "1", "fn_gap": "1", "bad": "1", "acts": "3",
            "dropped": str(kinds.count("D")), "b": "0"}
    check(all(last.get(k) == v for k, v in want.items()), "totals as expected %s" % want)
    print("BRIDGE_REFPROBE_PASS" if not fails else "BRIDGE_REFPROBE_FAIL %d" % len(fails))
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    if sys.argv[1:2] == ["--inside"]: inside(sys.argv[2])
    else: main()
