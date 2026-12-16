# MU1427 / 791 v1.5.4-e CarPlay pre-release

First-car-test package for exact K3342 MU1427. [Installation and recovery](START_HERE.md).
The immutable MU1367 v1.5.4 source and ZIP are the inputs; concurrent MU1367 day/night
and v1.5.5 home-screen work is excluded. No publication or vehicle validation is implied.

Revision 3 adds the default-off **Adapter cluster compatibility** setting in
CarPlay-Tuning. Its MU1427-specific core hook handles the separate display-property
response and preserves the main display. The extra stream is still requested by
the phone/adapter. Known revision-1/2 cores upgrade in one pass with a full reboot;
their OEM snapshots and card-mode selection stay intact. The persistent setting
uses the same private preference directory and rollback archival as other tuning.
Host sanitizer and QNX native results are separate from physical adapter/car tests.

Package revision 2 adds **Collect diagnostics to SD**, explicit **Restore saved OEM
snapshot**, **FULL ROLLBACK to OEM**, and interrupted-install recovery entries. The
repack starts from the published v1.5.4-e ZIP pinned to `30afe591…`; all 18 native/JAR
runtime files remain byte-identical. Full rollback also handles the old v1.2.0 stack
and archives active projection preferences on their original persistent filesystem.

```sh
python3 MU1427/integration/repack.py --base "$PUBLISHED_V154E_ZIP" --output "$PACKAGE"
```

Firmware adaptations:

- AirPlay AES session key at `0x1c0`, in both map-only and turn-card cores.
- Guidance, audio/artwork and navigation-active adapters rebuilt against MU1427 classes.
  The original five-argument CarPlay constructor and 3010002/3110002 property IDs remain.
- MU1427's lane-request handler shares source records without rebinding their header.
  Phone-owned replies get bounded independent copies with the requested record header.
  The source array, HUD replies and OEM output remain separate; regression checks cover all four records.
- The mirror renderer's two DT_NEEDED names use the unversioned EGL/GLES libraries in MU1427's IFS.
- The matched iAP2 driver retains its patched executable content; only the 20 non-loaded
  build-metadata bytes change back to MU1427's originals.
- A single snapshot transaction replaces the older layer stack. Published MU1427 v1.2.0
  has a pinned two-pass migration: preserve/restore, reboot, then install. Unknown old
  payloads and damaged OEM backups are refused before persistent writes.
- Settings use Toolbox and the native v1.5.4 CRC schemas. MU1367's view override is
  excluded because its widget template IDs are absent from MU1427's skins.
- No Android Auto hook, native wireless receiver, v1.5.5 tiles or MU1367 day/night tests.

## Revision 4: keep v1.2.0

The separate default-off v1.2.0 tuning entries install/remove a companion before
the unchanged legacy core. It gets the cluster descriptor from that core's /info
response, with a thread-local recursion guard. No fixed layout or new stream
implementation is introduced. Both DIO launcher copies are backed up and patched;
core/JAR/driver/boot/OEM backups are unchanged. Fully reboot after enable/remove.

The controller checks the complete published legacy baseline for all three core
variants, optional guidance/NAI and original backups. Removal can restore launchers
even if the companion library is damaged. Full upgrade is blocked while attached
and until reboot after detachment. Recovery/rescue and full rollback detach it.

To reproduce this revision while retaining every current runtime byte:

```sh
python3 MU1427/integration/build-legacy-adapter.py --toolchain "$QNX" --output "$LEGACY_BUILD"
python3 MU1427/integration/repack-legacy.py --base "$REVISION3_ZIP" \
  --legacy "$MU1427_V120_ZIP" --legacy-build "$LEGACY_BUILD" --output "$PACKAGE"
python3 MU1427/integration/test-legacy-native.py --legacy "$MU1427_V120_ZIP" \
  --legacy-build "$LEGACY_BUILD" --toolchain "$QNX" --boot-fixture "$QNX_BOOT" \
  --factory-airplay "$INPUTS/libairplay" --factory-libc "$FW_LIBC" \
  --factory-socket "$FW_SOCKET" --output "$LEGACY_NATIVE"
python3 MU1427/integration/test-legacy-install.py \
  --package "$PACKAGE/CarPlay_Maps_VC_MU1427_791_v1.5.4-e.zip" --base "$REVISION3_ZIP" \
  --legacy "$MU1427_V120_ZIP" --inputs "$INPUTS" --verifier "$HOST_SHA_VERIFIER" \
  --rescue "$RESCUE_ZIP" --output "$LEGACY_INSTALL"
```

