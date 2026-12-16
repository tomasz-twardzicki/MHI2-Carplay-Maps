#!/usr/bin/env python3
"""Exercise separate legacy entries through real Toolbox wrappers. GPL-3.0+."""
import argparse,importlib.util,json,os,shutil,subprocess,zipfile
from pathlib import Path
from build import sha
HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('support',HERE/'test-support.py');support=importlib.util.module_from_spec(spec);spec.loader.exec_module(support)
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for n in ('package','base','legacy','inputs','verifier','rescue','output'):p.add_argument('--'+n,type=Path,required=True)
 a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=False)
 for n,f in [('sd',a.package),('old',a.legacy),('base',a.base),('rescue',a.rescue)]:support.extract(f,out/n)
 sd=out/'sd';root=sd/'Custom/carplay_mu1427_v154';old=out/'old';unit=out/'unit';base=out/'base/Custom/carplay_mu1427_v154'
 for n,h in json.loads((sd/'FILES_SHA256.json').read_text()).items():assert sha((sd/n).read_bytes())==h,n
 assert sha(a.base.read_bytes())=='9abf9f144d3447b1ddd2e662bb5f2de607cc114e2a5986c0ec30a7955625c024'
 unchanged=[]
 for f in base.rglob('*'):
  if f.is_file() and (f.read_bytes().startswith(b'\x7fELF') or f.suffix=='.jar'):
   n=f.relative_to(base);assert f.read_bytes()==(root/n).read_bytes(),n;unchanged.append(str(n))
 assert len(unchanged)==18
 assert not json.loads((sd/'MU1427_RELEASE_MANIFEST.json').read_text())['legacy_adapter']['default_enabled']
 support.adapt(root,a.verifier);rescue=out/'rescue/MU1427Rescue/final';support.adapt(rescue,a.verifier)
 paths={'boot':'mnt/app/eso/hmi/lsd/lsd.sh','dio':'mnt/app/eso/bin/apps/dio_manager','driver':'mnt/app/armle/lib/dll/ipod-drvr-iap2.so','iap2.cfg':'mnt/system/etc/mm/iap2.cfg'}
 addon=unit/'mnt/app/carplay-mu1427-v120-adapter';wrapper=unit/'mnt/app/carplaymaps/dio_manager.wrapper.sh';results={}
 def run(script,args,label,ok=True,env=None):
  r=subprocess.run(['/bin/ksh',str(script),*map(str,args)],env={**os.environ,'CPMAP_TEST_ROOT':str(unit),'CPMAP_TEST_MEDIA':str(sd),**(env or {})},capture_output=True,text=True)
  (out/(label+'.log')).write_text(r.stdout+r.stderr);assert (r.returncode==0)==ok,label+'\n'+r.stdout+r.stderr;results[label]=True;return r.stdout
 def menu(action,label,ok=True,env=None):return run(sd/('Toolbox/scripts/cpmap_mu1427_'+action+'.sh'),[],label,ok,env)
 def snap():return {str(f.relative_to(unit)):('link:'+os.readlink(f) if f.is_symlink() else sha(f.read_bytes())) for f in unit.rglob('*') if f.is_symlink() or f.is_file()}
 def stable():return {k:v for k,v in snap().items() if not k.startswith(('ramdisk/','mnt/app/carplay-mu1427-v120-adapter/'))}
 def reboot():shutil.rmtree(unit/'ramdisk');(unit/'ramdisk').mkdir()
 def setup(variant='default',guidance=False,nai=False):
  if unit.exists():shutil.rmtree(unit)
  for d in ('ifs','ramdisk','mnt/system/etc/mm','mnt/app/eso/bin/apps','mnt/app/armle/lib/dll','mnt/app/eso/hmi/lsd/jars'):(unit/d).mkdir(parents=True,exist_ok=True)
  os.link(a.inputs.resolve()/'lsd.jxe',unit/'ifs/lsd.jxe')
  for n,d in paths.items():shutil.copy2(a.inputs/n,unit/d)
  for n in ('boot','dio'):(unit/paths[n]).chmod(0o755)
  payload=old/'Custom/carplay_maps_vc/payload';run(payload/'common/install-carplay-maps.sh',[payload,'MU1427','791'],'setup-video')
  if variant!='default':run(old/'Toolbox/scripts/cpmap_tune.sh',[variant],'setup-layout',env={'CPMAP_TEST_MEDIA':str(old)})
  if guidance:run(old/'Toolbox/scripts/cpmap_guidance.sh',['install',old/'Custom/carplay_native_guidance'],'setup-guidance')
  if nai:
   code=(old/'Toolbox/scripts/install_nav_active_ignore.sh').read_text();b=code.index('if [ "$_"');e=code.index('JXE=/ifs/lsd.jxe');code=code[:b]+'VOLUME='+str(old)+'\n'+code[e:]
   code=code.replace('JXE=/ifs/lsd.jxe','JXE='+str(unit/'ifs/lsd.jxe')).replace('/mnt/app/eso/hmi/lsd',str(unit/'mnt/app/eso/hmi/lsd')).replace('mount -uw /mnt/app',':').replace('mount -ur /mnt/app',':')
   f=out/'nai.sh';f.write_text(code);run(f,[],'setup-nai')
 for mode in ('default','no-card','wide-card'):
  for guidance in (False,True):
   for nai in (False,True):
    label=mode+'-rg'+str(int(guidance))+'-nai'+str(int(nai));setup(mode,guidance,nai);before=stable();all_before=snap()
    assert 'STATE=off' in menu('legacy-adapter-status',label+'-default-off');assert snap()==all_before
    assert 'ENABLED_FULL_REBOOT_REQUIRED' in menu('legacy-adapter-on',label+'-enable')
    after=stable();diff={k for k in before.keys()|after.keys() if before.get(k)!=after.get(k)};assert diff=={paths['dio'],'mnt/app/carplaymaps/dio_manager.wrapper.sh'},diff
    assert (unit/paths['dio']).read_bytes()==wrapper.read_bytes()==(root/'legacy-dio.wrapper.sh').read_bytes()
    assert (addon/'backup/dio').read_bytes()==(addon/'backup/runtime-wrapper').read_bytes()
    saved=snap();assert 'ALREADY_ENABLED' in menu('legacy-adapter-on',label+'-idempotent');assert snap()==saved
    menu('install',label+'-upgrade-blocked',False);assert snap()==saved
    menu('legacy-adapter-off',label+'-remove');assert stable()==before
    saved=snap();menu('legacy-adapter-status',label+'-read-removed');assert snap()==saved
    menu('install',label+'-upgrade-reboot-blocked',False);assert snap()==saved
    menu('legacy-adapter-on',label+'-reenable');menu('legacy-adapter-off',label+'-remove-again');assert stable()==before
    reboot();assert 'REBOOT_THEN_INSTALL_AGAIN' in menu('install',label+'-later-upgrade')
 # Preserve a layout change made with the original v1.2.0 toolbox.
 setup();menu('legacy-adapter-on','layout-enable');reboot()
 run(old/'Toolbox/scripts/cpmap_tune.sh',['wide-card'],'legacy-layout-change',env={'CPMAP_TEST_MEDIA':str(old)})
 core=(unit/'mnt/app/carplaymaps/core.so').read_bytes();menu('legacy-adapter-on','layout-still-enabled');menu('legacy-adapter-off','layout-remove');assert (unit/'mnt/app/carplaymaps/core.so').read_bytes()==core
 # Every refusal is read-only on the unit.
 for damage in ('core','dio','runtime-wrapper','backup','boot','firmware','symlink','lock','current-suite','upgrade-tree'):
  setup();f=unit/({'core':'mnt/app/carplaymaps/core.so','dio':paths['dio'],'runtime-wrapper':'mnt/app/carplaymaps/dio_manager.wrapper.sh','backup':'mnt/app/carplaymaps/stock_first/dio_manager.real','boot':paths['boot'],'firmware':'ifs/lsd.jxe'}.get(damage,'ramdisk/fixture'))
  if damage in ('core','dio','runtime-wrapper','backup','boot','firmware'):f.unlink();f.write_bytes(b'changed')
  elif damage=='symlink':f=wrapper;data=f.read_bytes();f.unlink();outside=out/'outside-wrapper';outside.write_bytes(data);f.symlink_to(outside)
  elif damage=='lock':(unit/'ramdisk/.carplay-guidance-install-lock').mkdir()
  else:(unit/('mnt/app/carplay-mu1427-v154' if damage=='current-suite' else 'mnt/app/carplay-mu1427-v120-upgrade')).mkdir()
  before=snap();menu('legacy-adapter-on','refuse-'+damage,False);assert snap()==before
 setup();menu('legacy-adapter-on','corrupt-library-setup');(addon/'legacy-adapter.so').write_bytes(b'bad');before=snap();menu('legacy-adapter-on','refuse-corrupt-library',False);assert snap()==before;menu('legacy-adapter-off','remove-with-corrupt-library')
 setup();menu('legacy-adapter-on','corrupt-backup-setup');(addon/'backup/dio').write_bytes(b'bad');before=snap();menu('legacy-adapter-off','refuse-corrupt-backup',False);assert snap()==before
 setup();menu('legacy-adapter-on','changed-wrapper-setup');wrapper.write_bytes(b'changed');before=snap();menu('legacy-adapter-off','refuse-changed-wrapper',False);assert snap()==before
 # Fail both launcher commits and snapshot staging; the live baseline must survive.
 for point in ('stage','dio','runtime'):
  setup();before=stable();fault=out/('fault-'+point);fault.mkdir();marker=fault/'once'
  pattern={'stage':'*/legacy-adapter.so','dio':'*/apps/dio_manager.mu1427-adapter-new','runtime':'*/carplaymaps/dio_manager.wrapper.sh.mu1427-adapter-new'}[point];name='cp' if point=='stage' else 'mv'
  (fault/name).write_text('#!/bin/sh\nfor A in "$@";do case "$A" in '+pattern+') if [ ! -e "'+str(marker)+'" ];then : > "'+str(marker)+'";exit 1;fi;;esac;done\nexec /bin/'+name+' "$@"\n');(fault/name).chmod(0o755)
  menu('legacy-adapter-on','fault-'+point,False,{'PATH':str(fault)+':'+os.environ['PATH']});assert stable()==before
  menu('legacy-adapter-off','fault-remove-'+point);assert stable()==before
 # Prepared and mixed launchers after a power loss can be restored.
 setup();before=stable();menu('legacy-adapter-on','interruption-setup');(addon/'STATE').write_text('prepared\n');(addon/'STATE.new').write_text('partial phase\n');shutil.copy2(addon/'backup/dio',unit/paths['dio']);menu('legacy-adapter-off','interruption-remove');assert stable()==before
 # Full rollback and rescue first detach the shim, then recover the legacy baseline.
 for kind in ('rollback','rescue'):
  setup('wide-card',True,True);menu('legacy-adapter-on',kind+'-setup')
  if kind=='rollback':menu('full-rollback','legacy-full-rollback')
  else:run(rescue/'control.sh',['recover',rescue],'legacy-rescue')
  for n,d in paths.items():assert (unit/d).read_bytes()==(a.inputs/n).read_bytes(),(kind,n)
 result={'passed':True,'archive_sha256':sha(a.package.read_bytes()),'rescue_sha256':sha(a.rescue.read_bytes()),'cases':results,'current_runtime_files_unchanged':unchanged,'all_three_layouts':True,'guidance_and_nai_combinations':True,'scope':'host filesystem fixtures; actual published legacy installers and generated menu wrappers; ARM verifier substituted; no car'}
 (out/'result.json').write_text(json.dumps(result,indent=2)+'\n');print('Legacy installation checks passed:',len(results),'cases;',len(unchanged),'current runtime files unchanged')
if __name__=='__main__':main()
