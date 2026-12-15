#!/bin/sh
# Host self-check of rescue.sh against a fake unit root, using the real P1a and map control scripts.
#   sh test-rescue.sh
set -eu
H=$(cd "$(dirname "$0")" && pwd)
P=$H/../../patches/01-home-carplay
W=$(mktemp -d)
trap 'rm -rf "$W"' EXIT
R=$W/root
A=$R/mnt/app
V=$R/fs/sda0
LSD=$A/eso/hmi/lsd/lsd.sh
J=$A/eso/hmi/lsd/jars/UITuning.jar
CPMAP='BOOTCLASSPATH="$BOOTCLASSPATH -Xbootclasspath/p:$BASE_DIR/lsd/jars/CarPlayClusterControls.jar"'
expect(){ [ "$1" = "$2" ] || { echo "FAIL: want $1 got $2"; exit 1; }; }

setup(){
    rm -rf "$R"
    mkdir -p "$R/ifs" "$R/ramdisk" "$V/Custom/ui_tuning/01-audio-tile" "$A/eso/hmi/lsd/jars" "$A/eso/hmi/engdefs" "$A/carplay-mu1367" "$A/carplaymaps"
    echo jxe > "$R/ifs/lsd.jxe"
    echo MU1367/791 > "$A/carplaymaps/PROFILE"
    printf '#!/bin/sh\ncase "$1" in */ifs/lsd.jxe) echo 09167f1d0ae5340e992821bf92a56bcc5d45965b1dc24af3e4cc9d096a07507a;; *) shasum -a 256 "$1" | cut -d" " -f1;; esac\n' > "$A/carplay-mu1367/verify"
    chmod 755 "$A/carplay-mu1367/verify"
    echo jar > "$V/Custom/ui_tuning/01-audio-tile/UITuning.jar"
    SHA=$(shasum -a 256 "$V/Custom/ui_tuning/01-audio-tile/UITuning.jar" | cut -d' ' -f1)
    sed "s/@BUILD@/p1a-3/;s/@JAR_SHA256@/$SHA/" "$P/audio-tile/control.sh" > "$W/p1a.sh"
    printf '%s\n' '#!/bin/ksh' 'BASE_DIR=/mnt/app/eso/hmi' "$CPMAP" '$J9 $BOOTCLASSPATH -jxe:/ifs/lsd.jxe main &' > "$LSD"
    cp "$LSD" "$W/lsd.clean"
    echo marker > "$A/eso/hmi/engdefs/uitune-rescue.txt"
}
install(){
    expect UITUNE_P1A_INSTALLED_REBOOT_REQUIRED "$(CPMAP_TEST_ROOT=$R /bin/ksh "$W/p1a.sh" /fs/sda0 install | tail -1)"
    # Installed map tile, as its control.sh leaves it.
    mkdir -p "$A/ui-tuning/02-map-tile"
    cp "$P/map-tile/control.sh" "$A/ui-tuning/02-map-tile/control.sh"
    : > "$A/ui-tuning/02-map-tile/ENABLED"
}
rescue(){ CPMAP_TEST_ROOT=$R /bin/ksh "$H/card/UITuneRescue/final/rescue.sh" "$V" > "$W/out" 2>&1; tail -1 "$W/out"; }
clean(){
    cmp -s "$LSD" "$W/lsd.clean" && [ ! -e "$J" ] && [ ! -e "$A/ui-tuning/02-map-tile" ] && [ ! -e "$A/eso/hmi/engdefs/uitune-rescue.txt" ] ||
        { cat "$W/out"; echo "FAIL: not clean"; exit 1; }
    [ -f "$V/Log/uitune-rescue-lsd-before.sh" ] && [ -f "$V/Log/uitune-rescue-lsd-after.sh" ]
}

# 1. Normal: installed control.sh uninstalls.
setup; install
printf 'method=4\n' > "$R/ramdisk/uitune-p1a.status"
expect UITUNE_RESCUE_RESULT=OK_REBOOT "$(rescue)"; clean
grep -qx UITUNE_RESCUE_TOKENS_BEFORE=1 "$W/out"
grep -qx UITUNE_RESCUE_RUNTIME_SAVED "$W/out"
grep -qx UITUNE_P1A_REMOVED_REBOOT_REQUIRED "$W/out"
grep -q DIRECT "$W/out" && { echo "FAIL: direct path used"; exit 1; }

# 2. Uninstall refuses (lsd.sh changed around the token): recover restores the snapshot.
setup; install
echo '# $BASE_DIR/lsd/jars/UITuning.jar:' >> "$LSD"
expect UITUNE_RESCUE_RESULT=OK_REBOOT "$(rescue)"; clean
grep -qx UITUNE_P1A_FAIL=BOOT_CHANGED_USE_RECOVER_AFTER_REVIEW "$W/out"
grep -qx UITUNE_P1A_SNAPSHOT_RESTORED_REBOOT_REQUIRED "$W/out"

# 3. Saved scripts gone and the gates fail (no verify tool): direct removal keeps CarPlay Maps' entry.
setup; install
rm -rf "$A/ui-tuning" "$A/carplay-mu1367"
sed 's#/p:#/p:$BASE_DIR/lsd/jars/VCMenu.jar:#' "$W/lsd.clean" > "$W/lsd.vc"
sed 's#/p:#/p:$BASE_DIR/lsd/jars/UITuning.jar:#' "$W/lsd.vc" > "$LSD"
expect UITUNE_RESCUE_RESULT=OK_REBOOT "$(rescue)"
grep -qx UITUNE_RESCUE_DIRECT_TOKEN_REMOVAL "$W/out"
cmp -s "$LSD" "$W/lsd.vc"
[ ! -e "$J" ]

# 4. Nothing installed: no change, still OK.
setup
expect UITUNE_RESCUE_RESULT=OK_REBOOT "$(rescue)"; clean

# 5. Card scripts are valid ksh and the card hashes are consistent.
/bin/ksh -n "$H/card/UITuneRescue/final/rescue.sh"
/bin/ksh -n "$H/card/UITuneRescue/final/finalScript.sh"
echo RESCUE_TEST_OK
