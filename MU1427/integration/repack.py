#!/usr/bin/env python3
"""Repair the published v1.5.4-e support tools without changing runtime payloads.
SPDX-License-Identifier: GPL-3.0-or-later
"""
import argparse
import json
from pathlib import Path
import shutil
import zipfile
from build import sha
from package import write_zip
from release import ARCHIVE
from menus import add_support

HERE = Path(__file__).resolve().parent
BASE_SHA = '30afe5916dbb8e9c6f12892632019b5d6f6c8574acca2bc85759ad60657101c2'


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for n in ('base', 'output'):
        p.add_argument('--' + n, type=Path, required=True)
    a = p.parse_args()
    assert sha(a.base.read_bytes()) == BASE_SHA
    out = a.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    sd = out / 'sd-card'
    with zipfile.ZipFile(a.base) as z:
        z.extractall(sd)
        for i in z.infolist():
            if not i.is_dir():
                (sd / i.filename).chmod((i.external_attr >> 16) & 0o777 or 0o644)
    for n, digest in json.loads((sd / 'FILES_SHA256.json').read_text()).items():
        assert sha((sd / n).read_bytes()) == digest, n
    root = sd / 'Custom/carplay_mu1427_v154'
    old = (root / 'control.sh').read_text()
    table = old[old.index('BUILD='):old.index('regular(){')]
    control = (HERE / 'control.sh').read_text().replace('@TABLE@', table)
    control = control.replace('MU1427_RELEASE_1_5_4_INSTALLED', 'MU1427_RELEASE_1_5_4_E_INSTALLED')
    (root / 'control.sh').write_text(control)
    support = add_support(sd, table)
    for n in ('START_HERE.md', 'KNOWN-ISSUES.md', 'NOTICE.md'):
        shutil.copy2(HERE / n, sd / n)
    shutil.copy2(HERE / 'START_HERE.md', sd / 'README.md')
    manifest = json.loads((sd / 'MU1427_RELEASE_MANIFEST.json').read_text())
    for key, entry in manifest['entries'].items():
        if key != 'config':
            assert sha((root / entry['payload']).read_bytes()) == entry['sha256'], key
    manifest.update({'support': support, 'repacked_from_sha256': BASE_SHA, 'runtime_payloads_unchanged': True})
    (sd / 'MU1427_RELEASE_MANIFEST.json').write_text(json.dumps(manifest, indent=2) + '\n')
    files = {str(f.relative_to(sd)): sha(f.read_bytes()) for f in sorted(sd.rglob('*'))
             if f.is_file() and f.name != 'FILES_SHA256.json'}
    (sd / 'FILES_SHA256.json').write_text(json.dumps(files, indent=2) + '\n')
    write_zip(out / ARCHIVE, sd)
    (out / 'manifest.json').write_text(json.dumps({**manifest, 'archive_sha256': sha((out / ARCHIVE).read_bytes())}, indent=2) + '\n')
    print(out / ARCHIVE)


if __name__ == '__main__':
    main()
