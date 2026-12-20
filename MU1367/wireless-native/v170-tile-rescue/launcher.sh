#!/bin/ksh
# SPDX-License-Identifier: GPL-3.0-or-later
# CarPlay Maps v1.7.0-e: tile rescue. Runs on MMX (from RCC through on -f mmx), from the SD that holds this package.
set -u
M=${CPMAP_TEST_ROOT:-}
REMOTE=no
MEDIA=${CPMAP_TEST_MEDIA:-/fs/sda0 /fs/sdb0}
if [ -z "$M" ] && [ ! -s /ifs/lsd.jxe ];then
 REMOTE=yes
 MEDIA="/net/mmx/fs/sda0 /net/mmx/fs/sdb0"
fi
P=""
for V in $MEDIA;do
 if [ -s "$V/Custom/carplay_mu1367_v170_rescue/rescue.sh" ];then P=$V/Custom/carplay_mu1367_v170_rescue;break;fi
done
if [ -z "$P" ];then echo RESCUE_SD_NOT_FOUND;exit 1;fi
if [ "$REMOTE" = yes ];then
 command -v on >/dev/null 2>&1 || { echo RESCUE_MISSING_on_RUN_FROM_MMX;exit 1; }
 P=${P#/net/mmx}
 exec on -f mmx /bin/ksh "$P/rescue.sh" "$P"
fi
exec /bin/ksh "$P/rescue.sh" "$P"
