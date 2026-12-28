#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The guidance JAR with Karan's CarPosition (the car's position for the phone over wireless).
Usage: build-guidance.py TOOLCHAIN_DIR BASE_GUIDANCE_JAR OUT_DIR (fresh)
Adds com.cpmap.rgi.CarPosition and one call to it at the start of GpsProbe.position; every other class stays byte-identical."""
import hashlib, os, subprocess, sys, zipfile
from pathlib import Path

H = Path(__file__).resolve().parent
TC, BASE, OUT = (Path(x).resolve() for x in sys.argv[1:4])
BASE_SHA = "98b42bf4824e8000a0ea4465a84da777f664b15ed275d2a4e1971636b1cbec75"   # v1.6.8-e-test5-r3, as in v1.7.0-e to v1.7.2-e
PROBE, CAR = "com/cpmap/rgi/GpsProbe.class", "com/cpmap/rgi/CarPosition.class"
assert hashlib.sha256(BASE.read_bytes()).hexdigest() == BASE_SHA
OUT.mkdir(parents=True)
J = TC / "jdk17/Contents/Home/bin"; asm = str(TC / "asm/asm-9.7.jar")
run = lambda *c: subprocess.run([str(x) for x in c], check=True)
run(J / "javac", "-nowarn", "-d", OUT / "tool", "-cp", asm, H / "CarPositionPatch.java")
# only the needed classes of the converted firmware JAR: javac cannot read some of its others
with zipfile.ZipFile(TC / "fw/K4525/lsd.jar") as z:
    for n in ("org/dsi/ifc/navigation/PosPosition", "de/vw/mib/bap/array/timer/TimerNotifier"): z.extract(n + ".class", OUT / "fw")
run(J / "javac", "-nowarn", "-Xlint:-options", "-g:none", "-encoding", "UTF-8", "--release", "7", "-cp", "%s%s%s" % (BASE, os.pathsep, OUT / "fw"), "-d", OUT / "cls", H / "CarPosition.java")
with zipfile.ZipFile(BASE) as z: old = {i.filename: z.read(i) for i in z.infolist()}
assert CAR not in old
(OUT / "probe.class").write_bytes(old[PROBE])
tool = (J / "java", "-cp", "%s%s%s" % (OUT / "tool", os.pathsep, asm), "CarPositionPatch")
run(*tool, "old", OUT / "cls" / CAR, OUT / "car.new"); run(*tool, "hook", OUT / "probe.class", OUT / "probe.new")
new = dict(old); new[PROBE] = (OUT / "probe.new").read_bytes(); new[CAR] = (OUT / "car.new").read_bytes()
assert all(d[4:8] == b"\0\0\0\x2e" for n, d in new.items() if n.endswith(".class")), "class version 46 needed (the unit's J9)"
jar = OUT / "guidance.jar"
with zipfile.ZipFile(jar, "w", zipfile.ZIP_DEFLATED) as z:
    for n in sorted(new): z.writestr(zipfile.ZipInfo(n, (2026, 12, 28, 0, 0, 0)), new[n], zipfile.ZIP_DEFLATED)
print(hashlib.sha256(jar.read_bytes()).hexdigest(), jar)
