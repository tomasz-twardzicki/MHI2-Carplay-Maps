#!/bin/sh
# Host self-check of the map-tile control.sh against a fake unit root.
# Usage: sh test-control.sh <cptile>
set -eu
H=$(cd "$(dirname "$0")" && pwd)
W=$(mktemp -d)
trap 'rm -rf "$W"' EXIT
R=$W/root
A=$R/mnt/app
P=$R/fs/sda0/Custom/ui_tuning/02-map-tile
mkdir -p "$R/ifs" "$R/ramdisk" "$P" "$A/eso/hmi/lsd/jars" "$A/carplay-mu1367" "$A/carplaymaps" "$A/ui-tuning/01-audio-tile"
echo jxe > "$R/ifs/lsd.jxe"
echo MU1367/791 > "$A/carplaymaps/PROFILE"
: > "$A/carplaymaps/libcpvc-dmdt-query.so"
cp "$1" "$P/cptile"
cp "$H/run.sh" "$P/run.sh"
printf 'p1a-7 jar' > "$A/eso/hmi/lsd/jars/UITuning.jar"
printf '#!/bin/sh\ncase "$1" in */ifs/lsd.jxe) echo 09167f1d0ae5340e992821bf92a56bcc5d45965b1dc24af3e4cc9d096a07507a;; *) shasum -a 256 "$1" | cut -d" " -f1;; esac\n' > "$A/carplay-mu1367/verify"
chmod 755 "$A/carplay-mu1367/verify"
sha(){ shasum -a 256 "$1" | cut -d' ' -f1; }
mk(){ sed "s/@BUILD@/$1/;s/@CPTILE_SHA256@/$(sha "$P/cptile")/;s/@RUN_SHA256@/$(sha "$P/run.sh")/;s/@P1A_JAR_SHA256@/$(sha "$A/eso/hmi/lsd/jars/UITuning.jar")/" "$H/control.sh" > "$2"; }
mk map-test "$W/control.sh"
run(){ CPMAP_TEST_ROOT=$R /bin/ksh "$W/control.sh" /fs/sda0 "$1" | tail -1; }
expect(){ [ "$1" = "$2" ] || { echo "FAIL: want $1 got $2"; exit 1; }; }
D=$A/ui-tuning/02-map-tile

expect UITUNE_MAP_STATE=not-installed "$(run status)"
expect UITUNE_MAP_FAIL=INSTALL_P1A_7_FIRST "$(run install)"
[ ! -e "$D" ]
echo installed > "$A/ui-tuning/01-audio-tile/STATE"
expect UITUNE_MAP_INSTALLED_NO_REBOOT_NEEDED "$(run install)"
cmp -s "$1" "$D/cptile" && [ -x "$D/cptile" ] && [ -x "$D/run.sh" ] && [ -f "$D/ENABLED" ] && [ -x "$D/control.sh" ]
expect UITUNE_MAP_STATE=installed "$(run status)"
expect UITUNE_MAP_ALREADY_INSTALLED "$(run install)"
/bin/ksh -n "$D/run.sh"

# Status shows the last run and copies its log to the SD.
printf 'cptile: display 0 -> context 96 (HMI over tile)\nCPTILE_RESULT mode=show frames=9\nrc=0\n' > "$R/ramdisk/uitune-map.last.log"
CPMAP_TEST_ROOT=$R /bin/ksh "$W/control.sh" /fs/sda0 status > "$W/st"
grep -q '^UITUNE_MAP_LAST_CPTILE_RESULT mode=show frames=9$' "$W/st"
grep -qx UITUNE_MAP_STARTER=p1a-7 "$W/st"
cmp -s "$R/ramdisk/uitune-map.last.log" "$R/fs/sda0/Log/uitune-map-last-"*.log

# A changed file shows as drift; install over it repairs it. Another build replaces in place.
echo x >> "$D/cptile"
expect UITUNE_MAP_STATE=drift "$(run status)"
expect UITUNE_MAP_INSTALLED_NO_REBOOT_NEEDED "$(run install)"
mk map-next "$W/next.sh"
expect UITUNE_MAP_STATE=older "$(CPMAP_TEST_ROOT=$R /bin/ksh "$W/next.sh" /fs/sda0 status | tail -1)"
CPMAP_TEST_ROOT=$R /bin/ksh "$W/next.sh" /fs/sda0 install > "$W/up"
grep -qx UITUNE_MAP_REPLACED=map-test "$W/up"
[ "$(cat "$D/VERSION")" = map-next ]

# Uninstall from the saved copy (no SD); the P1a folder stays.
expect UITUNE_MAP_REMOVED_NO_REBOOT_NEEDED "$(CPMAP_TEST_ROOT=$R /bin/ksh "$D/control.sh" - uninstall | tail -1)"
[ ! -e "$D" ] && [ -d "$A/ui-tuning/01-audio-tile" ]
expect UITUNE_MAP_FAIL=NOT_INSTALLED "$(run uninstall)"
mkdir "$R/ramdisk/.carplay-guidance-install-lock"
expect UITUNE_MAP_FAIL=OPERATION_LOCKED_BY_ANOTHER_INSTALLER "$(run install)"
echo MAP_TILE_CONTROL_TEST_OK
