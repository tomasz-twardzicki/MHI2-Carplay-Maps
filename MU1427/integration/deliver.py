#!/usr/bin/env python3
"""Collect only verified MU1427 artifacts, port sources and documentation. GPL-3.0+."""
import argparse
import io
import json
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile
from build import REPO, REVISION, sha
from package import ARCHIVE, write_zip
from release import VERSION

HERE = Path(__file__).resolve().parent


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for n in ('package', 'build', 'host-results', 'native-results', 'upgrade-results', 'support-results', 'adapter-results', 'adapter-qnx-results', 'legacy-native-results', 'legacy-install-results', 'rescue', 'output'):
        p.add_argument('--' + n, type=Path, required=True)
    a = p.parse_args()
    host = json.loads(a.host_results.read_text())
    native = json.loads(a.native_results.read_text())
    upgrade = json.loads(a.upgrade_results.read_text())
    support = json.loads(a.support_results.read_text())
    adapter = json.loads(a.adapter_results.read_text())
    adapter_qnx = json.loads(a.adapter_qnx_results.read_text())
    legacy_native = json.loads(a.legacy_native_results.read_text())
    legacy_install = json.loads(a.legacy_install_results.read_text())
    assert legacy_native['passed'] and legacy_native['qnx_execution'] and legacy_install['passed']
    assert adapter['passed'] and adapter_qnx['passed'] and adapter_qnx['qnx_execution']
    package = a.package / ARCHIVE
    assert host['passed'] and native['passed']
    assert legacy_install['archive_sha256'] == sha(package.read_bytes())
    assert legacy_install['rescue_sha256'] == sha(a.rescue.read_bytes())
    assert host['archive_sha256'] == sha(package.read_bytes())
    assert upgrade['passed'] and upgrade['archive_sha256'] == sha(package.read_bytes())
    assert support['passed'] and support['archive_sha256'] == sha(package.read_bytes())
    assert upgrade['rescue']['interrupted_upgrade_recovered'] and upgrade['rescue']['archive_sha256'] == sha(a.rescue.read_bytes())
    assert host['rescue']['passed'] and host['rescue']['archive_sha256'] == sha(a.rescue.read_bytes())
    payload = a.package / 'sd-card/Custom/carplay_mu1427_v154'
    assert legacy_native['companion_sha256'] == sha((payload / 'legacy-adapter.so').read_bytes())
    assert len(legacy_install['current_runtime_files_unchanged']) == 18
    for n, m in native['payloads'].items():
        assert sha((payload / n).read_bytes()) == m['sha256'], n
    for mode,name in (('base','core.so'),('tuning','core-turn-cards.so')):
        assert adapter['results'][mode]['core_sha256'] == adapter_qnx['core_sha256'][mode] == sha((payload/name).read_bytes())
    out = a.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    shutil.copy2(package, out / ARCHIVE)
    shutil.copy2(a.rescue, out / a.rescue.name)
    for n in ('START_HERE.md', 'KNOWN-ISSUES.md', 'NOTICE.md'):
        shutil.copy2(a.package / 'sd-card' / n, out / n)
    shutil.copy2(a.package / 'manifest.json', out / 'manifest.json')
    (out / 'README.md').write_text('''# MU1427 / 791 v1.5.4-e — pre-release

Complete MQB Toolbox package for K3342 MU1427, hardware 50/70, AID 791.
Read [START_HERE.md](START_HERE.md) before installation and prepare the separate
rescue card. **Upgrading from published MU1427 v1.2.0 is supported:** run Install /
upgrade, fully reboot, then run Install / upgrade again and reboot. The old runtime,
OEM originals and pairing data are preserved in an on-unit archive. Unknown test
add-ons, unrelated boot changes and damaged backups are refused before writes.

Based on the pinned wired v1.5.4 release. No v1.5.5 home-screen tiles, Android Auto,
native wireless receiver or MU1367 day/night experiments. Settings use **Toolbox**;
the MU1367 on-screen menu's widget templates are absent from MU1427.

The two map cores use MU1427's AES offset. Native guidance, lanes, arrival time,
audio/artwork, controls, mirroring, animation and stream settings are included.
The port also adapts lane-reply headers and the mirror renderer's library names.

**Revision 2 restores the missing log collector and explicit recovery entries:**

- **Collect diagnostics to SD**, directly in `carplay-maps-vc` and in `CarPlay-Diagnostics`.
  Output is `Log/cpmap-diag-PID-N/`; the unit files are read-only.
- **Restore saved OEM snapshot**, with backups and projection settings retained.
- **FULL ROLLBACK to OEM**, covering the current suite, v1.2.0 and interrupted upgrades,
  with projection settings moved to a separate archive on their persistent filesystem.
- **Recover interrupted installation**, including partial staging files left by power loss.

**Revision 4 adds a separate v1.2.0 adapter compatibility entry.**
A v1.2.0 user can update Toolbox only, then choose **CarPlay-Tuning → v1.2.0 adapter
compatibility: enable (full reboot)**. The existing core, layouts, JARs and guidance
remain unchanged. The adjacent remove action restores both original DIO launchers.
Both actions require a full reboot. Do not select Install / upgrade for this test.
Remove the companion and fully reboot before any later full upgrade. All 18 current
suite runtime files are unchanged from revision 3.

**Revision 3 adds Adapter cluster compatibility in CarPlay-Tuning, off by default.**
Enable it, then reconnect CarPlay to offer the cluster in the separate display
property response. Main-screen stream 110 remains separate from cluster stream 111;
the adapter still needs to carry the secondary stream. It does not add wireless
hardware or repair adapters that cannot relay cluster video. Disabling restores
the baseline property response and preserves ordinary wired cluster advertising.

In revision 3 only the two map cores changed; the other 16 native/JAR runtime files are unchanged.
Update Toolbox from the new card. Existing v1.5.4-e installations update the known
core in one Install / upgrade pass, preserving the original snapshot, settings and
turn-card choice; fully reboot afterwards. The option remains off unless selected.
The original v1.2.0 two-pass migration and the revision-2 recovery menus remain.

Passed: host behavior, fresh/repeat/restore/failure installation, Toolbox settings/readback,
both JAR linkage variants, native ELF/API/command checks, host rescue and exact-v1.2.0
upgrade checks for every published map layout, with/without native guidance and NAI.
Same-boot retries are blocked; interrupted upgrades resume from verified snapshots.
[VERIFICATION.json](VERIFICATION.json) pins the exact cases and results to this ZIP.
The new response passed host sanitizers and QNX ARM response/loader checks with
MU1427 firmware libc/socket and simulated CF/stock callbacks.
**Not run:** MU1427 factory J9 or shell in QNX emulation, or a car/adapter test. The rescue
autorun transport has not been exercised on an MU1427 unit. Treat this as a test
package until vehicle validation, rather than a vehicle-validated stable release.

[Checksums](SHA256SUMS.txt) · [Limits](KNOWN-ISSUES.md) · [Sources/credits](NOTICE.md).
''')
    verification = {'passed': True, 'archive_sha256': sha(package.read_bytes()),
        'host': host, 'native': native, 'upgrade': upgrade, 'support': support, 'adapter_host': adapter, 'adapter_qnx': adapter_qnx, 'legacy_native': legacy_native, 'legacy_install': legacy_install, 'qnx_factory_j9_tested': False,
        'qnx_factory_shell_tested': False, 'vehicle_tested': False,
        'native_check_note': 'Factory export inventory uses hardware 50; exact HMI, driver, AirPlay, config, DIO and boot fingerprints match hardware 70.',
        'source_revision': REVISION}
    (out / 'VERIFICATION.json').write_text(json.dumps(verification, indent=2) + '\n')
    with tempfile.TemporaryDirectory(prefix='mu1427-source-') as tmp:
        source = Path(tmp)
        for f in HERE.iterdir():
            if f.is_file() and f.suffix in ('.py', '.java', '.sh', '.json', '.md', '.c', '.h'):
                dest = source / 'MU1427/integration' / f.name
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(f, dest)
        # Exact build-source snapshot, with no converted factory classes or build outputs.
        exported = a.build / 'source/MU1367/integration'
        for f in exported.rglob('*'):
            if f.is_file() and f.suffix in ('.py', '.java', '.sh', '.json', '.md', '.c', '.h', '.S', '.txt'):
                dest = source / 'ported-v1.5.4/MU1367/integration' / f.relative_to(exported)
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(f, dest)
        archive = subprocess.check_output(['git', '-C', str(REPO), 'archive', REVISION,
            'MU1367/port', 'MU1427/route-guidance', 'MU1427/now-playing', 'MU1427/NavActiveIgnore', 'LICENSE'])
        with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
            for member in tar.getmembers():
                path = Path(member.name)
                if member.isfile() and (path.name == 'LICENSE' or path.suffix in
                    ('.py', '.java', '.sh', '.json', '.md', '.c', '.h', '.S', '.txt')):
                    dest = source / member.name
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    dest.write_bytes(tar.extractfile(member).read())
        (source / 'SOURCE_README.md').write_text('''# MU1427 v1.5.4-e port source companion

MU1427/integration contains the port recipe and tests. ported-v1.5.4 contains
the exact exported and adapted v1.5.4 integration source used for this runtime.
Shared MU1427 and MU1367/port patch dependencies are from the pinned base revision.

To rebuild with the recipe, use this repository at the base revision named in
build.py and overlay MU1427/integration. Supply the pinned published base ZIP,
private matching firmware/JXE/converted classes, a pinned MU1427 revision-2 or
revision-3 or revision-4 ZIP required by --published-runtime, and the documented toolchain.
Unchanged native helpers and the original Toolbox are reused from the pinned ZIP.
The v1.2.0 companion is built separately with build-legacy-adapter.py, then
repack-legacy.py adds it to the exact pinned revision-3 package. Full package.py
builds also require --legacy-adapter-build. test-legacy-native.py runs the companion
over the three real v1.2.0 cores on QNX with CF/stock callback doubles;
test-legacy-install.py checks the generated menus against the published installers.
Their upstream source/license provenance remains as documented in that release.

No OEM firmware, converted factory classes, unit captures or test snapshots are
included. The public FACTORY.json files contain fingerprints, not firmware bytes.
''')
        write_zip(out / ARCHIVE.replace('.zip', '-source.zip'), source)
    (out / '.gitignore').write_text('*.zip\n')
    sums = []
    for f in sorted(out.iterdir()):
        if f.is_file() and not f.name.startswith('.') and f.name != 'SHA256SUMS.txt':
            sums.append(sha(f.read_bytes()) + '  ' + f.name)
    (out / 'SHA256SUMS.txt').write_text('\n'.join(sums) + '\n')
    print(out / ARCHIVE)
    print(out / 'START_HERE.md')


if __name__ == '__main__':
    main()
