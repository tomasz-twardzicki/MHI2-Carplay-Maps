# CarPlay Maps v1.7.3 for MU1367 / AID 791 — install everything with one action

**Stable release.** For MU1367 K4525 or P4521 with the 12.3 inch AID (791). It installs CarPlay Maps v1.5.5 (CarPlay on
the AID, turn guidance, song info and cover, home-screen tiles, Android Auto) and native **wireless CarPlay** (the open
receiver, GPL-3.0). Tested in cars on K4525; P4521 is untested with wireless.

## It installs over

- **Stock (OEM)** units and any CarPlay Maps **v1.3.0 to v1.5.5** release: the v1.5.5 installer handles them, as before.
- **v1.6.x native wireless** (v1.6.1, v1.6.3-e, v1.6.6-e, v1.6.7-e, with the 790 or 791 profile): first that
  wireless layer is taken off with the v1.6.7-e removal included on this card, back to v1.5.4, then v1.5.5 is installed.
- **v1.7.2-e**, **v1.7.1-e**, **v1.7.0-e** and earlier wireless test builds of the open receiver (openwl s2/s3, local builds
  on top of v1.7.1-e or v1.7.2-e): that wireless layer is removed first, from its own snapshot. The phone pairing is kept, so the phone reconnects without pairing again.
- **v1.6.8-e test builds** (test1 to test5-r3): their health layer is taken off first by the controller it saved on
  the unit (one restart), then the v1.6.x wireless layer under it as above.

It refuses unknown or changed files (including a changed saved controller), and a unit with a phone connected.
AID 790 is not supported by v1.7.3.

While wireless CarPlay is installed, its layer also replaces the part of CarPlay Maps that sends the map to the
cluster (steadier map timing), the CarPlay core (cable keyframes and priority) and the program that switches the cluster
between VW's map and CarPlay's. All three are also used on cable. Removing the
wireless layer puts the originals back.

## Update from v1.7.2-e, v1.7.1-e or v1.7.0-e

Follow *Install* below with this card. It takes three INSTALL runs and two restarts:

1. INSTALL takes the old wireless layer off and keeps the phone pairing. Restart with the phones off.
2. INSTALL installs the new one. Restart.
3. INSTALL reports `V173_COMPLETE`. The phone reconnects without pairing again.

If the old card still asks for a restart, do that first. If you made `/mnt/persist/wlcp/airplayd-tune.conf` by hand, it is
kept and still wins over the new settings: delete it to use them (INSTALL says so at the end).
The update also switches the *reconnect fix after restart* on (see *New switches*).

## Install

1. Extract the whole ZIP to the root of a FAT32 SD card that holds nothing else. Put it in the unit.
2. Switch the phones' Wi-Fi and Bluetooth off (or unplug them), park, and restart the unit (hold the power knob
   about 10 seconds).
3. Refresh the Toolbox menus and scripts from this SD (Green Menu: **Update toolbox**, or on MMX
   `/bin/ksh /fs/sda0/Toolbox/final/install_scripts.sh /fs/sda0`). Under **MQB Coding > Customization > CarPlay Maps VC**
   the first line must read **MU1367 / 791 v1.7.3**.
4. Select **INSTALL / update everything**. Wait for the last line. **Do not restart while it runs.**
5. Each run does the next step. When it ends with `V173_RESTART_REQUIRED=...`, restart the unit and select INSTALL
   again. Follow the `NEXT:` line every time.
6. It is finished at **`V173_COMPLETE`**.

What the runs do, in order (steps that do not apply are skipped):

| Step | Restart after it |
| --- | --- |
| Remove an earlier wireless build (v1.7.2-e, v1.7.1-e, v1.7.0-e, openwl s2/s3), phone pairing kept | yes |
| Take the v1.6.x wireless layer off (one run per saved layer) | yes, each |
| Install CarPlay Maps v1.5.5 (two runs from v1.5.3 or older) | yes |
| Install wireless CarPlay. It is on from the next start | yes |
| Select INSTALL once more: it reports `V173_COMPLETE` | no |

