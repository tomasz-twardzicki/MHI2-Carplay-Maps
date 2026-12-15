# MU1367 UI-tuning rescue card: roll back P1a-3 without the screen

For a unit whose screen stays black after the startup logo following the
P1a-3 install. The card needs no screen and no green menu.

## What it does

`Swdlautorun.txt` in the card's root makes the unit start the card's software
update by itself. That update copies one harmless marker file, then runs the
card's final script, which:

1. Renames `Swdlautorun.txt` to `_Swdlautorun.txt`, so the card cannot start
   again after the reboot.
2. Removes the map tile (P1b) completely.
3. Removes the audio tile (P1a, any step) with the copy of its uninstall script
   saved on the unit. If that refuses, it uses the copy's recover instead, which
   restores the `lsd.sh` saved when P1a was first installed. If the UITuning
   entry is still in `lsd.sh` after that, it cuts out only that entry.
   CarPlay Maps' own entries stay.
4. Deletes `UITuning.jar` once `lsd.sh` no longer names it, and deletes the
   marker file.
5. Writes `Log/uitune-rescue.txt` to the card, with copies of `lsd.sh` before and
   after and the HMI patch's runtime status, if it exists.

CarPlay Maps and its add-ons are not touched. The unit ends up as it was before
the first UI-tuning install.

## Steps

1. Use a FAT32 SD card with nothing else on it, and copy the **contents** of the
   ZIP into its root. `metainfo2.txt` and `Swdlautorun.txt` must be in the root,
   not inside a folder.
2. Ignition on, with the unit running on its black screen. Insert the card into
   **SD slot 1**.
3. Wait **5 minutes**. The update runs on its own. The screen may stay black the
   whole time, and the unit may restart by itself.
4. If the screen is still black after 5 minutes, restart the unit by holding the
   power button for about 10 seconds. On the next start the HMI should come up
   without UI-tuning.
5. Take the card out and check that `Log/uitune-rescue.txt` ends with
   `UITUNE_RESCUE_RESULT=OK_REBOOT`, and that `Swdlautorun.txt` in the root is
   now `_Swdlautorun.txt`.

Send back the whole `Log` folder from the card: `uitune-rescue.txt`,
`uitune-rescue-lsd-before.sh`, `uitune-rescue-lsd-after.sh` and
`uitune-rescue-runtime.txt`, if it is there.

## If nothing happens

- `Log/uitune-rescue.txt` is missing and `Swdlautorun.txt` is not renamed: the
  update did not start or did not reach its final script. Report this; don't
  keep reinserting the card.
- The log ends with `UITUNE_RESCUE_RESULT=FAILED`: send the log. The card can
  run again after you rename `_Swdlautorun.txt` back to `Swdlautorun.txt`.
- Never leave `Swdlautorun.txt` on a card that stays in the car.
