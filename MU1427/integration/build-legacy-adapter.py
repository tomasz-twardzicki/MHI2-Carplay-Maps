#!/usr/bin/env python3
"""Build only the v1.2.0 companion; no legacy/current core or JAR changes. GPL-3.0+."""
import argparse,json,subprocess
from pathlib import Path
from build import sha
HERE=Path(__file__).resolve().parent

def main():
 p=argparse.ArgumentParser(description=__doc__)
 for n in ('toolchain','output'):p.add_argument('--'+n,type=Path,required=True)
 a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=False)
 root=a.toolchain.resolve()/'sdp/target/qnx6'
 flags=['--target=armv7-none-eabi','-D__QNXNTO__','-D__QNX__','-D__ARM__','-D__LITTLEENDIAN__','--sysroot='+str(root),'-isystem',str(root/'usr/include'),'-march=armv7-a','-mfloat-abi=softfp','-mno-unaligned-access','-fno-short-enums','-fno-stack-protector','-fno-builtin','-std=gnu99','-O2','-Wall','-Wextra','-Werror','-fPIC']
 subprocess.run(['clang',*flags,'-c',str(HERE/'legacy_adapter.c'),'-o',str(out/'legacy_adapter.o')],check=True)
 lib='/opt/qnx650/target/qnx6/armle-v7/lib'
 link='cat > /tmp/adapter.o && arm-unknown-nto-qnx6.5.0eabi-ld -m armnto -shared -L'+lib+' '+lib+'/crti.o '+lib+'/crtbegin.o /tmp/adapter.o -lc '+lib+'/crtend.o '+lib+'/crtn.o -o /tmp/legacy-adapter.so && cat /tmp/legacy-adapter.so'
 data=subprocess.check_output(['docker','--context','colima-cpmap-rgi','run','--rm','--pull=never','--network=none','-i','cpmap-qnx65-sdp','sh','-c',link],input=(out/'legacy_adapter.o').read_bytes())
 (out/'legacy-adapter.so').write_bytes(data)
 (out/'manifest.json').write_text(json.dumps({'source_sha256':sha((HERE/'legacy_adapter.c').read_bytes()),'library_sha256':sha(data),'firmware':'MU1427 K3342','legacy_release':'MU1427-v1.2.0','core_unchanged':True},indent=2)+'\n')
 print(out/'legacy-adapter.so')
if __name__=='__main__':main()
