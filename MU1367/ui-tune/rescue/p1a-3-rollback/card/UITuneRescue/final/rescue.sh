#!/bin/ksh
# SPDX-License-Identifier: GPL-3.0-or-later
# Runs on MMX from the rescue card: removes UI-tuning P1b (map tile) and P1a
# (audio tile, any step) and leaves CarPlay Maps' own boot entries alone.
#   /bin/ksh rescue.sh <card path>
# Order: the installed control.sh uninstall; if that refuses, its recover (the
# install-time lsd.sh snapshot); if the token is still there, cut it out directly.
export PATH=/proc/boot:/bin:/usr/bin:/sbin:/usr/sbin:$PATH
V=$1
M=${CPMAP_TEST_ROOT:-}
APP=$M/mnt/app
U=$APP/ui-tuning
LSD=$APP/eso/hmi/lsd/lsd.sh
JAR=$APP/eso/hmi/lsd/jars/UITuning.jar
TOKEN='$BASE_DIR/lsd/jars/UITuning.jar:'
tokens(){ awk -v t="$TOKEN" 'index($0,t){n++} END{print n+0}' "$1"; }

echo UITUNE_RESCUE_BEGIN
[ -n "$M" ] || mount -uw /mnt/app
mkdir -p "$V/Log"
cp "$M/ramdisk/uitune-p1a.status" "$V/Log/uitune-rescue-runtime.txt" 2>/dev/null && echo UITUNE_RESCUE_RUNTIME_SAVED
cp "$LSD" "$V/Log/uitune-rescue-lsd-before.sh"
echo "UITUNE_RESCUE_P1A_STATE=$(cat "$U/01-audio-tile/STATE" 2>/dev/null)"
echo "UITUNE_RESCUE_P1A_VERSION=$(cat "$U/01-audio-tile/VERSION" 2>/dev/null)"
echo "UITUNE_RESCUE_TOKENS_BEFORE=$(tokens "$LSD")"

# Map tile: started only by the P1a JAR, so its folder can simply go if its script refuses.
if [ -e "$U/02-map-tile" ]; then
    [ -f "$U/02-map-tile/control.sh" ] && /bin/ksh "$U/02-map-tile/control.sh" - uninstall
    rm -rf "$U/02-map-tile"
fi

if [ -f "$U/01-audio-tile/control.sh" ] && [ "$(tokens "$LSD")" != 0 ]; then
    /bin/ksh "$U/01-audio-tile/control.sh" - uninstall || /bin/ksh "$U/01-audio-tile/control.sh" - recover
fi

if [ "$(tokens "$LSD")" != 0 ]; then
    echo UITUNE_RESCUE_DIRECT_TOKEN_REMOVAL
    T=$M/ramdisk/uitune-rescue-lsd
    awk -v t="$TOKEN" '{while(i=index($0,t))$0=substr($0,1,i-1) substr($0,i+length(t));print}' "$LSD" > "$T" &&
        [ "$(tokens "$T")" = 0 ] && /bin/ksh -n "$T" &&
        cp -p "$LSD" "$LSD.uitune-rescue" && cat "$T" > "$LSD.uitune-rescue" && mv "$LSD.uitune-rescue" "$LSD" ||
        echo UITUNE_RESCUE_DIRECT_REMOVAL_FAILED
    rm -f "$T"
fi

# The JAR only goes once lsd.sh no longer names it.
[ "$(tokens "$LSD")" = 0 ] && rm -f "$JAR" "$JAR.uitune-new"
rm -f "$APP/eso/hmi/engdefs/uitune-rescue.txt"
sync
cp "$LSD" "$V/Log/uitune-rescue-lsd-after.sh"
echo "UITUNE_RESCUE_TOKENS_AFTER=$(tokens "$LSD")"
if [ "$(tokens "$LSD")" = 0 ] && [ ! -e "$JAR" ]; then
    echo UITUNE_RESCUE_RESULT=OK_REBOOT
else
    echo UITUNE_RESCUE_RESULT=FAILED
fi
