#!/usr/bin/env python3
"""Host sanitizer/ABI checks of the actual MU1427 display-response code. GPL-3.0+."""
import argparse,hashlib,io,json,os,shutil,struct,subprocess
from pathlib import Path
from elftools.elf.elffile import ELFFile
from build import sha
HERE=Path(__file__).resolve().parent
HOOKS=('CFStringCreateWithCString','CFArrayAppendValue','CFDictionaryGetInt64','CFEqual','CFGetTypeID','CFArrayGetTypeID','CFDictionaryGetTypeID','CFArrayCreateMutableCopy','CFArrayGetCount','CFArrayGetValueAtIndex','AirPlayReceiverServerPlatformCopyProperty')
def prepare(source,work):
 shutil.copytree(source,work/'card-core');fixture=work/'card-core/tests/test_scene_contract.original.c'
 text=fixture.read_text();needle='    (void)scope;';assert text.count(needle)==1
 fixture.write_text(text.replace(needle,needle+'\n    if ('+' || '.join('!strcmp(name,"'+n+'")' for n in HOOKS)+') return property_test_symbol(name);'))
 return fixture

def factory_check(path):
 raw=path.read_bytes();assert sha(raw)=='34503a9f18799420005d7bd40c3cbf84634c8c9030bb0dcba79d519f0227e949'
 elf=ELFFile(io.BytesIO(raw));sym=elf.get_section_by_name('.dynsym')
 def word(address):
  segment=next(s for s in elf.iter_segments() if s['p_type']=='PT_LOAD' and s['p_vaddr']<=address<s['p_vaddr']+s['p_filesz'])
  return struct.unpack_from('<I',raw,segment['p_offset']+address-segment['p_vaddr'])[0]
 # Factory register arguments 1/3/4 and the stack-supplied argument 5.
 for addr,expected in {0x1c374:0xe1a07000,0x1c384:0xe1a06002,0x1c388:0xe1a09003,0x1c38c:0xe59d8050}.items():assert word(addr)==expected,hex(addr)
 for name in HOOKS:assert sym.get_symbol_by_name(name),name
 tags=list(elf.get_section_by_name('.dynamic').iter_tags())
 assert not any(t.entry.d_tag=='DT_SYMBOLIC' or (t.entry.d_tag=='DT_FLAGS' and t.entry.d_val&2) for t in tags)
 assert sym.get_symbol_by_name(HOOKS[-1])[0]['st_other']['visibility']=='STV_DEFAULT'
 return {'factory_sha256':sha(raw),'five_argument_abi_pinned':True,'interposable':True}

def main():
 p=argparse.ArgumentParser(description=__doc__)
 for n in ('build','factory-airplay','output'):p.add_argument('--'+n,type=Path,required=True)
 a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=False);factory=factory_check(a.factory_airplay);results={}
 for mode in ('base','tuning'):
  work=out/mode;work.mkdir();fixture=prepare(a.build/'runtime'/mode/'src/card-core',work);source=work/'card-core/source'
  flags=['-std=gnu99','-O1','-g','-Wall','-Wextra','-Werror','-Wno-unused-function','-pthread','-fsanitize=address,undefined','-DCPMAP_FIRMWARE=1427','-DCPMAP_CLUSTER=791','-include',str(source/'profile_card.h'),'-DFIXTURE="'+str(fixture)+'"']
  subprocess.run(['clang',*flags,str(HERE/'test_adapter_response.c'),'-o',str(work/'check')],check=True)
  text=subprocess.check_output([str(work/'check')],text=True,env={**os.environ,'ASAN_OPTIONS':'halt_on_error=1','UBSAN_OPTIONS':'halt_on_error=1'});(work/'host.log').write_text(text)
  assert 'DISPLAY_PROPERTY_PASS cases=36' in text,text
  e=ELFFile(io.BytesIO((a.build/'runtime'/mode/'core.so').read_bytes()));exports={s.name for s in e.get_section_by_name('.dynsym').iter_symbols() if s['st_shndx']!='SHN_UNDEF'}
  assert 'AirPlayReceiverServerPlatformCopyProperty' in exports
  results[mode]={'passed':True,'cases':36,'output':text.strip(),'core_sha256':sha((a.build/'runtime'/mode/'core.so').read_bytes())};print(mode,text.strip())
 result={'passed':True,'host_sanitizers':True,'response_cases':72,'factory_abi':factory,'results':results,'qnx_execution':False,'adapter_test':False,'vehicle_tested':False}
 (out/'result.json').write_text(json.dumps(result,indent=2)+'\n')
if __name__=='__main__':main()
