# MU1427 handoff — 2026-12-16

Release line: **MU1427 / 791 v1.5.4-e**, Git branch **MU1427**, tag
`MU1427-v1.5.4-e`. Distribution, checksums and evidence live under
`releases/MU1427/v1.5.4-e/`; the build/installer/test sources are `MU1427/integration/`.
Release URL: https://github.com/tomasz-twardzicki/MHI2-Carplay-Maps/releases/tag/MU1427-v1.5.4-e

This is the wired v1.5.4 CarPlay port. The user explicitly excluded Android Auto.
No v1.5.5 home-screen tiles, native wireless or MU1367 day/night changes. Settings
use Toolbox: MU1367's view-template IDs do not exist on MU1427.

The latest previous MU1427 release is **v1.2.0**, whose original asset filename is
`CarPlay_Maps_VC_MU1427_Native_Guidance_v1.0.0.zip` and whose payload markers still
say 1.0.0. Its complete ZIP is pinned to SHA-256
`7cdebcf2ab7a37bbcb63d9fc4da58b645a9fac3aa9eee780e561ccdee45c9767`.

Upgrade: select Install / upgrade, fully reboot, select it again and fully reboot.
The first pass validates the old payloads and OEM originals, preserves the old
installation in `/mnt/app/carplay-mu1427-v120-upgrade/`, and restores OEM. A RAM
marker prevents same-boot continuation. The second pass installs the new suite.
The saved old controllers are never executed. Interrupted migrations and the new
suite have saved recovery plus a separate rescue card. New-suite removal restores
OEM and retains the old archive. Unknown test add-ons remain unsupported.

`VERIFICATION.json` pins the exact artifact and test outputs. Host checks include
the actual published v1.2.0 installers across all three map layouts, optional native
guidance/NAI, altered-file and damaged-backup refusals, reboot guards and interruption
recovery. Native payloads are byte-identical to the already checked local v1.5.4
port. No MU1427 factory J9/shell emulation or car test is claimed.

Private firmware, converted classes, old release download and host fixtures stay
outside Git, in `/private/tmp/mu1427-v154*` or `MHI2-unit-captures`. Do not add them.
Do not include the unrelated uncommitted MU1367 day/night work from the stable tree.
Use the explicit commit identity and LFS overrides documented in `MU1367/AGENTS.md`.

## Revision 2 — support menus and OEM rollback

The existing v1.5.4-e pre-release and tag are replaced with revision 2 at the user's
request. Package SHA-256:
`8de225a958fe4d494162cd11eb364ea0b1cc16467233ef8ebf5d1e9cbb083eec`.
The 18 native/JAR runtime files are byte-identical to the first published v1.5.4-e;
`repack.py` verifies that published ZIP before rebuilding its support layer.

Update Toolbox from the new card. Diagnostics are at Green menu → MQBCoding →
Customization → carplay-maps-vc → Collect diagnostics to SD, with output under
`Log/cpmap-diag-PID-N/`. `CarPlay-Recovery` exposes Restore saved OEM snapshot,
FULL ROLLBACK to OEM, and Recover interrupted installation. Restore keeps projection
settings; full rollback archives them on their persistent filesystem. Both preserve
OEM backups; rollback also covers v1.2.0 and interrupted migrations. Repeat Install /
upgrade refreshes the saved recovery controller of an original v1.5.4-e install.

Revision 2 passed 24 support cases through the generated menu wrappers, 17 host
behavior suites, 22 installer cases, 18 settings/readback cases, both JAR linkage
variants and all 26 exact-v1.2.0 upgrade cases. Native ELF/API evidence is reused
only after confirming all native payload hashes. No new QNX or car test is claimed.


## Revision 3 — opt-in adapter cluster compatibility

Replaces the assets and moves the same MU1427-v1.5.4-e tag at the user's request.
The setting is in CarPlay-Tuning as **Adapter cluster compatibility: on/off**,
with off as the default. Reconnect CarPlay after changing it. The canonical CRC
preference is `adapter-cluster.state` in the existing persistent `cpmap-ui` folder;
missing, malformed and symlinked records leave the option disabled.

