#!/usr/bin/env python3
"""Assemble an MU1427-only Toolbox from the pinned v1.5.4 archive and matched runtime.
SPDX-License-Identifier: GPL-3.0-or-later
"""
import argparse
import hashlib
import io
import json
from pathlib import Path
import shlex
import shutil
import subprocess
import zipfile
import importlib.util
from build import BASE_SHA, JXE_SHA, REVISION, sha
from release import VERSION, ARCHIVE
from menus import add_support
from legacy_assets import add as add_legacy_adapter

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]


def write_zip(path, root):
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as z:
        for f in sorted(root.rglob('*')):
            if not f.is_file():
                continue
            i = zipfile.ZipInfo(str(f.relative_to(root)), (2026, 12, 15, 0, 0, 0))
            i.external_attr = (0o100000 | (f.stat().st_mode & 0o777)) << 16
            i.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(i, f.read_bytes())


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('base', 'build', 'inputs', 'output'):
        p.add_argument('--' + name, type=Path, required=True)
    p.add_argument('--legacy', type=Path, required=True, help='Exact published MU1427 v1.2.0 ZIP')
    p.add_argument('--legacy-adapter-build',type=Path,required=True)
    a = p.parse_args()
    assert sha(a.base.read_bytes()) == BASE_SHA
    legacy = json.loads((HERE / 'LEGACY.json').read_text())
    assert sha(a.legacy.read_bytes()) == legacy['archive_sha256']
    bm = json.loads((a.build / 'manifest.json').read_text())
    assert bm['base_archive_sha256'] == BASE_SHA and bm['jxe_sha256'] == JXE_SHA
    for n, h in bm['files'].items():
        assert sha((a.build / 'runtime' / n).read_bytes()) == h, n
    pins = json.loads((HERE / 'FACTORY.json').read_text())
    for n, m in pins['50'].items():
        assert sha((a.inputs / n).read_bytes()) == m['sha256'], n
    out = a.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    sd = out / 'sd-card'
    sd.mkdir()
    base = zipfile.ZipFile(a.base)
    # Keep the original complete MQB Toolbox; remove the MU1367 integration and its entry points.
    for info in base.infolist():
        n = info.filename
        if info.is_dir() or n.startswith(('Custom/carplay_mu1367', 'Custom/carplay_maps_vc')):
            continue
        if n.startswith('Toolbox/scripts/cpmap') or n.startswith('RUN_'):
            continue
        if '/' not in n and n not in ('metainfo2.txt', 'WMPInfo.xml', 'LICENSE', '.gitattributes', '.gitignore'):
            continue
        if n.startswith('Toolbox/GEM/carplay-maps-vc'):
            continue
        f = sd / n
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(base.read(n))
        f.chmod((info.external_attr >> 16) & 0o777 or 0o644)
    root = sd / 'Custom/carplay_mu1427_v154'
    root.mkdir(parents=True)
    entries = {}

    def add(key, name, data, dest, mode='644'):
        (root / name).write_bytes(data)
        (root / name).chmod(int(mode, 8))
        entries[key] = {'payload': name, 'destination': dest, 'mode': mode, 'sha256': sha(data)}

    runtime = a.build / 'runtime'
    jars = 'eso/hmi/lsd/jars/'
    for key, name in [('guidance', 'CarPlayMU1427Guidance.jar'), ('audio', 'CarPlayMU1427Audio.jar'),
                      ('navignore', 'CarPlayMU1427NavIgnore.jar'), ('controls', 'CarPlayClusterControls.jar')]:
        add(key, name, (runtime / name).read_bytes(), jars + name)
    add('menu', 'VCMenu.jar', (runtime / 'base/VCMenu.jar').read_bytes(), jars + 'VCMenu.jar')
    add('core', 'core.so', (runtime / 'base/core.so').read_bytes(), 'carplaymaps/core.so')
    (root / 'core-turn-cards.so').write_bytes((runtime / 'tuning/core.so').read_bytes())
    (root / 'VCMenu-turn-cards.jar').write_bytes((runtime / 'tuning/VCMenu.jar').read_bytes())
    # The latest passive artwork driver has exactly the same loaded code on these
    # firmwares. Restore MU1427's 20 non-loaded metadata bytes, never patch code offsets.
    driver = bytearray(base.read('Custom/carplay_mu1367_artwork/ipod-drvr-iap2.so'))
    import sys
    sys.path.insert(0, str(REPO / 'MU1367/port'))
    from build_support import load
    port = load('mu1427_driver_equivalence', REPO / 'MU1367/port/build-driver.py')
    stock = (a.inputs / 'driver').read_bytes()
    assert sha(stock) == port.NORMAL_SHA
    for at, (old, new) in port.METADATA.items():
        assert driver[at] == old and stock[at] == new
        driver[at] = new
    add('driver', 'ipod-drvr-iap2.so', bytes(driver), 'armle/lib/dll/ipod-drvr-iap2.so')
    # Derive the target config on the unit from its verified factory snapshot.
    # No OEM configuration or OEM executable is distributed in this package.
    oldcfg = base.read('Custom/carplay_mu1367/iap2.cfg')
    ident = oldcfg[oldcfg.index(b'\n[ident]'):]
    (root / 'ident.txt').write_bytes(ident)
    config = (a.inputs / 'iap2.cfg').read_bytes() + ident
    entries['config'] = {'payload': 'config.new', 'destination': '', 'mode': '644', 'sha256': sha(config)}
    native = {
        'bridge': ('Custom/carplay_mu1367_guidance_v3/6/altscreen-most-bridge', 'altscreen-most-bridge', 'carplaymaps/altscreen-most-bridge'),
        'supervisor': ('Custom/carplay_mu1367_settings/carplay-cluster-supervisor', 'carplay-cluster-supervisor', 'carplaymaps/carplay-cluster-supervisor'),
        'canvas': ('Custom/carplay_mu1367_settings/cpvc-mirror-canvas-791', 'cpvc-mirror-canvas', 'carplaymaps/cpvc-mirror-canvas'),
        'query': ('Custom/carplay_mu1367_settings/libcpvc-dmdt-query.so', 'libcpvc-dmdt-query.so', 'carplaymaps/libcpvc-dmdt-query.so'),
        'tap': ('Custom/carplay_mu1367_settings/libcpvc-mirror-tap.so', 'libcpvc-mirror-tap.so', 'carplaymaps/libcpvc-mirror-tap.so'),
        'security': ('Custom/carplay_maps_vc/payload/common/libcarplay-security-bridge.so', 'libcarplay-security-bridge.so', 'carplaymaps/libcarplay-security-bridge.so'),
        'reader': ('Custom/carplay_mu1367_guidance_v3/6/rgi-observer', 'rgi-observer', 'carplay-mu1427-v154/rgi-observer'),
        'fetch': ('Custom/carplay_mu1367_artwork_png/artwork-fetch', 'artwork-fetch', 'carplay-mu1427-v154/artwork-fetch'),
    }
    for key, (source, name, dest) in native.items():
        data = base.read(source)
        if key == 'canvas':
            # MU1427's firmware IFS supplies unversioned SONAMEs; the SDK-linked
            # MU1367 canvas requests .so.1. Change only the two DT_NEEDED strings.
            for old in (b'libEGL.so.1\0', b'libGLESv2.so.1\0'):
                assert data.count(old) == 1
                data = data.replace(old, old[:-3] + b'\0\0\0')
        add(key, name, data, dest, '644' if name.endswith('.so') else '755')
    wrapper = base.read('Custom/carplay_mu1367_settings/dio_manager.wrapper.sh').decode()
    wrapper = wrapper.replace('MU1367', 'MU1427')
    add('dio', 'dio_manager.wrapper.sh', wrapper.encode(), 'eso/bin/apps/dio_manager', '755')
    add('profile', 'PROFILE', b'MU1427/791\n', 'carplaymaps/PROFILE')
    verify = base.read('Custom/carplay_mu1367/verify')
    (root / 'verify').write_bytes(verify)
    (root / 'verify').chmod(0o755)
    table = 'BUILD=MU1427-791-v' + VERSION + '\nH_JXE=' + JXE_SHA + '\nH_VERIFY=' + sha(verify) + '\nH_IDENT=' + sha(ident) + '\n'
    table += 'H_CORE_CARD=' + sha((root / 'core-turn-cards.so').read_bytes()) + '\nH_MENU_CARD=' + sha((root / 'VCMenu-turn-cards.jar').read_bytes()) + '\n'
    table += 'KEYS=' + shlex.quote(' '.join(entries)) + '\n'
    for func, field in [('payload', 'payload'), ('destination', 'destination'), ('expected', 'sha256'), ('mode', 'mode')]:
        table += func + '(){ case "$1" in\n'
        for key, m in entries.items():
            table += ' ' + key + ') echo ' + shlex.quote(m[field]) + ';;\n'
        if func == 'mode':
            table += ' boot) echo 755;;\n'
        table += ' *) return 1;; esac; }\n'
    table += 'factory(){ case "$1" in\n'
    for key, n in [('driver', 'driver'), ('config', 'iap2.cfg'), ('dio', 'dio'), ('boot', 'boot')]:
        table += ' ' + key + ') echo ' + pins['50'][n]['sha256'] + ';;\n'
    table += ' *) return 1;; esac; }\n'
    old = zipfile.ZipFile(a.legacy)
    lt = 'L_PROFILE=' + sha(b'MU1427/791\n') + '\n'
    for var, key in [('L_VIDEO_VERSION', 'video_version'), ('L_GUIDANCE_VERSION', 'guidance_version'), ('L_DRIVER_VERSION', 'driver_version')]:
        lt += var + '=' + sha((legacy[key] + '\n').encode()) + '\n'
    lt += 'L_RUNTIME=' + shlex.quote(' '.join(legacy['runtime'])) + '\n'
    lt += 'legacy_runtime(){ case "$1:$2" in\n'
    for n, hashes in legacy['runtime'].items():
        lt += ' ' + '|'.join(n + ':' + h for h in hashes) + ') return 0;;\n'
    lt += ' *) return 1;;esac; }\nlegacy(){ case "$1" in\n'
    for key, entry in legacy['files'].items():
        assert sha(old.read(entry['archive_path'])) == entry['sha256']
        lt += ' ' + key + ') echo ' + entry['sha256'] + ';;\n'
    lt += ' dio-wrapper) echo ' + legacy['runtime']['dio_manager.wrapper.sh'][0] + ';;\n *) return 1;;esac; }\n'
    legacy_adapter = add_legacy_adapter(root,a.legacy,a.legacy_adapter_build)
    table += 'H_LEGACY_CONTROLLER=' + legacy_adapter['controller_sha256'] + '\n'
    upgrade = (HERE / 'upgrade.sh').read_text().replace('@TABLE@', table).replace('@LEGACY_TABLE@', lt)
    (root / 'upgrade.sh').write_text(upgrade)
    table += 'H_UPGRADE=' + sha(upgrade.encode()) + '\n'
    previous = json.loads((HERE / 'PREVIOUS.json').read_text())
    table += 'H_PREVIOUS_CORE=' + previous['core'] + '\nH_PREVIOUS_CORE_CARD=' + previous['core-turn-cards'] + '\n'
    control = (HERE / 'control.sh').read_text().replace('@TABLE@', table)
    control = control.replace('MU1427_RELEASE_1_5_4_INSTALLED', 'MU1427_RELEASE_1_5_4_E_INSTALLED')
    (root / 'control.sh').write_text(control)
    # Include the exact v1.5.4 stream-test implementation without its layer migration logic.
    actions = subprocess.check_output(['git', '-C', str(REPO), 'show', REVISION + ':MU1367/integration/tools/actions.sh'], text=True)
    stream = actions[actions.index('case "$ACTION" in stream-*)'):actions.index('# v1.5.2: saved snapshots')]
    stream = '#!/bin/ksh\nset -u\nACTION=${1:-stream-show}\nM=${CPMAP_TEST_ROOT:-}\nif [ -z "$M" ] && [ ! -s /ifs/lsd.jxe ];then M=/net/mmx;fi\nregular(){ [ -f "$1" ] && [ ! -L "$1" ]; }\nparents(){ D=${1%/*};while [ -n "$D" ] && [ "$D" != / ];do [ ! -L "$D" ] || return 1;D=${D%/*};done; }\nfail(){ echo "MU1427_STREAM_FAIL=$1";exit 1; }\n' + stream.replace('MU1367', 'MU1427') + '\nexit 1\n'
    (root / 'stream.sh').write_text(stream)
    spec = importlib.util.spec_from_file_location('mu1427_settings', HERE / 'toolbox-settings.py')
    settings = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(settings)
    settings.add(root)
    scripts = sd / 'Toolbox/scripts'
    menu = 'screen carplay-maps-vc Customization\n\nkeyValue\n    value String sys 0x00000000 0\n    label "MU1427 / 791 v' + VERSION + ' (pre-release)"\n    poll 0\n'
    choices = [('install', 'Install / upgrade CarPlay v' + VERSION + ' (full reboot)'), ('status', 'Installation status'),
               ('cards-on', 'Phone turn card: on (full reboot)'), ('cards-off', 'Phone turn card: off (full reboot)'),
               ('remove', 'Restore saved OEM files (full reboot)'), ('recover', 'Recover interrupted installation (full reboot)'),
               ('stream-show', 'Stream test: show fps / IDR'), ('stream-fps-up5', 'Stream test: fps +5'),
               ('stream-fps-down5', 'Stream test: fps -5'), ('stream-fps-up1', 'Stream test: fps +1'),
               ('stream-fps-down1', 'Stream test: fps -1'), ('stream-idr-up', 'Stream test: IDR +1'),
               ('stream-idr-down', 'Stream test: IDR -1'), ('stream-reset', 'Stream test: off')] + settings.CHOICES
    for action, label in choices:
        code = '''#!/bin/ksh
set -u
for V in /fs/sda0 /fs/sdb0 /net/mmx/fs/sda0 /net/mmx/fs/sdb0; do
 P=$V/Custom/carplay_mu1427_v154
 if [ -f "$P/control.sh" ];then
  case "$V" in /net/mmx/*) P=${P#/net/mmx};exec on -f mmx /bin/ksh "$P/@SCRIPT@" @ACTION@ "$P";;
   *) exec /bin/ksh "$P/@SCRIPT@" @ACTION@ "$P";; esac
 fi
done
echo MU1427_V154_SD_NOT_FOUND
exit 1
'''.replace('@ACTION@', action).replace('@SCRIPT@', 'stream.sh' if action.startswith('stream-') else 'preferences.sh' if action.startswith('prefs-') else 'control.sh')
        name = 'cpmap_mu1427_' + action + '.sh'
        (scripts / name).write_text(code)
        menu += '\nscript\n    value sys 1 0x0100 "/eso/hmi/engdefs/scripts/mqb/' + name + '"\n    label "' + label + '"\n'
    for n in ('carplay-maps-vc', 'carplay-maps-vc-tuning', 'carplay-maps-vc-diagnostics', 'carplay-maps-vc-recovery'):
        (sd / ('Toolbox/GEM/' + n + '.esd')).write_text(menu.replace('screen carplay-maps-vc ', 'screen ' + n + ' ', 1))
    support = add_support(sd, table)
    for name in ('START_HERE.md', 'KNOWN-ISSUES.md', 'NOTICE.md'):
        shutil.copy2(HERE / name, sd / name)
    shutil.copy2(HERE / 'START_HERE.md', sd / 'README.md')
    manifest = {**bm, 'version': VERSION, 'prerelease': True, 'experimental': True, 'base_feature_version': '1.5.4',
                'upgrade_from': {'release': legacy['release_tag'], 'archive_sha256': legacy['archive_sha256'], 'passes': 2, 'reboot_between_passes': True},
                'archive': ARCHIVE, 'entries': entries, 'ident_sha256': sha(ident), 'support': support,
                'legacy_adapter':legacy_adapter,'source_directory': 'MU1427/integration', 'android_auto': False,
                'turn_card_default': False, 'defaults': {'fps': 40, 'idr': 5, 'adapter_cluster_compatibility': False},
                'installation': 'exact OEM transaction; automatic two-pass migration from published MU1427 v1.2.0',
                'reused_native_payloads': {k: {'base_path': v[0], 'sha256': entries[k]['sha256'],
                    'base_sha256': sha(base.read(v[0])),
                    'adaptation': 'MU1427 unversioned EGL/GLES DT_NEEDED names' if k == 'canvas' else None}
                    for k, v in native.items()}}
    (sd / 'MU1427_RELEASE_MANIFEST.json').write_text(json.dumps(manifest, indent=2) + '\n')
    files = {str(f.relative_to(sd)): sha(f.read_bytes()) for f in sorted(sd.rglob('*')) if f.is_file()}
    (sd / 'FILES_SHA256.json').write_text(json.dumps(files, indent=2) + '\n')
    write_zip(out / ARCHIVE, sd)
    (out / 'manifest.json').write_text(json.dumps({**manifest, 'archive_sha256': sha((out / ARCHIVE).read_bytes())}, indent=2) + '\n')
    print(out / ARCHIVE)


if __name__ == '__main__':
    main()
