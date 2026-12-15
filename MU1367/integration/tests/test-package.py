#!/usr/bin/env python3
"""Real v3 controllers/actions in isolated host filesystems."""
import argparse,hashlib,importlib.util,json,re,shlex,shutil,unittest,zipfile
from pathlib import Path
HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('v3_parent_tests',HERE/'baseline.py');parent=importlib.util.module_from_spec(spec);spec.loader.exec_module(parent)
sha=parent.sha
class Suite(parent.Suite):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.revisions=cls.work/'revisions'
        shutil.copytree(HERE/'revisions',cls.revisions,ignore=shutil.ignore_patterns('verify'))
        for f in cls.revisions.rglob('control.sh'):shutil.copy2(ARGS.verifier,f.parent/'verify')
    # Exercise current controllers using isolated actual-baseline fixtures.
    def setUp(self):
        super().setUp();self.parentp=self.p;self.p=self.sd/'Custom/carplay_mu1367_guidance_v3'
    @staticmethod
    def runtime(root):
        values=parent.Suite.runtime(root);p=root/'mnt/app/carplay-mu1367-guidance-v3/control.sh'
        values['carplay-mu1367-guidance-v3/control.sh']=(sha(p.read_bytes()),p.stat().st_mode&0o777) if p.is_file() else None
        p=root/'mnt/app/carplay-mu1367/rgi-observer'
        values['carplay-mu1367/rgi-observer']=(sha(p.read_bytes()),p.stat().st_mode&0o777) if p.is_file() else None
        # v1.5.1-e: the main layer owns the CarPlay video bridge.
        p=root/'mnt/app/carplaymaps/altscreen-most-bridge'
        values['carplaymaps/altscreen-most-bridge']=(sha(p.read_bytes()),p.stat().st_mode&0o777) if p.is_file() else None
        return values
    def expected(self,variant='6'):
        super().expected(variant)
        m=json.loads((self.p/variant/'manifest.json').read_text())
        self.assertEqual(sha((self.app/'carplay-mu1367/rgi-observer').read_bytes()),m['files']['reader'])
        b=self.app/'carplaymaps/altscreen-most-bridge'
        self.assertEqual(sha(b.read_bytes()),m['files']['bridge']);self.assertEqual(b.stat().st_mode&0o777,0o755)
        self.assertEqual(m['before']['bridge'],'6c5210cac43699caf027b1f217dc39f4fe87c8b2aee3fa6366c20856772f9c35')
    def saved(self,action,success=True,name='guidance-v3'):
        return self.run_script(self.app/('carplay-mu1367-'+name)/'control.sh',[action],success)
    def v2(self,v='6'):
        self.prepare(v);self.old_install()
        self.run_script(self.parentp/'actions.sh',['install',self.parentp])
    def compare_without_v3(self,before):
        after=self.runtime(self.root);after.pop('carplay-mu1367-guidance-v3/control.sh');before=dict(before);before.pop('carplay-mu1367-guidance-v3/control.sh');self.assertEqual(after,before)
    def progress(self,out,total=None):
        # One numbered line per completed layer, no reboot request before the end.
        lines=out.splitlines()
        planned=int(next(l for l in lines if l.startswith('MU1367_INSTALL_STEPS=')).split('=')[1].split()[0])
        # v1.5.5: every install ends with the media tile and map tile steps.
        if total is not None:self.assertEqual(planned,total+2)
        steps=[l.split(']')[0][1:] for l in lines if re.match(r'^\[\d+/\d+\] MU1367_',l)]
        self.assertEqual(steps,['%d/%d'%(i,planned) for i in range(1,planned+1)],out)
        self.assertIn('MU1367_INSTALL_COMPLETE=%d/%d'%(planned,planned),lines)
        self.assertEqual([l for l in lines if 'REBOOT_REQUIRED' in l],['MU1367_RELEASE_1_5_5_INSTALLED_FULL_REBOOT_REQUIRED'],out)
        self.assertEqual(lines[-1],'NEXT: disconnect phone/adapter, then select Reboot unit in this menu')
        self.assertFalse((self.root/'ramdisk/.cpmap-install-running').exists())
        return planned
    def test_v3_fresh_repeat_optional_and_oem(self):
        self.progress(self.action('install'));self.expected();after=self.runtime(self.root)
        self.progress(self.action('install'),3);self.assertEqual(self.runtime(self.root),after)
        self.action('enable-cards');self.assertIn('REMOVE_CHILD_FIRST',self.saved('uninstall',False))
        self.action('disable-cards');self.assertEqual(self.runtime(self.root),after)
        self.action('enable-cards');self.action('disable-cards')
        self.assertEqual(len(list(self.app.glob('carplay-mu1367-turn-cards.removed-*'))),1)
        self.action('enable-cards');self.action('restore-oem');self.assertEqual(self.runtime(self.root),self.original)
        archive=self.app/'carplay-mu1367-oem-reset/archive'
        for n in ('guidance-v3','map-only','turn-cards','refinements'):self.assertTrue((archive/('carplay-mu1367-'+n)).is_dir())
    def test_v3_all_four_existing_v2_upgrade_restore(self):
        for v in ('6','7','6-road','7-road'):
            with self.subTest(variant=v):
                if v!='6':shutil.rmtree(self.root);shutil.copytree(self.seed,self.root)
                self.v2(v);before=self.runtime(self.root);self.action('install');self.expected(v)
                self.assertIn('REMOVE_CHILD_FIRST',self.saved('uninstall',False,'map-only'))
                new=self.runtime(self.root);self.action('enable-cards');self.action('disable-cards');self.assertEqual(self.runtime(self.root),new)
                # Documented manual order: the home tiles (v1.5.5), the Android Auto layer, then the main layer.
                self.remove_tiles();self.saved('uninstall',name='android-auto');self.saved('uninstall');self.compare_without_v3(before)
    def test_v3_commit_faults_restore_parent_and_runtime(self):
        self.v2();before=self.runtime(self.root)
        for dest in ('carplaymaps/core.so','eso/hmi/lsd/jars/CarPlayMU1367Guidance.jar','eso/hmi/lsd/jars/VCMenu.jar','carplay-mu1367/rgi-observer','carplaymaps/altscreen-most-bridge','carplay-mu1367-map-only/control.sh'):
            with self.subTest(target=dest):
                tools=Path(self.tmp.name)/('fault-'+str(abs(hash(dest))));tools.mkdir();once=tools/'once';target=self.app/dest
                (tools/'mv').write_text('#!/bin/ksh\nif [ "$2" = '+shlex.quote(str(target))+' ] && [ ! -f '+shlex.quote(str(once))+' ];then : > '+shlex.quote(str(once))+';exit 1;fi\nexec '+shlex.quote(shutil.which('mv'))+' "$@"\n');(tools/'mv').chmod(0o755)
                self.assertIn('SNAPSHOT_RESTORED',self.run_script(self.p/'actions.sh',['install',self.p],False,dict(self.env,PATH=str(tools)+':'+self.env['PATH'])))
                self.compare_without_v3(before)
    def test_v3_removed_snapshot_and_corruption_protection(self):
        self.v2();before=self.runtime(self.root);self.action('install');self.action('uninstall');self.compare_without_v3(before)
        self.action('install');self.expected();self.assertEqual(len(list(self.app.glob('carplay-mu1367-guidance-v3.removed-*'))),1)
        r=self.app/'carplay-mu1367-guidance-v3';(r/'backup/menu').write_bytes(b'corrupt');before=self.runtime(self.root)
        self.saved('recover',False);self.assertEqual(self.runtime(self.root),before)
        (r/'STATE').write_text('removed\n');self.assertIn('REMOVED_SNAPSHOT_DAMAGED',self.action('install',False));self.assertEqual(len(list(self.app.glob('carplay-mu1367-guidance-v3.removed-*'))),1)
    def test_v3_checks_before_writes_and_reset_settings(self):
        # Optional Toolbox examples/customizations are unrelated to this suite.
        for path in list(self.sd.joinpath('Custom').iterdir()):
            if not (path.name in ('carplay_maps_vc', 'carplay_mu1367', 'ui_tuning') or path.name.startswith('carplay_mu1367_')):
                if path.is_dir():shutil.rmtree(path)
                else:path.unlink()
        before=self.runtime(self.root);ready=self.root/'ramdisk/carplay-altstream.ready';ready.touch();self.action('install',False);ready.unlink();self.assertEqual(self.runtime(self.root),before)
        f=self.p/'6/core.so';content=f.read_bytes();f.write_bytes(b'corrupt');self.assertIn('SD_PAYLOAD_HASH',self.action('install',False));self.assertEqual(self.runtime(self.root),before);f.write_bytes(content)
        prefs=self.root/'mnt/icab/persistent/cpmap-ui';(prefs/'display.state').write_text('saved');(prefs/'navigation-card.state').write_text('on')
        self.action('reset-settings');self.assertFalse(prefs.exists());saved=list(prefs.parent.glob('cpmap-ui.saved-*'));self.assertEqual(len(saved),1);self.assertEqual((saved[0]/'display.state').read_text(),'saved');self.assertEqual(self.runtime(self.root),before)
    def test_v3_lane_status_and_legacy_restore_wrappers(self):
        before=self.runtime(self.root);self.assertIn('NO_LANE_EVIDENCE_YET',self.action('lane-status'))
        f=self.root/'ramdisk/carplay-route-guidance/lane-evidence.txt';f.parent.mkdir();f.write_text('selected_lane=0 description=0 recommendation=0\n')
        self.assertIn(f.read_text(),self.action('lane-status'));self.assertEqual(self.runtime(self.root),before)
        scripts=ARGS.package/'sd-card/Toolbox/scripts'
        for name in ('cpmap_suite_install.sh','cpmap_suite_enable-cards.sh','cpmap_restore.sh','cpmap_restore_core.sh'):
            self.assertIn('carplay_mu1367_guidance_v3',(scripts/name).read_text())
    def test_v3_old_optional_tuning_refuses_update(self):
        self.v2();self.run_script(self.parentp/'actions.sh',['enable-cards',self.parentp]);before=self.runtime(self.root)
        self.assertIn('REMOVE_OR_RECOVER_TURN_CARD_TUNING_FIRST',self.action('install',False));self.assertEqual(before,self.runtime(self.root))


    def test_release_published_prefixes_and_integrated_arrows(self):
        for count in (2,3,5,6):
            with self.subTest(baseline=count):
                shutil.rmtree(self.root);shutil.copytree(self.seed,self.root)
                custom=self.sd/'Custom';maps=custom/'carplay_maps_vc/payload'
                self.run_script(maps/'common/install-carplay-maps.sh',[maps,'MU1367','791'])
                for name in ('carplay_mu1367','carplay_mu1367_settings','carplay_mu1367_lanes','carplay_mu1367_wireless','carplay_mu1367_artwork')[:min(count,5)]:
                    layer=custom/name;self.run_script(layer/'control.sh',['install',layer])
                if count==6:self.old_install()
                out=self.action('install');self.assertIn('RELEASE_1_5_5_INSTALLED',out);self.expected()
                self.progress(out,5+5-min(count,5))

    def revision(self, revision, variant='6', tuning=False):
        old=self.revisions/revision
        # Actual archived controllers and payloads; only the verifier is host-native.
        main=old/'carplay_mu1367_guidance_v3'/variant
        self.run_script(main/'control.sh',['install',main])
        if tuning:
            t=old/'carplay_mu1367_v3_turn_cards'/variant
            self.run_script(t/'control.sh',['install',t])
    def reboot(self):
        f=self.root/'ramdisk/.cpmap-release-migration-reboot'
        if f.exists():f.unlink()
    def test_release_supported_revision_migrations(self):
        cases=[(release,v,t) for release in ('release-v1.4.1','release-v1.4.2','release-v1.4.3','release-v1.4.3-e','release-v1.4.4-e','release-v1.4.5-e','release-v1.4.6-e','release-v1.4.6','test-v1.5.0-e-pre','release-v1.5.0-e','release-v1.5.1-e','release-v1.5.2-e','release-v1.5.2','release-v1.5.3-e','release-v1.5.3') for v in ('6','7','6-road','7-road') for t in (False,True)]+[('guidance-v3','6',False),('lane-window','6',False),('lane-type','6',False),
               ('safe-area','6',False),('safe-area','7',False),('safe-area','6-road',False),
               ('safe-area','7-road',False),('safe-area','6',True)]
        self.revision_migrations(cases)
    def test_release_v153_d1_migrations(self):
        # Local v1.5.3-d1 diagnostics build: its main layer also replaced the steering-wheel controls JAR.
        controls=self.app/'eso/hmi/lsd/jars/CarPlayClusterControls.jar'
        self.revision_migrations([('release-v1.5.3-d1',v,t) for v in ('6','7','6-road','7-road') for t in (False,True)],controls)
    def revision_migrations(self,cases,controls=None):
        for revision,variant,tuning in cases:
            with self.subTest(revision=revision,variant=variant,tuning=tuning):
                shutil.rmtree(self.root);shutil.copytree(self.seed,self.root)
                self.v2(variant);self.revision(revision,variant,tuning)
                r=self.app/'carplay-mu1367-guidance-v3'
                version=(r/'VERSION').read_text()
                backups={f.name:sha(f.read_bytes()) for f in (r/'backup').iterdir()}
                if controls:
                    m=json.loads((self.revisions/revision/'carplay_mu1367_guidance_v3'/variant/'manifest.json').read_text())
                    self.assertEqual(sha(controls.read_bytes()),m['files']['controls'])
                stage=self.action('install');self.assertIn('MIGRATION_BASE_RESTORED',stage);self.assertIn('MU1367_STAGE_1_OF_2_COMPLETE',stage)
                if controls:self.assertEqual(sha(controls.read_bytes()),m['before']['controls'])
                self.assertNotIn('MU1367_INSTALL_STEPS=',stage)
                before=self.runtime(self.root)
                self.assertIn('FULL_REBOOT_REQUIRED',self.action('install',False))
                self.assertEqual(before,self.runtime(self.root))
                self.reboot();out=self.action('install');self.assertIn('RELEASE_1_5_5_INSTALLED',out);self.expected(variant);self.progress(out,3)
                archives=list(self.app.glob('carplay-mu1367-guidance-v3.removed-*'))
                self.assertEqual(len(archives),1);self.assertEqual((archives[0]/'VERSION').read_text(),version)
                self.assertEqual({f.name:sha(f.read_bytes()) for f in (archives[0]/'backup').iterdir()},backups)
                after=self.runtime(self.root);self.action('install');self.assertEqual(after,self.runtime(self.root))
    def test_release_published_v15x_with_android_auto_migrates(self):
        # Units on a published v1.5.x: its main layer plus its Android Auto layer, then the two-stage update.
        # First v1.5.1-e: main = v1.5.0-e, upstream bridge. Published v1.5.1-e: its own main layer owns the bridge.
        cases=[('release-v1.5.0-e','release-v1.5.1-e-first','6'),('release-v1.5.0-e','release-v1.5.1-e-first','7-road'),
               ('release-v1.5.1-e','release-v1.5.1-e','6'),('release-v1.5.1-e','release-v1.5.1-e','7-road'),
               ('release-v1.5.2-e','release-v1.5.2-e','6'),('release-v1.5.2-e','release-v1.5.2-e','7-road'),
               ('release-v1.5.2','release-v1.5.2','6'),('release-v1.5.2','release-v1.5.2','7-road'),
               ('release-v1.5.3-e','release-v1.5.3-e','6'),('release-v1.5.3-e','release-v1.5.3-e','7-road'),
               ('release-v1.5.3','release-v1.5.3','6'),('release-v1.5.3','release-v1.5.3','7-road')]
        self.android_auto_migrations(cases)
    def test_release_v153_d1_with_android_auto_migrates(self):
        self.android_auto_migrations([('release-v1.5.3-d1','release-v1.5.3-d1',v) for v in ('6','7-road')])
    def android_auto_migrations(self,cases):
        upstream='6c5210cac43699caf027b1f217dc39f4fe87c8b2aee3fa6366c20856772f9c35'
        for main_rev,aa_rev,variant in cases:
            with self.subTest(main=main_rev,aa=aa_rev,variant=variant):
                shutil.rmtree(self.root);shutil.copytree(self.seed,self.root)
                self.v2(variant);bridge=self.app/'carplaymaps/altscreen-most-bridge'
                self.assertEqual(sha(bridge.read_bytes()),upstream)
                self.revision(main_rev,variant);installed_bridge=sha(bridge.read_bytes())
                gal=self.app/'eso/bin/apps/gal';factory_gal=sha(gal.read_bytes())
                aa=self.revisions/aa_rev/'carplay_mu1367_android_auto'
                self.run_script(aa/'control.sh',['install',aa])
                layer=self.app/'carplay-mu1367-android-auto'
                self.assertEqual((layer/'STATE').read_text().strip(),'installed');self.assertNotEqual(sha(gal.read_bytes()),factory_gal)
                stage=self.action('install');self.assertIn('MIGRATION_BASE_RESTORED',stage)
                self.assertEqual((layer/'STATE').read_text().strip(),'removed');self.assertEqual(sha(gal.read_bytes()),factory_gal)
                # Stage 1 restores the upstream bridge from the old main snapshot (if it owned one).
                self.assertEqual(sha(bridge.read_bytes()),upstream)
                self.reboot();out=self.action('install');self.assertIn('RELEASE_1_5_5_INSTALLED',out);self.expected(variant);self.progress(out,3)
                self.assertEqual((self.app/'carplay-mu1367-android-auto/STATE').read_text().strip(),'installed')
                self.action('uninstall');self.assertEqual(sha(bridge.read_bytes()),upstream);self.assertEqual(sha(gal.read_bytes()),factory_gal)
    def tiles(self):
        state=self.app/'ui-tuning/01-audio-tile/STATE'
        return ((self.app/'eso/hmi/lsd/lsd.sh').read_text().count('$BASE_DIR/lsd/jars/UITuning.jar:'),
                state.read_text().strip() if state.exists() else None,(self.app/'ui-tuning/02-map-tile/ENABLED').exists(),
                (self.app/'eso/hmi/lsd/jars/UITuning.jar').exists())
    def remove_tiles(self):
        self.run_script(self.app/'ui-tuning/02-map-tile/control.sh',['-','uninstall'])
        self.run_script(self.app/'ui-tuning/01-audio-tile/control.sh',['-','uninstall'])
        self.assertEqual(self.tiles(),(0,'removed',False,False))
    def test_release_v155_home_tiles(self):
        out=self.action('install');self.progress(out);self.expected();self.assertEqual(self.tiles(),(1,'installed',True,True))
        ui=self.sd/'Custom/ui_tuning'
        self.assertEqual(sha((self.app/'eso/hmi/lsd/jars/UITuning.jar').read_bytes()),sha((ui/'01-audio-tile/UITuning.jar').read_bytes()))
        for f in ('cptile','run.sh'):self.assertEqual(sha((self.app/'ui-tuning/02-map-tile'/f).read_bytes()),sha((ui/'02-map-tile'/f).read_bytes()))
        st=self.action('status');self.assertIn('UITUNE_P1A_STATE=installed',st);self.assertIn('UITUNE_MAP_STATE=installed',st)
        after=self.runtime(self.root)
        # A v1.5.4 unit: CarPlay layers current, no tiles. One pass adds only the tiles.
        self.remove_tiles();out=self.action('install');self.assertNotIn('STAGE_1_OF_2',out);self.progress(out,3)
        self.assertEqual(self.runtime(self.root),after);self.assertEqual(self.tiles(),(1,'installed',True,True))
        self.progress(self.action('install'),3);self.assertEqual(self.runtime(self.root),after)
        # Uninstall takes the tiles out first, then the main layer; only the UITuning token leaves lsd.sh.
        self.action('uninstall');self.assertEqual(self.tiles(),(0,'removed',False,False))
        self.assertFalse((self.app/'ui-tuning/02-map-tile').exists())
        self.action('install');self.expected();self.assertEqual(self.tiles(),(1,'installed',True,True))
        self.action('restore-oem');self.assertEqual(self.runtime(self.root),self.original);self.assertFalse((self.app/'eso/hmi/lsd/jars/UITuning.jar').exists())
    def test_release_v155_refuses_native_wireless(self):
        # v1.6.x keeps v1.5.4's main build_ids: without the refusal its base would pass as current.
        self.action('install');w=self.app/'carplay-mu1367-wireless-native-v161t2';w.mkdir();before=self.runtime(self.root)
        for state in ('installed','prepared',None):
            (w/'STATE').unlink(missing_ok=True)
            if state:(w/'STATE').write_text(state+'\n')
            for a in ('install','uninstall','recover','restore-oem','enable-cards','aa-disable'):
                self.assertIn('NATIVE_WIRELESS_INSTALLED',self.action(a,False));self.assertEqual(self.runtime(self.root),before)
        self.action('status')
        (w/'STATE').write_text('removed\n');self.progress(self.action('install'),3);self.assertEqual(self.runtime(self.root),before)
    def test_release_v155_upgrades_ui_tune_p1a_7(self):
        # A v1.5.4 unit with the separately installed, car-tested UI-Tune P1a-7 media tile and map tile.
        self.action('install');self.remove_tiles();after=self.runtime(self.root)
        fx=self.revisions/'ui-tune-p1a-7';card=self.root/'fs/sda0';card.mkdir(parents=True);shutil.copytree(fx/'Custom',card/'Custom')
        self.assertIn('UITUNE_P1A_INSTALLED_REBOOT_REQUIRED',self.run_script(fx/'uitune_p1a.sh',['/fs/sda0','install']))
        self.assertIn('UITUNE_MAP_INSTALLED_NO_REBOOT_NEEDED',self.run_script(fx/'uitune_map.sh',['/fs/sda0','install']))
        old=sha((self.app/'eso/hmi/lsd/jars/UITuning.jar').read_bytes());self.assertEqual(self.tiles(),(1,'installed',True,True))
        out=self.action('install');self.assertIn('UITUNE_P1A_UPGRADED_FROM=UITUNE-P1A-'+old[:12],out);self.progress(out,3)
        self.assertEqual(sha((self.app/'eso/hmi/lsd/jars/UITuning.jar').read_bytes()),sha((self.sd/'Custom/ui_tuning/01-audio-tile/UITuning.jar').read_bytes()))
        self.assertEqual(self.tiles(),(1,'installed',True,True));self.assertIn('UITUNE_P1A_STATE=installed',self.action('status'))
        self.action('uninstall');self.assertEqual(self.tiles(),(0,'removed',False,False))
    def snapshots(self):
        out=self.action('snapshots');rows=re.findall(r'^[ >]\[(\d+)\] (\S+) (\d+) KB - (.+)$',out,re.M)
        self.assertEqual([int(r[0]) for r in rows],list(range(1,len(rows)+1)),out)
        self.assertIn('MU1367_SAVED_SNAPSHOTS=%d TOTAL_KB=%d'%(len(rows),sum(int(r[2]) for r in rows)),out)
        return {r[1]:(int(r[2]),r[3]) for r in rows},out
    def tree(self):
        # The RAM-disk selection is not a change to the unit's files.
        return sorted(str(f.relative_to(self.root)) for f in self.root.rglob('*') if f.name!='.cpmap-snapshot-selected')
    def test_saved_snapshots_list_select_remove(self):
        # v1.5.2: list and remove saved snapshots of earlier installations and rollbacks from the tuning menu.
        self.action('install');self.action('enable-cards');self.action('disable-cards');self.action('enable-cards');self.action('disable-cards')
        self.action('restore-oem')
        self.action('install');self.action('uninstall');self.action('install')
        prefs=self.root/'mnt/icab/persistent/cpmap-ui';prefs.mkdir(parents=True,exist_ok=True);(prefs/'display.state').write_text('saved')
        self.action('reset-settings')
        reset=self.app/'carplay-mu1367-oem-reset'
        self.assertEqual((reset/'STATE').read_text().strip(),'complete')
        # Never listed: a bad suffix, a link, another project's directory and live layers.
        bad=self.app/'carplay-mu1367-guidance-v3.removed-x1';bad.mkdir();(bad/'keep').write_text('x')
        link=self.app/'carplay-mu1367-lanes.removed-7';link.symlink_to(self.app/'carplay-mu1367')
        other=self.app/'carplaymaps.removed-5';other.mkdir()
        sized=self.app/'carplay-mu1367-lanes.removed-77';(sized/'d').mkdir(parents=True);(sized/'f').write_bytes(b'x'*3000);(sized/'d/g').write_bytes(b'y'*2048)
        expect={p.name for pat in ('carplay-mu1367*.removed-*','carplay-mu1367*.stale-*','carplay-mu1367-oem-reset.completed-*') for p in self.app.glob(pat)}-{bad.name,link.name}
        expect|={'carplay-mu1367-oem-reset'}|{p.name for p in prefs.parent.glob('cpmap-ui.saved-*')}
        for n in ('carplay-mu1367-guidance-v3.removed-','carplay-mu1367-turn-cards.removed-','carplay-mu1367-android-auto.removed-','cpmap-ui.saved-'):
            self.assertTrue(any(e.startswith(n) for e in expect),n)
        live=self.runtime(self.root);tree=self.tree()
        listed,out=self.snapshots();self.assertEqual(set(listed),expect,out);self.assertIn('NO_FILES_CHANGED',out)
        self.assertEqual(listed[sized.name],(5,'removed layer from an earlier installation'))
        self.assertEqual(listed['carplay-mu1367-oem-reset'][1],'completed OEM reset (pre-reset files + archived layers)')
        self.assertTrue(all(k>0 for k,_ in listed.values()));self.assertEqual(self.tree(),tree)
        # One at a time: nothing selected, select twice, a refused removal keeps the selection.
        self.assertIn('SELECT_A_SNAPSHOT_FIRST',self.action('snapshot-remove',False));self.assertEqual(self.tree(),tree)
        names=[n for n in re.findall(r'^[ >]\[\d+\] (\S+) ',out,re.M)]
        self.assertIn('MU1367_SNAPSHOT_SELECTED='+names[0],self.action('snapshot-next'))
        nxt=self.action('snapshot-next');self.assertIn('MU1367_SNAPSHOT_SELECTED='+names[1],nxt);self.assertIn('>[2] '+names[1]+' ',nxt)
        lock=self.root/'ramdisk/.carplay-guidance-install-lock';lock.mkdir()
        self.assertIn('INSTALLER_LOCKED',self.action('snapshot-remove',False));lock.rmdir();self.assertEqual(self.tree(),tree)
        out=self.action('snapshot-remove');self.assertIn('MU1367_SNAPSHOT_REMOVED='+names[1],out)
        left,_=self.snapshots();self.assertEqual(set(left),expect-{names[1]});self.assertEqual(self.runtime(self.root),live)
        self.assertIn('SELECT_A_SNAPSHOT_FIRST',self.action('snapshot-remove',False))
        # Selection of a snapshot that has gone since is refused.
        gone=re.search(r'SELECTED=(\S+)',self.action('snapshot-next')).group(1)
        target=(prefs.parent if gone.startswith('cpmap-ui') else self.app)/gone;shutil.rmtree(target)
        self.assertIn('SELECTED_SNAPSHOT_GONE_SELECT_AGAIN',self.action('snapshot-remove',False))
        # All at once, refused while an install runs.
        marker=self.root/'ramdisk/.cpmap-install-running';marker.touch()
        before=self.tree();self.assertIn('INSTALL_RUNNING',self.action('snapshots-remove-all',False));self.assertEqual(self.tree(),before);marker.unlink()
        out=self.action('snapshots-remove-all');self.assertIn('MU1367_SAVED_SNAPSHOTS=0 TOTAL_KB=0',out)
        for n in expect-{names[1],gone}:self.assertIn('MU1367_SNAPSHOT_REMOVED='+n,out)
        self.assertEqual(self.snapshots()[0],{})
        for f in (bad/'keep',other,self.app/'carplay-mu1367'):self.assertTrue(f.exists())
        self.assertTrue(link.is_symlink());self.assertFalse(any(self.app.glob('carplay-mu1367-oem-reset*')))
        self.assertEqual(self.runtime(self.root),live);self.assertIn('MU1367_SAVED_SNAPSHOTS=0',self.action('snapshots-remove-all'))
        # Live layers still uninstall and a new OEM reset still works.
        self.action('restore-oem');self.assertEqual(self.runtime(self.root),self.original)
        (reset/'STATE').write_text('archiving\n');self.assertNotIn('carplay-mu1367-oem-reset ',self.snapshots()[1])
        scripts=ARGS.package/'sd-card/Toolbox/scripts';menu=(ARGS.package/'sd-card/Toolbox/GEM/carplay-maps-vc-tuning.esd').read_text()
        for a in ('snapshots','snapshot-next','snapshot-remove','snapshots-remove-all'):
            self.assertIn('"/eso/hmi/engdefs/scripts/mqb/cpmap_suite_'+a+'.sh"',menu);self.assertIn(' '+a+' "$P"',(scripts/('cpmap_suite_'+a+'.sh')).read_text())
    def test_install_running_marker_and_reboot_unit(self):
        script=ARGS.package/'sd-card/Toolbox/scripts/cpmap_reboot.sh'
        helper=Path(self.tmp.name)/'fake-reboot.sh';helper.write_text('echo FAKE_REBOOT_HELPER_RAN\n')
        env=dict(self.env,CPMAP_REBOOT_HELPER=str(helper))
        marker=self.root/'ramdisk/.cpmap-install-running';marker.touch()
        before=self.runtime(self.root)
        self.assertIn('INSTALL_ALREADY_RUNNING',self.action('install',False));self.assertTrue(marker.exists());self.assertEqual(before,self.runtime(self.root))
        out=self.run_script(script,[],False,env);self.assertIn('MU1367_REBOOT_REFUSED_INSTALL_STILL_RUNNING',out);self.assertNotIn('FAKE_REBOOT',out)
        marker.unlink();lock=self.root/'ramdisk/.carplay-guidance-install-lock';lock.mkdir()
        self.assertIn('MU1367_REBOOT_REFUSED_INSTALL_STILL_RUNNING',self.run_script(script,[],False,env));lock.rmdir()
        out=self.run_script(script,[],True,env);self.assertIn('MU1367_REBOOT_REQUESTED',out);self.assertIn('FAKE_REBOOT_HELPER_RAN',out)
        self.assertIn('MU1367_REBOOT_HELPER_MISSING',self.run_script(script,[],False,dict(self.env,CPMAP_REBOOT_HELPER=str(helper)+'.absent')))
        menu=(ARGS.package/'sd-card/Toolbox/GEM/carplay-maps-vc.esd').read_text()
        self.assertIn('"/eso/hmi/engdefs/scripts/mqb/cpmap_reboot.sh"',menu);self.assertIn('Reboot unit (after install completes)',menu)
        self.assertTrue((ARGS.package/'sd-card/Toolbox/scripts/util_reboot.sh').is_file())
    def test_failed_step_stops_progress_and_clears_marker(self):
        self.v2();before=self.runtime(self.root)
        tools=Path(self.tmp.name)/'fault-progress';tools.mkdir();once=tools/'once';target=self.app/'carplaymaps/core.so'
        (tools/'mv').write_text('#!/bin/ksh\nif [ "$2" = '+shlex.quote(str(target))+' ] && [ ! -f '+shlex.quote(str(once))+' ];then : > '+shlex.quote(str(once))+';exit 1;fi\nexec '+shlex.quote(shutil.which('mv'))+' "$@"\n');(tools/'mv').chmod(0o755)
        out=self.run_script(self.p/'actions.sh',['install',self.p],False,dict(self.env,PATH=str(tools)+':'+self.env['PATH']))
        self.assertIn('SNAPSHOT_RESTORED',out);self.assertIn('MU1367_GUIDANCE_V3_SUITE_FAIL=MAP_ONLY_INSTALL_FAILED_USE_RECOVERY',out)
        self.assertNotIn('MU1367_INSTALL_COMPLETE',out);self.assertNotIn('RELEASE_1_5_5_INSTALLED',out);self.assertNotIn('NEXT: disconnect',out)
        self.assertFalse((self.root/'ramdisk/.cpmap-install-running').exists());self.compare_without_v3(before)
    def test_release_unknown_or_corrupt_legacy_refused_before_writes(self):
        self.v2();self.revision('release-v1.4.1');r=self.app/'carplay-mu1367-guidance-v3'
        control=(r/'control.sh').read_bytes();(r/'control.sh').write_bytes(control+b'\n# changed\n')
        before=self.runtime(self.root);self.assertIn('UNKNOWN_OR_DAMAGED_LEGACY_REVISION',self.action('install',False));self.assertEqual(before,self.runtime(self.root))
        (r/'control.sh').write_bytes(control);backup=r/'backup/menu';backup.write_bytes(b'corrupt')
        before=self.runtime(self.root);self.assertIn('UNKNOWN_OR_DAMAGED_LEGACY_REVISION',self.action('install',False));self.assertEqual(before,self.runtime(self.root))
    def test_release_legacy_tuning_and_corrupt_parent_refused(self):
        self.v2();self.revision('release-v1.4.1',tuning=True)
        r=self.app/'carplay-mu1367-guidance-v3';(self.app/'eso/hmi/lsd/jars/CarPlayMU1367Guidance.jar').write_bytes(b'corrupt')
        before=self.runtime(self.root);self.action('install',False)
        self.assertEqual((self.app/'carplay-mu1367-turn-cards/STATE').read_text().strip(),'installed')
        self.assertEqual(before,self.runtime(self.root))

