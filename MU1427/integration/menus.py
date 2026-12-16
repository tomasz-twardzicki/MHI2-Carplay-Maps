"""MQB Toolbox entry points for the MU1427 support repack (GPL-3.0-or-later)."""
from pathlib import Path
import importlib.util
from build import sha
from release import VERSION

HERE = Path(__file__).resolve().parent
REVISION = 4


def add_support(sd, table):
    root = sd / 'Custom/carplay_mu1427_v154'
    (root / 'diagnostics.sh').write_bytes((HERE / 'diagnostics.sh').read_bytes())
    table += 'H_CONTROL=' + sha((root / 'control.sh').read_bytes()) + '\n'
    (root / 'rollback.sh').write_text((HERE / 'rollback.sh').read_text().replace('@TABLE@', table))
    spec = importlib.util.spec_from_file_location('mu1427_settings_menu', HERE / 'toolbox-settings.py')
    settings = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(settings)
    streams = [('stream-show', 'Stream test: show fps / IDR'), ('stream-fps-up5', 'Stream test: fps +5'),
               ('stream-fps-down5', 'Stream test: fps -5'), ('stream-fps-up1', 'Stream test: fps +1'),
               ('stream-fps-down1', 'Stream test: fps -1'), ('stream-idr-up', 'Stream test: IDR +1'),
               ('stream-idr-down', 'Stream test: IDR -1'), ('stream-reset', 'Stream test: off')]
    recovery = [('remove', 'Restore saved OEM snapshot (full reboot)'),
                ('full-rollback', 'FULL ROLLBACK to OEM (full reboot)'),
                ('recover', 'Recover interrupted installation (full reboot)')]
    logs = ('collect', 'Collect diagnostics to SD')
    status = ('status', 'Installation status')
    pages = {
        'carplay-maps-vc': ('carplay-maps-vc', 'Customization',
            [('install', 'Install / upgrade CarPlay v' + VERSION + ' (full reboot)'), status, logs] + recovery),
        'carplay-maps-vc-diagnostics': ('CarPlay-Diagnostics', 'carplay-maps-vc', [logs, status, streams[0]]),
        'carplay-maps-vc-recovery': ('CarPlay-Recovery', 'carplay-maps-vc', recovery),
        'carplay-maps-vc-tuning': ('CarPlay-Tuning', 'carplay-maps-vc',
            [('cards-on', 'Phone turn card: on (full reboot)'), ('cards-off', 'Phone turn card: off (full reboot)')]
            + streams + settings.CHOICES + [
                ('legacy-adapter-on','v1.2.0 adapter compatibility: enable (full reboot)'),
                ('legacy-adapter-off','v1.2.0 adapter compatibility: remove (full reboot)'),
                ('legacy-adapter-status','v1.2.0 adapter compatibility: status')]),
    }
    actions = {}
    for file, (screen, parent, entries) in pages.items():
        text = 'screen ' + screen + ' ' + parent + '\n\nkeyValue\n    value String sys 0x00000000 0\n'
        text += '    label "MU1427 / 791 v' + VERSION + ' (pre-release, revision 4)"\n    poll 0\n'
        for action, label in entries:
            actions[action] = label
            name = 'cpmap_mu1427_' + action + '.sh'
            text += '\nscript\n    value sys 1 0x0100 "/eso/hmi/engdefs/scripts/mqb/' + name + '"\n    label "' + label + '"\n'
        (sd / ('Toolbox/GEM/' + file + '.esd')).write_text(text)
    for action in actions:
        script = ('legacy-adapter.sh' if action.startswith('legacy-adapter-') else 'diagnostics.sh' if action == 'collect' else 'rollback.sh' if action == 'full-rollback'
                  else 'stream.sh' if action.startswith('stream-') else 'preferences.sh' if action.startswith('prefs-') else 'control.sh')
        code = '''#!/bin/ksh
set -u
MEDIA=${CPMAP_TEST_MEDIA:-/fs/sda0 /fs/sdb0 /net/mmx/fs/sda0 /net/mmx/fs/sdb0}
for V in $MEDIA;do
 P=$V/Custom/carplay_mu1427_v154
 if [ -f "$P/control.sh" ];then
  case "$V" in /net/mmx/*) P=${P#/net/mmx};exec on -f mmx /bin/ksh "$P/@SCRIPT@" @ACTION@ "$P";;
   *) exec /bin/ksh "$P/@SCRIPT@" @ACTION@ "$P";;esac
 fi
done
echo MU1427_V154_SD_NOT_FOUND
exit 1
'''.replace('@SCRIPT@', script).replace('@ACTION@', action)
        (sd / ('Toolbox/scripts/cpmap_mu1427_' + action + '.sh')).write_text(code)
    return {'revision': REVISION, 'collector': 'Collect diagnostics to SD',
            'collector_output': 'Log/cpmap-diag-PID-N/', 'root_screen': 'carplay-maps-vc',
            'recovery_screen': 'CarPlay-Recovery', 'full_rollback': 'OEM including preference archival',
            'actions': sorted(actions)}
