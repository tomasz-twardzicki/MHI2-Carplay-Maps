#!/usr/bin/env python3
"""MU1427 host linkage, behavior and installer regressions. No live-unit access.
SPDX-License-Identifier: GPL-3.0-or-later
"""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import zipfile
from build import REPO, REVISION, sha

HERE = Path(__file__).resolve().parent
TESTS = ['TestLive', 'TestText', 'TestCover', 'TestLanes', 'TestRoad', 'TestArrow',
         'TestUturn', 'TestUturnSide', 'TestReroute', 'TestRecovery', 'TestLaneCanonical',
         'TestLaneWindow', 'TestNormalLanes', 'TestQuietHold', 'TestSourceName', 'TestSessions',
         'TestPhoneLaneReply']


def command(args, log, **kw):
    r = subprocess.run(list(map(str, args)), capture_output=True, text=True, **kw)
    log.write_text(r.stdout + r.stderr)
    assert r.returncode == 0, str(log) + '\n' + (r.stdout + r.stderr)[-2000:]
    return r.stdout


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for n in ('package', 'build', 'inputs', 'stock-jar', 'java-home', 'asm-dir', 'verifier', 'output'):
        p.add_argument('--' + n, type=Path, required=True)
    p.add_argument('--rescue', type=Path)
    a = p.parse_args()
    out = a.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    package = a.package.resolve()
    with zipfile.ZipFile(package) as z:
        z.extractall(out / 'sd')
        for i in z.infolist():
            if not i.is_dir():
                (out / 'sd' / i.filename).chmod((i.external_attr >> 16) & 0o777 or 0o644)
    sd = out / 'sd'
    checks = json.loads((sd / 'FILES_SHA256.json').read_text())
    for n, h in checks.items():
        assert sha((sd / n).read_bytes()) == h, n
    assert not any(f.name.startswith('carplay_mu1367') for f in (sd / 'Custom').iterdir())
    assert not (sd / 'Custom/ui_tuning').exists()
    jwork = out / 'java'
    jwork.mkdir()
    sources = jwork / 'source'
    sources.mkdir()
    for n in subprocess.check_output(['git', '-C', str(REPO), 'ls-tree', '-r', '--name-only', REVISION,
                                      'MU1367/integration/tests/java'], text=True).splitlines():
        if n.endswith('.java'):
            (sources / Path(n).name).write_bytes(subprocess.check_output(['git', '-C', str(REPO), 'show', REVISION + ':' + n]))
    shutil.copy2(HERE / 'TestPhoneLaneReply.java', sources)
    runtime = a.build.resolve() / 'runtime'
    jars = [runtime / n for n in ('CarPlayMU1427Guidance.jar', 'CarPlayMU1427Audio.jar',
            'CarPlayMU1427NavIgnore.jar', 'CarPlayClusterControls.jar', 'base/VCMenu.jar')]
    cp = ':'.join(map(str, jars + [a.stock_jar.resolve()]))
    java, javac = (a.java_home / ('bin/' + n) for n in ('java', 'javac'))
    command([javac, '-cp', cp, '-d', jwork, *sorted(sources.glob('*.java'))], out / 'javac.log')
    command([javac, '-cp', cp, '-d', jwork, HERE / 'TestPreferences.java'], out / 'prefs-compile.log')
    host = {}
    for n in TESTS:
        package_name = 'audio' if n in ('TestText', 'TestCover') else 'rgi'
        data = out / ('data-' + n)
        extra = [data] if n in ('TestRecovery', 'TestLaneCanonical', 'TestQuietHold', 'TestSessions') else []
        host[n] = command([java, '-Xverify:all', '-cp', str(jwork) + ':' + cp,
                           'com.cpmap.' + package_name + '.' + n, *extra], out / (n + '.log')).strip()
    asm = ':'.join(str((a.asm_dir / n).resolve()) for n in ('asm-9.7.jar', 'asm-tree-9.7.jar'))
    command([javac, '-cp', asm, '-d', jwork, HERE / 'VerifyABI.java'], out / 'abi-compile.log')
    abi = {}
    for mode in ('base', 'tuning'):
        abi[mode] = json.loads(command([java, '-cp', str(jwork) + ':' + asm, 'VerifyABI',
            a.stock_jar, *jars[:-1], runtime / mode / 'VCMenu.jar'], out / ('abi-' + mode + '.log')))
    payload = sd / 'Custom/carplay_mu1427_v154'
    # Host installer execution substitutes ONLY the native SHA verifier. Record this
    # explicitly; this is not a claim that the firmware shell or verifier ran.
    native_verify_sha = sha((payload / 'verify').read_bytes())
    host_verify_sha = sha(a.verifier.read_bytes())
    old_upgrade = sha((payload / 'upgrade.sh').read_bytes())
    (payload / 'upgrade.sh').write_text((payload / 'upgrade.sh').read_text().replace(native_verify_sha, host_verify_sha))
    new_upgrade = sha((payload / 'upgrade.sh').read_bytes())
    (payload / 'control.sh').write_text((payload / 'control.sh').read_text().replace(native_verify_sha, host_verify_sha).replace(old_upgrade,new_upgrade))
    shutil.copy2(a.verifier, payload / 'verify')
    (payload / 'verify').chmod(0o755)
    command(['/bin/ksh', '-n', payload / 'control.sh'], out / 'syntax.log')
    manifest = json.loads((sd / 'MU1427_RELEASE_MANIFEST.json').read_text())
    installer = {}
    root = out / 'unit'
    def reset():
        if root.exists():
            shutil.rmtree(root)
        for d in ('ifs', 'ramdisk', 'mnt/system/etc/mm', 'mnt/app/eso/bin/apps', 'mnt/app/armle/lib/dll', 'mnt/app/eso/hmi/lsd/jars'):
            (root / d).mkdir(parents=True, exist_ok=True)
        for n, dest in [('lsd.jxe', 'ifs/lsd.jxe'), ('driver', 'mnt/app/armle/lib/dll/ipod-drvr-iap2.so'),
                        ('iap2.cfg', 'mnt/system/etc/mm/iap2.cfg'), ('boot', 'mnt/app/eso/hmi/lsd/lsd.sh'),
                        ('dio', 'mnt/app/eso/bin/apps/dio_manager')]:
            os.link(a.inputs.resolve() / n, root / dest)
    def invoke(action, ok, label):
        r = subprocess.run(['/bin/ksh', str(payload / 'control.sh'), action, str(payload)],
                           env={**os.environ, 'CPMAP_TEST_ROOT': str(root)}, capture_output=True, text=True)
        (out / ('install-' + label + '.log')).write_text(r.stdout + r.stderr)
        assert (r.returncode == 0) == ok, label + '\n' + r.stdout + r.stderr
        installer[label] = {'passed': True, 'output': r.stdout.strip()[-300:]}
    def originals():
        for n, dest in [('driver', 'mnt/app/armle/lib/dll/ipod-drvr-iap2.so'), ('iap2.cfg', 'mnt/system/etc/mm/iap2.cfg'),
                        ('boot', 'mnt/app/eso/hmi/lsd/lsd.sh'), ('dio', 'mnt/app/eso/bin/apps/dio_manager')]:
            assert (root / dest).read_bytes() == (a.inputs / n).read_bytes(), dest
    reset()
    invoke('status', True, 'status-before')
    invoke('install', True, 'install')
    for key, entry in manifest['entries'].items():
        f = root / ('mnt/system/etc/mm/iap2.cfg' if key == 'config' else 'mnt/app/' + entry['destination'])
        assert sha(f.read_bytes()) == entry['sha256'], key
    boot = (root / 'mnt/app/eso/hmi/lsd/lsd.sh').read_text()
    assert boot.count('MU1427_V154_AUTOSTART') == 1
    assert boot.index('CarPlayMU1427Guidance.jar') < boot.index('$J9 $VMOPTIONS $BOOTCLASSPATH -jxe $HMI_JXE')
    settings_checks = {}
    import zlib
    actions = ['prefs-map', 'prefs-mirror', 'prefs-oem', 'prefs-info-all', 'prefs-info-nav',
               'prefs-info-music', 'prefs-info-off', 'prefs-fps25', 'prefs-fps30', 'prefs-fps40',
               'prefs-layout0', 'prefs-layout1', 'prefs-layout2', 'prefs-layout3',
               'prefs-animation0', 'prefs-animation1', 'prefs-animation2', 'prefs-adapter-on', 'prefs-adapter-off', 'prefs-show']
    for action in actions:
        text = command(['/bin/ksh', payload / 'preferences.sh', action, payload],
                       out / (action + '.log'), env={**os.environ, 'CPMAP_TEST_ROOT': str(root)})
        for file in (root / 'mnt/icab/persistent/cpmap-ui').glob('*.state'):
            data = file.read_bytes()
            body, crc = data.rsplit(b'crc32=', 1)
            assert zlib.crc32(body) & 0xffffffff == int(crc.strip(), 16)
            assert file.with_suffix('.previous').read_bytes() == data
        settings_checks[action] = {'passed': True, 'output': text.strip()}
        settings_checks[action]['runtime_store'] = command([java, '-Xverify:all', '-cp', str(jwork) + ':' + cp,
            'TestPreferences', root / 'mnt/icab/persistent/cpmap-ui'], out / (action + '-store.log')).strip()
    invoke('install', True, 'repeat')
    invoke('cards-on', True, 'cards-on')
    invoke('install', True, 'repeat-cards')
    invoke('cards-off', True, 'cards-off')
    invoke('remove', True, 'remove')
    originals()
    assert not (root / 'mnt/app/carplaymaps').exists()
    invoke('recover', True, 'recover-again')
    originals()
    for case in ('wrong-firmware', 'changed-driver', 'changed-config', 'changed-boot', 'changed-dio',
                 'old-map-install', 'lock', 'symlink-root', 'old-jar', 'payload-corruption'):
        reset()
        paths = {'wrong-firmware': 'ifs/lsd.jxe', 'changed-driver': 'mnt/app/armle/lib/dll/ipod-drvr-iap2.so',
                 'changed-config': 'mnt/system/etc/mm/iap2.cfg', 'changed-boot': 'mnt/app/eso/hmi/lsd/lsd.sh',
                 'changed-dio': 'mnt/app/eso/bin/apps/dio_manager'}
        if case in paths:
            f = root / paths[case]
            f.unlink()
            f.write_bytes(b'unknown')
        if case == 'old-map-install':
            (root / 'mnt/app/carplaymaps').mkdir()
        if case == 'lock':
            (root / 'ramdisk/.carplay-guidance-install-lock').mkdir()
        if case == 'symlink-root':
            (root / 'mnt/app/carplay-mu1427-v154').symlink_to(root / 'ramdisk', target_is_directory=True)
        if case == 'old-jar':
            (root / 'mnt/app/eso/hmi/lsd/jars/NavActiveIgnore.jar').write_bytes(b'old')
        saved = (payload / 'core.so').read_bytes()
        if case == 'payload-corruption':
            (payload / 'core.so').write_bytes(b'corrupt')
        invoke('install', False, case)
        (payload / 'core.so').write_bytes(saved)
        assert not (root / 'mnt/app/carplay-mu1427-v154/STATE').exists()
        if case not in paths:
            originals()
    reset()
    # Fail one persistent rename after earlier files were committed. The same
    # command then works during automatic rollback, exercising the real path.
    injected = out / 'failure-bin'
    injected.mkdir()
    marker = out / 'rename-failed-once'
    mv = injected / 'mv'
    mv.write_text('#!/bin/sh\ncase "$1" in *iap2.cfg.mu1427-new)\n'
                  'if [ ! -f "' + str(marker) + '" ];then : > "' + str(marker) + '";exit 1;fi;;esac\nexec /bin/mv "$@"\n')
    mv.chmod(0o755)
    saved_path = os.environ.get('PATH', '')
    os.environ['PATH'] = str(injected) + ':' + saved_path
    try:
        invoke('install', False, 'automatic-rollback-after-write')
    finally:
        os.environ['PATH'] = saved_path
    originals()
    assert (root / 'mnt/app/carplay-mu1427-v154/STATE').read_text().strip() == 'removed'
    reset()
    invoke('install', True, 'backup-test-install')
    backup = root / 'mnt/app/carplay-mu1427-v154/backup/boot'
    backup.write_bytes(b'damaged snapshot')
    live = (root / 'mnt/app/eso/hmi/lsd/lsd.sh').read_bytes()
    invoke('recover', False, 'damaged-backup-refusal')
    assert (root / 'mnt/app/eso/hmi/lsd/lsd.sh').read_bytes() == live
    rescue_result = None
    if a.rescue:
        reset()
        invoke('install', True, 'rescue-test-install')
        rescue = out / 'rescue'
        with zipfile.ZipFile(a.rescue) as z:
            z.extractall(rescue)
        final = rescue / 'MU1427Rescue/final'
        import hashlib, re
        meta = (rescue / 'metainfo2.txt').read_text()
        assert hashlib.sha1((final / 'finalScript.sh').read_bytes()).hexdigest() in meta
        hashes = (final / 'hashes.txt').read_text()
        for name, size, digest in re.findall(r'FileName = "([^"]+)"\nFileSize = "(\d+)"\nCheckSum = "([a-f0-9]+)"', hashes):
            data = (final / name).read_bytes()
            assert len(data) == int(size) and hashlib.sha1(data).hexdigest() == digest
        assert hashlib.sha1((final / 'hashes.txt').read_bytes()).hexdigest().upper() in meta
        command(['/bin/ksh', '-n', final / 'finalScript.sh'], out / 'rescue-syntax.log')
        script = final / 'control.sh'
        (final / 'upgrade.sh').write_text((final / 'upgrade.sh').read_text().replace(native_verify_sha, host_verify_sha))
        script.write_text(script.read_text().replace(native_verify_sha, host_verify_sha).replace(old_upgrade,new_upgrade))
        shutil.copy2(a.verifier, final / 'verify')
        (final / 'verify').chmod(0o755)
        text = command(['/bin/ksh', script, 'recover', final], out / 'rescue-recover.log',
                       env={**os.environ, 'CPMAP_TEST_ROOT': str(root)})
        originals()
        assert 'MU1427_V154_RESTORED_FULL_REBOOT_REQUIRED' in text
        rescue_result = {'passed': True, 'archive_sha256': sha(a.rescue.read_bytes()),
                         'host_snapshot_recovery': True, 'swdl_hashes_checked': True,
                         'autorun_on_vehicle_tested': False}
    result = {'passed': True, 'archive_sha256': sha(package.read_bytes()), 'abi': abi,
              'host_behavior': host, 'installer': installer,
              'toolbox_settings': settings_checks,
              'rescue': rescue_result,
              'host_verifier_substitution': True, 'factory_shell_emulated': False,
              'factory_j9_emulated': False, 'vehicle_tested': False}
    (out / 'result.json').write_text(json.dumps(result, indent=2) + '\n')
    print('MU1427 host checks passed:', len(host), 'behavior suites,', len(installer), 'installer cases')


if __name__ == '__main__':
    main()
