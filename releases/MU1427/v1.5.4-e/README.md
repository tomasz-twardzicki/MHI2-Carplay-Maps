# MU1427 / 791 v1.5.4-e — pre-release

Complete MQB Toolbox package for K3342 MU1427, hardware 50/70, AID 791.
Read [START_HERE.md](START_HERE.md) before installation and prepare the separate
rescue card. **Upgrading from published MU1427 v1.2.0 is supported:** run Install /
upgrade, fully reboot, then run Install / upgrade again and reboot. The old runtime,
OEM originals and pairing data are preserved in an on-unit archive. Unknown test
add-ons, unrelated boot changes and damaged backups are refused before writes.

Based on the pinned wired v1.5.4 release. No v1.5.5 home-screen tiles, Android Auto,
native wireless receiver or MU1367 day/night experiments. Settings use **Toolbox**;
the MU1367 on-screen menu's widget templates are absent from MU1427.

The two map cores use MU1427's AES offset. Native guidance, lanes, arrival time,
audio/artwork, controls, mirroring, animation and stream settings are included.
The port also adapts lane-reply headers and the mirror renderer's library names.

**Revision 2 restores the missing log collector and explicit recovery entries:**

- **Collect diagnostics to SD**, directly in `carplay-maps-vc` and in `CarPlay-Diagnostics`.
  Output is `Log/cpmap-diag-PID-N/`; the unit files are read-only.
- **Restore saved OEM snapshot**, with backups and projection settings retained.
- **FULL ROLLBACK to OEM**, covering the current suite, v1.2.0 and interrupted upgrades,
  with projection settings moved to a separate archive on their persistent filesystem.
- **Recover interrupted installation**, including partial staging files left by power loss.

All 18 native/JAR runtime files are unchanged from the original v1.5.4-e. Update the
Toolbox from the rebuilt card to install its menu scripts. Repeating Install / upgrade
refreshes the saved recovery controller on an already installed v1.5.4-e.

Passed: host behavior, fresh/repeat/restore/failure installation, Toolbox settings/readback,
both JAR linkage variants, native ELF/API/command checks, host rescue and exact-v1.2.0
upgrade checks for every published map layout, with/without native guidance and NAI.
Same-boot retries are blocked; interrupted upgrades resume from verified snapshots.
[VERIFICATION.json](VERIFICATION.json) pins the exact cases and results to this ZIP.
**Not run:** MU1427 factory J9 or shell in QNX emulation, or a car test. The rescue
autorun transport has not been exercised on an MU1427 unit. Treat this as a test
package until vehicle validation, rather than a vehicle-validated stable release.

[Checksums](SHA256SUMS.txt) · [Limits](KNOWN-ISSUES.md) · [Sources/credits](NOTICE.md).
