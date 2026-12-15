#!/bin/sh
# Host self-check of control.sh against a fake unit root.
# Usage: sh test-control.sh <UITuning.jar>
set -eu
H=$(cd "$(dirname "$0")" && pwd)
W=$(mktemp -d)
trap 'rm -rf "$W"' EXIT
JAR_IN=$1
SHA=$(shasum -a 256 "$JAR_IN" | cut -d' ' -f1)
R=$W/root
A=$R/mnt/app
mkdir -p "$R/ifs" "$R/ramdisk" "$R/fs/sda0/Custom/ui_tuning/01-audio-tile" "$A/eso/hmi/lsd/jars" "$A/carplay-mu1367" "$A/carplaymaps"
echo jxe > "$R/ifs/lsd.jxe"
echo MU1367/791 > "$A/carplaymaps/PROFILE"
cp "$JAR_IN" "$R/fs/sda0/Custom/ui_tuning/01-audio-tile/UITuning.jar"
# Stand-in for the CarPlay Maps verify tool: prints a file's SHA-256 (the JXE as the exact firmware).
printf '#!/bin/sh\ncase "$1" in */ifs/lsd.jxe) echo 09167f1d0ae5340e992821bf92a56bcc5d45965b1dc24af3e4cc9d096a07507a;; *) shasum -a 256 "$1" | cut -d" " -f1;; esac\n' > "$A/carplay-mu1367/verify"
chmod 755 "$A/carplay-mu1367/verify"
sed "s/@BUILD@/test-build/;s/@JAR_SHA256@/$SHA/" "$H/control.sh" > "$W/control.sh"
LSD=$A/eso/hmi/lsd/lsd.sh
STOCK='#!/bin/ksh
BASE_DIR=/mnt/app/eso/hmi
BOOTCLASSPATH="-Xbootclasspath:$BASE_DIR/lib/a.jar"
$J9 $BOOTCLASSPATH -jxe:/ifs/lsd.jxe main &'
CPMAP='BOOTCLASSPATH="$BOOTCLASSPATH -Xbootclasspath/p:$BASE_DIR/lsd/jars/CarPlayClusterControls.jar"'
run(){ CPMAP_TEST_ROOT=$R /bin/ksh "$W/control.sh" /fs/sda0 "$1" | tail -1; }
expect(){ [ "$1" = "$2" ] || { echo "FAIL: want $1 got $2"; exit 1; }; }
lsd(){ printf '%s\n' "$@" > "$LSD"; }

lsd "$STOCK"
expect UITUNE_P1A_STATE=not-installed "$(run status)"
expect UITUNE_P1A_FAIL=CARPLAY_MAPS_BOOT_LINE_REQUIRED "$(run install)"
[ ! -e "$A/eso/hmi/lsd/jars/UITuning.jar" ] && [ ! -e "$A/ui-tuning" ]

lsd '#!/bin/ksh' 'BASE_DIR=/mnt/app/eso/hmi' "$CPMAP" '$J9 $BOOTCLASSPATH -jxe:/ifs/lsd.jxe main &'
cp "$LSD" "$W/lsd.before"
expect UITUNE_P1A_INSTALLED_REBOOT_REQUIRED "$(run install)"
grep -qx 'BOOTCLASSPATH="$BOOTCLASSPATH -Xbootclasspath/p:$BASE_DIR/lsd/jars/UITuning.jar:$BASE_DIR/lsd/jars/CarPlayClusterControls.jar"' "$LSD"
cmp -s "$JAR_IN" "$A/eso/hmi/lsd/jars/UITuning.jar"
/bin/ksh -n "$LSD"
expect UITUNE_P1A_STATE=installed "$(run status)"
expect UITUNE_P1A_ALREADY_INSTALLED "$(run install)"
printf 'method=4\napp=Spotify\n' > "$R/ramdisk/uitune-p1a.status"
CPMAP_TEST_ROOT=$R /bin/ksh "$W/control.sh" /fs/sda0 status > "$W/st"
grep -qx UITUNE_P1A_RUNTIME_app=Spotify "$W/st"
cmp -s "$R/ramdisk/uitune-p1a.status" "$R/fs/sda0/Log/uitune-p1a-status-"*.txt
expect UITUNE_P1A_STATE=installed "$(tail -1 "$W/st")"
rm "$R/ramdisk/uitune-p1a.status"
[ -x "$A/ui-tuning/01-audio-tile/control.sh" ] && [ -x "$A/ui-tuning/01-audio-tile/verify" ]

# A later CarPlay Maps add-on prepends its own JAR; uninstall must keep it.
sed 's#/p:#/p:$BASE_DIR/lsd/jars/VCMenu.jar:#' "$LSD" > "$W/l" && cat "$W/l" > "$LSD"
expect UITUNE_P1A_REMOVED_REBOOT_REQUIRED "$(run uninstall)"
grep -qx 'BOOTCLASSPATH="$BOOTCLASSPATH -Xbootclasspath/p:$BASE_DIR/lsd/jars/VCMenu.jar:$BASE_DIR/lsd/jars/CarPlayClusterControls.jar"' "$LSD"
[ ! -e "$A/eso/hmi/lsd/jars/UITuning.jar" ]
expect UITUNE_P1A_STATE=removed "$(run status)"

