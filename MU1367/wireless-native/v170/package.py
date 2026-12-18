#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Build the CarPlay Maps v1.7.0-e SD card and ZIP from published inputs, without rebuilding them.
Usage: package.py V155_ZIP V167E_ZIP OPENWL_BUILD_DIR OUT_DIR (fresh)
  V155_ZIP          the published CarPlay_Maps_VC_MU1367_791_v1.5.5.zip (pinned): the whole card, unchanged installers
  V167E_ZIP         the published CarPlay_Maps_VC_MU1367_790_791_v1.6.7-e.zip (pinned): its Custom/ only, nested, to take a
                    v1.6.x wireless layer off with its own tested removal
  OPENWL_BUILD_DIR  the output of ../openwl-s2/assemble.py at VERSION v1.7.0-e: the wireless layer"""
import hashlib, json, shutil, sys, zipfile
from pathlib import Path

H = Path(__file__).resolve().parent
V155, V167, OWL, OUT = (Path(x).resolve() for x in sys.argv[1:5])
VERSION = "v1.7.0-e"
V155_SHA = "13ffc6915af415f0904e1f43fea32c1978ce57412dc75a18e5717f056ec1692f"
V167_SHA = "c262dd53523e2bd812c4769eeda139540c4ee3a84fc41bf5aee5dd3dcdb887f5"
NEST = "Custom/carplay_mu1367_v16_removal/"
sha = lambda b: hashlib.sha256(b).hexdigest()


def once(text, old, new):
    assert text.count(old) == 1, "expected exactly once: " + old[:70]
    return text.replace(old, new)


assert not OUT.exists(), "use a fresh output directory"
assert sha(V155.read_bytes()) == V155_SHA and sha(V167.read_bytes()) == V167_SHA, "not the published v1.5.5 / v1.6.7-e ZIP"
owl = OWL / "sd-card/Custom/carplay_mu1367_openwl"
BUILD = (owl / "VERSION").read_text().strip()
assert BUILD.startswith("MU1367-%s-" % VERSION), BUILD
sd = OUT / "sd-card"
with zipfile.ZipFile(V155) as z:
    z.extractall(sd)
    base = {n: z.read(n) for n in z.namelist() if not n.endswith("/")}
with zipfile.ZipFile(V167) as z:
    nested = {NEST + n: z.read(n) for n in z.namelist() if n.startswith("Custom/") and not n.endswith("/")}
assert not any(Path(n).parts[0] == "Custom" and Path(n).parts[1] in ("carplay_mu1367_openwl", "carplay_mu1367_v170", "carplay_mu1367_v16_removal") for n in base)
for n, data in nested.items():
    (sd / n).parent.mkdir(parents=True, exist_ok=True); (sd / n).write_bytes(data)
(sd / NEST / "README.md").write_text(
    "# v1.6.7-e removal path\n\nThe unchanged `Custom/` folder of the published CarPlay Maps v1.6.7-e (ZIP SHA-256 `%s`).\n"
    "CarPlay Maps v1.7.0-e uses it only to take a v1.6.x wireless layer off (its *Remove latest update* and *complete OEM\n"
    "restore*) before it installs v1.5.5 and the new wireless layer. Do not run anything here by hand.\n" % V167_SHA)
shutil.copytree(owl, sd / "Custom/carplay_mu1367_openwl")
L = sd / "Custom/carplay_mu1367_v170"
L.mkdir()
shutil.copy2(H / "actions.sh", L / "actions.sh")
(L / "VERSION").write_text(VERSION + "\n")

# entry points: the SD scripts and the Toolbox scripts are the same file with the action filled in
entry = (H / "RUN.sh.in").read_text()
runs = {"INSTALL": "install", "UNINSTALL": "uninstall", "RESTORE": "restore-oem", "STATUS": "status", "LOGS": "logs",
        "REMOVE_WIRELESS": "remove-wireless", "RECOVER_WIRELESS": "recover-wireless", "WIRELESS_RETRY": "wireless-retry"}
for name, action in runs.items():
    (sd / ("RUN_%s.sh" % name)).write_text(entry.replace("@ACTION@", action))
S = sd / "Toolbox/scripts"
for script, action in (("cpmap_suite_install.sh", "install"), ("cpmap_suite_uninstall.sh", "uninstall"), ("cpmap_suite_restore-oem.sh", "restore-oem")):
    assert (S / script).is_file(); (S / script).write_text(entry.replace("@ACTION@", action))
for action in ("status", "logs", "remove-wireless", "recover-wireless", "wireless-retry"):
    (S / ("cpmap_v170_%s.sh" % action)).write_text(entry.replace("@ACTION@", action))

G = sd / "Toolbox/GEM"
main = (G / "carplay-maps-vc.esd").read_text()
main = once(main, '"MU1367 / 791 v1.5.5 (CarPlay + Android Auto, home tiles)"', '"MU1367 / 791 %s (CarPlay, wireless CarPlay, Android Auto, home tiles)"' % VERSION)
main = once(main, '"Install / update CarPlay integration (reboot)"', '"INSTALL / update everything (repeat after each restart)"')
(G / "carplay-maps-vc.esd").write_text(main)
rec = (G / "carplay-maps-vc-recovery.esd").read_text()
rec = once(rec, '"RESTORE OEM + retain all snapshots (reboot)"', '"RESTORE OEM, wireless first (repeat after each restart)"')
rec = once(rec, '"Remove latest update only (reboot)"', '"Remove latest update only, wireless first (reboot)"')
(G / "carplay-maps-vc-recovery.esd").write_text(rec)
wl = "screen CarPlay-Wireless carplay-maps-vc\n\nkeyValue\n    value String sys 0x00000000 0\n    label \"Wireless CarPlay (%s)\"\n    poll 0\n" % BUILD
for action, label in (("status", "Status (read only)"), ("logs", "Save wireless logs to the SD"),
                      ("remove-wireless", "Remove wireless CarPlay, keep v1.5.5 (reboot)"),
                      ("recover-wireless", "Recover an interrupted wireless step (reboot)"),
                      ("wireless-retry", "New wireless trial start, after it switched off (reboot)")):
    wl += '\nscript\n    value sys 1 0x0100 "/eso/hmi/engdefs/scripts/mqb/cpmap_v170_%s.sh"\n    label "%s"\n' % (action, label)
(G / "carplay-maps-vc-wireless.esd").write_text(wl)
# menus that earlier cards left on the unit: same file names, now only a pointer (Update toolbox overwrites them)
moved = 'screen %s %s\n\nkeyValue\n    value String sys 0x00000000 0\n    label "Not used since %s: see CarPlay Maps VC"\n    poll 0\n'
(G / "openwl-wireless.esd").write_text(moved % ("OpenWL-Wireless-Test", "Customization", VERSION))
(G / "carplay-maps-vc-experimental.esd").write_text(moved % ("CarPlay-Experimental", "carplay-maps-vc", VERSION))

for n in ("START_HERE.md", "RELEASE-NOTES.md"):
    (sd / n).rename(sd / ("BASELINE_V155_" + n))
    shutil.copy2(H / n, sd / n)
(sd / "MU1367_RELEASE_MANIFEST.json").rename(sd / "BASELINE_V155_MU1367_RELEASE_MANIFEST.json")
(sd / "FILES_SHA256.json").unlink()

# self-checks: every installer this card runs is byte-identical to the one its own tests passed with
for n, data in base.items():
    if n.startswith("Custom/"): assert (sd / n).read_bytes() == data, n
for n, data in nested.items(): assert (sd / n).read_bytes() == data, n
for f in owl.rglob("*"):
    if f.is_file(): assert (sd / "Custom/carplay_mu1367_openwl" / f.relative_to(owl)).read_bytes() == f.read_bytes(), f

files = {str(f.relative_to(sd)): sha(f.read_bytes()) for f in sorted(sd.rglob("*")) if f.is_file()}
(sd / "FILES_SHA256.json").write_text(json.dumps(files, indent=1, sort_keys=True) + "\n")
manifest = {"package": VERSION, "profile": "MU1367/791", "wireless_build": BUILD,
            "inputs": {"v1.5.5": V155_SHA, "v1.6.7-e (Custom/ nested, removal only)": V167_SHA},
            "unchanged_from_inputs": ["Custom/ of v1.5.5", NEST + "Custom/ of v1.6.7-e", "Custom/carplay_mu1367_openwl (wireless build)"],
            "changed": ["RUN_*.sh", "Toolbox/scripts/cpmap_suite_{install,uninstall,restore-oem}.sh", "Toolbox/scripts/cpmap_v170_*.sh",
                        "Toolbox/GEM/carplay-maps-vc{,-recovery,-wireless,-experimental}.esd", "Toolbox/GEM/openwl-wireless.esd",
                        "START_HERE.md", "RELEASE-NOTES.md", "FILES_SHA256.json"],
            "added": ["Custom/carplay_mu1367_v170"]}
(sd / "MU1367_RELEASE_MANIFEST.json").write_text(json.dumps(manifest, indent=1) + "\n")
name = "CarPlay_Maps_VC_MU1367_791_%s.zip" % VERSION
with zipfile.ZipFile(OUT / name, "w", zipfile.ZIP_DEFLATED) as z:
    for f in sorted(sd.rglob("*")):
        if f.is_file():
            i = zipfile.ZipInfo(str(f.relative_to(sd)), (2026, 12, 18, 0, 0, 0)); i.external_attr = 0o644 << 16
            z.writestr(i, f.read_bytes(), zipfile.ZIP_DEFLATED)
(OUT / (name + ".sha256")).write_text("%s  %s\n" % (sha((OUT / name).read_bytes()), name))
print(VERSION, BUILD, len(files), "files", OUT / name)
