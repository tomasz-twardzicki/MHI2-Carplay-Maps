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

**Revision 4 adds a separate v1.2.0 adapter compatibility entry.**
A v1.2.0 user can update Toolbox only, then choose **CarPlay-Tuning → v1.2.0 adapter
compatibility: enable (full reboot)**. The existing core, layouts, JARs and guidance
remain unchanged. The adjacent remove action restores both original DIO launchers.
Both actions require a full reboot. Do not select Install / upgrade for this test.
Remove the companion and fully reboot before any later full upgrade. All 18 current
suite runtime files are unchanged from revision 3.

**Revision 3 adds Adapter cluster compatibility in CarPlay-Tuning, off by default.**
Enable it, then reconnect CarPlay to offer the cluster in the separate display
property response. Main-screen stream 110 remains separate from cluster stream 111;
the adapter still needs to carry the secondary stream. It does not add wireless
hardware or repair adapters that cannot relay cluster video. Disabling restores
the baseline property response and preserves ordinary wired cluster advertising.

In revision 3 only the two map cores changed; the other 16 native/JAR runtime files are unchanged.
Update Toolbox from the new card. Existing v1.5.4-e installations update the known
core in one Install / upgrade pass, preserving the original snapshot, settings and
turn-card choice; fully reboot afterwards. The option remains off unless selected.
The original v1.2.0 two-pass migration and the revision-2 recovery menus remain.

Passed: host behavior, fresh/repeat/restore/failure installation, Toolbox settings/readback,
both JAR linkage variants, native ELF/API/command checks, host rescue and exact-v1.2.0
upgrade checks for every published map layout, with/without native guidance and NAI.
Same-boot retries are blocked; interrupted upgrades resume from verified snapshots.
[VERIFICATION.json](VERIFICATION.json) pins the exact cases and results to this ZIP.
The new response passed host sanitizers and QNX ARM response/loader checks with
MU1427 firmware libc/socket and simulated CF/stock callbacks.
**Not run:** MU1427 factory J9 or shell in QNX emulation, or a car/adapter test. The rescue
autorun transport has not been exercised on an MU1427 unit. Treat this as a test
package until vehicle validation, rather than a vehicle-validated stable release.

[Checksums](SHA256SUMS.txt) · [Limits](KNOWN-ISSUES.md) · [Sources/credits](NOTICE.md).