The legacy QNX harness uses the actual published cores plus matching MU1427 libc
and socket libraries. CF and factory callbacks are reference-counted test doubles.
The host sanitizer harness uses a core double; neither is a physical adapter test.

## Build and check

Use Python 3.12+ with pyelftools, JDK 8, ASM 9.7, clang, the pinned QNX SDK headers
and the local `cpmap-qnx65-sdp` Docker image. Set the paths below to private inputs
outside the repository. `STOCK` must be converted from the exact JXE pinned in
`FACTORY.json`; the class hashes also gate conversion output. The supplied SWDL
package can be read with `MU1367/port/firmware.py`; do not mount or modify it.

```sh
python3 MU1427/integration/build.py --base "$BASE154" --published-runtime "$PUBLISHED_V154E_ZIP" --jxe "$JXE" \
  --stock-jar "$STOCK" --java-home "$JDK8" --asm-dir "$ASM" \
  --toolchain "$QNX" --output "$BUILD"
python3 MU1427/integration/package.py --base "$BASE154" --build "$BUILD" \
  --inputs "$INPUTS" --legacy "$MU1427_V120_ZIP" --legacy-adapter-build "$LEGACY_BUILD" --output "$PACKAGE"
python3 MU1427/integration/rescue.py --package "$PACKAGE" --output "$RESCUE"
python3 MU1427/integration/verify.py --package "$PACKAGE/CarPlay_Maps_VC_MU1427_791_v1.5.4-e.zip" \
  --build "$BUILD" --inputs "$INPUTS" --stock-jar "$STOCK" --java-home "$JDK8" \
  --asm-dir "$ASM" --verifier "$HOST_SHA_VERIFIER" --output "$HOST_RESULTS"
python3 MU1427/integration/check-native.py --firmware "$FW1427" \
  --package "$PACKAGE" --build "$BUILD" --output "$NATIVE_RESULTS"
python3 MU1427/integration/test-upgrade.py --legacy "$MU1427_V120_ZIP" \
  --package "$PACKAGE/CarPlay_Maps_VC_MU1427_791_v1.5.4-e.zip" \
  --inputs "$INPUTS" --verifier "$HOST_SHA_VERIFIER" --output "$UPGRADE_RESULTS"
python3 MU1427/integration/test-support.py --package "$PACKAGE/CarPlay_Maps_VC_MU1427_791_v1.5.4-e.zip" \
  --base "$PUBLISHED_V154E_ZIP" --legacy "$MU1427_V120_ZIP" --inputs "$INPUTS" \
  --verifier "$HOST_SHA_VERIFIER" --output "$SUPPORT_RESULTS"
```

`INPUTS` holds `lsd.jxe`, `driver`, `libairplay`, `boot`, `dio`, `gal`, `iap2.cfg`;
the complete original fingerprints for both hardware variants are in `FACTORY.json`.
The host SHA verifier implements the same file/hash CLI as `MU1367/port/verify.c`.
The host installer checks explicitly substitute it for the ARM executable.

`--native-reference` optionally reuses previously linked cores, only when freshly
compiled object bytes and the reference ELF hashes match `native-manifest.json`.
It is useful when the build VM is unavailable; it never substitutes a differently compiled core.

Host behavior, linkage, ELF/firmware checks, QNX execution and a car test are distinct
results. The release's `VERIFICATION.json` records which actually ran on that ZIP.
Keep OEM files, converted factory classes and test filesystem snapshots private.


Revision-3 adapter checks, in addition to the package suites:

```sh
python3 MU1427/integration/test-adapter.py --build "$BUILD" \
  --factory-airplay "$INPUTS/libairplay" --output "$ADAPTER_HOST"
python3 MU1427/integration/test-adapter-qnx.py --build "$BUILD" \
  --toolchain "$QNX" --boot-fixture "$QNX_BOOT" \
  --factory-airplay "$INPUTS/libairplay" --factory-libc "$FW_LIBC" \
  --factory-socket "$FW_SOCKET" --output "$ADAPTER_QNX"
```

The host suite covers 72 response/preference cases with ASan/UBSan. QNX runs
66 response/preference cases and 32 loader/argument cases over the actual cores,
using MU1427 firmware libc/socket. The minimal QNX fixture stores the preference
as a flat `/dev/shmem` file; directory/symlink/FIFO rejection is covered on the
host filesystem. Both use CF/stock callback doubles and do not test an adapter.
Unchanged JARs are reused from a pinned MU1427 revision-2 or revision-3 ZIP only after all
uncompressed entries match the fresh rebuild, so metadata timestamps do not
unnecessarily change installation identities.
