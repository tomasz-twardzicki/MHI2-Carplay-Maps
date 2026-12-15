#!/usr/bin/env python3
"""MU1367 v1.5.5: the published v1.5.4 package plus the home-screen tiles in the regular install.

The CarPlay Maps layers stay byte-identical to v1.5.4, so a unit on v1.5.4 updates in one pass.
Added: UI-Tune's media tile (P1a), the CarPlay map in the big tile (P1b) and a big-tile tap that
opens CarPlay while the map is on it, installed as the last two install steps and removed before
uninstall / OEM restore. v1.5.3-d1 (local diagnostics build) is recognised for the tested
two-stage migration.

Usage: package-v155.py --base-archive V154_ZIP --ui-tune MHI2-UI-Tune --ui-jar UITuning.jar
                        --cptile cptile --output NEW_DIR
SPDX-License-Identifier: GPL-3.0-or-later
"""
import argparse, hashlib, json, shutil, zipfile
from pathlib import Path
import package
from tools.payload_checks import write_payload_checks

HERE = Path(__file__).resolve().parent
VERSION = '1.5.5'  # the payloads are those of the car-tested v1.5.5-e2
EXPERIMENTAL = '-e' in VERSION
ARCHIVE = 'CarPlay_Maps_VC_MU1367_791_v%s.zip' % VERSION
BASE_ARCHIVE_SHA256 = 'c56fa5187ad11895d29ac5c61ae9b29a963bf4b1fc552ea14fe06f23e4e48ba0'  # published v1.5.4
UI_JAR_SHA256 = '9817fa33dc6f92cb2653f08d95c3ce741825b7f04372b08dae244f4b32f21964'  # UI-Tune P1a-7 + big-tile tap and hold
CPTILE_SHA256 = '93b8c5a2e33bf4048ac1b7eee62ba082a6c563d751bb24e835f1f59d7cc9919c'  # P1a-7, car-tested
RUN_SHA256 = 'd8b8da9d3e91ac7446f48e6f5cb2baf0d75ff76b5374e4a592768455318acdcc'
D1 = 'release-v1.5.3-d1'


def sha(b): return hashlib.sha256(b).hexdigest()


def change(text, old, new, count=1):
    assert text.count(old) == count, (old, text.count(old))
    return text.replace(old, new)


