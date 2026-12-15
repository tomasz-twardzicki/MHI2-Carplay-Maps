#!/bin/ksh
# SPDX-License-Identifier: GPL-3.0-or-later
# One map-tile run, started by the UI-tuning HMI patch (MapTile) while CarPlay
# is connected. cptile exits 3 at once off the home screen and 7 when the
# cluster stream is idle; the log of the last run that got further is kept in /ramdisk/uitune-map.last.log.
D=/mnt/app/ui-tuning/02-map-tile
export LD_LIBRARY_PATH=/lib:/usr/lib:/mnt/app/root/lib-target:/eso/lib:/mnt/app/usr/lib:/mnt/app/armle/lib:/mnt/app/armle/lib/dll:/mnt/app/armle/usr/lib
"$D/cptile" show 0 annexb0 > /ramdisk/uitune-map.run.log 2>&1 &
P=$!
echo $P > /ramdisk/uitune-map.pid # holding the tile ends this run with SIGTERM
wait $P
RC=$?
rm -f /ramdisk/uitune-map.pid
[ $RC -eq 3 ] || [ $RC -eq 7 ] || { echo "rc=$RC" >> /ramdisk/uitune-map.run.log; cp /ramdisk/uitune-map.run.log /ramdisk/uitune-map.last.log; }
# A crash after the map was on screen (proto 2 crashed on exit) still counts as a run, not a setup failure.
[ $RC -gt 128 ] && grep -q 'context 96' /ramdisk/uitune-map.run.log && RC=0
exit $RC
