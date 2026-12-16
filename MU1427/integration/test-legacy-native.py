#!/usr/bin/env python3
"""Sanitize the companion on host; load it over actual v1.2.0 cores on QNX. GPL-3.0+."""
import argparse,hashlib,io,json,subprocess,tarfile,time,zipfile,importlib.util
from pathlib import Path
from build import sha
HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('qnx_helpers',HERE/'test-adapter-qnx.py');qnx=importlib.util.module_from_spec(spec);spec.loader.exec_module(qnx)
DOCKER=qnx.DOCKER

def main():
 p=argparse.ArgumentParser(description=__doc__)
 for n in ('legacy','legacy-build','toolchain','factory-airplay','factory-libc','factory-socket','boot-fixture','output'):p.add_argument('--'+n,type=Path,required=True)
 a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=False)
 qnx.adapter.factory_check(a.factory_airplay)
 assert sha(a.factory_libc.read_bytes())=='775139dc7381b8aa7001330dafe93b5cb8b0f779eb8e97d5ee32ca93bb85d2f1'
 assert sha(a.factory_socket.read_bytes())=='1428b0fe57178db6ebb119d5600eab6cc930938b349ab63bc5adaa9b77ca073b'
 catalog=json.loads((HERE/'LEGACY.json').read_text());assert sha(a.legacy.read_bytes())==catalog['archive_sha256']
 source={n:(HERE/n).read_bytes() for n in ('legacy_adapter.c','test_legacy_cf.c','test_legacy_core.c','test_legacy_probe.c')}
 hostscript='''set -eu
mkdir /w;tar -xf - -C /w;cd /w
F='-std=gnu99 -O1 -g -Wall -Wextra -Werror -Wno-unused-function -fsanitize=address,undefined -fno-omit-frame-pointer -pthread'
cc $F -shared -fPIC test_legacy_cf.c -ldl -o libfactory.so
cc $F -shared -fPIC legacy_adapter.c -ldl -o companion.so
cc $F -shared -fPIC test_legacy_core.c -L. -lfactory -Wl,-rpath,/w -ldl -o old-core.so
cc $F -DLEGACY_HOST_DOUBLE test_legacy_probe.c -L. -lfactory -Wl,-rpath,/w -ldl -o probe
export ASAN_OPTIONS=halt_on_error=1:detect_leaks=1 UBSAN_OPTIONS=halt_on_error=1
for V in default no-card wide-card;do LEGACY_TEST_VARIANT=$V LD_PRELOAD="$(cc -print-file-name=libasan.so):/w/companion.so:/w/old-core.so" ./probe $V;done
'''
 host=qnx.container(hostscript,qnx.tar_bytes(source),image='cpvc-settings-host-tests').decode();(out/'host.log').write_text(host);assert host.count('LEGACY_ADAPTER_PASS')==3,host
 root=a.toolchain.resolve()/'sdp/target/qnx6'
 flags=['--target=armv7-none-eabi','-D__QNXNTO__','-D__QNX__','-D__ARM__','-D__LITTLEENDIAN__','--sysroot='+str(root),'-isystem',str(root/'usr/include'),'-march=armv7-a','-mfloat-abi=softfp','-mno-unaligned-access','-fno-short-enums','-fno-stack-protector','-fno-builtin','-std=gnu99','-O1','-Wall','-Wextra','-Werror','-Wno-unused-function']
 files={}
 for name in ('test_legacy_cf','test_legacy_probe'):
  obj=out/(name+'.o');qnx.run('clang',*flags,*(['-fPIC'] if name=='test_legacy_cf' else []),'-c',HERE/(name+'.c'),'-o',obj);files[obj.name]=obj.read_bytes()
 lib='/opt/qnx650/target/qnx6/armle-v7/lib';ld='arm-unknown-nto-qnx6.5.0eabi-ld -m armnto -L'+lib
 link='set -eu;mkdir /w;tar -xf - -C /w;cd /w;'+ld+' -shared -soname libfactory.so '+lib+'/crti.o '+lib+'/crtbegin.o test_legacy_cf.o -lsocket -lc '+lib+'/crtend.o '+lib+'/crtn.o -o libfactory.so;'
 link+=ld+' --dynamic-linker /usr/lib/ldqnx.so.2 '+lib+'/crt1.o '+lib+'/crti.o '+lib+'/crtbegin.o test_legacy_probe.o -L/w -lfactory -lc '+lib+'/crtend.o '+lib+'/crtn.o -o legacy-probe;tar -cf - libfactory.so legacy-probe'
 linked=qnx.container(link,qnx.tar_bytes(files));files={}
 with tarfile.open(fileobj=io.BytesIO(linked)) as t:
  for member in t:assert member.name in ('libfactory.so','legacy-probe');files[member.name]=t.extractfile(member).read()
 hashes={}
 with zipfile.ZipFile(a.legacy) as z:
  for mode in ('default','no-card','wide-card'):
   data=z.read('Custom/carplay_maps_vc/tuning/MU1427/791/'+mode+'/core.so');assert sha(data) in catalog['runtime']['core.so'];files[mode+'-legacy.so']=data;hashes[mode]=sha(data)
 files['legacy-adapter.so']=(a.legacy_build/'legacy-adapter.so').read_bytes()
 for name in ('startup-virt','libstartup.a','devc-serdebug','u-boot.bin'):files[name]=(a.boot_fixture/name).read_bytes()
 files['libc.so.3']=a.factory_libc.read_bytes();files['libsocket.so.3']=a.factory_socket.read_bytes()
 # Reuse the known QNX boot topology, changing only the test programs.
 template=(HERE/'test-adapter-qnx.py').read_text();template=template[template.index(" template='''")+13:];template=template[:template.index("'''\n template+=")]
 begin=template.index(' /proc/boot/base-response');end=template.index(' display_msg "@@PROPERTY-END@@"')
 commands=''.join(' CARPLAY_ALTSCREEN_ENABLE=1 LD_PRELOAD=/proc/boot/legacy-adapter.so:/proc/boot/'+mode+'-legacy.so /proc/boot/legacy-probe '+mode+'\n' for mode in ('default','no-card','wide-card'))
 template=template[:begin]+commands+template[end:]
 template+='\n'.join(n for n in files if n not in ('u-boot.bin','startup-virt','libstartup.a'))+'\n';files['test.build']=template.encode()
 buildifs='set -eu;mkdir /w;tar -xf - -C /w;cd /w;T=/opt/qnx650/target/qnx6/armle-v7;cp $T/boot/sys/procnto-smp /w/procnto-smp;export MKIFS_PATH=/w:$T/boot/sys:$T/bin:$T/sbin:$T/lib:$T/lib/dll:$T/usr/lib:$T/usr/bin;mkifs test.build ifs.bin;cat ifs.bin'
 ifs=qnx.container(buildifs,qnx.tar_bytes(files));(out/'ifs.bin').write_bytes(ifs)
 cid=subprocess.check_output(DOCKER+['create','--network=none','-i','cpmap-qemu-arm','sh','-c','qemu-system-arm -M virt -m 256 -cpu cortex-a15 -bios /w/u-boot.bin -drive file=fat:rw:/w/fat,format=raw,media=disk -nic none -display none -serial stdio'],text=True).strip()
 try:
  qnx.run(*DOCKER,'cp','-',cid+':/',input=qnx.tar_bytes({'w/u-boot.bin':files['u-boot.bin'],'w/fat/ifs.bin':ifs}))
  with (out/'qemu.log').open('wb') as log:
   proc=subprocess.Popen(DOCKER+['start','-ai',cid],stdin=subprocess.PIPE,stdout=log,stderr=subprocess.STDOUT)
   def expect(token,offset=0):
    until=time.monotonic()+25
    while time.monotonic()<until and proc.poll() is None:
     data=(out/'qemu.log').read_bytes();at=data.find(token,offset)
     if at>=0:return at+len(token)
     time.sleep(.1)
    raise RuntimeError('missing QEMU token '+repr(token))
   def send(data):proc.stdin.write(data);proc.stdin.flush()
   try:
    off=expect(b'Hit any key to stop autoboot:');send(b'\n');off=expect(b'=> ',off)
    for cmd in (b'virtio scan\n',b'fatload virtio 0:1 0x40200000 ifs.bin\n'):send(cmd);off=expect(b'=> ',off)
    send(b'go 0x40200000\n');expect(b'@@PROPERTY-END@@',off)
   finally:proc.stdin.close();qnx.run(*DOCKER,'stop','-t','1',cid,stdout=subprocess.DEVNULL);proc.wait(timeout=10)
 finally:qnx.run(*DOCKER,'rm','-f',cid,stdout=subprocess.DEVNULL)
 log=(out/'qemu.log').read_text(errors='replace');assert log.count('LEGACY_ADAPTER_PASS')==3,log[-6000:]
 result={'passed':True,'host_sanitizers':True,'host_cases':30,'host_core':'test double','qnx_execution':True,'qnx_cases':30,'qnx_core':'actual unmodified published v1.2.0 binaries','legacy_core_sha256':hashes,'companion_sha256':sha(files['legacy-adapter.so']),'factory_libc_sha256':sha(files['libc.so.3']),'factory_socket_sha256':sha(files['libsocket.so.3']),'factory_cf_and_properties':'reference-counted test doubles','geometry_preserved':True,'adapter_test':False,'vehicle_tested':False}
 (out/'result.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
if __name__=='__main__':main()
