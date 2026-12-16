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