def actions(text, d1_mains):
    # Main snapshots of v1.5.3-d1 own the reader and the bridge, like v1.5.3.
    text = change(text, 'mu1367-guidance-v3-b20e8ae643d5|', '|'.join(d1_mains) + '|mu1367-guidance-v3-b20e8ae643d5|', 2)
    text = change(text, 'trap \'fail INTERRUPTED_KEEP_SNAPSHOTS\' HUP INT TERM\n', '''trap 'fail INTERRUPTED_KEEP_SNAPSHOTS' HUP INT TERM
# v1.5.5: the home-screen tiles (UI-Tune media tile and map tile) belong to the release. They are
# removed first, from their saved controllers: the base layers and the OEM reset put back their own lsd.sh.
UIT=$APP/ui-tuning
ui_remove(){
 if [ -d "$UIT/02-map-tile" ];then
  regular "$UIT/02-map-tile/control.sh" || fail NO_SAVED_MAP_TILE_CONTROLLER
  /bin/ksh "$UIT/02-map-tile/control.sh" - uninstall || fail MAP_TILE_REMOVAL_FAILED
 fi
 [ -d "$UIT/01-audio-tile" ] || return 0
 regular "$UIT/01-audio-tile/control.sh" || fail NO_SAVED_MEDIA_TILE_CONTROLLER
 case "$(cat "$UIT/01-audio-tile/STATE" 2>/dev/null)" in
  removed) :;;
  installed) /bin/ksh "$UIT/01-audio-tile/control.sh" - uninstall || fail MEDIA_TILE_REMOVAL_FAILED_RUN_RECOVER;;
  *) /bin/ksh "$UIT/01-audio-tile/control.sh" - recover || fail MEDIA_TILE_RECOVERY_FAILED;;
 esac
}
''')
    # The v1.6.x wireless layers keep v1.5.4's main build_ids, so they would pass as a current base.
    text = change(text, 'echo "MU1367_FIRMWARE_TYPE=$FW_TYPE"\n', '''echo "MU1367_FIRMWARE_TYPE=$FW_TYPE"
# v1.6.x native wireless sits on this base and owns some of the same files: never change the base under it.
case "$ACTION" in install|uninstall|recover|restore-oem|enable-cards|disable-cards|recover-cards|aa-disable|aa-enable)
 for W in "$APP"/carplay-mu1367-wireless-native*;do
  case "${W##*/}" in *.removed-*|*.stale-*|*.completed-*) continue;;esac
  [ -d "$W" ] || [ -L "$W" ] || continue
  [ "$(cat "$W/STATE" 2>/dev/null)" = removed ] || fail NATIVE_WIRELESS_INSTALLED_REMOVE_IT_WITH_ITS_OWN_V1_6_SD_AND_REBOOT_FIRST
 done;;
esac
''')
    text = change(text, '  /bin/ksh "$CUSTOM/carplay_mu1367_android_auto/control.sh" status "$CUSTOM/carplay_mu1367_android_auto" || :\n',
                  '  /bin/ksh "$CUSTOM/carplay_mu1367_android_auto/control.sh" status "$CUSTOM/carplay_mu1367_android_auto" || :\n'
                  '  for U in 01-audio-tile 02-map-tile;do /bin/ksh "$CUSTOM/ui_tuning/$U/control.sh" "${CUSTOM%/Custom}" status || :;done\n')
    text = change(text, '  if [ "$ACTION" = restore-oem ] && [ "$(cat "$APP/carplay-mu1367-android-auto/STATE" 2>/dev/null)" = installed ];then\n',
                  '  if [ "$ACTION" = restore-oem ];then ui_remove;fi\n'
                  '  if [ "$ACTION" = restore-oem ] && [ "$(cat "$APP/carplay-mu1367-android-auto/STATE" 2>/dev/null)" = installed ];then\n')
    text = change(text, ' uninstall|recover)\n  aa_remove\n', ' uninstall|recover)\n  if [ "$ACTION" = uninstall ];then ui_remove;fi\n  aa_remove\n')
    text = change(text, '# Main release layer and the Android Auto layer (v1.5.0-e).\nTOTAL=2\n',
                  '# Main release layer, the Android Auto layer (v1.5.0-e), the media tile and the map tile (v1.5.5).\nTOTAL=4\n')
    text = change(text, ' /bin/ksh "$CUSTOM/carplay_mu1367_android_auto/control.sh" install "$CUSTOM/carplay_mu1367_android_auto" || { echo MU1367_GUIDANCE_V3_SUITE_FAIL=ANDROID_AUTO_INSTALL_FAILED_CARPLAY_INSTALLED_USE_RECOVERY;return 1; }\n',
                  ' /bin/ksh "$CUSTOM/carplay_mu1367_android_auto/control.sh" install "$CUSTOM/carplay_mu1367_android_auto" || { echo MU1367_GUIDANCE_V3_SUITE_FAIL=ANDROID_AUTO_INSTALL_FAILED_CARPLAY_INSTALLED_USE_RECOVERY;return 1; }\n'
                  ' # Home-screen tiles: a fresh install, or an in-place upgrade of an earlier UI-Tune P1a / map tile.\n'
                  ' /bin/ksh "$CUSTOM/ui_tuning/01-audio-tile/control.sh" "${CUSTOM%/Custom}" install || { echo MU1367_GUIDANCE_V3_SUITE_FAIL=MEDIA_TILE_INSTALL_FAILED_CARPLAY_INSTALLED;return 1; }\n'
                  ' /bin/ksh "$CUSTOM/ui_tuning/02-map-tile/control.sh" "${CUSTOM%/Custom}" install || { echo MU1367_GUIDANCE_V3_SUITE_FAIL=MAP_TILE_INSTALL_FAILED_CARPLAY_INSTALLED;return 1; }\n')
    text = change(text, '   *_REBOOT_REQUIRED) echo "${L%_REBOOT_REQUIRED}";;\n',
                  '   UITUNE_P1A_INSTALLED_REBOOT_REQUIRED|UITUNE_P1A_UPGRADED_REBOOT_REQUIRED|UITUNE_P1A_ALREADY_INSTALLED) N=$((N+1));echo "[$N/$TOTAL] MU1367_HOME_MEDIA_TILE_INSTALLED";;\n'
                  '   UITUNE_MAP_INSTALLED_NO_REBOOT_NEEDED|UITUNE_MAP_ALREADY_INSTALLED) N=$((N+1));echo "[$N/$TOTAL] MU1367_HOME_MAP_TILE_INSTALLED";;\n'
                  '   *_REBOOT_REQUIRED) echo "${L%_REBOOT_REQUIRED}";;\n')
    return change(text, 'echo MU1367_RELEASE_1_5_4_INSTALLED_FULL_REBOOT_REQUIRED', 'echo MU1367_RELEASE_1_5_5_INSTALLED_FULL_REBOOT_REQUIRED')


