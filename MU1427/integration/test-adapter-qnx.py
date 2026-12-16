#!/usr/bin/env python3
"""Exercise the response code and actual core preloads on QNX ARM under QEMU.
CF objects and the stock property function are test doubles; no adapter is used.
SPDX-License-Identifier: GPL-3.0-or-later
"""
import argparse,hashlib,io,json,shutil,struct,subprocess,tarfile,time
from pathlib import Path
from elftools.elf.elffile import ELFFile
import importlib.util
spec=importlib.util.spec_from_file_location("adapter_checks",Path(__file__).resolve().parent/"test-adapter.py")
adapter=importlib.util.module_from_spec(spec);spec.loader.exec_module(adapter)
HERE=Path(__file__).resolve().parent
DOCKER=['docker','--context','colima-cpmap-rgi']
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def run(*args,**kwargs):return subprocess.run(list(map(str,args)),check=True,**kwargs)
def tar_bytes(files):
 b=io.BytesIO()
 with tarfile.open(fileobj=b,mode='w') as t:
  for name,data in files.items():
   info=tarfile.TarInfo(name);info.size=len(data);info.mode=0o755;t.addfile(info,io.BytesIO(data))
 return b.getvalue()
def container(script,data,image='cpmap-qnx65-sdp'):
 return subprocess.check_output(DOCKER+['run','--rm','--pull=never','--network=none','-i',image,'sh','-c',script],input=data)
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for name in ('build','toolchain','boot-fixture','factory-airplay','factory-socket','factory-libc','output'):p.add_argument('--'+name,type=Path,required=True)
 p.add_argument('--compile-only',action='store_true',help='Compile/link our probes, then stop before loading any firmware libraries or starting QEMU')
 a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=False)
 adapter.factory_check(a.factory_airplay)
 root=a.toolchain.resolve()/'sdp/target/qnx6'
 flags=['--target=armv7-none-eabi','-D__QNXNTO__','-D__QNX__','-D__ARM__','-D__LITTLEENDIAN__','--sysroot='+str(root),'-isystem',str(root/'usr/include'),'-march=armv7-a','-mfloat-abi=softfp','-mno-unaligned-access','-fno-short-enums','-fno-stack-protector','-fno-builtin','-std=gnu99','-O1','-Wall','-Wextra','-Werror','-Wno-unused-function']
 files={}
 for mode in ('base','tuning'):
  work=out/(mode+'-source');work.mkdir();fixture=adapter.prepare(a.build.resolve()/'runtime'/mode/'src/card-core',work);src=work/'card-core';obj=out/(mode+'-response.o')
  run('clang',*flags,'-DCPMAP_FIRMWARE=1427','-DCPMAP_CLUSTER=791','-include',src/'source/profile_card.h','-DFIXTURE="'+str(fixture)+'"','-c',HERE/'test_adapter_response.c','-o',obj)
  files[obj.name]=obj.read_bytes();files[mode+'-core.so']=(a.build/'runtime'/mode/'core.so').read_bytes()
 for mode in ('stock','probe'):
  obj=out/(mode+'.o');run('clang',*flags,*(['-fPIC','-DPROPERTY_STOCK_SHIM'] if mode=='stock' else []),'-c',HERE/'adapter_abi.c','-o',obj);files[obj.name]=obj.read_bytes()
 lib='/opt/qnx650/target/qnx6/armle-v7/lib';ld='arm-unknown-nto-qnx6.5.0eabi-ld -m armnto -L'+lib
 crt=lib+'/crt1.o '+lib+'/crti.o '+lib+'/crtbegin.o '
 tail=' -lsocket -lc '+lib+'/crtend.o '+lib+'/crtn.o '
 script='set -eu; mkdir /w; tar -xf - -C /w; cd /w; '+ld+' -shared -soname libproperty-stock.so '+lib+'/crti.o '+lib+'/crtbegin.o stock.o -lc '+lib+'/crtend.o '+lib+'/crtn.o -o libproperty-stock.so; '
 script+=ld+' --dynamic-linker /usr/lib/ldqnx.so.2 '+crt+'probe.o -L/w -lproperty-stock'+tail+'-o property-abi; '
 for mode in ('base','tuning'):script+=ld+' --dynamic-linker /usr/lib/ldqnx.so.2 '+crt+mode+'-response.o'+tail+'-o '+mode+'-response; '
 script+='tar -cf - libproperty-stock.so property-abi base-response tuning-response'
 native=container(script,tar_bytes(files))
 with tarfile.open(fileobj=io.BytesIO(native)) as t:
  for member in t:
   assert member.name in ('libproperty-stock.so','property-abi','base-response','tuning-response');files[member.name]=t.extractfile(member).read()
 if a.compile_only:
  (out/'native-probes.tar').write_bytes(native)
  result=dict(passed=True,compile_only=True,qnx_execution=False,car_test=False,adapter_test=False,objects_linked=('base-response','tuning-response','libproperty-stock.so','property-abi'),native_tar_sha256=hashlib.sha256(native).hexdigest())
  (out/'COMPILE-ONLY.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result));return
 for name in ('base-response.o','tuning-response.o','stock.o','probe.o'):files.pop(name)
 for name in ('startup-virt','libstartup.a','devc-serdebug','u-boot.bin'):
  files[name]=(a.boot_fixture/name).read_bytes()
 files['libc.so.3']=a.factory_libc.read_bytes()
 assert hashlib.sha256(files['libc.so.3']).hexdigest()=='775139dc7381b8aa7001330dafe93b5cb8b0f779eb8e97d5ee32ca93bb85d2f1'
 assert sha(a.factory_socket)=='1428b0fe57178db6ebb119d5600eab6cc930938b349ab63bc5adaa9b77ca073b'
 files['libsocket.so.3']=a.factory_socket.read_bytes()
 template='''[linker="(40;1;)arm-unknown-nto-qnx6.5.0eabi-ld -m armnto -static -Ttext 0x%t -o%o %i /w/libstartup.a -L/opt/qnx650/target/qnx6/armle-v7/lib -L/opt/qnx650/target/qnx6/armle-v7/usr/lib -llzo -lucl -ldrvr"]
[linker="(40;2;)cp %i %o"]
[image=0x40200000]
[virtual=armle-v7,raw] .bootstrap = {
 startup-virt -v -S
 PATH=:/proc/boot LD_LIBRARY_PATH=:/proc/boot procnto-smp -vvv
}
[+script] .script = {
 procmgr_symlink ../../proc/boot/libc.so.3 /usr/lib/ldqnx.so.2
 devc-serdebug -e -F -S
 waitfor /dev/ser1 4
 reopen /dev/ser1
 display_msg "@@PROPERTY-START@@"
 /proc/boot/base-response
 /proc/boot/tuning-response
 LD_PRELOAD=/proc/boot/base-core.so /proc/boot/property-abi
 LD_PRELOAD=/proc/boot/tuning-core.so /proc/boot/property-abi
 display_msg "@@PROPERTY-END@@"
}
[type=link] /usr/lib/ldqnx.so.2=/proc/boot/libc.so.3
[type=file]
[data=copy]
[perms=+r,+x]
procnto-smp
[+raw]
'''
 template+='\n'.join(name for name in files if name not in ('u-boot.bin','startup-virt','libstartup.a'))+'\n'
 files['test.build']=template.encode()
 buildifs='set -eu; mkdir /w; tar -xf - -C /w; cd /w; T=/opt/qnx650/target/qnx6/armle-v7; cp $T/boot/sys/procnto-smp /w/procnto-smp; export MKIFS_PATH=/w:$T/boot/sys:$T/bin:$T/sbin:$T/lib:$T/lib/dll:$T/usr/lib:$T/usr/bin; mkifs test.build ifs.bin; cat ifs.bin'
 ifs=container(buildifs,tar_bytes(files));(out/'ifs.bin').write_bytes(ifs)
 cid=subprocess.check_output(DOCKER+['create','--network=none','-i','cpmap-qemu-arm','sh','-c','qemu-system-arm -M virt -m 256 -cpu cortex-a15 -bios /w/u-boot.bin -drive file=fat:rw:/w/fat,format=raw,media=disk -nic none -display none -serial stdio'],text=True).strip()
 try:
  run(*DOCKER,'cp','-',cid+':/',input=tar_bytes({'w/u-boot.bin':files['u-boot.bin'],'w/fat/ifs.bin':ifs}))
  with (out/'qemu.log').open('wb') as log:
   proc=subprocess.Popen(DOCKER+['start','-ai',cid],stdin=subprocess.PIPE,stdout=log,stderr=subprocess.STDOUT)
   def expect(token,offset=0):
    until=time.monotonic()+25
    while time.monotonic()<until and proc.poll() is None:
     text=(out/'qemu.log').read_bytes();at=text.find(token,offset)
     if at>=0:return at+len(token)
     time.sleep(.1)
    raise RuntimeError('missing QEMU token '+repr(token))
   def send(data):proc.stdin.write(data);proc.stdin.flush()
   try:
    off=expect(b'Hit any key to stop autoboot:');send(b'\n');off=expect(b'=> ',off)
    for cmd in (b'virtio scan\n',b'fatload virtio 0:1 0x40200000 ifs.bin\n'):
     send(cmd);off=expect(b'=> ',off)
    send(b'go 0x40200000\n');expect(b'@@PROPERTY-END@@',off)
   finally:
    proc.stdin.close();run(*DOCKER,'stop','-t','1',cid,stdout=subprocess.DEVNULL);proc.wait(timeout=10)
 finally:run(*DOCKER,'rm','-f',cid,stdout=subprocess.DEVNULL)
 log=(out/'qemu.log').read_text(errors='replace');assert log.count('DISPLAY_PROPERTY_PASS cases=33')==2,log[-5000:];assert log.count('PROPERTY_ABI_PASS cases=16')==2,log[-5000:]
 result=dict(passed=True,qnx_execution=True,response_cases=66,preloaded_core_abi_cases=32,preference_storage='QNX /dev/shmem flat file; symlink/directory/FIFO rejection covered by host filesystem tests',cf_objects='reference-counted test doubles',stock_property='recording shim',factory_abi_checked=True,factory_airplay_sha256=sha(a.factory_airplay),factory_libc_sha256=hashlib.sha256(files['libc.so.3']).hexdigest(),factory_socket_sha256=sha(a.factory_socket),adapter_test=False,car_test=False,core_sha256={mode:sha(a.build/'runtime'/mode/'core.so') for mode in ('base','tuning')},qemu_log_sha256=sha(out/'qemu.log'))
 (out/'RESULTS.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
if __name__=='__main__':main()
