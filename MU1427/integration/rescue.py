#!/usr/bin/env python3
"""Build the MU1427 v1.5.4 SWDL-autorun rescue card (GPL-3.0-or-later)."""
import argparse
import hashlib
from pathlib import Path
import shutil
from package import write_zip
from release import VERSION

HERE = Path(__file__).resolve().parent
FINAL = '''#!/bin/ksh
# Runs on RCC. Disable autorun first, then execute recovery on MMX.
V=${2:-}
case "$V" in /net/mmx/*) V=${V#/net/mmx};; esac
if [ -z "$V" ]; then
 if [ -f /net/mmx/fs/sda0/MU1427Rescue/final/control.sh ];then V=/fs/sda0
 elif [ -f /net/mmx/fs/sdb0/MU1427Rescue/final/control.sh ];then V=/fs/sdb0
 else echo MU1427_RESCUE_CARD_NOT_FOUND;touch /tmp/SWDLScript.Result;exit 0;fi
fi
on -f mmx /bin/mount -uw "$V" || { touch /tmp/SWDLScript.Result;exit 0; }
on -f mmx /bin/mv "$V/Swdlautorun.txt" "$V/_Swdlautorun.txt" || { touch /tmp/SWDLScript.Result;exit 0; }
on -f mmx /bin/mkdir -p "$V/Log"
on -f mmx /bin/ksh "$V/MU1427Rescue/final/control.sh" recover "$V/MU1427Rescue/final" > "/net/mmx$V/Log/mu1427-v154-rescue.txt" 2>&1
on -f mmx /bin/sync
on -f mmx /bin/mount -ur "$V"
touch /tmp/SWDLScript.Result
'''
README = '''# MU1427 v1.5.4 rescue SD card

Prepare this separate FAT32 card BEFORE the first v1.5.4 car test. Extract the
ZIP contents to its root. Keep the installation card separate.

If the HMI is blank after installation, disconnect the phone and insert this
card in SD1. Its Swdlautorun.txt invokes the Toolbox SWDL mechanism without
requiring the HMI. Allow several minutes for it to finish. Remove the card,
then fully reboot the unit using the normal hardware reboot/power-cycle procedure.

On a computer check Log/mu1427-v154-rescue.txt. Success ends with
MU1427_V154_RESTORED_FULL_REBOOT_REQUIRED. Autorun is renamed before recovery,
so reinsertions do not repeatedly start the operation. To rearm, rename
_Swdlautorun.txt to Swdlautorun.txt.

This card restores the verified v1.5.4-e OEM snapshot, or the exact published
v1.2.0 stack's verified OEM originals through the pinned migration controller.
Revision 4 first detaches a recognized v1.2.0 adapter companion and restores its
original DIO launchers. This is full OEM recovery, not just removal of that
companion; use its Toolbox remove entry to keep the v1.2.0 installation.
It checks exact K3342 MU1427 firmware and every backup before restoring any.
It contains no OEM firmware and cannot repair missing/damaged backups or unknown
add-ons. Keep every on-unit snapshot and companion backup directory.

The autorun transport follows the existing Toolbox rescue-card mechanism.
This MU1427 card has host recovery tests but has not been run on an MU1427 unit.
'''


def build(package, output):
    output.mkdir(parents=True, exist_ok=False)
    card = output / 'card'
    final = card / 'MU1427Rescue/final'
    final.mkdir(parents=True)
    payload = package / 'sd-card/Custom/carplay_mu1427_v154'
    for name in ('control.sh', 'verify', 'upgrade.sh', 'legacy-adapter.sh'):
        shutil.copy2(payload / name, final / name)
    (final / 'finalScript.sh').write_text(FINAL)
    marker = card / 'MU1427Rescue/marker/mu1427-rescue.txt'
    marker.parent.mkdir()
    marker.write_text('MU1427 v1.5.4 snapshot recovery marker.\n')
    hashes = []
    count = 0
    for f in sorted(final.iterdir()):
        b = f.read_bytes()
        assert len(b) < 524288
        count += len(b)
        hashes.append('FileName = "' + f.name + '"\nFileSize = "' + str(len(b)) +
                      '"\nCheckSum = "' + hashlib.sha1(b).hexdigest() + '"\n')
    body = '\n'.join(hashes).encode()
    (final / 'hashes.txt').write_bytes(body)
    donor = (package / 'sd-card/metainfo2.txt').read_text()
    head = donor[:donor.index('\n[common]', donor.index('[Signature]'))]
    meta = head + '''
[common]
skipSaveTrainName = "true"
vendor = "CarPlay Maps VC"
skipCheckSignatureAndVariant = "true"
region = "Europe"
region2 = "RoW"
variant = "FM?-*-*-*-*"
release = "MU1427 v1.5.4 snapshot rescue"
skipMetaCRC = "true"
skipFileCopyCrc = "true"
skipCheckVariant = "true"
skipCheckRegion = "true"
FinalScript = "./MU1427Rescue/final/finalScript.sh"
FinalScriptChecksum = "@FINAL@"
FinalScriptMaxTime = "120"
FinalScriptName = "Final Script"

[MU1427Rescue\\final\\Dir]
FileSize = "@SIZE@"
CheckSum = "@DIR@"

[MU1427Rescue]
VendorInfo = "CarPlay Maps VC"
DeviceDescription = "MU1427 v1.5.4 rescue"
DownloadGroup = "MU1427Rescue"

[MU1427Rescue\\marker\\0\\default\\File]
checkUpdate = "true"
CheckSumSize = "524288"
CheckSum = "@MARKER@"
FileSize = "@MARKERSIZE@"
Version = "1"
Source = "../../mu1427-rescue.txt"
Destination = "/net/mmx/mnt/app/eso/hmi/engdefs/mu1427-rescue.txt"
DisplayName = "MU1427 snapshot rescue"
DeleteDestinationDirBeforeCopy = "false"
UpdateOnlyExisting = "false"
'''
    for key, value in {'FINAL': hashlib.sha1(FINAL.encode()).hexdigest(),
                       'SIZE': str(count + len(body)), 'DIR': hashlib.sha1(body).hexdigest().upper(),
                       'MARKER': hashlib.sha1(marker.read_bytes()).hexdigest().upper(),
                       'MARKERSIZE': str(marker.stat().st_size)}.items():
        meta = meta.replace('@' + key + '@', value)
    meta = meta.replace('MU1427 v1.5.4', 'MU1427 v' + VERSION)
    (card / 'metainfo2.txt').write_bytes(meta.replace('\n', '\r\n').encode())
    (card / 'Swdlautorun.txt').touch()
    (card / 'START_HERE.md').write_text(README.replace('v1.5.4', 'v' + VERSION) + '\nInterrupted v1.2.0 upgrades are also resumed to the verified OEM baseline; reboot afterwards, then run Install / upgrade again. The old installation is preserved under /mnt/app/carplay-mu1427-v120-upgrade.\n')
    archive = output / ('MU1427_791_v' + VERSION + '_rescue.zip')
    write_zip(archive, card)
    return archive


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--package', required=True, type=Path)
    p.add_argument('--output', required=True, type=Path)
    a = p.parse_args()
    print(build(a.package.resolve(), a.output.resolve()))
