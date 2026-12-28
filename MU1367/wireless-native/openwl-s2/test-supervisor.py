#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""cluster-supervisor.patch on the build machine: the real supervisor under a fake root, with a dmdt that hangs once and an ignition
that goes off and on. The unpatched source must fail both. Usage: test-supervisor.py   (about 30 s, needs cc and patch)"""
import os, re, shutil, subprocess, tempfile, time
from pathlib import Path

H = Path(__file__).resolve().parent
D = Path(tempfile.mkdtemp()).resolve()


def start(name, patched):
    src, r = D / (name + "-src"), D / name
    shutil.copytree(H / "../../settings-v2/vendor/vc-runtime", src)
    if patched: subprocess.run(["patch", "-s", "-p0", "-i", str(H / "cluster-supervisor.patch")], cwd=src, check=True)
    subprocess.run(["cc", "-O1", "-w", '-DCPMAP_ROOT_PREFIX="%s"' % r, "carplay_cluster_supervisor.c", "-o", str(D / (name + "-bin"))], cwd=src / "runtime", check=True)
    def put(p, t, mode=0o644): f = r / p; f.parent.mkdir(parents=True, exist_ok=True); f.write_text(t); f.chmod(mode)
    put("eso/bin/apps/dmdt", '#!/bin/sh\necho "$*" >> %s/dmdt.log\nif [ -e %s/hang ];then rm %s/hang;exec sleep 60;fi\n' % (r, r, r), 0o755)
    put("mnt/app/carplaymaps/altscreen-most-bridge", "#!/bin/sh\nexec sleep 300\n", 0o755)
    put("mnt/app/carplaymaps/CLUSTER_AUTO_ENABLE", ""); put("ramdisk/carplay-dio-manager.pid", "%d\n" % os.getpid())
    put("mnt/icab/persistent/cpmap-ui/x", ""); put("mnt/persist/wlcp/x", "")
    put("dev/slog", "Dec 28 iocHandleClampStateChanged KL15(1)\n"); put("hang", ""); put("ramdisk/carplay-altstream.ready", "")
    return r, subprocess.Popen([D / (name + "-bin")])


log = lambda r: (r / "ramdisk/carplay-cluster-supervisor.log").read_text() if (r / "ramdisk/carplay-cluster-supervisor.log").exists() else ""
count = lambda r, e: len(re.findall("event=%s " % e, log(r)))
def wait(r, e, n, limit):
    t = time.monotonic()
    while count(r, e) < n: assert time.monotonic() - t < limit, "no %s x%d in %d s:\n%s" % (e, n, limit, log(r)); time.sleep(0.05)
    return time.monotonic() - t
def ignition(r, v):
    with open(r / "dev/slog", "a") as f: f.write("x iocHandleClamp"); f.flush(); time.sleep(0.3); f.write("StateChanged KL15(%d)\n" % v)   # cut in two reads


r, p = start("new", True); old, q = start("old", False)
try:
    wait(r, "display-command-timeout", 1, 8); wait(r, "takeover-failed", 1, 2); wait(r, "state-carplay-active", 1, 6)
    ignition(r, 0); ignition(old, 0); wait(r, "ignition-off-handback", 1, 2); wait(r, "state-oem-active", 1, 6)
    assert (r / "dmdt.log").read_text().splitlines()[-2:] == ["dc 70 33", "sc 4 70"]
    time.sleep(3); assert count(r, "state-carplay-active") == 1, "took the dash with the ignition off"
    ignition(r, 1); t = wait(r, "state-carplay-active", 2, 22); assert t > 14, "took the dash %.1f s after the ignition" % t
    (r / "mnt/persist/wlcp/IGNITION_HANDBACK_OFF").write_text(""); ignition(r, 0); wait(r, "ignition-off", 2, 2)
    time.sleep(1); assert count(r, "ignition-off-handback") == 1, "the off switch is ignored"
    assert not count(old, "takeover-failed") and not count(old, "state-carplay-active"), "the unpatched supervisor should still wait for its hung dmdt"
    print("SUPERVISOR_PASS")
finally:
    for x in (p, q): x.terminate()
    try: p.wait(15); q.wait(1)
    except subprocess.TimeoutExpired: p.kill(); q.kill()
    subprocess.run(["pkill", "-f", str(D)]); shutil.rmtree(D)