# Reinstall after removal, then drift detection, then full snapshot recovery (SD-less copy).
expect UITUNE_P1A_INSTALLED_REBOOT_REQUIRED "$(run install)"
cp "$LSD" "$W/lsd.installed2"
echo x >> "$A/eso/hmi/lsd/jars/UITuning.jar"
expect UITUNE_P1A_STATE=drift "$(run status)"
expect UITUNE_P1A_FAIL=INSTALLED_FILES_CHANGED_RUN_RECOVER "$(run install)"
expect UITUNE_P1A_SNAPSHOT_RESTORED_REBOOT_REQUIRED "$(CPMAP_TEST_ROOT=$R /bin/ksh "$A/ui-tuning/01-audio-tile/control.sh" - recover | tail -1)"
[ ! -e "$A/eso/hmi/lsd/jars/UITuning.jar" ]
! grep -q UITuning.jar "$LSD"

# Interrupted install: a stale stage blocks install until recover.
expect UITUNE_P1A_INSTALLED_REBOOT_REQUIRED "$(run install)"
: > "$LSD.uitune-new"
expect UITUNE_P1A_FAIL=STALE_STAGE_RUN_RECOVER "$(run uninstall)"
expect UITUNE_P1A_SNAPSHOT_RESTORED_REBOOT_REQUIRED "$(run recover)"
[ ! -e "$LSD.uitune-new" ] && ! grep -q UITuning.jar "$LSD"

# Upgrade in place from an older build (P1a-1/P1a-2 on the car), then a rerun.
printf 'old jar' > "$W/old.jar"
OLDSHA=$(shasum -a 256 "$W/old.jar" | cut -d' ' -f1)
sed "s/@BUILD@/old-build/;s/@JAR_SHA256@/$OLDSHA/" "$H/control.sh" > "$W/old.sh"
cp "$R/fs/sda0/Custom/ui_tuning/01-audio-tile/UITuning.jar" "$W/new.jar"
cp "$W/old.jar" "$R/fs/sda0/Custom/ui_tuning/01-audio-tile/UITuning.jar"
expect UITUNE_P1A_INSTALLED_REBOOT_REQUIRED "$(CPMAP_TEST_ROOT=$R /bin/ksh "$W/old.sh" /fs/sda0 install | tail -1)"
cp "$LSD" "$W/lsd.old"
cp "$W/new.jar" "$R/fs/sda0/Custom/ui_tuning/01-audio-tile/UITuning.jar"
expect UITUNE_P1A_STATE=older "$(run status)"
CPMAP_TEST_ROOT=$R /bin/ksh "$W/control.sh" /fs/sda0 install > "$W/up"
grep -qx UITUNE_P1A_UPGRADED_FROM=old-build "$W/up"
expect UITUNE_P1A_UPGRADED_REBOOT_REQUIRED "$(tail -1 "$W/up")"
cmp -s "$W/new.jar" "$A/eso/hmi/lsd/jars/UITuning.jar" && cmp -s "$W/lsd.old" "$LSD"
expect UITUNE_P1A_STATE=installed "$(run status)"
expect UITUNE_P1A_ALREADY_INSTALLED "$(run install)"
# Interrupted upgrade: new JAR in place, VERSION still old; the rerun completes it.
echo old-build > "$A/ui-tuning/01-audio-tile/VERSION"
expect UITUNE_P1A_UPGRADED_REBOOT_REQUIRED "$(run install)"
# A changed JAR is not upgraded over.
echo old-build > "$A/ui-tuning/01-audio-tile/VERSION"
echo x >> "$A/eso/hmi/lsd/jars/UITuning.jar"
expect UITUNE_P1A_STATE=drift "$(run status)"
expect UITUNE_P1A_FAIL=INSTALLED_FILES_CHANGED_RUN_RECOVER "$(run install)"
expect UITUNE_P1A_SNAPSHOT_RESTORED_REBOOT_REQUIRED "$(run recover)"
! grep -q UITuning.jar "$LSD"
# The new toolbox also uninstalls an older install directly.
cp "$W/old.jar" "$R/fs/sda0/Custom/ui_tuning/01-audio-tile/UITuning.jar"
expect UITUNE_P1A_INSTALLED_REBOOT_REQUIRED "$(CPMAP_TEST_ROOT=$R /bin/ksh "$W/old.sh" /fs/sda0 install | tail -1)"
cp "$W/new.jar" "$R/fs/sda0/Custom/ui_tuning/01-audio-tile/UITuning.jar"
expect UITUNE_P1A_REMOVED_REBOOT_REQUIRED "$(run uninstall)"
! grep -q UITuning.jar "$LSD" && [ ! -e "$A/eso/hmi/lsd/jars/UITuning.jar" ]

# Wrong firmware and a held lock are refused.
mkdir "$R/ramdisk/.carplay-guidance-install-lock"
expect UITUNE_P1A_FAIL=OPERATION_LOCKED_BY_ANOTHER_INSTALLER "$(run install)"
rmdir "$R/ramdisk/.carplay-guidance-install-lock"
echo MU1367/790 > "$A/carplaymaps/PROFILE"
expect UITUNE_P1A_FAIL=MU1367_791_ONLY "$(run install)"
# The fake root skips remount, so check the order: uninstall remounts before its first write.
awk '/^# uninstall/{u=1} u&&/^remount /{r=1} u&&/> "\$ROOT\/boot\.remove"/{if(!r)exit 1;w=1} END{exit !w}' "$H/control.sh" || { echo "FAIL uninstall writes before remount"; exit 1; }
echo AUDIO_TILE_CONTROL_TEST_OK
