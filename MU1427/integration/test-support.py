#!/usr/bin/env python3
"""Exercise the actual log/restore/rollback menu wrappers in private host fixtures.
SPDX-License-Identifier: GPL-3.0-or-later
"""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import zipfile
from build import sha

HERE = Path(__file__).resolve().parent


def extract(archive, root):
    with zipfile.ZipFile(archive) as z:
        z.extractall(root)
        for i in z.infolist():
            if not i.is_dir():
                (root / i.filename).chmod((i.external_attr >> 16) & 0o777 or 0o644)


def adapt(root, verifier):
    """Only substitute the native hash helper and update its script hash pins."""
    original = {n: (root / n).read_bytes() for n in ('control.sh', 'upgrade.sh', 'verify')}
    old_v, old_u, old_c = (sha(original[n]) for n in ('verify', 'upgrade.sh', 'control.sh'))
    host = sha(verifier.read_bytes())
    (root / 'upgrade.sh').write_text(original['upgrade.sh'].decode().replace(old_v, host))
    new_u = sha((root / 'upgrade.sh').read_bytes())
    (root / 'control.sh').write_text(original['control.sh'].decode().replace(old_v, host).replace(old_u, new_u))
    if (root / 'rollback.sh').exists():
        (root / 'rollback.sh').write_text((root / 'rollback.sh').read_text().replace(old_v, host)
            .replace(old_u, new_u).replace(old_c, sha((root / 'control.sh').read_bytes())))
    shutil.copy2(verifier, root / 'verify')
    (root / 'verify').chmod(0o755)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for n in ('package', 'base', 'legacy', 'inputs', 'verifier', 'output'):
        p.add_argument('--' + n, type=Path, required=True)
    a = p.parse_args()
    out = a.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    extract(a.package, out / 'sd')
    extract(a.base, out / 'base')
    extract(a.legacy, out / 'legacy')
    sd = out / 'sd'
    root = sd / 'Custom/carplay_mu1427_v154'
    base = out / 'base/Custom/carplay_mu1427_v154'
    for name, digest in json.loads((sd / 'FILES_SHA256.json').read_text()).items():
        assert sha((sd / name).read_bytes()) == digest, name
    unchanged = []
    changed = []
    prior = json.loads((HERE / 'PREVIOUS.json').read_text())
    assert sha(a.base.read_bytes()) == prior['archive_sha256']
    for f in base.rglob('*'):
        if f.is_file() and (f.read_bytes().startswith(b'\x7fELF') or f.suffix == '.jar'):
            name = f.relative_to(base)
            if str(name) in ('core.so','core-turn-cards.so'):
                expected = prior['core' if str(name)=='core.so' else 'core-turn-cards']
                assert sha(f.read_bytes()) == expected
                assert (root / name).read_bytes() != f.read_bytes()
                changed.append(str(name))
            else:
                assert (root / name).read_bytes() == f.read_bytes(), name
                unchanged.append(str(name))
    # Validate the real parent graph and every generated script target.
    entries = {}
    for name in ('carplay-maps-vc', 'carplay-maps-vc-diagnostics', 'carplay-maps-vc-recovery', 'carplay-maps-vc-tuning'):
        text = (sd / ('Toolbox/GEM/' + name + '.esd')).read_text()
        screen, parent = re.search(r'^screen (\S+) (\S+)', text).groups()
        assert parent == ('Customization' if screen == 'carplay-maps-vc' else 'carplay-maps-vc')
        for path, label in re.findall(r'value sys 1 0x0100 "([^"]+)"\n    label "([^"]+)"', text):
            script = sd / 'Toolbox/scripts' / Path(path).name
            assert script.is_file(), label
            target = re.search(r'exec /bin/ksh "\$P/([^"]+)"', script.read_text()).group(1)
            assert (root / target).is_file(), (label, target)
            entries[label] = script
    for label in ('Collect diagnostics to SD', 'Restore saved OEM snapshot (full reboot)',
                  'FULL ROLLBACK to OEM (full reboot)', 'Recover interrupted installation (full reboot)'):
        assert label in entries
    adapt(root, a.verifier)
    adapt(base, a.verifier)
    unit = out / 'unit'
    paths = {'boot': 'mnt/app/eso/hmi/lsd/lsd.sh', 'dio': 'mnt/app/eso/bin/apps/dio_manager',
             'driver': 'mnt/app/armle/lib/dll/ipod-drvr-iap2.so', 'iap2.cfg': 'mnt/system/etc/mm/iap2.cfg'}
    results = {}
    def reset():
        if unit.exists(): shutil.rmtree(unit)
        for d in ('ifs', 'ramdisk', 'mnt/system/etc/mm', 'mnt/app/eso/bin/apps', 'mnt/app/armle/lib/dll', 'mnt/app/eso/hmi/lsd/jars'):
            (unit / d).mkdir(parents=True, exist_ok=True)
        os.link(a.inputs.resolve() / 'lsd.jxe', unit / 'ifs/lsd.jxe')
        for name, dest in paths.items(): shutil.copy2(a.inputs / name, unit / dest)
    def snap():
        return {str(f.relative_to(unit)): ('link:' + os.readlink(f) if f.is_symlink() else sha(f.read_bytes()))
                for f in unit.rglob('*') if f.is_symlink() or f.is_file()}
    def command(script, args, label, ok=True, env=None):
        r = subprocess.run(['/bin/ksh', str(script), *map(str, args)],
            env={**os.environ, 'CPMAP_TEST_ROOT': str(unit), 'CPMAP_TEST_MEDIA': str(sd), **(env or {})},
            capture_output=True, text=True)
        (out / (label + '.log')).write_text(r.stdout + r.stderr)
        assert (r.returncode == 0) == ok, label + '\n' + r.stdout + r.stderr
        results[label] = {'passed': True}
        return r.stdout
    def menu(action, label, ok=True, env=None):
        return command(sd / ('Toolbox/scripts/cpmap_mu1427_' + action + '.sh'), [], label, ok, env)
    def install(payload=root): command(payload / 'control.sh', ['install', payload], 'setup-install')
    def originals():
        for name, path in paths.items(): assert (unit / path).read_bytes() == (a.inputs / name).read_bytes(), name
        assert not (unit / 'mnt/app/carplaymaps').exists()
    def prefs():
        directory = unit / 'mnt/icab/persistent/cpmap-ui'
        directory.mkdir(parents=True, exist_ok=True)
        (directory / 'settings.state').write_bytes((root / 'preferences/projection-0-0').read_bytes())
        return directory
    reset()
    (unit / 'ramdisk/carplaymaps-video.log').write_text('video fixture\n')
    (unit / 'ramdisk/carplay_altscreen_handshake').mkdir()
    (unit / 'ramdisk/carplay_altscreen_handshake/handshake.log').write_text('handshake fixture\n')
    (unit / 'ramdisk/carplay-route-guidance').mkdir()
    (unit / 'ramdisk/carplay-route-guidance/status.txt').write_text('reader fixture\n')
    for name in ('carplay-alt-ring.bin', 'carplay-route-guidance/latest.bin', 'carplay-cover.jpg'):
        (unit / 'ramdisk' / name).write_bytes(b'NEVER_EXPORT_RAW')
    (unit / 'ramdisk/carplay-large.log').write_bytes(b'x' * 524289)
    outside = out / 'outside.log'
    outside.write_text('NEVER_EXPORT_PRIVATE\n')
    (unit / 'ramdisk/carplay-link.log').symlink_to(outside)
    prefs()
    before = snap()
    text = menu('collect', 'collect-read-only')
    assert 'MU1427_DIAG_OK' in text and snap() == before
    dump = Path(re.search(r'Diagnostics written to: (.+)', text).group(1))
    assert (dump / 'ramdisk/carplaymaps-video.log').read_text() == 'video fixture\n'
    assert (dump / 'ramdisk/carplay_altscreen_handshake-handshake.log').is_file()
    assert (dump / 'ramdisk/carplay-route-guidance-status.txt').is_file()
    assert 'SKIPPED_LIMIT' in (dump / 'collection.txt').read_text()
    assert not any(b'NEVER_EXPORT' in f.read_bytes() for f in dump.rglob('*') if f.is_file())
    reset()
    before = snap()
    menu('collect', 'collect-missing-logs')
    assert snap() == before
    strict = out / 'firmware-command-path'
    strict.mkdir()
    for name in ('cat', 'cp', 'ls', 'awk', 'mkdir', 'sync'):
        (strict / name).symlink_to(shutil.which(name))
    before = snap()
    menu('collect', 'collect-without-optional-tools', env={'PATH': str(strict)})
    assert snap() == before
    log = sd / 'Log'
    shutil.move(log, out / 'retained-log-tests')
    log.symlink_to(out / 'retained-log-tests', target_is_directory=True)
    menu('collect', 'collect-refuses-symlink-output', ok=False)
    log.unlink()
    reset();install();directory = prefs()
    (unit / 'mnt/app/carplaymaps/retained-note').write_text('keep runtime residue\n')
    for name in ('boot', 'driver'):
        (unit / (paths[name] + '.mu1427-new')).write_bytes(b'partial staging bytes')
    menu('recover', 'recover-partial-staging')
    originals();assert directory.exists()
    assert any(f.name == 'retained-note' for f in (unit / 'mnt/app/carplay-mu1427-v154').rglob('*'))
    reset();install();prefs()
    (unit / 'mnt/app/carplay-mu1427-v154/backup/driver').write_bytes(b'bad backup')
    before = snap();menu('full-rollback', 'rollback-damaged-backup-refusal', ok=False);assert snap() == before
    reset();install();prefs()
    stage = unit / (paths['boot'] + '.mu1427-new')
    stage.symlink_to(outside)
    before = snap();menu('remove', 'restore-symlink-stage-refusal', ok=False);assert snap() == before
    reset();install();directory = prefs();settings = (directory / 'settings.state').read_bytes()
    menu('remove', 'restore-keeps-settings');originals();assert (directory / 'settings.state').read_bytes() == settings
    reset();install();directory = prefs();settings = (directory / 'settings.state').read_bytes()
    menu('cards-on', 'setup-cards')
    menu('full-rollback', 'rollback-installed-cards');originals()
    assert not directory.exists()
    assert (directory.parent / 'cpmap-ui-rollback-0/settings.state').read_bytes() == settings
    assert (unit / 'mnt/app/carplay-mu1427-v154/backup/driver').is_file()
    menu('full-rollback', 'rollback-repeat');originals()
    # New preference defaults off and is independent of every existing store.
    reset();install()
    text=menu('prefs-show','adapter-default-off');assert 'ADAPTER_CLUSTER_COMPATIBILITY=off' in text
    assert not (unit/'mnt/icab/persistent/cpmap-ui/adapter-cluster.state').exists()
    menu('prefs-map','adapter-setup-map');directory=unit/'mnt/icab/persistent/cpmap-ui'
    old_settings=(directory/'settings.state').read_bytes()
    menu('prefs-adapter-on','adapter-enable');assert (directory/'adapter-cluster.state').read_bytes()==(root/'preferences/adapter-1').read_bytes()
    text=menu('prefs-show','adapter-read-on');assert 'ADAPTER_CLUSTER_COMPATIBILITY=on' in text
    menu('cards-on','adapter-card-change-preserves-on');assert (directory/'adapter-cluster.state').read_bytes()==(root/'preferences/adapter-1').read_bytes()
    menu('prefs-adapter-off','adapter-disable');text=menu('prefs-show','adapter-read-off');assert 'ADAPTER_CLUSTER_COMPATIBILITY=off' in text
    assert (directory/'settings.state').read_bytes()==old_settings
    (directory/'adapter-cluster.state').write_text('corrupt')
    assert 'ADAPTER_CLUSTER_COMPATIBILITY=off' in menu('prefs-show','adapter-corrupt-default-off')
    (directory/'adapter-cluster.state').unlink();(directory/'adapter-cluster.state').symlink_to(outside)
    before=snap();menu('prefs-adapter-on','adapter-state-symlink-refusal',ok=False);assert snap()==before
    (directory/'adapter-cluster.state').unlink()
    template=root/'preferences/adapter-1';saved=template.read_bytes();template.write_bytes(b'bad template')
    before=snap();menu('prefs-adapter-on','adapter-template-corruption-refusal',ok=False);assert snap()==before;template.write_bytes(saved)
    menu('prefs-adapter-on','adapter-enable-before-rollback')
    menu('full-rollback','adapter-rollback-archives-setting');originals()
    assert (directory.parent/'cpmap-ui-rollback-0/adapter-cluster.state').read_bytes()==saved
    # Both original published core modes update in one pass and keep their OEM snapshot.
    for cards in (False,True):
        reset();install(base)
        if cards:command(base/'control.sh',['cards-on',base],'prior-cards-on')
        before_backup={str(f.relative_to(unit)):f.read_bytes() for f in (unit/'mnt/app/carplay-mu1427-v154/backup').rglob('*') if f.is_file()}
        before_index=(unit/'mnt/app/carplay-mu1427-v154/backup-index').read_bytes()
        menu('prefs-adapter-on','adapter-refuses-old-core-'+str(cards),ok=False)
        menu('install','update-published-core-'+str(cards))
        assert (unit/'mnt/app/carplaymaps/core.so').read_bytes()==(root/('core-turn-cards.so' if cards else 'core.so')).read_bytes()
        assert before_backup=={str(f.relative_to(unit)):f.read_bytes() for f in (unit/'mnt/app/carplay-mu1427-v154/backup').rglob('*') if f.is_file()}
        assert before_index==(unit/'mnt/app/carplay-mu1427-v154/backup-index').read_bytes()
        if cards:assert (unit/'mnt/app/carplay-mu1427-v154/CARDS').read_text().strip()=='on'
        menu('prefs-adapter-on','adapter-enable-after-update-'+str(cards))
        menu('install','update-idempotent-'+str(cards))
        assert (directory/'adapter-cluster.state').read_bytes()==saved
        menu('remove','update-published-restore-'+str(cards));originals()
    for damage in ('core','backup','boot'):
        reset();install(base)
        f=unit/({'core':'mnt/app/carplaymaps/core.so','backup':'mnt/app/carplay-mu1427-v154/backup/driver','boot':paths['boot']}[damage]);f.write_bytes(b'altered')
        before=snap();menu('install','update-refuses-altered-'+damage,ok=False);assert snap()==before
    reset();install(base)
    menu('install', 'refresh-published-recovery-controller')
    assert (unit / 'mnt/app/carplay-mu1427-v154/control.sh').read_bytes() == (root / 'control.sh').read_bytes()
    menu('full-rollback', 'rollback-original-published-install');originals()
    for point in ('core-stage','core-commit','controller-commit'):
        reset();install(base)
        inject=out/('update-fault-'+point);inject.mkdir();marker=out/('update-fault-marker-'+point)
        if point=='core-stage':name='cp';pattern='*carplaymaps/core.so'
        elif point=='core-commit':name='mv';pattern='*carplaymaps/core.so.mu1427-new'
        else:name='mv';pattern='*control.sh.refresh'
        (inject/name).write_text('#!/bin/sh\nfor ARG in "$@";do case "$ARG" in '+pattern+') if [ ! -e "'+str(marker)+'" ];then : > "'+str(marker)+'";exit 1;fi;;esac;done\nexec /bin/'+name+' "$@"\n')
        (inject/name).chmod(0o755)
        menu('install','update-fault-'+point,ok=False,env={'PATH':str(inject)+':'+os.environ['PATH']})
        originals();assert (unit/'mnt/app/carplay-mu1427-v154/backup-index').is_file()

    for guidance in (False, True):
        reset();prefs()
        old = out / 'legacy'
        payload = old / 'Custom/carplay_maps_vc/payload'
        command(payload / 'common/install-carplay-maps.sh', [payload, 'MU1427', '791'], 'setup-legacy-video')
        if guidance:
            command(old / 'Toolbox/scripts/cpmap_guidance.sh', ['install', old / 'Custom/carplay_native_guidance'], 'setup-legacy-guidance')
        menu('full-rollback', 'rollback-legacy-' + str(guidance));originals()
        assert not (unit / 'mnt/icab/persistent/cpmap-ui').exists()
        assert (unit / 'mnt/app/carplay-mu1427-v120-upgrade/archive/carplaymaps/stock_first/dio_manager.real').is_file()
    reset();directory = prefs()
    old = out / 'legacy'
    payload = old / 'Custom/carplay_maps_vc/payload'
    command(payload / 'common/install-carplay-maps.sh', [payload, 'MU1427', '791'], 'setup-interrupted-video')
    command(old / 'Toolbox/scripts/cpmap_guidance.sh', ['install', old / 'Custom/carplay_native_guidance'], 'setup-interrupted-guidance')
    inject = out / 'failure-bin'
    inject.mkdir()
    marker = out / 'failed-once'
    (inject / 'mv').write_text('#!/bin/sh\ncase "$1" in *ipod-drvr-iap2.so.mu1427-upgrade) if [ ! -e "' + str(marker) + '" ];then : > "' + str(marker) + '";exit 1;fi;;esac\nexec /bin/mv "$@"\n')
    (inject / 'mv').chmod(0o755)
    menu('install', 'interrupt-legacy-migration', ok=False, env={'PATH': str(inject) + ':' + os.environ['PATH']})
    menu('full-rollback', 'rollback-interrupted-legacy-migration');originals()
    assert not directory.exists()
    reset();prefs();menu('full-rollback', 'rollback-clean-oem');originals()
    reset();install();directory = prefs();shutil.move(directory, directory.parent / 'settings-target')
    directory.symlink_to(directory.parent / 'settings-target', target_is_directory=True)
    before = snap();menu('full-rollback', 'rollback-settings-symlink-refusal', ok=False);assert snap() == before
    report = {'passed': True, 'archive_sha256': sha(a.package.read_bytes()), 'base_archive_sha256': sha(a.base.read_bytes()),
              'runtime_files_unchanged': unchanged, 'runtime_files_changed': changed, 'menu_entries': len(entries), 'cases': results,
              'scope': 'host fixtures; actual generated menu wrappers; ARM hash helper substituted; no car/QNX execution'}
    (out / 'result.json').write_text(json.dumps(report, indent=2) + '\n')
    print('MU1427 support checks passed:', len(results), 'cases;', len(unchanged), 'runtime files unchanged')


if __name__ == '__main__':
    main()
