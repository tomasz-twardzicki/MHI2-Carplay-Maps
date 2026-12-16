# MU1427 / AID 791 — v1.5.4-e pre-release

For **MHI2_ER_VWG11_K3342_MU1427**, MMX hardware 50 or 70, and **AID 791 / 12.3 inch**.
The installer checks the complete factory HMI, launch script, DIO manager, iAP2 driver
and iAP2 configuration by SHA-256. AID 790 and other firmware are unsupported.

This is the first MU1427 port of v1.5.4. It has **not been tested in a car**.
It includes the CarPlay cluster map, steering-wheel controls, native route guidance,
lanes, street names, arrival time using the OEM setting, audio text, compressed artwork,
projection settings through Toolbox, startup animation and the Toolbox stream test.
It contains no v1.5.5 home-screen tiles and no native wireless receiver.
Android Auto is outside this build: the v1.5.4 hook uses MU1367-specific offsets.

## Keep v1.2.0 and test only adapter compatibility

**You do not need to upgrade to v1.5.4-e for this test.** This card has a separate,
default-off companion for the exact published **MU1427 v1.2.0** installation.

1. Extract this card and **update the Toolbox only**. Disconnect the phone/adapter.
2. Open **MQBCoding → Customization → carplay-maps-vc → CarPlay-Tuning**.
3. Choose **v1.2.0 adapter compatibility: enable (full reboot)**.
4. Fully reboot the unit, then reconnect the phone/adapter.
5. To undo, select **v1.2.0 adapter compatibility: remove (full reboot)** and reboot.
   The adjacent status entry reports the saved state and a pending reboot.

For this path, use the entries explicitly labelled **v1.2.0**. Do not select
**Install / upgrade CarPlay v1.5.4-e** or the ordinary **Adapter cluster compatibility**
setting; those belong to the full v1.5.4-e suite.

The companion preserves the existing core, all three map layouts, JARs, guidance,
driver, boot script and OEM backups. It changes only the two DIO launcher copies,
with exact originals saved under `/mnt/app/carplay-mu1427-v120-adapter/`, and adds
its own small library. Removing it restores both original launchers. It checks the
complete known legacy baseline and refuses unknown modifications or damaged backups.
If interrupted, choose the legacy **remove** action before retrying. Keep its saved
backup directory. Full OEM rollback and the rescue controller also detach it.

Before a later full upgrade, **remove this companion and fully reboot first**.
Its saved backup directory can remain. No physical adapter/car compatibility is
claimed: the adapter must still request and carry stream 111. Existing stream 110
handling is unchanged. Collect diagnostics before rebooting when reporting a test.

## Before installing

1. Prepare the separate **MU1427 v1.5.4-e rescue SD card** before the first installation.
   Keep it separate from the installation card. A failed HMI patch can leave the screen blank.
2. Disconnect the phone and any CarPlay adapter.
3. **Published MU1427 v1.2.0 is supported automatically.** Keep its runtime and OEM
   backups intact and use the same Install / upgrade action below. The package's old
   filename is `CarPlay_Maps_VC_MU1427_Native_Guidance_v1.0.0.zip`; its embedded version
   is 1.0.0 even though the release tag is `MU1427-v1.2.0`.
4. Other test audio/artwork adapters, unknown core builds or unrelated boot-script
   changes must be removed with their own controller and a reboot first. A refusal
   preserves the existing files. Never delete backups to get past a refusal.

## Upgrade from MU1427 v1.2.0

Use the published v1.2.0 installation as it is; do not manually uninstall it.
The three published map layouts (default, wide card and map only), video-only
and full native-guidance installations, and the optional MU1427 NavActiveIgnore
adapter are supported.

1. Extract the new card and update the Toolbox, then disconnect the phone.
2. Select **Install / upgrade CarPlay v1.5.4-e (full reboot)**. The first pass checks
   the exact old payloads and OEM backups, restores verified OEM files and preserves
   the old installation under `/mnt/app/carplay-mu1427-v120-upgrade/`.
3. At `MU1427_UPGRADE_V1_2_0_REBOOT_THEN_INSTALL_AGAIN`, **fully reboot**. Running the
   action again in the same boot will keep asking for that reboot.
4. Select the same **Install / upgrade** action again. This installs the new suite.
   Fully reboot once more at `MU1427_RELEASE_1_5_4_E_INSTALLED_FULL_REBOOT_REQUIRED`.

No saved legacy script is executed. All old backups and runtime files are archived,
including pairing data; nothing from that private archive is exported or published.
The old core/layout is preserved in that archive; the new package starts with its
documented defaults. Removal of the new suite returns to OEM, leaving the old archive.
If the first pass is interrupted, rerun Install / upgrade or use the rescue card;
the saved upgrade controller is `/mnt/app/carplay-mu1427-v120-upgrade/control.sh`.

## Install

1. Extract the **contents** of `CarPlay_Maps_VC_MU1427_791_v1.5.4-e.zip` to the root of
   a FAT32 SD card. This is a complete MQB Toolbox card.
2. Install/update the Toolbox from that card using the ordinary Toolbox procedure.
3. In the green menu open **CarPlay Maps VC → Install / upgrade CarPlay v1.5.4-e (full reboot)**.
4. Wait for `MU1427_RELEASE_1_5_4_E_INSTALLED_FULL_REBOOT_REQUIRED`.
5. Perform a full reboot, then connect the iPhone by USB.

