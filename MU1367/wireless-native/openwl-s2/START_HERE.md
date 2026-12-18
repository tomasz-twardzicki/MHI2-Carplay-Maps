# Wireless CarPlay test for MU1367, stage 3 (openwl-s3-r4)

For MU1367 (K4525 or P4521) with CarPlay Maps installed and profile **791**. The installer refuses anything else.

Already seen working over Wi-Fi in one car: the main CarPlay screen, touch, sound, microphone, song title, artist and cover in the cluster and on the home screen tile, and turn guidance in the cluster.

**Changed since openwl-s3-r3:** the part of the receiver that passes your touches to the phone now runs ahead of the rest of the unit's software, as the receiver intends. In r3 it waited behind it, for up to 2.6 seconds at a time, which made the CarPlay screen react late now and then. Nothing else changed. Not yet tried in a car.

Install it only if you accept that the unit may need several restarts.

## How it protects you

- Before it changes a file, it saves the original. UNINSTALL puts the originals back. If an install step fails, it undoes the changes by itself.
- The first starts are **one-time trials**. If the screen or Bluetooth misbehaves, restart the unit and the next start leaves the new parts out.
- After KEEP it runs at every start. If the screen then stays black, **restart the unit up to three times, each time within 3 minutes**. The start after that leaves the new parts out, and you can use the menu again. No computer or SSH is needed.

"Restart" always means: hold the power knob for about 10 seconds until the unit restarts.

## Coming from an earlier openwl version (s2-r2, s2-r3, s3-r1, s3-r2 or s3-r3)

1. Switch the phones off, run **UNINSTALL** and restart.
2. Then start at INSTALL below.

UNINSTALL also deletes the pairing, so the phone has to be paired again. The first connection must be started on the phone. After that the car should connect by itself.

## Prepare

1. Use an SD card that already holds the MQB Toolbox. Copy the contents of this ZIP onto its root and keep the folders.
2. Insert the card, open the Green Menu and run **Update toolbox**. Close and reopen the Green Menu.
3. Open **Customization > OpenWL-Wireless-Test**. Leave the card inserted during the whole test.
4. Park, use a healthy battery or a power supply, unplug all phones and switch their Bluetooth off.

While this is installed, do not install, change or remove CarPlay Maps, its profile or UI tuning. Uninstall this first.

## Test

Continue only when a button's output ends with `=OK`.

1. **INSTALL**, then restart. An older wireless CarPlay is off from now until you uninstall. The cable still works.
2. Look at the screen, radio, media and Bluetooth menu. They must be normal. Then run **CHECK**.
3. Switch the car's hotspot on and run **RADIO TEST** while parked. It reads the Wi-Fi status six times. A similar command once reset the Wi-Fi/Bluetooth chip on an MU1367. If it ends with `FAIL`, **stop here**: restart, run LOGS and UNINSTALL, and report it.
4. **ARM**, then restart. Wireless CarPlay runs for this one start.
5. On the phone, remove the car under Settings > General > CarPlay and under Bluetooth. Switch Bluetooth on, pair with the car and accept CarPlay. Try picture, touch, music, a call and Siri first.
6. Then try the new parts. The map must be switched on in the CarPlay Maps menu, as for the cable.
   - Start a route in Apple Maps: map and turn arrows in the cluster
   - Play music: title, artist and cover, also after skipping a few songs
   - Home screen: the audio tile shows the song, and a tap on it opens CarPlay. A swipe to the previous song first restarts the current one, as on the phone.
   - If the sound drops out: note the time, then repeat a drive with the Bluetooth of every other phone that knows this car switched off
   - Switch the map off and on in the menu, and lock and unlock the phone
   - Watch whether the main picture or the sound is less smooth than before
7. Run **LOGS** before the next restart, whatever the result.
8. For another try, run ARM and restart again. If a trial start works well, run **KEEP** during that start.

After KEEP, three starts in a row shorter than 3 minutes also switch it off, for example very short trips. Status then says so. Run ARM to start again.

## What to test after KEEP

- 10 cold starts, each reconnecting without touching the phone
- 10 reconnects after walking away
- 5 times 45 seconds in reverse or a car menu, then back to CarPlay with picture and sound
- calls in both directions, Siri, music with navigation prompts
- plugging in the cable during wireless CarPlay, then unplugging it; the map must come back both times
- cable CarPlay alone: map, turn arrows, song and cover as before

A black screen of about 11 seconds after unplugging the cable is known. Uninstall if wireless is unreliable, or if cable CarPlay, Bluetooth or the screen is worse than before.

## Remove it

1. Phones off and unplugged. Run **UNINSTALL**, then restart.
2. If it says `FAIL`, restart with the phones off and run **RECOVER**.
3. Remove the car on the phone.

Some things can remain: the empty folder `/mnt/app/carplay-mu1367-wireless-media`, a "Wireless CarPlay" entry in the car's CarPlay device list, and the car's hotspot setting if it was switched on. The menu page also stays and does nothing by itself.

| Message | Meaning |
|---|---|
| `UNSUPPORTED_BLUETOOTH_BASE` | Another wireless or Bluetooth change is installed. Nothing was changed. |
| `MU1367_PROFILE_REQUIRED` | The unit does not use profile 791. Nothing was changed. |
| `UNSUPPORTED_UI_TUNING_VERSION` | Another version of UI tuning is installed than the one this package was built for. Nothing was changed. |
| `DISCONNECT_PHONES_AND_REBOOT_FIRST` | Unplug phones, switch their Bluetooth off and restart. |
| `RADIO_RESET` or `RADIO_NO_REPLY` | The Wi-Fi/Bluetooth chip restarted or did not answer. |
| `RADIO_UNEXPECTED_REPLY` or `RADIO_UNSUPPORTED_SECURITY` | The chip answered, but the new receiver cannot use the answer. Report it. |
| `UNKNOWN_CHANGED_TARGET_PRESERVED` | Another package changed the same files. The new parts are switched off. Report it before doing anything else. |

## Report

Send the folder `Log/openwl-s2` from the card **only to the person who gave you this package**. It leaves out the hotspot password, pairing keys, identity files, song titles, covers and the route, but it can contain device names or addresses.

## With SSH

The `RUN_*.sh` files in the card's root do the same as the buttons, for example `ksh /fs/sda0/RUN_STATUS.sh`. Without the card: `ksh /mnt/app/carplay-mu1367-openwl-s2/actions.sh uninstall`.

## Source

GPL-3.0-or-later. Based on github.com/chrzanowy/mhi2-wireless-carplay, commit 27a9c6a. The guidance and song readers and the cover decoder are the unchanged files from CarPlay Maps v1.6.8-e-test5-r3. The home tile part is built from UI tuning's `NowPlayingTile.java`, which is included. The license, the patch and the build script are in `Custom/carplay_mu1367_openwl/source`.
