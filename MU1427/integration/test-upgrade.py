#!/usr/bin/env python3
"""Install the exact published v1.2.0 into host fixtures, then exercise the upgrade.
Only firmware IO/mounts and the ARM hash helper are substituted. GPL-3.0-or-later.
"""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import zipfile
from build import sha
from release import ARCHIVE

HERE = Path(__file__).resolve().parent


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for n in ('legacy', 'package', 'inputs', 'verifier', 'output'):
        p.add_argument('--' + n, type=Path, required=True)
    p.add_argument('--rescue', type=Path)
    a = p.parse_args()
    legacy = json.loads((HERE / 'LEGACY.json').read_text())
    assert sha(a.legacy.read_bytes()) == legacy['archive_sha256']
    out = a.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    for archive, name in [(a.legacy, 'old-sd'), (a.package, 'new-sd')]:
        with zipfile.ZipFile(archive) as z:
            z.extractall(out / name)
            for entry in z.infolist():
                if not entry.is_dir():
                    (out / name / entry.filename).chmod((entry.external_attr >> 16) & 0o777 or 0o644)
    oldsd = out / 'old-sd'
    new = out / 'new-sd/Custom/carplay_mu1427_v154'
    oldsha = sha((new / 'verify').read_bytes())
    oldup = sha((new / 'upgrade.sh').read_bytes())
    hostsha = sha(a.verifier.read_bytes())
    (new / 'upgrade.sh').write_text((new / 'upgrade.sh').read_text().replace(oldsha, hostsha))
    newup = sha((new / 'upgrade.sh').read_bytes())
    (new / 'control.sh').write_text((new / 'control.sh').read_text().replace(oldsha, hostsha).replace(oldup, newup))
    shutil.copy2(a.verifier, new / 'verify')
    (new / 'verify').chmod(0o755)
    unit = out / 'unit'
    results = {}
    def run(script, args, label, ok=True, env=None):
        r = subprocess.run(['/bin/ksh', str(script), *map(str, args)],
            env={**os.environ, 'CPMAP_TEST_ROOT': str(unit), **(env or {})}, capture_output=True, text=True)
        (out / (label + '.log')).write_text(r.stdout + r.stderr)
        assert (r.returncode == 0) == ok, label + '\n' + r.stdout + r.stderr
        return r.stdout
    original_paths = {'boot': 'mnt/app/eso/hmi/lsd/lsd.sh', 'dio': 'mnt/app/eso/bin/apps/dio_manager',
                      'driver': 'mnt/app/armle/lib/dll/ipod-drvr-iap2.so', 'iap2.cfg': 'mnt/system/etc/mm/iap2.cfg'}
    def setup(variant='default', guidance=True, nai=False):
        if unit.exists():
            shutil.rmtree(unit)
        for d in ('ifs', 'ramdisk', 'mnt/system/etc/mm', 'mnt/app/eso/bin/apps', 'mnt/app/armle/lib/dll', 'mnt/app/eso/hmi/lsd/jars'):
            (unit / d).mkdir(parents=True, exist_ok=True)
        os.link(a.inputs.resolve() / 'lsd.jxe', unit / 'ifs/lsd.jxe')
        for n, dest in original_paths.items():
            shutil.copy2(a.inputs / n, unit / dest)
        for key in ('boot', 'dio'):
            (unit / original_paths[key]).chmod(0o755)
        payload = oldsd / 'Custom/carplay_maps_vc/payload'
        text = run(payload / 'common/install-carplay-maps.sh', [payload, 'MU1427', '791'], 'old-video')
        assert 'CPMAP_INSTALL_OK' in text
        if variant != 'default':
            run(oldsd / 'Toolbox/scripts/cpmap_tune.sh', [variant], 'old-tune', env={'CPMAP_TEST_MEDIA': str(oldsd)})
        if guidance:
            text = run(oldsd / 'Toolbox/scripts/cpmap_guidance.sh', ['install', oldsd / 'Custom/carplay_native_guidance'], 'old-guidance')
            assert 'CPMAP_GUIDANCE_INSTALLED_REBOOT_REQUIRED' in text
        if nai:
            # Run the published NAI script with only absolute fixture paths, media
            # discovery and mount calls adapted; keep its actual patch algorithm.
            code = (oldsd / 'Toolbox/scripts/install_nav_active_ignore.sh').read_text()
            begin = code.index('if [ "$_"')
            end = code.index('JXE=/ifs/lsd.jxe')
            code = code[:begin] + 'VOLUME=' + str(oldsd) + '\n' + code[end:]
            code = code.replace('JXE=/ifs/lsd.jxe', 'JXE=' + str(unit / 'ifs/lsd.jxe'))
            code = code.replace('/mnt/app/eso/hmi/lsd', str(unit / 'mnt/app/eso/hmi/lsd'))
            code = code.replace('mount -uw /mnt/app', ':').replace('mount -ur /mnt/app', ':')
            fixture = out / 'old-nai-fixture.sh'
            fixture.write_text(code)
            run(fixture, [], 'old-nai')
        # Model the completed old installation after its required boot.
        (unit / 'ramdisk/old-synthetic-status').write_text('fixture\n')
    def originals():
        for n, dest in original_paths.items():
            assert sha((unit / dest).read_bytes()) == sha((a.inputs / n).read_bytes()), n
    def reboot():
        shutil.rmtree(unit / 'ramdisk')
        (unit / 'ramdisk').mkdir()
    def preserved():
        root = unit / 'mnt/app/carplay-mu1427-v120-upgrade'
        for n in ('boot', 'dio', 'driver', 'config'):
            assert (root / 'previous' / n).is_file()
        assert (root / 'archive/carplaymaps/stock_first/dio_manager.real').read_bytes() == (a.inputs / 'dio').read_bytes()
        return root
    for variant in ('default', 'wide-card', 'no-card'):
        for guidance in (False, True):
            for nai in (False, True):
                label = variant + '-rg' + str(int(guidance)) + '-nai' + str(int(nai))
                setup(variant, guidance, nai)
                previous = {n: (unit / path).read_bytes() for n, path in original_paths.items()}
                text = run(new / 'control.sh', ['install', new], label + '-pass1')
                assert 'MU1427_UPGRADE_V1_2_0_REBOOT_THEN_INSTALL_AGAIN' in text
                originals()
                assert not (unit / 'mnt/app/carplay-mu1427-v154').exists()
                u = preserved()
                for n, old in previous.items():
                    assert (u / 'previous' / ('config' if n == 'iap2.cfg' else n)).read_bytes() == old
                text = run(new / 'control.sh', ['install', new], label + '-same-boot')
                assert 'REBOOT_THEN_INSTALL_AGAIN' in text
                assert not (unit / 'mnt/app/carplay-mu1427-v154').exists()
                reboot()
                text = run(new / 'control.sh', ['install', new], label + '-pass2')
                assert 'MU1427_RELEASE_1_5_4_E_INSTALLED_FULL_REBOOT_REQUIRED' in text
                run(new / 'control.sh', ['install', new], label + '-repeat')
                run(new / 'control.sh', ['remove', new], label + '-remove')
                originals()
                preserved()
                results[label] = {'passed': True, 'old_installer_executed': True,
                                  'same_boot_refused': True, 'upgrade_and_repeat': True,
                                  'oem_restore': True, 'legacy_snapshot_preserved': True}
    for case in ('unknown-core', 'bad-driver-backup', 'bad-dio-backup', 'modified-jar',
                 'modified-controller', 'modified-boot', 'unknown-nai', 'symlink-backup', 'lock', 'corrupt-new-payload', 'symlink-nai-backup'):
        setup(guidance=True, nai=True)
        app = unit / 'mnt/app'
        changes = {'unknown-core': 'carplaymaps/core.so', 'bad-driver-backup': 'route-guidance-b1/stock-driver.so',
                   'bad-dio-backup': 'carplaymaps/stock_first/dio_manager.real',
                   'modified-jar': 'eso/hmi/lsd/jars/CarPlayRouteGuidanceD1.jar',
                   'modified-controller': 'carplay-route-guidance/control.sh',
                   'unknown-nai': 'eso/hmi/lsd/jars/NavActiveIgnore.jar'}
        if case in changes:
            (app / changes[case]).write_bytes(b'unknown')
        elif case == 'modified-boot':
            with (app / 'eso/hmi/lsd/lsd.sh').open('a') as f:
                f.write('# unrelated customization\n')
        elif case == 'symlink-backup':
            f = app / 'route-guidance-b1/stock-driver.so'
            f.unlink()
            f.symlink_to(a.inputs.resolve() / 'driver')
        elif case == 'lock':
            (unit / 'ramdisk/.carplay-guidance-install-lock').mkdir()
        elif case == 'symlink-nai-backup':
            f = app / 'eso/hmi/lsd/lsd.sh.bu'
            f.unlink()
            f.symlink_to(a.inputs.resolve() / 'boot')
        saved = (new / 'core.so').read_bytes()
        if case == 'corrupt-new-payload':
            (new / 'core.so').write_bytes(b'corrupt')
        before = {n: (unit / path).read_bytes() for n, path in original_paths.items()}
        run(new / 'control.sh', ['install', new], case, ok=False)
        (new / 'core.so').write_bytes(saved)
        assert not (app / 'carplay-mu1427-v120-upgrade').exists(), case
        for n, data in before.items():
            assert (unit / original_paths[n]).read_bytes() == data, case
        results[case] = {'passed': True, 'refused_before_persistent_writes': True}
    setup()
    inject = out / 'failure-bin'
    inject.mkdir()
    marker = out / 'rename-failed-once'
    (inject / 'mv').write_text('#!/bin/sh\ncase "$1" in *ipod-drvr-iap2.so.mu1427-upgrade) if [ ! -e "' + str(marker) + '" ];then : > "' + str(marker) + '";exit 1;fi;;esac\nexec /bin/mv "$@"\n')
    (inject / 'mv').chmod(0o755)
    run(new / 'control.sh', ['install', new], 'interrupted', ok=False, env={'PATH': str(inject) + ':' + os.environ['PATH']})
    assert (unit / 'mnt/app/carplay-mu1427-v120-upgrade/STATE').read_text().strip() == 'prepared'
    text = run(new / 'control.sh', ['recover', new], 'resume-interrupted')
    assert 'REBOOT_THEN_INSTALL_AGAIN' in text
    originals()
    reboot()
    run(new / 'control.sh', ['install', new], 'resume-pass2')
    results['interrupted-restore-and-resume'] = {'passed': True}
    # The card must also recover an interrupted pre-new-suite migration, when
    # /mnt/app/carplay-mu1427-v154 does not yet exist.
    rescue_result = None
    if a.rescue:
        setup(guidance=True, nai=True)
        marker.unlink()
        run(new / 'control.sh', ['install', new], 'rescue-interrupt', ok=False, env={'PATH': str(inject) + ':' + os.environ['PATH']})
        rescue = out / 'rescue'
        with zipfile.ZipFile(a.rescue) as z:
            z.extractall(rescue)
        final = rescue / 'MU1427Rescue/final'
        (final / 'upgrade.sh').write_text((final / 'upgrade.sh').read_text().replace(oldsha, hostsha))
        (final / 'control.sh').write_text((final / 'control.sh').read_text().replace(oldsha, hostsha).replace(oldup, newup))
        shutil.copy2(a.verifier, final / 'verify')
        (final / 'verify').chmod(0o755)
        text = run(final / 'control.sh', ['recover', final], 'rescue-upgrade')
        assert 'REBOOT_THEN_INSTALL_AGAIN' in text
        originals()
        reboot()
        run(new / 'control.sh', ['install', new], 'rescue-upgrade-pass2')
        results['rescue-interrupted-upgrade'] = {'passed': True}
        rescue_result = {'archive_sha256': sha(a.rescue.read_bytes()), 'interrupted_upgrade_recovered': True}
    setup()
    run(new / 'control.sh', ['install', new], 'recover-after-restored-pass1')
    reboot()
    text = run(new / 'control.sh', ['recover', new], 'recover-after-restored')
    assert 'MU1427_V154_RESTORED_FULL_REBOOT_REQUIRED' in text
    originals()
    assert not (unit / 'mnt/app/carplay-mu1427-v154').exists()
    run(new / 'control.sh', ['install', new], 'install-after-recover')
    results['recover-completed-oem-transition'] = {'passed': True}
    result = {'passed': True, 'legacy_archive_sha256': legacy['archive_sha256'],
              'archive_sha256': sha(a.package.read_bytes()), 'cases': results, 'rescue': rescue_result,
              'scope': 'host fixtures installed with the exact published v1.2.0 scripts and payloads; hash helper substituted; reboot modeled by fresh RAM',
              'vehicle_tested': False}
    (out / 'result.json').write_text(json.dumps(result, indent=2) + '\n')
    print('MU1427 v1.2.0 upgrade passed:', len(results), 'cases')


if __name__ == '__main__':
    main()