def legacy_check(old, legacy):
    head, cases = old.split('\n case "$("$P/verify" "$IDENTITY")" in\n')
    head += '\n case "$("$P/verify" "$IDENTITY")" in\n'
    tail = ' *) return 1;;\n esac\n}\n'
    # The shared renderer must reproduce v1.5.4's checks exactly before d1 is added.
    assert head + ''.join(package.legacy_case(h, m) for h, m in legacy.items() if m.get('revision') != D1) + tail == old
    return head + ''.join(package.legacy_case(h, m) for h, m in legacy.items()) + tail


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for n in ('base-archive', 'ui-tune', 'ui-jar', 'cptile', 'output'):
        p.add_argument('--' + n, type=Path, required=True)
    a = p.parse_args()
    assert sha(a.base_archive.read_bytes()) == BASE_ARCHIVE_SHA256, 'not the published v1.5.4 ZIP'
    jar, cptile = a.ui_jar.read_bytes(), a.cptile.read_bytes()
    assert sha(jar) == UI_JAR_SHA256 and sha(cptile) == CPTILE_SHA256, 'UI-Tune payload differs from the pinned build'
    tiles = a.ui_tune.resolve() / 'patches/01-home-carplay'
    run = (tiles / 'map-tile/run.sh').read_bytes()
    assert sha(run) == RUN_SHA256

    out = a.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    sd = out / 'sd-card'
    with zipfile.ZipFile(a.base_archive) as z:
        z.extractall(sd)
        attrs = {i.filename: i.external_attr for i in z.infolist()}
    inventory = json.loads((sd / 'FILES_SHA256.json').read_text())
    assert all(sha((sd / n).read_bytes()) == h for n, h in inventory.items())
    custom = sd / 'Custom'
    main_dir = custom / 'carplay_mu1367_guidance_v3'
    checks = {f: f.read_text() for f in custom.glob('*/payload-check.sh')}
    write_payload_checks(custom)
    assert all(f.read_text() == t for f, t in checks.items()), 'payload checks no longer reproduce v1.5.4'

    # UI-Tune controllers, templated as UI-Tune's toolbox/build.sh does.
    ui = custom / 'ui_tuning'
    (ui / '01-audio-tile').mkdir(parents=True)
    (ui / '02-map-tile').mkdir()
    (ui / '01-audio-tile/UITuning.jar').write_bytes(jar)
    (ui / '02-map-tile/cptile').write_bytes(cptile)
    (ui / '02-map-tile/run.sh').write_bytes(run)
    p1a_build = 'UITUNE-P1A-' + UI_JAR_SHA256[:12]
    map_build = 'UITUNE-MAP-' + sha((CPTILE_SHA256 + RUN_SHA256 + '\n').encode())[:12]
    c = (tiles / 'audio-tile/control.sh').read_text()
    (ui / '01-audio-tile/control.sh').write_text(change(change(c, '@BUILD@', p1a_build), '@JAR_SHA256@', UI_JAR_SHA256))
    c = (tiles / 'map-tile/control.sh').read_text()
    for k, v in (('@BUILD@', map_build), ('@CPTILE_SHA256@', CPTILE_SHA256), ('@RUN_SHA256@', RUN_SHA256), ('@P1A_JAR_SHA256@', UI_JAR_SHA256)):
        c = change(c, k, v)
    (ui / '02-map-tile/control.sh').write_text(c)
    for f in ui.rglob('*'):
        if f.is_file(): f.chmod(0o644 if f.suffix == '.jar' else 0o755)

    legacy = json.loads((HERE / 'tools/legacy-revisions.json').read_text())
    d1_mains = sorted(m['build_id'] for m in legacy.values() if m.get('revision') == D1 and m['layer'] == 'carplay_mu1367_guidance_v3')
    assert len(d1_mains) == 4
    f = main_dir / 'actions.sh'
    f.write_text(actions(f.read_text(), d1_mains))
    f = main_dir / 'legacy-check.sh'
    f.write_text(legacy_check(f.read_text(), legacy))
    write_payload_checks(custom)

    f = sd / 'Toolbox/GEM/carplay-maps-vc.esd'
    f.write_text(change(f.read_text(), 'MU1367 / 791 v1.5.4 (CarPlay + Android Auto)', 'MU1367 / 791 v%s (CarPlay + Android Auto, home tiles)' % VERSION))
    for n in ('INSTALL.md', 'RELEASE-NOTES.md', 'DEVELOPMENT.md', 'KNOWN-ISSUES.md'):
        t = (HERE / n).read_text()
        if n == 'INSTALL.md':
            t = t.replace('791 v1.5.5 ', '791 v%s ' % VERSION).replace('791_v1.5.5.zip', ARCHIVE[-len(VERSION) - 9:])
        if EXPERIMENTAL:
            t = t.replace('**Stable release', '**Test build', 1).replace('# MU1367 v1.5.5 — stable:', '# MU1367 v%s — test build:' % VERSION)
        (sd / ('START_HERE.md' if n == 'INSTALL.md' else n)).write_text(t)
    (sd / 'README.md').write_text(
        '# MU1367 / 791 v%s\n\n%s: v1.5.4 plus CarPlay on the home screen.\n\n' % (VERSION, 'Test build' if EXPERIMENTAL else 'Stable release') +
        '- **Media tile.** With CarPlay as the audio source, the small home tile is the car\'s own media tile with '
        'CarPlay\'s title, artist and cover. Its buttons, swipes and tap control CarPlay.\n'
        '- **Map tile.** On the home screen the big tile shows the CarPlay map from the cluster stream.\n'
        '- **Tap the map tile** or its header to open CarPlay.\n'
        '- **Hold the map tile for a second** to switch it between the CarPlay and the OEM map. The choice is kept.\n\n'
        'Known issue: on the latest iOS releases the CarPlay map may not follow the car\'s day/night mode (fix in progress). '
        'Native wireless CarPlay is not included; it is being actively worked on and will follow in the near future.\n\n'
        'Both tiles are part of the normal install. Everything else is v1.5.4, byte for byte. '
        'Start with [START_HERE.md](START_HERE.md) and [RELEASE-NOTES.md](RELEASE-NOTES.md).\n')

    m = json.loads((sd / 'MU1367_RELEASE_MANIFEST.json').read_text())
    m.update({'version': VERSION, 'experimental': EXPERIMENTAL, 'prerelease': EXPERIMENTAL, 'base_version': '1.5.4', 'previous_stable_version': '1.5.4',
              'base_archive_sha256': BASE_ARCHIVE_SHA256, 'base_verified_package_sha256': BASE_ARCHIVE_SHA256, 'archive_name': ARCHIVE,
              'release_changes': 'v1.5.4 plus the home-screen tiles in the regular install: UI-Tune P1a media tile for the CarPlay '
                                 'audio source, P1b CarPlay map in the big tile, a tap that opens CarPlay and a hold that switches '
                                 'between the CarPlay and the OEM map. CarPlay Maps layers byte-identical to v1.5.4; v1.5.3-d1 migrates in two stages.',
              'ui_tuning': {'media_tile': {'build': p1a_build, 'jar_sha256': UI_JAR_SHA256, 'vehicle_tested': 'v1.5.5-e2'},
                            'map_tile': {'build': map_build, 'cptile_sha256': CPTILE_SHA256, 'run_sha256': RUN_SHA256, 'vehicle_tested': 'v1.5.5-e2'},
                            'tile_tap': 'NavMapTileAdapter (tile and header) -> DSICarplay.requestUI(UI_NAVIGATION) while the CarPlay map is chosen and streaming',
                            'removed_before': ['uninstall', 'restore-oem']},
              'migrations': {'one_pass': ['1.5.4'], 'two_stage': ['1.5.3-d1 (local diagnostics build)', 'every revision v1.5.4 migrates']},
              'release_package_vehicle_tested': False,
              'feature_vehicle_results': 'v1.5.4 base unchanged. Media tile, map tile, tile tap and hold confirmed in a car with v1.5.5-e2; this package has the same payloads, only version labels and documents differ.'})
    (sd / 'MU1367_RELEASE_MANIFEST.json').write_text(json.dumps(m, indent=2) + '\n')

    files = sorted(f for f in sd.rglob('*') if f.is_file() and f.name != 'FILES_SHA256.json')
    inventory = {f.relative_to(sd).as_posix(): sha(f.read_bytes()) for f in files}
    (sd / 'FILES_SHA256.json').write_text(json.dumps(inventory, indent=2) + '\n')
    zpath = out / ARCHIVE
    with zipfile.ZipFile(zpath, 'w', zipfile.ZIP_DEFLATED) as z:
        for f in sorted(f for f in sd.rglob('*') if f.is_file()):
            i = zipfile.ZipInfo(f.relative_to(sd).as_posix(), (2026, 12, 14, 0, 0, 0))
            i.compress_type = zipfile.ZIP_DEFLATED
            i.external_attr = attrs.get(i.filename, (f.stat().st_mode & 0o777 | 0o100000) << 16)
            z.writestr(i, f.read_bytes())
    digest = sha(zpath.read_bytes())
    (out / 'manifest.json').write_text(json.dumps({'version': VERSION, 'archive_name': ARCHIVE, 'archive_sha256': digest,
                                                   'base_archive_sha256': BASE_ARCHIVE_SHA256, 'files': len(inventory)}, indent=2) + '\n')
    (out / 'SHA256SUMS.txt').write_text(digest + '  ' + ARCHIVE + '\n')
    print(zpath, digest)


if __name__ == '__main__':
    main()
