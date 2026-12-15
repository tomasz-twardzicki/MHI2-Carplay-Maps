#!/bin/ksh
# SPDX-License-Identifier: GPL-3.0-or-later
# UI-tuning patch 1a step 4: the stock media tile for the CarPlay audio source (title,
# artist, cover, CarPlay controls) and the app name header; the same JAR starts the map
# tile (patch 1b) when that is installed.
# Layers UITuning.jar onto CarPlay Maps' single -Xbootclasspath/p: line in
# lsd.sh, the same way CarPlay Maps' own settings add-on adds VCMenu.jar.
# Uninstall removes only this token, so later entries by others survive;
# recover restores the complete snapshot taken at install.
#   /bin/ksh control.sh <sd|-> status|install|uninstall|recover
# Run on MMX. A copy is kept in the recovery root, so uninstall and recover
# also work without the SD: /bin/ksh /mnt/app/ui-tuning/01-audio-tile/control.sh - uninstall
set -u
V=${1:--}
ACTION=${2:-status}
M=${CPMAP_TEST_ROOT:-}
APP=$M/mnt/app
ROOT=$APP/ui-tuning/01-audio-tile
JAR=$APP/eso/hmi/lsd/jars/UITuning.jar
LSD=$APP/eso/hmi/lsd/lsd.sh
LOCK=$M/ramdisk/.carplay-guidance-install-lock # shared with CarPlay Maps installers
BUILD=@BUILD@
JAR_SHA=@JAR_SHA256@
JXE=09167f1d0ae5340e992821bf92a56bcc5d45965b1dc24af3e4cc9d096a07507a
TOKEN='$BASE_DIR/lsd/jars/UITuning.jar'
# Literal matches (index), not awk -v regexes: -v would turn \$ into an anchor.
AWKLIB='function prepend(){return index($0,"BOOTCLASSPATH=\"$BOOTCLASSPATH -Xbootclasspath/p:")==1}
function launch(){return $0 ~ /^\$J9 .*\$BOOTCLASSPATH .*-jxe/}
'
OWN=no
ROLLBACK=no

regular(){ [ -f "$1" ] && [ ! -L "$1" ]; }
absent(){ [ ! -e "$1" ] && [ ! -L "$1" ]; }
check(){ regular "$1" && [ "$("$VERIFY" "$1" 2>/dev/null)" = "$2" ]; }
state(){ echo "$1" > "$ROOT/STATE.new" && mv "$ROOT/STATE.new" "$ROOT/STATE" && sync; }
# JAR hash of the version installed now, from the copy of its control.sh saved at install.
saved_sha(){ awk -F= '$1=="JAR_SHA"{print $2;exit}' "$ROOT/control.sh" 2>/dev/null; }
tokens(){ awk -v t="$TOKEN" 'index($0,t){n++} END{print n+0}' "$LSD"; }
remount(){ [ -n "$M" ] || mount -uw /mnt/app >/dev/null 2>&1; }
restore(){
    regular "$ROOT/BACKUPS_READY" && check "$ROOT/backup/boot" "$(cat "$ROOT/backup/boot.sha256")" || return 1
    remount || return 1
    # Boot first: once it no longer names the JAR, removing the JAR is harmless.
    cp -p "$ROOT/backup/boot" "$LSD.uitune-new" && mv "$LSD.uitune-new" "$LSD" || return 1
    rm -f "$JAR" "$JAR.uitune-new" || return 1
    state removed && echo UITUNE_P1A_SNAPSHOT_RESTORED_REBOOT_REQUIRED
}
fail(){
    echo "UITUNE_P1A_FAIL=$1"
    if [ "$ROLLBACK" = yes ];then ROLLBACK=no;restore || echo UITUNE_P1A_ROLLBACK_INCOMPLETE_RUN_RECOVER;fi
    exit 1
}
cleanup(){ if [ "$OWN" = yes ];then rm -f "$JAR.uitune-new" "$LSD.uitune-new";rm -rf "$LOCK";fi; }
trap cleanup EXIT
trap 'fail INTERRUPTED' HUP INT TERM

[ -s "$M/ifs/lsd.jxe" ] || fail RUN_ON_MMX
case "$ACTION" in status|install|uninstall|recover) ;; *) fail INVALID_ACTION;;esac
# CarPlay Maps' verify tool; the copy saved at install covers its absence.
VERIFY=$ROOT/verify
for F in "$APP"/carplay-mu1367*/verify;do regular "$F" && { VERIFY=$F;break; };done
regular "$VERIFY" || fail NEEDS_CARPLAY_MAPS_VERIFY_TOOL
check "$M/ifs/lsd.jxe" "$JXE" || fail EXACT_MU1367_K4525_REQUIRED
[ "$(cat "$APP/carplaymaps/PROFILE" 2>/dev/null)" = MU1367/791 ] || fail MU1367_791_ONLY
[ ! -L "$ROOT" ] && [ ! -L "$ROOT/backup" ] && regular "$LSD" && { regular "$JAR" || absent "$JAR"; } || fail TARGET_SYMLINK_OR_MISSING

