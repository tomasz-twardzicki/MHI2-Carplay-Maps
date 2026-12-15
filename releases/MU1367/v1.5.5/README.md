# MU1367 v1.5.5 — stable: CarPlay on the home screen

**Stable release** for **K4525 / P4521 MU1367 + AID 791**. Replaces v1.5.4 as the
recommended release.

[Complete Toolbox ZIP](https://github.com/tomasz-twardzicki/MHI2-Carplay-Maps/releases/download/MU1367-v1.5.5/CarPlay_Maps_VC_MU1367_791_v1.5.5.zip) ·
[Install/update/rollback](START_HERE.md) · [Release notes](RELEASE-NOTES.md) ·
[Reader recovery](READER-RECOVERY.md) · [Known issues](KNOWN-ISSUES.md) ·
[Checksums](SHA256SUMS.txt) · [Verification](VERIFICATION.json).

![MU1367 home screen with the CarPlay map and the CarPlay track](../../../assets/mu1367-home-screen-carplay.jpg)

- **CarPlay map on the home screen**, in the big navigation tile.
- **Tap the map tile** or its header to open CarPlay instead of the OEM navigation.
- **Hold the map tile for about a second and let go** to switch it between the CarPlay and
  the OEM map. The choice is kept after a reboot.
- **CarPlay in the media tile:** title, artist, cover and controls.
- Everything else is v1.5.4, byte for byte. **Android Auto** is included but **not yet
  fully tested**.

The tiles, the tap and the hold were confirmed in a car with the v1.5.5-e2 test build, which
has the same payloads. From v1.5.4 the update is a single pass; from older releases:
install → full reboot → install again. The final message is
`MU1367_RELEASE_1_5_5_INSTALLED_FULL_REBOOT_REQUIRED`.

**If the screen stays black after a reboot**, use the
[rescue SD card](https://github.com/tomasz-twardzicki/MHI2-Carplay-Maps/releases/download/MU1367-v1.5.5/MU1367_UI-tuning_rescue_p1a-3-rollback.zip).
It removes both tiles without the screen and leaves CarPlay Maps installed
([how to use it](../../../MU1367/ui-tune/rescue/p1a-3-rollback/README.md)). Source of the tiles and
the card: [MU1367/ui-tune](../../../MU1367/ui-tune/README.md).

**Known issue:** on the latest iOS releases the CarPlay map may not follow the car's
day/night mode; a fix is in progress. **Native wireless CarPlay** is not included; it is
being actively worked on and will follow in the near future. Units with a v1.6.x wireless
layer must remove it first (see [START_HERE.md](START_HERE.md)).
