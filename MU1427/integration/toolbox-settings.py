"""MU1427 Toolbox settings using the v1.5.4 native readers' exact CRC schemas (GPL-3.0+)."""
import hashlib
from pathlib import Path
import zlib

CHOICES = [
    ('prefs-show', 'Show saved projection settings'),
    ('prefs-map', 'Projection: CarPlay map'), ('prefs-mirror', 'Projection: full CarPlay mirror'),
    ('prefs-oem', 'Projection: OEM map'),
    ('prefs-info-all', 'Information: guidance and music'), ('prefs-info-nav', 'Information: guidance only'),
    ('prefs-info-music', 'Information: music only'), ('prefs-info-off', 'Information: off'),
    ('prefs-fps25', 'Map stream: 25 fps / IDR 5'), ('prefs-fps30', 'Map stream: 30 fps / IDR 5'),
    ('prefs-fps40', 'Map stream: 40 fps / IDR 5'),
    ('prefs-layout0', 'Turn-card layout: narrow'), ('prefs-layout1', 'Turn-card layout: wide'),
    ('prefs-layout2', 'Turn-card layout: compact'), ('prefs-layout3', 'Turn-card layout: upstream compact'),
    ('prefs-animation0', 'Startup animation: every connection'),
    ('prefs-animation1', 'Startup animation: once per boot'), ('prefs-animation2', 'Startup animation: off'),
    ('prefs-adapter-on', 'Adapter cluster compatibility: on (reconnect)'),
    ('prefs-adapter-off', 'Adapter cluster compatibility: off (default; reconnect)')]


def crc(body):
    return (body + 'crc32=' + format(zlib.crc32(body.encode()) & 0xffffffff, 'x') + '\n').encode()


