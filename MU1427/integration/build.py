#!/usr/bin/env python3
"""Build the wired v1.5.4 CarPlay port against exact MU1427 factory classes.
SPDX-License-Identifier: GPL-3.0-or-later
"""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import tarfile
import zipfile

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
REVISION = '97bcb0434bff804fadf7910deadf7364d2a63273'
BASE_SHA = 'c56fa5187ad11895d29ac5c61ae9b29a963bf4b1fc552ea14fe06f23e4e48ba0'
JXE_SHA = 'f46290b4a33b98d957170f6207073ad329316902a87cd4c27da4168548ad911a'


def sha(b):
    return hashlib.sha256(b).hexdigest()


def replace(text, old, new):
    assert text.count(old) == 1, old
    return text.replace(old, new)


def run(*args, **kw):
    return subprocess.run(list(map(str, args)), check=True, **kw)


def reuse_unchanged_jars(runtime, published):
    previous=json.loads((HERE/'PREVIOUS.json').read_text())
    assert sha(published.read_bytes()) in previous['runtime_reuse_archives']
    names={'CarPlayMU1427Guidance.jar':'CarPlayMU1427Guidance.jar',
           'CarPlayMU1427Audio.jar':'CarPlayMU1427Audio.jar',
           'CarPlayMU1427NavIgnore.jar':'CarPlayMU1427NavIgnore.jar',
           'CarPlayClusterControls.jar':'CarPlayClusterControls.jar',
           'base/VCMenu.jar':'VCMenu.jar','tuning/VCMenu.jar':'VCMenu-turn-cards.jar'}
    receipts={}
    with zipfile.ZipFile(published) as outer:
        for path,name in names.items():
            target=runtime/path;old=outer.read('Custom/carplay_mu1427_v154/'+name)
            with zipfile.ZipFile(io.BytesIO(old)) as a,zipfile.ZipFile(target) as b:
                assert set(a.namelist())==set(b.namelist()),path
                assert all(a.read(n)==b.read(n) for n in a.namelist()),path
            target.write_bytes(old)
            receipts[path]={'sha256':sha(old),'every_uncompressed_entry_matched':True}
    return receipts


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for n in ('base', 'stock-jar', 'jxe', 'java-home', 'asm-dir', 'toolchain', 'output'):
        p.add_argument('--' + n, type=Path, required=True)
    p.add_argument('--native-reference', type=Path,
                   help='Reuse linked cores only when freshly compiled object bytes match exactly')
    p.add_argument('--published-runtime',type=Path,required=True,help='Pinned MU1427 release ZIP (revision 2, 3 or 4); reuse JARs only after comparing every entry')
    a = p.parse_args()
    assert sha(a.base.read_bytes()) == BASE_SHA
    assert sha(a.jxe.read_bytes()) == JXE_SHA
    out = a.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    # Export an immutable source revision: concurrent MU1367 changes never enter this build.
    archive = subprocess.check_output(['git', '-C', str(REPO), 'archive', REVISION,
        'MU1367/integration/src', 'MU1367/integration/tools', 'MU1367/integration/build.py',
        'MU1367/integration/FACTORY.json', 'MU1367/integration/ARTWORK-FACTORY.json'])
    with tarfile.open(fileobj=io.BytesIO(archive)) as t:
        t.extractall(out / 'source', filter='data')
    src = out / 'source/MU1367/integration'
    for f in src.rglob('*'):
        if f.is_file() and f.suffix in ('.java', '.c', '.h', '.S', '.sh', '.json', '.py'):
            f.write_text(f.read_text().replace('MU1367', 'MU1427').replace('mu1367', 'mu1427'))
    stock = zipfile.ZipFile(a.stock_jar)
    pins = json.loads((HERE / 'FACTORY.json').read_text())
    for name, digest in pins['classes'].items():
        assert sha(stock.read(name)) == digest, name
    for name in ('FACTORY.json', 'ARTWORK-FACTORY.json'):
        m = json.loads((src / name).read_text())
        m['jxe_sha256'] = JXE_SHA
        for key in ('classes', 'nav_ignore_classes'):
            if key in m:
                m[key] = {n: pins['classes'][n] for n in m[key]}
        (src / name).write_text(json.dumps(m, indent=2) + '\n')
    profile = src / 'src/runtime/card-core/source/profile_card.h'
    profile.write_text(replace(profile.read_text(), 'CPMAP_FIRMWARE != 1367',
        'CPMAP_FIRMWARE != 1427') + '\n#define MHI2_SESSION_AES_KEY_OFFSET 448U /* MU1427 AirPlay 210.81 */\n')
    # Both variants share the same opt-in property-response hook. Keep the
    # default /info behavior and all MU1427-specific crypto offsets intact.
    for variant in ('runtime', 'card-tuning'):
        folder = src / ('src/' + variant + '/card-core/source')
        (folder / 'adapter_display_response.h').write_bytes((HERE / 'adapter_display_response.h').read_bytes())
        core = folder / 'altscreen_handshake_probe.c'
        core.write_text(core.read_text() + '\n#include "adapter_display_response.h"\n')
    cover = src / 'src/audio/CoverBridge.java'
    cover.write_text(replace(cover.read_text(), '/mnt/app/carplay-mu1427-artwork',
                            '/mnt/app/carplay-mu1427-v154'))
    (src / 'src/guidance/PhoneLaneReply.java').write_bytes((HERE / 'PhoneLaneReply.java').read_bytes())
    bridge = src / 'src/guidance/LiveBridge.java'
    bridge.write_text(replace(bridge.read_text(), '    private static LiveModel.Frame laneFrame() {',
        '    static boolean phoneLanesOwned() { return INSTANCE.current()!=null; }\n'
        '    private static LiveModel.Frame laneFrame() {'))
    live_patcher = src / 'tools/PatchLive.java'
    live_patcher.write_text(replace(live_patcher.read_text(),
        'observedReply.add(new VarInsnNode(ALOAD,2));',
        'observedReply.add(new VarInsnNode(ALOAD,2));'
        'observedReply.add(new MethodInsnNode(INVOKESTATIC,"com/cpmap/rgi/PhoneLaneReply","prepare",'
        '"(Lde/vw/mib/bap/mqbab2/generated/navsd/serializer/LaneGuidance_StatusArray;)V",false));'
        'observedReply.add(new VarInsnNode(ALOAD,2));'))
    patcher = src / 'tools/PatchSettings.java'
    code = replace(patcher.read_text(), 'm.name.equals("setup")', 'm.name.equals("init")')
    code = replace(code, 'if(hook!=null&&m.desc.equals("()V"))',
                   'if(hook!=null&&m.desc.equals(m.name.equals("init")?"(Z)V":"()V"))')
    patcher.write_text(code)
    builder = src / 'build.py'
    code = builder.read_text().replace('CPMAP_FIRMWARE=1367', 'CPMAP_FIRMWARE=1427')
    for name in ('de/vw/mib/bap/mqbab2/navsd/functions/TurnToInfo.class',
                 'de/vw/mib/view/internal/AbstractViewHandler.class'):
        line = next(s for s in code.splitlines() if "pins['" + name + "'] =" in s)
        code = replace(code, line, "    pins['" + name + "'] = '" + pins['classes'][name] + "'")
    # Pipe objects through Docker; the build does not depend on host-directory VM mounts.
    begin = code.index("        run('docker'")
    code = code[:begin] + '''        import os
        reference=os.environ.get('MU1427_NATIVE_REFERENCE')
        if reference:
            ref=Path(reference)
            pin=json.loads((ref/'native-manifest.json').read_text())[mode]
            assert sha(w/'core.o')==pin['object_sha256']==sha(ref/mode/'core.o')
            assert sha(ref/mode/'core.so')==pin['elf_sha256']
            (w/'core.so').write_bytes((ref/mode/'core.so').read_bytes())
            continue
        binary=subprocess.run(['docker','--host','unix://'+os.path.expanduser('~/.colima/cpmap-rgi/docker.sock'),'run','--rm','--pull=never','--network=none','-i','cpmap-qnx65-sdp','sh','-c',
            'cat > /tmp/core.o && arm-unknown-nto-qnx6.5.0eabi-ld -m armnto -shared -L'+lib+' '+lib+'/crti.o '+lib+'/crtbegin.o /tmp/core.o -lsocket -lc '+lib+'/crtend.o '+lib+'/crtn.o -o /tmp/core.so && cat /tmp/core.so'],input=(w/'core.o').read_bytes(),stdout=subprocess.PIPE,check=True).stdout
        (w/'core.so').write_bytes(binary)
if __name__=='__main__': main()
'''
    builder.write_text(code)
    env = dict(os.environ)
    if a.native_reference:
        env['MU1427_NATIVE_REFERENCE'] = str(a.native_reference.resolve())
    run('python3', builder, '--java-home', a.java_home, '--stock-jar', a.stock_jar,
        '--asm-dir', a.asm_dir, '--toolchain', a.toolchain, '--output', out / 'runtime', env=env)
    # MU1427's SMI_SETUP_MAIN uses different widget templates. The first port
    # supplies native settings through Toolbox. Do not install MU1367's view hook.
    for mode in ('base', 'tuning'):
        path = out / 'runtime' / mode / 'VCMenu.jar'
        with zipfile.ZipFile(path) as z:
            content = {n: z.read(n) for n in z.namelist()
                       if n != 'de/vw/mib/view/internal/AbstractViewHandler.class'
                       and not n.startswith('org/omonob/cpmap/ui/IndependentMenuViewBridge')}
        with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as z:
            for n, data in content.items():
                z.writestr(n, data)
    # Use the MU1427 NAI patcher unchanged: its five-argument CarPlay constructor and
    # property IDs 3010002 / 3110002 must not be replaced by MU1367's versions.
    work = out / 'navignore'
    for d in ('stock', 'helpers', 'tools', 'patched'):
        (work / d).mkdir(parents=True)
    for name in json.loads((src / 'FACTORY.json').read_text())['nav_ignore_classes']:
        f = work / 'stock' / name
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(stock.read(name))
    nai = REPO / 'MU1427/NavActiveIgnore'
    javac, java = (a.java_home / ('bin/' + n) for n in ('javac', 'java'))
    asm = ':'.join(str((a.asm_dir / n).resolve()) for n in ('asm-9.7.jar', 'asm-tree-9.7.jar'))
    run(javac, '-source', '7', '-target', '7', '-Xlint:-options', '-bootclasspath', a.stock_jar,
        '-cp', a.stock_jar, '-d', work / 'helpers', nai / 'src/de/vw/mib/navactiveignore/NavActiveIgnore.java')
    run(javac, '-cp', asm, '-d', work / 'tools', nai / 'patcher/Patch.java')
    run(java, '-cp', str(work / 'tools') + ':' + asm, 'Patch', work / 'stock', work / 'helpers', work / 'patched')
    # The historical patcher leaves factory overrides at 49. Convert all to 46.
    run(java, '-cp', str(out / 'runtime/base/tools') + ':' + asm, 'PatchSettings',
        'legacy', work / 'patched', work / 'classes46')
    with zipfile.ZipFile(out / 'runtime/CarPlayMU1427NavIgnore.jar', 'w', zipfile.ZIP_DEFLATED) as z:
        for f in sorted((work / 'classes46').rglob('*.class')):
            z.writestr(str(f.relative_to(work / 'classes46')), f.read_bytes())
    # Helpers belong to VCMenu.jar only. Remove the historical duplicate helper
    # classes from the controls JAR, retaining its four key-dispatch/control classes.
    with zipfile.ZipFile(a.base) as z:
        controls = zipfile.ZipFile(io.BytesIO(z.read('Custom/carplay_mu1367_settings/CarPlayClusterControls.jar')))
        with zipfile.ZipFile(out / 'runtime/CarPlayClusterControls.jar', 'w', zipfile.ZIP_DEFLATED) as j:
            for name in controls.namelist():
                if name.startswith('de/'):
                    j.writestr(name, controls.read(name))
    reused_jars = reuse_unchanged_jars(out / 'runtime',a.published_runtime)
    result = {'unchanged_jars':reused_jars,'published_runtime_sha256':sha(a.published_runtime.read_bytes()),'version': '1.5.4', 'firmware': 'MU1427 K3342', 'source_revision': REVISION,
              'base_archive_sha256': BASE_SHA, 'jxe_sha256': JXE_SHA,
              'aes_session_key_offset': 448, 'home_tiles': False,
              'settings_interface': 'Toolbox; no HMI view override',
              'files': {str(f.relative_to(out / 'runtime')): sha(f.read_bytes())
                        for f in (out / 'runtime').rglob('*') if f.suffix in ('.jar', '.so')},
              'vehicle_tested': False}
    (out / 'runtime/native-manifest.json').write_text(json.dumps({mode: {
        'object_sha256': sha((out / 'runtime' / mode / 'core.o').read_bytes()),
        'elf_sha256': sha((out / 'runtime' / mode / 'core.so').read_bytes())}
        for mode in ('base', 'tuning')}, indent=2) + '\n')
    (out / 'manifest.json').write_text(json.dumps(result, indent=2) + '\n')
    print('MU1427 v1.5.4 runtime complete; host/firmware validation required before packaging.')


if __name__ == '__main__':
    main()