Both map cores add `AirPlayReceiverServerPlatformCopyProperty` and reuse their
existing cluster descriptor builder. The main display objects stay intact;
existing type-111 descriptors are not duplicated. Ordinary wired `/info` behavior
is unchanged when disabled. This enables extra advertising, not a conversion of
110 into 111 or an adapter-side video relay.

The package keeps all 16 other native/JAR runtime files byte-identical to revision
2. Freshly rebuilt JAR entries were compared before retaining published ZIP bytes.
Known revision-1/2 cores upgrade in one Install / upgrade pass followed by a full
reboot, preserving the original snapshot, preferences and turn-card selection.
Unknown changes and damaged snapshots are refused. The published v1.2.0 two-pass
migration and the revision-2 recovery menus remain supported.

Validation: 72 ASan/UBSan host response/preference cases; 66 QNX ARM response cases
and 32 loader/argument checks over the actual cores with MU1427 firmware
libc/socket and CF/stock callback doubles; 53 menu/settings/update/recovery cases;
26 v1.2.0 upgrade cases; 17 host behavior suites, 22 installer cases, 20 preference
cases, both JAR linkage variants, 12 ELFs and 37 late-bound APIs. No physical
adapter/car test, factory J9 or full factory-shell execution is claimed.

Package SHA-256: `9abf9f144d3447b1ddd2e662bb5f2de607cc114e2a5986c0ec30a7955625c024`.
Private inputs/builds/receipts are in `/private/tmp/mu1427-v154e-r3/`. Public delivery
is `releases/MU1427/v1.5.4-e/`, with START_HERE, source companion, rescue card,
manifest, checksums and VERIFICATION.json. Pre-release status stays on; Latest
remains the stable MU1367 release. No MU1367 source/working-tree changes enter it.


## Revision 4 — independent v1.2.0 adapter companion

The same pre-release/tag now also supports a user staying on published MU1427
v1.2.0: update Toolbox only, then CarPlay-Tuning → v1.2.0 adapter compatibility:
enable/remove/status. Off by default. Enable/remove require a full unit reboot.
Do not choose full Install / upgrade for this path. All three original layouts,
cores, JARs, guidance, driver, boot and OEM backup files remain unchanged.

A small separate DSO precedes the unchanged legacy core. It gets that core's own
111 descriptor via AirPlayCopyServerInfo with a per-thread recursion guard and
appends it only to an eligible separate displays response. No fixed layout or new
transport implementation. The two DIO launcher copies are backed up and patched
atomically under /mnt/app/carplay-mu1427-v120-adapter. Removal restores exact original
launchers even if the add-on DSO is corrupt. Full upgrade is blocked until remove
and reboot; OEM rollback and rescue detach it before their legacy recovery.

All 18 current v1.5.4-e runtime binaries remain byte-identical to revision 3.
Build only the companion with build-legacy-adapter.py, then repack-legacy.py uses
the pinned revision-3 ZIP. Source rebuilds require --legacy-adapter-build too.
Private inputs/builds/receipts are /private/tmp/mu1427-v154e-r4.

Validation: 30 host ASan/UBSan cases using a core double; 30 QNX ARM cases over
all three actual published v1.2.0 core binaries, exact MU1427 libc/socket and
reference-counted CF/stock callback doubles. 157 host legacy menu/install checks
cover all layouts × guidance × NAI, unchanged baseline, idempotency, exact restore,
refusals, both launcher-commit failures, staging failure, interrupted prepared
state, later upgrade guards, full rollback and rescue. Current-suite host/support/
upgrade regressions and native export inventory are bound in VERIFICATION.json.
No physical adapter/car, full factory receiver, factory J9 or factory-shell test.

Main package SHA-256:
8c101a3cee4e3dbce19d995200baff9c16b4dd5a822d14cba77069a3ee3f2c1c.
Companion SHA-256:
f8a6f80864811209fc599265ba03899016a60b9f2862186c8240f68e2153ec0b.