if [ "$ACTION" = status ];then
    S=$(cat "$ROOT/STATE" 2>/dev/null || echo not-installed)
    if [ "$S" = installed ];then
        if [ "$(cat "$ROOT/VERSION" 2>/dev/null)" = "$BUILD" ];then
            check "$JAR" "$JAR_SHA" && [ "$(tokens)" = 1 ] || S=drift
        else
            # Another version: install upgrades it in place.
            check "$JAR" "$(saved_sha)" && [ "$(tokens)" = 1 ] && S=older || S=drift
        fi
    fi
    regular "$ROOT/VERSION" && echo "UITUNE_P1A_VERSION=$(cat "$ROOT/VERSION")"
    # Runtime diagnostic written by the HMI patch; a copy goes only to <sd>/Log.
    RS=$M/ramdisk/uitune-p1a.status
    if regular "$RS";then
        awk '{print "UITUNE_P1A_RUNTIME_" $0}' "$RS"
        case "$V" in /fs/sda0|/fs/sdb0)
            if [ -d "$M$V" ] && [ ! -L "$M$V" ] && [ ! -L "$M$V/Log" ];then
                [ -n "$M" ] || mount -uw "$V" >/dev/null 2>&1
                mkdir -p "$M$V/Log"
                N=$$
                while [ -e "$M$V/Log/uitune-p1a-status-$N.txt" ];do N=$((N+1));done
                cp "$RS" "$M$V/Log/uitune-p1a-status-$N.txt" && echo "UITUNE_P1A_STATUS_SAVED=$V/Log/uitune-p1a-status-$N.txt"
            fi;;
        esac
    else
        echo UITUNE_P1A_RUNTIME=none
    fi
    echo "UITUNE_P1A_STATE=$S"
    exit 0
fi

mkdir "$LOCK" 2>/dev/null || fail OPERATION_LOCKED_BY_ANOTHER_INSTALLER
OWN=yes
absent "$JAR.uitune-new" && absent "$LSD.uitune-new" || [ "$ACTION" = recover ] || fail STALE_STAGE_RUN_RECOVER

if [ "$ACTION" = recover ];then restore || fail RECOVERY_FAILED_KEEP_BACKUPS;exit 0;fi

