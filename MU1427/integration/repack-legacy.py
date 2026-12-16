#!/usr/bin/env python3
"""Add the independent v1.2.0 entry to the pinned r3 ZIP; reuse all current runtime bytes.
SPDX-License-Identifier: GPL-3.0-or-later
"""
import argparse,json,shutil,zipfile
from pathlib import Path
from build import sha
from package import write_zip
from release import ARCHIVE
from menus import add_support
from legacy_assets import add
HERE=Path(__file__).resolve().parent
BASE_SHA='9abf9f144d3447b1ddd2e662bb5f2de607cc114e2a5986c0ec30a7955625c024'
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for n in ('base','legacy','legacy-build','output'):p.add_argument('--'+n,type=Path,required=True)
 a=p.parse_args();assert sha(a.base.read_bytes())==BASE_SHA
 out=a.output.resolve();out.mkdir(parents=True,exist_ok=False);sd=out/'sd-card'
 with zipfile.ZipFile(a.base) as z:
  z.extractall(sd)
  for i in z.infolist():
   if not i.is_dir():(sd/i.filename).chmod((i.external_attr>>16)&0o777 or 0o644)
 for n,h in json.loads((sd/'FILES_SHA256.json').read_text()).items():assert sha((sd/n).read_bytes())==h,n
 root=sd/'Custom/carplay_mu1427_v154';old=(root/'control.sh').read_text()
 table=old[old.index('BUILD='):old.index('regular(){')]
 table='\n'.join(line for line in table.splitlines() if not line.startswith('H_UPGRADE='))+'\n'
 lt=(root/'upgrade.sh').read_text();lt=lt[lt.index('L_PROFILE='):lt.index('regular(){')]
 addon=add(root,a.legacy,a.legacy_build);table+='H_LEGACY_CONTROLLER='+addon['controller_sha256']+'\n'
 upgrade=(HERE/'upgrade.sh').read_text().replace('@TABLE@',table).replace('@LEGACY_TABLE@',lt)
 (root/'upgrade.sh').write_text(upgrade);table+='H_UPGRADE='+sha(upgrade.encode())+'\n'
 control=(HERE/'control.sh').read_text().replace('@TABLE@',table).replace('MU1427_RELEASE_1_5_4_INSTALLED','MU1427_RELEASE_1_5_4_E_INSTALLED')
 (root/'control.sh').write_text(control);support=add_support(sd,table)
 for name in ('START_HERE.md','KNOWN-ISSUES.md','NOTICE.md'):shutil.copy2(HERE/name,sd/name)
 shutil.copy2(HERE/'START_HERE.md',sd/'README.md')
 manifest=json.loads((sd/'MU1427_RELEASE_MANIFEST.json').read_text())
 for key,entry in manifest['entries'].items():
  if key!='config':assert sha((root/entry['payload']).read_bytes())==entry['sha256'],key
 manifest.update(support=support,legacy_adapter=addon,repacked_from_sha256=BASE_SHA,current_runtime_payloads_unchanged=True)
 (sd/'MU1427_RELEASE_MANIFEST.json').write_text(json.dumps(manifest,indent=2)+'\n')
 files={str(f.relative_to(sd)):sha(f.read_bytes()) for f in sorted(sd.rglob('*')) if f.is_file() and f.name!='FILES_SHA256.json'}
 (sd/'FILES_SHA256.json').write_text(json.dumps(files,indent=2)+'\n');write_zip(out/ARCHIVE,sd)
 (out/'manifest.json').write_text(json.dumps({**manifest,'archive_sha256':sha((out/ARCHIVE).read_bytes())},indent=2)+'\n');print(out/ARCHIVE)
if __name__=='__main__':main()
