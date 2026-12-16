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

Passed: host behavior, fresh/repeat/restore/failure installation, Toolbox settings/readback,
both JAR linkage variants, native ELF/API/command checks, host rescue and exact-v1.2.0
upgrade checks for every published map layout, with/without native guidance and NAI.
Same-boot retries are blocked; interrupted upgrades resume from verified snapshots.
[VERIFICATION.json](VERIFICATION.json) pins the exact cases and results to this ZIP.
**Not run:** MU1427 factory J9 or shell in QNX emulation, or a car test. The rescue
autorun transport has not been exercised on an MU1427 unit. Treat this as a test
package until vehicle validation, rather than a vehicle-validated stable release.

[Checksums](SHA256SUMS.txt) · [Limits](KNOWN-ISSUES.md) · [Sources/credits](NOTICE.md).