The map uses the v1.5.4 default **40 fps / IDR 5**. The earlier MU1427 port was
vehicle-tested at 30 fps; use the Toolbox stream choice or stream test
to select 30 if 40 stutters. Stream changes apply after disconnecting and reconnecting
the phone. The stream test accepts 20–40 fps and IDR intervals 5–15; **Stream test: off**
returns to the MU setting. Startup animation defaults to once per boot.

Projection settings are in the Toolbox menu. Choose CarPlay map, full CarPlay mirror
or the OEM map, then the desired information, frame rate, card layout and animation.
The MU1367 on-screen menu is excluded: MU1427's page uses different templates.
The initial display is map only; native VW maneuver and lane guidance remain available.
**Phone turn card: on/off** switches both the map core and its matching helpers;
fully reboot after switching. Layout preferences apply to the phone turn-card mode.

To show the arrival clock on the cluster, choose arrival time in the OEM navigation
settings. Until the unit clock becomes valid, the adapter shows remaining travel time.

## Restore or recover

The root **carplay-maps-vc** menu and its **CarPlay-Recovery** submenu contain all
three actions. Prepare the separate rescue card before using a new HMI package.

- **Restore saved OEM snapshot (full reboot):** restores the installation's OEM
  snapshot and removes the suite. Projection settings and all backups are retained.
- **FULL ROLLBACK to OEM (full reboot):** returns the unit entirely to OEM, including
  a published v1.2.0 installation or an interrupted upgrade. Projection settings are
  moved aside to `cpmap-ui-rollback-N` on the same persistent filesystem. All snapshots
  and retained runtime files stay on the unit; nothing is erased to reset the settings.
- **Recover interrupted installation (full reboot):** resumes verified recovery
  after a partial write or power loss, including known leftover staging files.

Fully reboot after any of these actions. Snapshot recovery validates every saved OEM
file before restoring any. It restores the HMI launch script, DIO manager, driver
and configuration, removes the project HMI JARs, and archives residual runtime files.

Without the SD card, from an MMX shell:

```sh
/bin/ksh /mnt/app/carplay-mu1427-v154/control.sh recover
```

If the HMI is blank, use the separate rescue card following its `START_HERE.md`.
Never erase `/mnt/app/carplay-mu1427-v154`: it contains the verified OEM snapshot.

## Collect CarPlay logs

**Green menu → MQBCoding → Customization → carplay-maps-vc → Collect diagnostics to SD**.
The same action is also under **CarPlay-Diagnostics**.

Keep the package SD inserted. The collector reports its output folder under
`Log/cpmap-diag-PID-N/`. It reads unit logs, guidance/audio status, settings and recovery
markers, and writes only to SD. Raw video/mailbox data, pictures, pairing keys and
OEM backups are excluded. Missing logs and optional diagnostic tools are tolerated.
Collect logs before rebooting if reporting a runtime problem.

This is package revision **4** of v1.5.4-e. Update the Toolbox from this revised card
to refresh the menu scripts. Repeating Install / upgrade on an already installed
v1.5.4-e refreshes its saved recovery controller. Revision 4 retains every current-suite
runtime binary from revision 3 and adds the separate legacy companion.

## Verification limits

Read `VERIFICATION.json` delivered next to the ZIP for the checks actually completed.
Host linkage/behavior checks do not prove on-screen behavior. A factory Java VM run
and a car test are separate checks. No car validation is claimed for this package.

Baseline CarPlay Maps VC: omonob (QCDWJ). MU1427 port: tomasz-twardzicki.
Protocol and maneuver work retains LuKa's GPL-3.0-or-later attribution.


## Revision 3: wireless-adapter cluster compatibility

This replaces the assets under the existing MU1427-v1.5.4-e tag. Update the Toolbox
from this card, then select Install / upgrade and fully reboot. An existing,
unchanged revision-1/2 installation updates its two map-core variants in one pass;
the OEM snapshot, saved settings and phone-turn-card choice are retained. The
published v1.2.0 installation still uses the two-pass/full-reboot upgrade above.

Green menu → MQBCoding → Customization → carplay-maps-vc → **CarPlay-Tuning**:

- **Adapter cluster compatibility: on (reconnect)** enables the extra display
  response. Disconnect and reconnect CarPlay after selecting it.
- **Adapter cluster compatibility: off (default; reconnect)** restores the baseline
  response. The default on a fresh install is off. Ordinary wired cluster-map
  advertising remains available when this option is off.

The setting is persistent and independent of the phone turn card, map layout,
frame rate and native wireless features. It offers the cluster display even when
an adapter does not announce altScreen. The peer must then request stream 111
and forward valid cluster video; stream 110 continues to serve the main screen.
This does not make an Android AI box or other incompatible adapter relay a second
stream. If the main screen changes proportions or the session drops, disable the
option and reconnect. No adapter or vehicle compatibility is claimed from the
local tests. Collect diagnostics to SD for comparison when testing an adapter.

Restore saved OEM snapshot keeps preferences. FULL ROLLBACK to OEM archives the
preferences, including this option. Default-off status can be read with the
existing saved-settings/status action in CarPlay-Tuning.


## Revision 4 validation scope

The separate legacy companion passed host ASan/UBSan tests and QNX ARM execution
with each actual, unchanged published v1.2.0 core, matching MU1427 libc/socket,
and simulated reference-counted CF and stock property callbacks. Local tests check
main-display preservation, each cluster safe area, recursion, errors and ownership.
Installer tests use the published legacy installers in private host fixtures. These
checks do not execute the full factory receiver or prove adapter video forwarding.
