"""Pinned v1.2.0 companion assets and controller generation. GPL-3.0-or-later."""
import json,shlex,zipfile
from pathlib import Path
from build import sha,JXE_SHA
HERE=Path(__file__).resolve().parent
OLD_WRAPPER='c7889641338663fc9575834307f6d170a363644a85e5e66bb5b59fa1cfd358fc'

def add(root,legacy_zip,build):
 catalog=json.loads((HERE/'LEGACY.json').read_text());pins=json.loads((HERE/'FACTORY.json').read_text())['50']
 assert sha(legacy_zip.read_bytes())==catalog['archive_sha256']
 receipt=json.loads((build/'manifest.json').read_text());library=(build/'legacy-adapter.so').read_bytes()
 assert receipt['library_sha256']==sha(library) and receipt['source_sha256']==sha((HERE/'legacy_adapter.c').read_bytes())
 with zipfile.ZipFile(legacy_zip) as z:wrapper=z.read('Custom/carplay_maps_vc/payload/common/dio_manager.wrapper.sh')
 assert sha(wrapper)==OLD_WRAPPER
 needle='export LD_PRELOAD="$PRELOAD"';assert wrapper.decode().count(needle)==1
 extra='''# MU1427 v1.2.0 opt-in compatibility companion. Original core stays first
# after this shim so its descriptor/stream handling is retained.
if test -r /mnt/app/carplay-mu1427-v120-adapter/legacy-adapter.so; then
 PRELOAD="/mnt/app/carplay-mu1427-v120-adapter/legacy-adapter.so:$PRELOAD"
 export CARPLAY_LEGACY_ADAPTER_ENABLE=1
fi
'''
 patched=wrapper.decode().replace(needle,extra+needle).encode()
 (root/'legacy-adapter.so').write_bytes(library);(root/'legacy-dio.wrapper.sh').write_bytes(patched)
 table='H_JXE='+JXE_SHA+'\nH_VERIFY='+sha((root/'verify').read_bytes())+'\nH_LEGACY_ADAPTER='+sha(library)+'\nH_LEGACY_WRAPPER='+sha(patched)+'\n'
 table+='factory(){ case "$1" in\n'
 for key,name in [('boot','boot'),('dio','dio'),('driver','driver'),('config','iap2.cfg')]:table+=' '+key+') echo '+pins[name]['sha256']+';;\n'
 table+=' *) return 1;;esac; }\n'
 import hashlib
 table+='L_PROFILE='+sha(b'MU1427/791\n')+'\n'
 for var,key in [('L_VIDEO_VERSION','video_version'),('L_GUIDANCE_VERSION','guidance_version'),('L_DRIVER_VERSION','driver_version')]:table+=var+'='+sha((catalog[key]+'\n').encode())+'\n'
 table+='L_RUNTIME='+shlex.quote(' '.join(catalog['runtime']))+'\nlegacy_runtime(){\n'
 table+=' if [ "$1" = dio_manager.wrapper.sh ];then [ "$2" = "$L_DIO_WRAPPER_HASH" ];return;fi\n case "$1:$2" in\n'
 for name,hashes in catalog['runtime'].items():
  if name!='dio_manager.wrapper.sh':table+=' '+'|'.join(name+':'+h for h in hashes)+') return 0;;\n'
 table+=' *) return 1;;esac; }\nlegacy(){ case "$1" in\n'
 for key,entry in catalog['files'].items():table+=' '+key+') echo '+entry['sha256']+';;\n'
 table+=' dio-wrapper) echo "$L_DIO_WRAPPER_HASH";; *) return 1;;esac; }\n'
 upgrade=(HERE/'upgrade.sh').read_text()
 begin=upgrade.index(' [ -d "$OLD" ]');end=upgrade.index(' # Persistent writes start only',begin)
 validator=upgrade[begin:end]
 control=(HERE/'legacy-adapter.sh').read_text().replace('@TABLE@',table).replace('@VALIDATOR@',validator).replace('@OLD_WRAPPER@',OLD_WRAPPER)
 (root/'legacy-adapter.sh').write_text(control)
 return {'release':'MU1427-v1.2.0','library_sha256':sha(library),'controller_sha256':sha(control.encode()),'wrapper_sha256':sha(patched),'old_wrapper_sha256':OLD_WRAPPER,'legacy_archive_sha256':catalog['archive_sha256'],'default_enabled':False,'core_unchanged':True,'layout_source':'existing legacy core /info descriptor'}
