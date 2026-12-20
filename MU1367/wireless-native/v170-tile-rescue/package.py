#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Overlay ZIP for the published v1.7.0-e card: extract it over the v1.7.0-e SD, refresh the Toolbox, and
# Recovery gets "FIX stuck home media tile". Only adds files and one menu entry; no installer payload changes.
import hashlib, zipfile
from pathlib import Path

H = Path(__file__).resolve().parent
BASE = H.parent / "dist/v1.7.0-e-c07e6e6b/CarPlay_Maps_VC_MU1367_791_v1.7.0-e.zip"
BASE_SHA = "c07e6e6be38bf81493198369485b1ac5572211d4c8d61c01ae5b81a3fbf2fda7"
OUT = H.parent / "dist/v1.7.0-e-tile-rescue/CarPlay_Maps_VC_MU1367_791_v1.7.0-e_tile-rescue.zip"
ESD = "Toolbox/GEM/carplay-maps-vc-recovery.esd"
ANCHOR = '    label "Recovery - stop on any failure"\n    poll 0\n'
ENTRY = ('\nscript\n    value sys 1 0x0100 "/eso/hmi/engdefs/scripts/mqb/cpmap_v170_tile-rescue.sh"\n'
         '    label "FIX stuck home media tile, then INSTALL or RESTORE OEM"\n')

assert hashlib.sha256(BASE.read_bytes()).hexdigest() == BASE_SHA, "not the published v1.7.0-e ZIP"
with zipfile.ZipFile(BASE) as z:
    esd = z.read(ESD).decode()
assert esd.count(ANCHOR) == 1 and "tile-rescue" not in esd
esd = esd.replace(ANCHOR, ANCHOR + ENTRY)
launcher = (H / "launcher.sh").read_bytes()
files = {ESD: esd.encode(), "Toolbox/scripts/cpmap_v170_tile-rescue.sh": launcher, "RUN_TILE_RESCUE.sh": launcher,
         "Custom/carplay_mu1367_v170_rescue/rescue.sh": (H / "rescue.sh").read_bytes(),
         "TILE_RESCUE.md": (H / "TILE_RESCUE.md").read_bytes()}
OUT.parent.mkdir(parents=True, exist_ok=True)
with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
    for name, data in files.items():
        i = zipfile.ZipInfo(name, (2026, 12, 18, 0, 0, 0)); i.external_attr = (0o755 if name.endswith(".sh") else 0o644) << 16
        z.writestr(i, data, zipfile.ZIP_DEFLATED)
(OUT.parent / (OUT.name + ".sha256")).write_text("%s  %s\n" % (hashlib.sha256(OUT.read_bytes()).hexdigest(), OUT.name))
print(OUT)