There is no check start, trial start or KEEP step any more. Wireless CarPlay starts every time once it is installed.

Switch the car's Wi-Fi hotspot on. Pair the phone with the car over Bluetooth as usual. The first wireless connection
may have to be started on the phone (Settings > General > CarPlay). After an upgrade from v1.7.0-e or later the phone that was
already paired reconnects by itself.

During a wireless session the car drops the phone's Bluetooth audio and calls link, so Bluetooth does not share the
2.4 GHz radio with the hotspot. Calls and music go through CarPlay. Not yet tried in a car: whether the phone's
Bluetooth audio comes back by itself after the wireless session ends.

The CarPlay screen shows the unit's own Volkswagen icon and name. The CarPlay dock is on the right on right-hand drive
cars (the side CarPlay Maps detected). Steering-wheel zoom works on the cluster map over wireless too.

After the ignition is switched off, the cluster goes back to VW's map at once. After it is switched on, CarPlay's map comes
back after 15 seconds at the earliest. This is intended: the cluster restarts with the ignition and can hang if the picture
changes meanwhile.

After you unplug the cable, wireless CarPlay comes back after about 25 seconds. It waits on purpose: the unit cannot confirm
itself to the phone right after the cable comes out.

## New switches

Under **Wireless**:

- **Car GPS for the phone ON / OFF**: over wireless the phone gets the car's position, as it does on cable. On after an
  install. It takes effect at the next CarPlay connection, and an update keeps your choice.
- **Reconnect fix after restart ON / OFF**: after a restart of the unit the hotspot confirms the phone's old address, so the
  first connection does not drop. On after an install. It takes effect at the next restart. An update switches it on again.

## If something goes wrong

- **The position in the map app is wrong or jumps over wireless:** select **Car GPS for the phone OFF** and reconnect. The
  phone then uses its own GPS, as before.
- **Wireless CarPlay misbehaves:** select **Wireless > Save wireless logs**, then **Remove wireless CarPlay, keep
  v1.5.5** and restart. INSTALL puts it back.
- **The screen stays black or the menus do not open:** there is no automatic fall-back any more. Restart once; if it
  stays black, take the wireless layer off over SSH (see Remove below), or use the GEM restore paths from this SD.
- **Bluetooth crash:** if the Bluetooth stack restarts while wireless runs, that start continues on the factory
  Bluetooth stack (the receiver's own crash guard); the next start tries wireless again.
- **Home tiles black screen:** the v1.5.5 rescue card `MU1367_UI-tuning_rescue_p1a-3-rollback.zip` (attached to
  v1.5.5) still applies.
- An action that fails stops with `V173_FAIL=...` and changes nothing more. Every step's lines are also in
  `Log/cpmap-v173/` on the SD; the wireless logs are in `Log/openwl-s2/`.

## Remove

All on this SD, phones off, repeat after each restart until it says that nothing is left to do:

- **Wireless > Remove wireless CarPlay, keep v1.5.5**: only the wireless layer. Its saved originals come back,
  including the boot files, the Bluetooth start and the receiver settings, and its pairing records are deleted.
- **Recovery > Remove latest update only**: wireless first, then the v1.5.5 release update as in v1.5.5.
- **Recovery > RESTORE OEM**: wireless first, then the complete OEM restore of v1.5.5 (on a v1.6.x unit: the
  complete OEM restore of v1.6.7-e). All snapshots are kept.

Without the SD, the wireless layer can be switched off for good over SSH:
`/bin/ksh /mnt/app/carplay-mu1367-openwl-s2/actions.sh uninstall /mnt/app/carplay-mu1367-openwl-s2`, then restart.

## Logs and privacy

`Log/cpmap-v173/` and `Log/openwl-s2/` hold installer output and receiver logs. They contain no pairing keys and no
hotspot password, but they can contain the phone's name, song titles and route text: look before you share them.
The car's position is never logged, only how many positions were sent.
