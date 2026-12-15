#!/bin/ksh
# SPDX-License-Identifier: GPL-3.0-or-later
# UI-tuning rescue card. Swdlautorun.txt starts this software update without the
# screen; its FinalScript runs here (RCC) and does the rollback on MMX.
echo "[uitune-rescue] FinalScript for HW ${1} on medium ${2}"

VOLUME="${2}"
if [ -z "$VOLUME" ]; then
    if [ -d /net/mmx/fs/sda0 ] && [ -d /net/mmx/fs/sda0/UITuneRescue ]; then
        VOLUME=/net/mmx/fs/sda0
    elif [ -d /net/mmx/fs/sdb0 ] && [ -d /net/mmx/fs/sdb0/UITuneRescue ]; then
        VOLUME=/net/mmx/fs/sdb0
    else
        echo "[uitune-rescue] card not found"
        touch /tmp/SWDLScript.Result
        exit 0
    fi
fi

on -f mmx /bin/mount -uw $VOLUME
# Disarm the autostart first, so the card cannot start the update again after the reboot.
on -f mmx /bin/mv $VOLUME/Swdlautorun.txt $VOLUME/_Swdlautorun.txt
on -f mmx /bin/mkdir -p $VOLUME/Log
on -f mmx /bin/ksh $VOLUME/UITuneRescue/final/rescue.sh $VOLUME > $VOLUME/Log/uitune-rescue.txt 2>&1
on -f mmx /bin/sync
on -f mmx /bin/mount -ur $VOLUME

echo "[uitune-rescue] done"
touch /tmp/SWDLScript.Result
