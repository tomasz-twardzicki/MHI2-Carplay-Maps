# v1.7.0-e tile rescue

For a unit where v1.7.0-e stops with one of these lines:

- INSTALL: `UITUNE_P1A_FAIL=INSTALLED_FILES_CHANGED_RUN_RECOVER` / `MEDIA_TILE_INSTALL_FAILED_CARPLAY_INSTALLED`
- RESTORE OEM: `UITUNE_P1A_FAIL=BOOT_CHANGED_USE_RECOVER_AFTER_REVIEW` / `MEDIA_TILE_REMOVAL_FAILED_RUN_RECOVER`

**Why it happens:** CarPlay Maps v1.5.5 was installed a second time while the home media tile was still installed.
That second install put back its own boot file, without the tile's entry, but the tile's record still says
"installed". INSTALL and RESTORE OEM both stop on that record, and no menu item could clear it.

**What the fix does:** first it copies the boot file and the saved snapshots to `Log/cpmap-v170/rescue-N/` on the SD,
and it checks in advance whether the wireless step will accept the boot file. Then it removes the tile's JAR, which
nothing loads any more, and marks the tile as removed. It does not change the boot file. It refuses to run, and
changes nothing, if a phone is connected, wireless CarPlay is installed, or a file is not the one it expects.

## Steps

1. Use the SD with the latest v1.7.0-e on it. Extract this ZIP to the root of that SD and allow it to overwrite files.
2. Switch the phones' Wi-Fi and Bluetooth off (or unplug them), then restart the unit.
3. Refresh the Toolbox from the SD (Green Menu: **Update toolbox**).
4. **CarPlay Maps VC > Recovery > FIX stuck home media tile**. Wait for the last line:
   - `RESCUE_MEDIA_TILE_RECORD_CLOSED`: fixed.
   - `RESCUE_NOTHING_TO_FIX`: this was not the problem. Send the logs.
   - `RESCUE_FAIL=...`: nothing was changed. Send the logs.
5. Restart the unit with the phones off. Then select **INSTALL / update everything** (or **RESTORE OEM**) and follow
   the `NEXT:` lines as usual.

Please send the whole `Log/cpmap-v170/` folder in any case. It holds no keys or passwords. If the fix printed
`RESCUE_WIRELESS_MERGE_NOW=FAIL_...`, CarPlay Maps v1.5.5 will still install, but the wireless step will stop again
with `GENERATE_k22`. The files in that folder show the reason.