if [ "$ACTION" = install ];then
    # A unit SD (the Green Menu wrapper) is below the test root; CarPlay Maps passes the path of the SD it runs from.
    case "$V" in /fs/sda0|/fs/sdb0) P=$M$V;; *) P=$V;; esac
    P=$P/Custom/ui_tuning/01-audio-tile
    check "$P/UITuning.jar" "$JAR_SHA" || fail PAYLOAD_HASH
    # A removed install keeps its restored snapshot only until the next install.
    [ "$(cat "$ROOT/STATE" 2>/dev/null)" = removed ] && { remount && rm -rf "$ROOT" || fail CLEAR_REMOVED_ROOT; }
    if regular "$ROOT/STATE";then
        [ "$(cat "$ROOT/STATE")" = installed ] || fail RECOVERY_ROOT_EXISTS_UNINSTALL_OR_RECOVER_FIRST
        [ "$(tokens)" = 1 ] || fail INSTALLED_FILES_CHANGED_RUN_RECOVER
        OLDV=$(cat "$ROOT/VERSION" 2>/dev/null)
        if [ "$OLDV" = "$BUILD" ];then
            check "$JAR" "$JAR_SHA" || fail INSTALLED_FILES_CHANGED_RUN_RECOVER
            echo UITUNE_P1A_ALREADY_INSTALLED;exit 0
        fi
        # Upgrade in place. lsd.sh already names the JAR, so only the JAR changes
        # and the install-time boot snapshot stays valid for recover. A rerun
        # after an interruption finds either the old or the new JAR.
        check "$JAR" "$(saved_sha)" || check "$JAR" "$JAR_SHA" || fail INSTALLED_FILES_CHANGED_RUN_RECOVER
        remount || fail APP_REMOUNT
        cp "$P/UITuning.jar" "$JAR.uitune-new" && chmod 644 "$JAR.uitune-new" || fail STAGE_JAR
        check "$JAR.uitune-new" "$JAR_SHA" || fail STAGE_JAR_HASH
        mv "$JAR.uitune-new" "$JAR" && check "$JAR" "$JAR_SHA" || fail COMMIT_JAR
        cp "$0" "$ROOT/control.sh.new" && chmod 755 "$ROOT/control.sh.new" && mv "$ROOT/control.sh.new" "$ROOT/control.sh" || fail SAVE_RECOVERY_TOOLS
        echo "$BUILD" > "$ROOT/VERSION.new" && mv "$ROOT/VERSION.new" "$ROOT/VERSION" && sync || fail VERSION_MARKER
        echo "UITUNE_P1A_UPGRADED_FROM=$OLDV"
        echo UITUNE_P1A_UPGRADED_REBOOT_REQUIRED
        exit 0
    fi
    absent "$ROOT" || fail RECOVERY_ROOT_EXISTS_PRESERVE_IT
    absent "$JAR" && [ "$(tokens)" = 0 ] || fail UITUNING_JAR_ALREADY_PRESENT
    # CarPlay Maps must own exactly one prepend line, before the J9 launch line.
    [ "$(awk "$AWKLIB"'prepend(){n++} END{print n+0}' "$LSD")" = 1 ] || fail CARPLAY_MAPS_BOOT_LINE_REQUIRED
    [ "$(awk "$AWKLIB"'launch(){n++} END{print n+0}' "$LSD")" = 1 ] || fail UNKNOWN_LAUNCH_LAYOUT
    awk "$AWKLIB"'launch(){l=NR} prepend(){p=NR} END{exit (!p || p>=l)}' "$LSD" || fail PREPEND_AFTER_LAUNCH
    remount || fail APP_REMOUNT
    mkdir -p "$ROOT/backup" || fail RECOVERY_ROOT
    cp "$0" "$ROOT/control.sh" && cp "$VERIFY" "$ROOT/verify" && chmod 755 "$ROOT/control.sh" "$ROOT/verify" || fail SAVE_RECOVERY_TOOLS
    VERIFY=$ROOT/verify
    cp -p "$LSD" "$ROOT/backup/boot" && "$VERIFY" "$LSD" > "$ROOT/backup/boot.sha256" || fail BACKUP_BOOT
    check "$ROOT/backup/boot" "$(cat "$ROOT/backup/boot.sha256")" || fail BACKUP_VERIFY
    echo "$BUILD" > "$ROOT/VERSION" && : > "$ROOT/BACKUPS_READY" || fail BACKUP_MARKERS
    state prepared || fail PREPARED_MARKER
    ROLLBACK=yes
    cp "$P/UITuning.jar" "$JAR.uitune-new" && chmod 644 "$JAR.uitune-new" || fail STAGE_JAR
    check "$JAR.uitune-new" "$JAR_SHA" || fail STAGE_JAR_HASH
    cp -p "$LSD" "$LSD.uitune-new" || fail STAGE_BOOT_MODE
    awk -v t="$TOKEN" "$AWKLIB"'prepend(){i=index($0,"/p:")+3;$0=substr($0,1,i-1) t ":" substr($0,i);n++}{print}END{if(n!=1)exit 1}' "$LSD" > "$ROOT/boot.new" || fail STAGE_BOOT
    cat "$ROOT/boot.new" > "$LSD.uitune-new" && /bin/ksh -n "$LSD.uitune-new" || fail BOOT_SYNTAX
    # JAR first, boot last: the HMI never names a JAR that is not there.
    mv "$JAR.uitune-new" "$JAR" && mv "$LSD.uitune-new" "$LSD" || fail COMMIT
    [ "$(tokens)" = 1 ] && check "$JAR" "$JAR_SHA" || fail COMMIT_VERIFY
    state installed || fail COMMIT_STATE
    ROLLBACK=no
    echo UITUNE_P1A_INSTALLED_REBOOT_REQUIRED
    exit 0
fi

# uninstall
[ "$(cat "$ROOT/STATE" 2>/dev/null)" = installed ] || fail NOT_INSTALLED_USE_RECOVER_FOR_INTERRUPTED_INSTALL
check "$ROOT/backup/boot" "$(cat "$ROOT/backup/boot.sha256")" || fail BACKUP_CORRUPT
# /mnt/app is read-only at boot: remount before the first write (P1a-1..5 uninstall failed here).
remount || fail APP_REMOUNT
awk -v t="$TOKEN:" "$AWKLIB"'index($0,t){if(!prepend() || ++n>1)exit 1;i=index($0,t);$0=substr($0,1,i-1) substr($0,i+length(t));if(index($0,t))exit 2}{print}END{if(n!=1)exit 3}' "$LSD" > "$ROOT/boot.remove" || fail BOOT_CHANGED_USE_RECOVER_AFTER_REVIEW
/bin/ksh -n "$ROOT/boot.remove" || fail REMOVE_BOOT_SYNTAX
cp -p "$LSD" "$LSD.uitune-new" && cat "$ROOT/boot.remove" > "$LSD.uitune-new" && mv "$LSD.uitune-new" "$LSD" || fail REMOVE_BOOT
rm -f "$JAR" || fail REMOVE_JAR
state removed || fail REMOVE_STATE
echo UITUNE_P1A_REMOVED_REBOOT_REQUIRED
