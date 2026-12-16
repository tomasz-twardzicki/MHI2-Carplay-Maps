#!/usr/bin/env python3
"""Check every packaged ELF and core late-bound API against matching MU1427 firmware.
Requires pyelftools. Private firmware stays outside the source tree. GPL-3.0-or-later.
"""
import argparse
import io
import json
from pathlib import Path
import re
import sys
import posixpath
from elftools.elf.elffile import ELFFile
from build import REPO, sha

sys.path.insert(0, str(REPO / 'MU1367/port'))
from firmware import QNX6, image_files, stage1, stage2


def symbols(data):
    e = ELFFile(io.BytesIO(data))
    d = next((p for p in e.iter_segments() if p['p_type'] == 'PT_DYNAMIC'), None)
    if d is None:
        return set(), set(), []
    exports = set()
    imports = set()
    for s in d.iter_symbols():
        if s.name:
            if s['st_shndx'] != 'SHN_UNDEF':
                exports.add(s.name)
            elif s['st_info']['bind'] != 'STB_WEAK':
                imports.add(s.name)
    return exports, imports, [t.needed for t in d.iter_tags() if t.entry.d_tag == 'DT_NEEDED']


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for n in ('firmware', 'package', 'build', 'output'):
        p.add_argument('--' + n, type=Path, required=True)
    a = p.parse_args()
    fw = a.firmware / 'MMX2'
    files = image_files(stage1(fw / 'mifs-stage1/50/default/mifs-stage1.img'))
    files.update(image_files(stage2(fw / 'mifs-stage2/50/default/mifs-stage2.img')))
    app = QNX6(fw / 'app/50/default/app.img')
    links = {}
    def walk(ino, path):
        for name, child in app.entries(ino).items():
            if name in ('.', '..'):
                continue
            node, mode = app.inode(child)
            full = path + name
            if mode & 0o170000 == 0o040000:
                walk(child, full + '/')
            elif mode & 0o170000 == 0o120000:
                links[full] = app.read(node).rstrip(b'\0').decode()
            elif mode & 0o170000 == 0o100000 and ('.so' in name or name in ('awk', 'gawk', 'ksh', 'mount', 'on', 'touch')):
                files[full] = app.read(node)
    walk(1, '')
    for _ in range(16):
        changed = False
        for name, target in links.items():
            dest = posixpath.normpath(target.lstrip('/') if target.startswith('/')
                                     else posixpath.join(posixpath.dirname(name), target))
            if name not in files and dest in files:
                files[name] = files[dest]
                changed = True
        if not changed:
            break
    libraries = {}
    for name, data in files.items():
        if data.startswith(b'\x7fELF') and '.so' in Path(name).name:
            libraries.setdefault(Path(name).name, []).append((name, data, symbols(data)))
    # Keep a private inventory to explain a failure without redisplaying firmware.
    a.output.with_suffix('.inventory.json').write_text(json.dumps({
        name: [{'path': path, 'sha256': sha(data), 'exports': sorted(sym[0]), 'needed': sym[2]}
               for path, data, sym in group] for name, group in libraries.items()}, indent=2) + '\n')
    available = set().union(*(s[2][0] for group in libraries.values() for s in group))
    # iAP2 is a plugin of mm-ipod; its stock imports are supplied by that process.
    owner = app.get('armle/usr/sbin/mm-ipod')
    available.update(symbols(owner)[0])
    payload = a.package / 'sd-card/Custom/carplay_mu1427_v154'
    report = {}
    for f in payload.iterdir():
        if not f.is_file():
            continue
        data = f.read_bytes()
        if not data.startswith(b'\x7fELF'):
            continue
        e = ELFFile(io.BytesIO(data))
        assert e.elfclass == 32 and e.little_endian and e['e_machine'] == 'EM_ARM'
        assert not e['e_flags'] & 0x400, 'hard-float ABI'
        ex, imports, needed = symbols(data)
        absent = set(needed) - set(libraries)
        missing = imports - available
        assert not absent, (f.name, 'missing libraries', sorted(absent))
        inherited = set()
        if f.name == 'ipod-drvr-iap2.so':
            factory_imports = symbols(app.get('armle/lib/dll/ipod-drvr-iap2.so'))[1]
            assert imports == factory_imports, 'driver must not introduce any imported API'
            inherited = missing & factory_imports
            missing -= inherited
        assert not missing, (f.name, 'missing imports', sorted(missing))
        report[f.name] = {'sha256': sha(data), 'needed': needed, 'strong_imports': len(imports),
                          'unresolved_new_imports': [], 'inherited_factory_host_symbols': sorted(inherited),
                          'matching_firmware_exports': not inherited}
    source = (a.build / 'source/MU1367/integration/src/runtime/card-core/source/altscreen_handshake_probe.c').read_text()
    source += (a.build / 'source/MU1367/integration/src/runtime/card-core/source/adapter_display_response.h').read_text()
    late = set(re.findall(r'resolve\(\s*"([A-Za-z0-9_]+)"', source))
    companion = (Path(__file__).parent / "legacy_adapter.c").read_text()
    late.update(re.findall(r'dlsym\(RTLD_NEXT,\s*"([A-Za-z0-9_]+)"', companion))
    # AirPlayCopyServerInfo is intentionally supplied by the unchanged legacy core.
    assert "AirPlayCopyServerInfo" in late
    assert not late - available, ('missing late-bound core API', sorted(late - available))
    # Inventory comes from these firmware images, never from SDK/emulator additions.
    command_paths = {}
    for name in ('ksh', 'awk', 'cat', 'cp', 'mv', 'rm', 'mkdir', 'chmod', 'sync', 'mount', 'on', 'touch'):
        paths = sorted(n for n in files if Path(n).name == name)
        assert paths, ('missing factory command', name)
        command_paths[name] = paths
    result = {'passed': True, 'firmware': 'K3342 MU1427', 'payloads': report,
              'late_bound_core_symbols': sorted(late), 'factory_commands': command_paths,
              'scope': 'ELF format and firmware export/command availability; not execution',
              'factory_shell_emulated': False, 'vehicle_tested': False}
    a.output.write_text(json.dumps(result, indent=2) + '\n')
    print('MU1427 native compatibility:', len(report), 'ELFs,', len(late), 'late-bound APIs; factory commands present')


if __name__ == '__main__':
    main()
