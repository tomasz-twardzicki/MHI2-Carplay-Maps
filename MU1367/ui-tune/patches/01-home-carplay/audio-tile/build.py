#!/usr/bin/env python3
"""Build UITuning.jar (patch 1a step 4: the media tile for the CarPlay source, app name header; 1b map starter, tile tap and hold).

Usage: build.py --java-home <JDK 8> --stock-jar <converted factory JAR> --asm-dir <asm 9.7 jars>
                --carplay-maps <dir with CarPlay Maps' Custom/ JARs> --output <new dir>
UITuning.jar is first on the boot class path: any class it shares with a CarPlay Maps JAR
would shadow CarPlay Maps' version (P1a-4 shadowed its HsmTarget and CarPlay stopped starting),
so the build fails on any overlap.
SPDX-License-Identifier: GPL-3.0-or-later
"""
import argparse, hashlib, struct, subprocess, zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
TARGET = 'de/vw/mib/appadapter/appconnecttiles/component/AppConnectTileApiListener.class'
TARGET_SHA = '2682fa310678ffe437fe28f49398ab56255dccf1162da45d7acd77d0702e3719'  # K4525, JXE 09167f1d...
SERVICE = 'generated/de/vw/mib/appconnecttilesmedia/appui/internal/AppConnectTileSmediaCioVisualizationService.class'
SERVICE_SHA = '287156c517ec1e171f438f18364d2b9a524b4051d86806a28a432775aa579fee'
TILES = 'de/vw/mib/appadapter/audiotiles/AudioTileSAdapter.class'
TILES_SHA = '94ddd7367182623e4bcb8516d67a27a6c0c44d7fc6cd7ac8eb7d44ed247afb83'
ACTIVITY = 'generated/de/vw/mib/mediatiles/sm/MediaTileSActivity.class'
ACTIVITY_SHA = '8301155df2c5b36510400e5273f0c85954037291b95935ef435d53b0b3f82e06'
NAV = 'de/vw/mib/appadapter/navmaptile/NavMapTileAdapter.class'  # big tile and its header: open CarPlay, not the OEM navigation
NAV_SHA = 'e11695d02d38a8a0770eab840d9a15355f2ba0293c77885074895ae2f1dd152a'
TOUCH = 'de/vw/mib/widgets/controller/DefaultTouchAreaController.class'  # hold the big tile: switch its map
TOUCH_SHA = '432ed30b6f102e181a6a8fa09e83cda5e844b617d7432f2443a248d00afbf63a'
PATCHED = ((TARGET, TARGET_SHA), (SERVICE, SERVICE_SHA), (TILES, TILES_SHA), (ACTIVITY, ACTIVITY_SHA), (NAV, NAV_SHA), (TOUCH, TOUCH_SHA))
# Never replace large view-path classes (P1a-3 replaced the 786 KB CommonScript and the screen stayed black).
MAX_PATCHED_BYTES = 64 * 1024
KEEP_VERSION = {}  # P1a-5 shipped AudioTileSAdapter at 49 and the J9 never loaded it: everything at 46


def sha(b):
    return hashlib.sha256(b).hexdigest()


def class_refs(raw):
    """Class names referenced from a class file's constant pool."""
    n, p, i, utf, classes = struct.unpack_from('>H', raw, 8)[0], 10, 1, {}, []
    while i < n:
        t = raw[p]
        if t == 1:
            l = struct.unpack_from('>H', raw, p + 1)[0]; utf[i] = raw[p + 3:p + 3 + l].decode('utf-8', 'replace'); p += 3 + l
        elif t in (3, 4): p += 5
        elif t in (5, 6): p += 9; i += 1
        elif t == 7: classes.append(struct.unpack_from('>H', raw, p + 1)[0]); p += 3
        elif t in (8, 16): p += 3
        elif t in (9, 10, 11, 12, 18): p += 5
        elif t == 15: p += 4
        else: raise ValueError('constant pool tag %d' % t)
        i += 1
    return [utf[c].lstrip('[').removeprefix('L').removesuffix(';') for c in classes]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for n in ('java-home', 'stock-jar', 'asm-dir', 'carplay-maps', 'output'):
        p.add_argument('--' + n, type=Path, required=True)
    a = p.parse_args()
    out = a.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    for d in ('stock', 'helpers', 'tools', 'patched'):
        (out / d).mkdir()
    stock = str(a.stock_jar.resolve())
    asm = ':'.join(str((a.asm_dir / n).resolve()) for n in ('asm-9.7.jar', 'asm-tree-9.7.jar'))
    java, javac = a.java_home / 'bin/java', a.java_home / 'bin/javac'
    with zipfile.ZipFile(stock) as z:
        known = set(n[:-6] for n in z.namelist() if n.endswith('.class'))
        stock_classes = []
        for name, want in PATCHED:
            raw = z.read(name)
            assert sha(raw) == want, 'factory class differs: ' + name
            assert len(raw) <= MAX_PATCHED_BYTES, 'too large to replace safely: ' + name
            f = out / 'stock' / name.rsplit('/', 1)[1]
            f.write_bytes(raw)
            stock_classes.append(f)

    def run(*args):
        subprocess.run([str(x) for x in args], check=True)
    run(javac, '-source', '7', '-target', '7', '-Xlint:-options', '-encoding', 'ASCII', '-bootclasspath', stock, '-cp', stock,
        '-d', out / 'helpers', *sorted((HERE / 'src').rglob('*.java')))
    run(javac, '-cp', asm, '-d', out / 'tools', HERE / 'tools/PatchApiListener.java')
    run(java, '-cp', '%s:%s' % (out / 'tools', asm), 'PatchApiListener', *stock_classes, out / 'helpers', out / 'patched')

    files = sorted((out / 'patched').rglob('*.class'))
    ours = set(str(f.relative_to(out / 'patched'))[:-6] for f in files)
    assert all(n[:-6] in ours for n, _ in PATCHED) and len(ours) >= len(PATCHED) + 4, ours
    for f in files:
        b = f.read_bytes()
        rel = str(f.relative_to(out / 'patched'))
        assert struct.unpack_from('>H', b, 6)[0] == KEEP_VERSION.get(rel, 46), f
        assert len(b) <= MAX_PATCHED_BYTES, f
        # Self-check: every referenced class exists on the unit (e.g. no java/lang/StringBuilder in this J9).
        missing = [c for c in class_refs(b) if c not in known and c not in ours]
        assert not missing, '%s references classes absent from the factory library: %s' % (f, missing)

    theirs = set()
    cpm = sorted(a.carplay_maps.resolve().rglob('*.jar'))
    assert cpm, 'no CarPlay Maps JARs under ' + str(a.carplay_maps)
    for j in cpm:
        with zipfile.ZipFile(j) as z:
            theirs.update(n[:-6] for n in z.namelist() if n.endswith('.class'))
    shared = sorted(ours & theirs)
    assert not shared, 'would shadow CarPlay Maps classes: %s' % shared

    jar = out / 'UITuning.jar'
    with zipfile.ZipFile(jar, 'w') as z:
        for f in files:
            i = zipfile.ZipInfo(str(f.relative_to(out / 'patched')), (2026, 12, 10, 0, 0, 0))
            i.compress_type = zipfile.ZIP_DEFLATED
            i.external_attr = 0o100644 << 16
            z.writestr(i, f.read_bytes())
    print(jar, sha(jar.read_bytes()))


if __name__ == '__main__':
    main()