def main():
    global ARGS
    p=argparse.ArgumentParser()
    for n in ('package','inputs','verifier','output'):p.add_argument('--'+n,type=Path,required=True)
    p.add_argument('--tests',nargs='*')
    ARGS=p.parse_args();parent.ARGS=ARGS;parent.base.ARGS=ARGS
    sd=ARGS.package/'sd-card';m=json.loads((ARGS.package/'manifest.json').read_text());inventory=json.loads((sd/'FILES_SHA256.json').read_text())
    with zipfile.ZipFile(ARGS.package/m['archive_name']) as z:
        assert z.testzip() is None and sha((ARGS.package/m['archive_name']).read_bytes())==m['archive_sha256']
        for n,h in inventory.items():assert sha(z.read(n))==h==sha((sd/n).read_bytes()),n
    tests=ARGS.tests or [n for n in Suite.__dict__ if n.startswith('test_')]
    r=unittest.TextTestRunner(verbosity=2).run(unittest.TestSuite(Suite(n) for n in tests))
    result={'passed':r.wasSuccessful(),'tests':r.testsRun,'test_names':tests,'inventory_checks':len(inventory),'archive_sha256':m['archive_sha256'],'mounts_and_sync_mocked_on_host':True,'on_unit_validated':False}
    ARGS.output.write_text(json.dumps(result,indent=2)+'\n');raise SystemExit(not r.wasSuccessful())
if __name__=='__main__':main()