def add(root):
    templates = root / 'preferences'
    templates.mkdir()
    for mode, (maps, mirror) in enumerate(((1, 0), (0, 1), (0, 0))):
        for info in range(4):
            (templates / ('projection-' + str(mode) + '-' + str(info))).write_bytes(crc(
                'format=3\nvc_map_mask=' + str(maps) + '\nvc_mirror_mask=' + str(mirror) +
                '\ncarplay_information=' + str(info) + '\ngeneration=1\n'))
    for stream in (1, 2, 4):
        for layout in range(4):
            (templates / ('display-' + str(stream) + '-' + str(layout))).write_bytes(crc(
                'format=1\nstream=' + str(stream) + '\nlayout=' + str(layout) + '\ngeneration=1\n'))
    for mode in range(3):
        (templates / ('animation-' + str(mode))).write_bytes(crc('format=1\nmode=' + str(mode) + '\ngeneration=1\n'))
    for enabled in (0, 1):
        (templates / ('adapter-' + str(enabled))).write_bytes(crc('format=1\nenabled=' + str(enabled) + '\ngeneration=1\n'))
    hashes = 'expected(){ case "$1" in\n'
    for f in sorted(templates.iterdir()):
        hashes += ' ' + f.name + ') echo ' + hashlib.sha256(f.read_bytes()).hexdigest() + ';;\n'
    hashes += ' *) return 1;;esac; }\n'
    script = '''#!/bin/ksh
set -u
ACTION=${1:-prefs-show}
P=${2:-${0%/*}}
M=${CPMAP_TEST_ROOT:-}
if [ -z "$M" ] && [ ! -s /ifs/lsd.jxe ];then M=/net/mmx;fi
ROOT=$M/mnt/app/carplay-mu1427-v154
PREF=$M/mnt/icab/persistent/cpmap-ui
LOCK=$M/ramdisk/.carplay-guidance-install-lock
OWN=no
regular(){ [ -f "$1" ] && [ ! -L "$1" ]; }
parents(){ D=$1;while [ -n "$D" ] && [ "$D" != / ];do [ ! -L "$D" ] || return 1;D=${D%/*};done; }
fail(){ echo "MU1427_PREFS_FAIL=$1";exit 1; }
native(){ if [ -z "$M" ] || [ -n "${CPMAP_TEST_ROOT:-}" ];then "$@";else C=$1;shift;C=${C#/net/mmx};on -f mmx "$C" "$@";fi; }
check(){ regular "$1" || return 1;F=$1;[ "$M" != /net/mmx ] || F=${F#/net/mmx};native "$P/verify" "$F" "$2"; }
@HASHES@
for C in cat awk cp mv rm mkdir sync;do command -v "$C" >/dev/null 2>&1 || fail "MISSING_$C";done
parents "$PREF" && parents "$ROOT" && parents "$LOCK" || fail SYMLINK_PARENT
if [ "$ACTION" = prefs-show ];then
 for N in settings.state display.state animation.state adapter-cluster.state;do if regular "$PREF/$N";then echo "$N";cat "$PREF/$N";fi;done
 if regular "$PREF/adapter-cluster.state" && check "$PREF/adapter-cluster.state" "$(expected adapter-1)";then
  echo ADAPTER_CLUSTER_COMPATIBILITY=on
 else echo ADAPTER_CLUSTER_COMPATIBILITY=off;fi
 exit 0
fi
check "$M/ifs/lsd.jxe" f46290b4a33b98d957170f6207073ad329316902a87cd4c27da4168548ad911a || fail EXACT_FIRMWARE_REQUIRED
[ "$(cat "$ROOT/STATE" 2>/dev/null)" = installed ] || fail INSTALL_FIRST
mkdir "$LOCK" || fail LOCK_BUSY
OWN=yes
trap 'if [ "$OWN" = yes ];then rm -rf "$LOCK";fi' EXIT
MODE=0;INFO=0;STREAM=1;LAYOUT=0
if regular "$PREF/settings.state";then
 MAP=$(awk -F= '$1=="vc_map_mask"{print $2}' "$PREF/settings.state")
 MIRROR=$(awk -F= '$1=="vc_mirror_mask"{print $2}' "$PREF/settings.state")
 INFO=$(awk -F= '$1=="carplay_information"{print $2}' "$PREF/settings.state")
 case "$MAP:$MIRROR" in 1:0) MODE=0;;0:1) MODE=1;;0:0) MODE=2;;*) fail UNKNOWN_PROJECTION_STATE;;esac
 case "$INFO" in 0|1|2|3) :;;*) fail UNKNOWN_INFORMATION_STATE;;esac
fi
if regular "$PREF/display.state";then
 STREAM=$(awk -F= '$1=="stream"{print $2}' "$PREF/display.state")
 LAYOUT=$(awk -F= '$1=="layout"{print $2}' "$PREF/display.state")
 case "$STREAM" in 0|2) STREAM=2;;4) STREAM=4;;1|3|5|6) STREAM=1;;*) fail UNKNOWN_STREAM_STATE;;esac
 case "$LAYOUT" in 0|1|2|3) :;;*) fail UNKNOWN_LAYOUT_STATE;;esac
fi
KIND=projection
case "$ACTION" in
 prefs-map) MODE=0;;prefs-mirror) MODE=1;;prefs-oem) MODE=2;;
 prefs-info-all) INFO=0;;prefs-info-nav) INFO=2;;prefs-info-music) INFO=1;;prefs-info-off) INFO=3;;
 prefs-fps25) KIND=display;STREAM=4;;prefs-fps30) KIND=display;STREAM=2;;prefs-fps40) KIND=display;STREAM=1;;
 prefs-layout0) KIND=display;LAYOUT=0;;prefs-layout1) KIND=display;LAYOUT=1;;
 prefs-layout2) KIND=display;LAYOUT=2;;prefs-layout3) KIND=display;LAYOUT=3;;
 prefs-adapter-on)
  check "$M/mnt/app/carplaymaps/core.so" @CORE_HASH@ ||
   check "$M/mnt/app/carplaymaps/core.so" @CORE_CARD_HASH@ || fail INSTALL_UPDATED_CORE_FIRST
  KIND=adapter;MODE=1;;prefs-adapter-off) KIND=adapter;MODE=0;;
 prefs-animation0) KIND=animation;MODE=0;;prefs-animation1) KIND=animation;MODE=1;;prefs-animation2) KIND=animation;MODE=2;;
 *) fail UNKNOWN_ACTION;;
esac
case "$KIND" in
 projection) NAME=projection-$MODE-$INFO;FILE=settings;;
 display) NAME=display-$STREAM-$LAYOUT;FILE=display;;
 animation) NAME=animation-$MODE;FILE=animation;;
 adapter) NAME=adapter-$MODE;FILE=adapter-cluster;;
esac
H=$(expected "$NAME") || fail UNKNOWN_TEMPLATE
check "$P/preferences/$NAME" "$H" || fail TEMPLATE_HASH
for N in "$FILE.state" "$FILE.previous" "$FILE.new";do [ ! -L "$PREF/$N" ] || fail STATE_SYMLINK;done
mkdir -p "$PREF" || fail CREATE_SETTINGS
cp "$P/preferences/$NAME" "$PREF/$FILE.new" && mv "$PREF/$FILE.new" "$PREF/$FILE.state" || fail SAVE_SETTINGS
cp "$P/preferences/$NAME" "$PREF/$FILE.new" && mv "$PREF/$FILE.new" "$PREF/$FILE.previous" || fail SAVE_FALLBACK
sync
echo MU1427_PREFS_SAVED_RECONNECT_PHONE_FOR_STREAM_CHANGES
'''.replace('@HASHES@', hashes).replace('@CORE_HASH@', hashlib.sha256((root / 'core.so').read_bytes()).hexdigest()).replace('@CORE_CARD_HASH@', hashlib.sha256((root / 'core-turn-cards.so').read_bytes()).hexdigest())
    (root / 'preferences.sh').write_text(script)
