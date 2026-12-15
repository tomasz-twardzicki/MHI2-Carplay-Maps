# Source, builds and validation

## v1.5.5 (home-screen tiles)

Based on tag `MU1367-v1.5.4` (test builds: v1.5.5-e, v1.5.5-e2). It does not rebuild CarPlay
Maps: `package-v155.py` starts from the published v1.5.4 ZIP (SHA-256 pinned) and adds
`Custom/ui_tuning` (UI-Tune media tile + map tile), two install steps, tile removal before
uninstall / restore-oem and the v1.5.3-d1 legacy identities (`tools/legacy-revisions.json`,
revision `release-v1.5.3-d1`). It asserts that the shared `package.legacy_case` renderer and
`write_payload_checks` reproduce v1.5.4's files before changing them.

`UITuning.jar` is built in the MHI2-UI-Tune repo (`patches/01-home-carplay/audio-tile/build.py`,
JDK 8, ASM 9.7, `stock.jar` converted from the K4525 `lsd.jxe` with jxe2jar `9eeb45bb`; it
reproduced P1a-7 byte for byte). `cptile` is the car-tested P1a-7 file. Their
hashes are pinned in `package-v155.py`.

```sh
python3 package-v155.py --base-archive CarPlay_Maps_VC_MU1367_791_v1.5.4.zip \
  --ui-tune ../../../MHI2-UI-Tune --ui-jar UITuning.jar --cptile cptile --output "$PACKAGE"
python3 tests/test-package.py --package "$PACKAGE" --inputs "$OEM_INPUTS" \
  --verifier "$HOST_VERIFY" --output "$FILESYSTEM_RESULT"
```

`OEM_INPUTS` comes from the firmware with `tools/verify-p4521.py`'s `extract()` plus
`proc/boot/libz.so.2` (stage 1) and `eso/bin/apps/gal` (app image). New tests:
`test_release_v155_home_tiles`, `test_release_v155_upgrades_ui_tune_p1a_7` (fixture
`tests/revisions/ui-tune-p1a-7`), `test_release_v153_d1_migrations` and
`test_release_v153_d1_with_android_auto_migrates` (fixture `tests/revisions/release-v1.5.3-d1`).
`test_release_v155_refuses_native_wireless` covers the refusal on units with a v1.6.x wireless layer.
The QNX shell suite (`test-actions-qnx.py`) was not rerun for this package.

Current MU1367 development lives here. The older `port`, `settings-v2` and
`lanes` trees retain the published baseline recipes and evidence; previously
shared experimental ZIPs are not rewritten. No step-5/6/7/8 or v3 patch-chain
builder is needed to assemble the current release.

## Layout

- `src/guidance`: canonical route/lane/current-road model, factory bridge,
  progress logic, bounded feed recovery and diagnostic evidence writer.
- `src/audio`: canonical text/identity-bound artwork bridge and bounded cache.
- `src/runtime`: complete normal-aligned map-only core, MU menu and common
  map/mirror runtime sources. `src/card-tuning` contains only the five source
  overrides for optional card support; no duplicate source tree is maintained.
- `src/artwork-native`: supervised fetch/decoder and artwork/identity hooks.
- `tools`: explicit factory patchers, snapshot transaction generator, release
  orchestration and exact legacy controller identities. `migrate.sh` implements
  the checked removal/reboot boundary for known active v3 revisions.
- `toolbox`: pinned complete distribution inputs and internal compatibility
  transactions. These retain the original baseline fingerprints/backup formats;
  they are not exposed as feature-test steps. `toolbox-inputs.json` pins every
  input. `package.py` generates release/tuning transactions and one full-payload
  preflight before writes. Recovery controllers stay on-unit without the SD.
- `tests`: host factory/model regressions, native sanitizer/settings parity,
  filesystem fault/migration tests and real factory-shell QNX tests.
- `evidence`: preceding exact-runtime factory/J9 and reset fault proofs, plus
  adapter firmware/reference analysis. `VERIFICATION.json` identifies which
  proofs cover unchanged bytes and which checks ran on this release package.

The same shared lock, staged replacements, exact firmware/parent gates and
whole-snapshot verification are retained. A failed layer stops the suite; the
suite does not guess a mixed installation or automatically erase lower layers.
Fresh installation internally uses the established transactional baselines.
This preserves compatibility with v1.4.0 backups instead of converting their
formats. There is one user-facing install action, not one unprotected bulk copy.

## Optional artwork test

`src/artwork-test` holds the R3 refresh sources separately from `src/audio` and
`src/artwork-native`, which remain pinned by `RUNTIME.json`. The JAR's pin is
`ARTWORK-R3-RUNTIME.json`. `tools/package-artwork.py` is a post-processor over the
published v1.4.5-e archive: it adds one Tuning layer and leaves every release payload
byte-identical. Build with `tools/build-audio.py` and `tools/build-artwork-native.py`,
test with `tests/test-artwork-native.py`, `test-audio.py`, `test-audio-qnx.py`, then
package and run `test-audio-package-qnx.py` and `test-audio-package.py`. Those tools
need `pyelftools`, the pinned QNX image and the retained R1/R2 test packages.

Later layers' install branches gate on the exact release audio JAR, so they refuse
while this test is active. Promoting it means updating those pins and `RUNTIME.json`.
See [ARTWORK-R3.md](ARTWORK-R3.md).

## Build

`RUNTIME.json` pins the six accepted v1.4.3 runtime payloads (the same
runtime bytes as v1.4.2). This release retains the corresponding v1.4.3
audio sources. The experimental native reader has its separate source and
`READER-RUNTIME.json` identity.

Use JDK 8, ASM 9.7, the matching converted stock JAR and the pinned QNX 6.5
SDK/container environment used by `MU1367/port`. Firmware class hashes are
checked before patching; installed JAR classes target major 46 for factory J9.
The Docker context is `colima-cpmap-rgi`; the SDK image is `cpmap-qnx65-sdp`.
Place outputs in a directory shared with that VM. Host build utilities are not
installed on the unit.

```sh
python3 MU1367/integration/build.py --java-home "$JDK" --stock-jar "$STOCK" \
  --asm-dir "$ASM" --toolchain "$QNX" --output "$BUILD"
python3 MU1367/integration/package.py --runtime "$BUILD" \
  --reader-build "$READER_BUILD" --output "$PACKAGE"
```

`build.py` directly compiles the maintained guidance, artwork, menu and core
sources and requires all six rebuilt outputs to match `RUNTIME.json`. It does
not import successive experiment staging scripts. The v1.4.2 guidance ID is `MU1367-guidance-v1.4.2`; its rebuilt JAR includes the
reviewed U-turn mapping from PR #8. Audio remains `MU1367-artwork-55008dbaf18e`.
The other five runtime payloads retain their v1.4.1 hashes. Release controller
IDs and `MU1367_RELEASE_MANIFEST.json` identify the complete v1.4.3-e package.
Published v1.4.1 controllers and payloads are retained as exact migration fixtures;
updates retire that layer through the same verified removal/reboot boundary as
older v3 tests, preserving original snapshots.

`tools/build-driver.py STOCK_DRIVER OUTPUT` builds the identity-bound artwork
driver using the shared verified firmware normalization and hook assembler
under `MU1367/port` / `MU1427/now-playing/n3`. `tools/build-fetch.py` rebuilds the
supervised artwork worker and checks imports against the real firmware libc.
The latter preserves the existing decoder assertion filename through a compiler
macro-prefix mapping so source relocation does not change validated bytes.
Original video/mirror/controls/OEM payloads remain pinned compatibility inputs;
their published source recipes are retained in this repository.

The SD carries a source link and notices rather than many nested historical
source dumps. To change runtime behavior, update its source, tests and explicit
payload fingerprints together; do not relax factory or saved-snapshot gates.

## Tests

```sh
python3 MU1367/integration/tests/test-guidance.py --build "$BUILD" \
  --java-home "$JDK" --stock-jar "$STOCK" --output "$MODEL_TESTS"
python3 MU1367/integration/tests/test-runtime.py --build "$BUILD" \
  --java-home "$JDK" --stock-jar "$STOCK" --output "$NATIVE_TESTS"
python3 MU1367/integration/tests/test-package.py --package "$PACKAGE" \
  --inputs "$OEM_INPUTS" --verifier "$HOST_VERIFY" --output "$FILESYSTEM_RESULT"
```

`test-actions-qnx.py` uses the matching firmware-extracted commands and libc,
with no SDK-only utility injection. Its small RAM-disk fixture replaces only
the firmware JXE constant and dependent controller hashes; full real firmware
and full SD inventory checks run on the host. Mounts are mocked, not a test of
physical storage remountability or power-loss durability.

No new target shell commands/options are introduced by release migration.
Required commands are checked before writes. Keep diagnostic files bounded;
never add append-only route histories on the unit's small RAM disk.

The U-turn factory-runtime probe can be rerun with:

```sh
python3 MU1367/integration/tests/test-guidance-qnx.py --build "$BUILD" \
  --java-home "$JDK" --stock-jar "$STOCK" --asm-dir "$ASM" \
  --sysroot "$QNX" --j9-setup "$FIRMWARE_J9_SETUP" --output "$J9_TESTS"
```

The setup contains the matching extracted JRE/JXE, factory libc and previously
validated QNX boot fixture. Outputs must be shared with the build VM. The test
checks left/right U-turn bytes through the decoder, actual factory builder and
serializer under both `-noverify` and `-verify`; it also runs the road/arrow probes.
This establishes runtime compatibility and encoding, while vehicle rendering
remains a separate acceptance check.

## P4521 support in v1.4.3

The six runtime outputs retain their exact v1.4.2 hashes, including the guidance
ID `MU1367-guidance-v1.4.2`. Release/controller IDs identify v1.4.3 separately.
`evidence/p4521-factory.json` pins both P4521 hardware variants and their identical
K4525 HMI, driver, configuration, boot and J9/libc inputs. Recheck them with:

```sh
python3 MU1367/integration/tools/verify-p4521.py /path/to/P4521 /tmp/p4521-inputs
```

The main action reports the actual RCC train when available and always retains
the exact JXE gate. A missing RCC train uses the documented shared-hash identity;
an explicit unsupported train is refused. Recognition adds only shell syntax,
`cat` and `awk`, already verified in the matching firmware command inventory.
The older separate P4521 controller chain uses the independent OEM reset and a
full reboot before integrated installation, preserving archived originals.
v1.4.2 base/card transactions are archived as exact migration fixtures alongside
v1.4.1. `test-p4521.py` checks recognition, unsupported identities, unchanged
runtime bytes, installation/tuning and the old experimental reset/update path.

## Experimental v1.4.3-e reader

Further work uses the v1.4.3 source baseline and exact published archive
`62cd0bb55f874e206f37bfc09952da3bee137421b9fdc695c1a2b1419c0543e3`.
`RUNTIME.json` retains all six v1.4.3 runtime pins; `READER-RUNTIME.json` separately
pins the experimental native reader. The normal main transaction snapshots and
restores `reader` alongside core/menu/guidance/parent. Optional tuning therefore
uses the same ownership/removal chain without an extra reader layer.

Build the reader with `tools/build-reader.py`, using a verified QNX/factory-libc
setup; run `tests/test-reader.py` against the v1.4.3 guidance JAR and
`tests/test-reader-qnx.py` with matching firmware libc/pipe. Package with
`package.py --runtime BASE_RUNTIME --reader-build READER_BUILD --output PACKAGE`.
`BASE_RUNTIME` may contain the six exact payloads extracted from the verified
published v1.4.3 ZIP; the builder checks each against `RUNTIME.json`.

Release validation includes full host transactions, all v1.4.3 migration variants,
P4521 identity/install/reset checks and factory-shell QNX transactions. Tests
mock mounts and do not establish vehicle endurance or power-loss durability.
The earlier v1.4.1-only standalone reader test is historical; this experimental
release uses the integrated builder above.

## Experimental v1.5.1-e Android Auto bridge

Car test 2026-11-10 (`Logs/AA`): guidance worked, the cluster map froze. The MU1367
bridge's `process_frame` enters low-latency recovery on a source-sequence gap or a backlog
over `TS_LOW_LATENCY_LIMIT_PACKETS`, then discards frames until a keyframe and requests one;
the AA feeder never forwards that request. `-DALTSCREEN_AA_SINGLE_IDR` builds
`altscreen-most-bridge-aa` (by `tools/build-aa-feeder.py`), which logs and counts
(`aa-chain-gap-kept`, `aa-backlog-kept`) and keeps forwarding. The feeder (v10-mu1367.2)
starts it from `carplaymaps/aa`, and matches CarPlay's bridge by exact program name.
`tests/android-auto/e2e/bridge_recovery.py` runs both builds after a sequence gap
(CarPlay 29/89 P slices and an IDR request; AA 89/89, none). `cpmap_diag.sh` exports
`/ramdisk/pmcp-aa*`. The AA controller upgrades layers of the builds in `AA_PREVIOUS`
(published v1.5.0-e and the car-tested pre-release build, whose main controllers are
`tests/revisions/test-v1.5.0-e-pre`) in place. All six runtime payloads are unchanged from
v1.5.0-e.

## Experimental v1.5.1-e CarPlay bridge: boot-time MOST reclaim

Exports 2026-11-10 (`Logs/v145/user2`, v1.4.6-e): the first bridge of every boot exits
about 18 s after it starts with `MOST write failed: Not enough memory`. The boot slog shows
the factory `NvVideoStreamEncoder` + `TsMux` opening `isoTX2` twice (flush + START, about
15 s after the bridge), `io_write(): Error: ENOMEM` for the bridge, and the encoder
closing only after the supervisor's next `dmdt dc 72` / `sc 4 72`. `most_writer_thread` now
treats ENOMEM within `ALTSCREEN_BRIDGE_RECLAIM_WINDOW_US` (180 s of `CLOCK_MONOTONIC`, i.e.
uptime) as recoverable, at most `ALTSCREEN_BRIDGE_RECLAIM_MAX` (3) times. It closes the
device, re-runs the same `dmdt` release (environment built before `fork`, 3 s timeout),
waits 0.5 s, reopens, flushes, restarts, and re-sends PAT/PMT. The input thread then enters
the usual low-latency recovery: it waits for healthy writes and requests an IDR. The AA build
only marks a discontinuity. Anything else keeps the old exit and supervisor restart.

`tools/build-aa-feeder.py` also builds the CarPlay bridge (`altscreen-most-bridge`, no
flags) twice with the same clang/QNX binutils recipe and resolves its imports in the factory
libc. The upstream `6c5210ca…` was built with GCC 4.9.4, which is not available here. The main
transaction owns a fifth file, `bridge` → `carplaymaps/altscreen-most-bridge` (before:
the settings layer's upstream bridge), so `actions.sh` validates it in removed snapshots
(`@BRIDGE_VERSIONS@`). The published v1.5.0-e main controllers (identical in the first
v1.5.1-e) are archived under `tests/revisions/release-v1.5.0-e` and registered in
`legacy-revisions.json`, so those installs take the two-stage migration, whose stage 1
removes their Android Auto layer. The first v1.5.1-e Android Auto layer is in
`tests/revisions/release-v1.5.1-e` and `AA_PREVIOUS`.

Tests: `tests/android-auto/e2e/most_reclaim.py` (from `test-aa-host.py`) runs host builds
with `ALTSCREEN_BRIDGE_TEST_ENOMEM_AT_BLOCKS` / `_REPEAT` and a fake `dmdt`. It covers the
CarPlay reclaim, IDR request and resume, AA reclaim without an IDR request, exhaustion after
three attempts, and no reclaim outside the window (18 checks). `test-aa-feeder-qnx.py` runs both
bridge builds on QNX with the factory libraries. `test-actions-qnx.py` checks the installed
bridge and its restore. `test-package.py` adds `release-v1.5.0-e` to the migration matrix (80
combinations), bridge commit-fault rollback, and the published v1.5.1-e + Android Auto
upgrade.

## Experimental v1.5.0-e Android Auto

Based on the published stable v1.4.6 archive `91d2530c…`. Analysis of chrzanowy/mhi2-aid-carplay `af98480` for MU1367:

- **Hook.** K4525 and P4521 (HW 50 and 70) ship the same `gal` (`f8472217…`) and
  `libautoreceiver.so` (`b04cb5cf…`). Its exported-symbol fingerprint and constructor
  guard word match the hook's car-tested P4521 profile; the pinned `libgal_hook.so`
  (`bdd76a85…`, tag `07361db-pmcp-g2`) contains that record once.
  `tools/verify-aa-hook.py FIRMWARE OUT` re-checks all of this. The binary is used
  unchanged; `src/android-auto/hook` keeps the pmcp sources and recipe.
- **Video.** The feeder writes the same ring (`CPRG`, 64 × 0x4001c) and uses the same
  bridge, `dmdt`, MOST device and paths as the MU1367 supervisor. MU1367 changes in
  `src/android-auto/feeder` (v10-mu1367.1): the shared video-cache lease for the whole
  MOST session (the MU1367 supervisor deletes the ring while CarPlay is idle), and the
  supervisor's map policy (`cpvc_video_requested`). `aeabi_conv.c` supplies the two
  conversions the factory libc lacks. `tools/build-aa-feeder.py` builds it twice with
  the pinned SDK image and resolves every import in the factory libc/libsocket.
- **Guidance.** ASL connection type 3 is DSI `GAL` on K4525
  (`SmartPhoneIntegrationHelper.convertConnectionMethod`). `LiveBridge` reads
  `/ramdisk/pmcp-aa-rg` for type 3 with a 10 s hold, otherwise the CarPlay directory
  unchanged. Destination distance/time absent in the AA mailbox stay on the factory path.
- **Install.** `tools/android-auto.sh` is the controller of the new layer
  `carplay-mu1367-android-auto`, generated by `package.py` with exact hashes and run as
  the last step of the suite install; uninstall/recover remove it first. Its directory
  is not archived by the OEM reset, so the wrapper keeps a factory `gal` to run.
  No new unit commands (`rmdir` is avoided). The menu's OEM reset removes it first.
- v1.4.6 controllers/payloads are archived under `tests/revisions/release-v1.4.6`
  and registered in `legacy-revisions.json`.

Tests: `tests/test-android-auto-guidance.py` (hook mailbox → release JAR),
`tests/java/TestAndroidAuto.java` (in `test-guidance.py`), the feeder harness
`tests/android-auto/feeder/run_host_test.py`, the end-to-end
`tests/android-auto/e2e/run_e2e.py` (real MU1367 bridge and supervisor built for the
host), `tests/test-aa-feeder-qnx.py` (QEMU, factory libraries),
`tests/test-android-auto-layer.py` (controller, wrapper, fault injection) and the
extended `test-actions-qnx.py`. Native host parts run in the Debian test image.

## Stable v1.4.6

Built from v1.4.6-e (verified package `a33c03d4…`, published ZIP `d38a53b3…`).

- `display_settings.h` (base and tuning) and `DisplaySettings.DEFAULT_STREAM` use stream
  value 6, 27 fps / IDR 5, when nothing is saved. Stored values keep their meaning.
  Guidance, audio and reader are byte-identical to v1.4.6-e (`verify.py` pins them).
- Compressed artwork is built into the package: `package.py --artwork-png-build
  --artwork-png-host` calls `tools/package-artwork-png.py:add_layer`. The suite install
  runs that layer after the main layer unless its state is `removed` (user opt-out);
  uninstall/recover and the menu OEM reset remove it first; an install archives a layer
  left `installed` without its helper (OEM reset run outside the menu).
- v1.4.6-e controllers are migration fixtures (`tests/revisions/release-v1.4.6-e`).
- The test fixture needs the factory `proc/boot/libz.so.2` in its inputs.

## Experimental v1.4.6-e U-turn side, Apple names, streams and artwork

Based on the published v1.4.5 archive
`80e38ec252a8bf84af628e450af80e6a992319315aa8e4be4c66837fb61f4826`. The guidance JAR
(`MU1367-guidance-v1.4.6-e`) and both base and tuning `core.so` and `VCMenu.jar` change;
the audio JAR and reader match v1.4.5.

- `LaneData` marks lanes and branches decoded from exactly ±180° as unsided (byte 114).
  `LiveModel.frame()` resolves them with `forSide()` from the current maneuver's
  driving side (`0x5202` key 8: 0 right-hand, 1 left-hand traffic), else the last one
  seen. `map()` applies the same rule to an exact ±180° U-turn angle. `TestUturnSide`.
- `LiveModel.sameSource()` merges source names containing the word "Apple";
  `GuidanceEvidence` reports clears by cause and the first/latest name flips.
  `TestSourceName`.
- Stored stream values keep their meaning: 0 and 3 (former IDR 20) now use IDR 5, 4 is
  25 fps and the default, 5 is 20 fps and 6 is 27 fps. `DisplaySettings` maps menu
  positions 20/25/27/30/40 to values 5/4/6/2/1.
- `src/artwork-png` is the release `fetch.c` with the R3 lossless zlib writer; build it
  with `tools/build-artwork-png.py` (needs `pyelftools` and the K4525 firmware image) and
  test with `tests/test-artwork-png-native.py`. After `package.py` and `verify.py`,
  `tools/package-artwork-png.py` adds the optional Tuning layer and the final archive is
  checked again with `tests/test-artwork-png-qnx.py`, the host suites and the
  firmware-shell actions. The pinned base `src/artwork-native` is unchanged.
- v1.4.5 controllers/payloads are archived under `tests/revisions/release-v1.4.5-e` and
  registered in `legacy-revisions.json`.

## Experimental v1.4.5-e reroute handling and stream option

Based on the published v1.4.4 archive
`264c298ff67ad9bfb4e19793800e1d754942c81c50931b4f5b33caa9e5a2b99f`. The guidance JAR
(`MU1367-guidance-v1.4.5-e`) and both base and tuning `core.so` and `VCMenu.jar` change.
`verify.py` requires the audio JAR and reader to match v1.4.4. The reader keeps its
`MU1367-reader-v1.4.4-e` identity. The reroute analysis is in
`evidence/REROUTE-2026-11-05.md`.

- `LiveModel` treats a transition from guiding to loading or rerouting, with the same
  source and destination, as one episode. Maneuvers and lanes are dropped because the
  new route reuses indexes; counters are held until the first nonzero distance.
- `STOP_GRACE_MS` (1.5 s) makes a stop inside that episode provisional. `RECOVER_MS`
  (20 s) and the reader's STALE record bound the wait.
- `ArrowProgress` keeps the bar on `CALC_ROUTE`; the factory whitelist is unchanged.
- Stream choice 4 is 25 fps / IDR 5 in `DisplaySettings` and `display_settings.h`.
- v1.4.4 controllers/payloads are archived under `tests/revisions/release-v1.4.4-e`,
  named after the byte-identical ZIP's original build, and registered in
  `legacy-revisions.json`.

The input reconstruction and test sequence below still apply.

## Experimental v1.4.4-e guidance and reader

Based on the published v1.4.3-e archive
`3ecb5304c8a9e85c43a01dd532dfc5c920c3e1a866321a7c1d667d750260afa5`. Only the
guidance JAR (`MU1367-guidance-v1.4.4-e`) and reader (`MU1367-reader-v1.4.4-e`)
change; `RUNTIME.json` and `READER-RUNTIME.json` pin them, and `verify.py`
requires the other five runtime payloads to match v1.4.3-e. The capture analysis
is in `evidence/APP-GUIDANCE-2026-11-04.md`.

- `LiveModel.HOLD_MS` (180 s) replaces every former 5-second guidance gate.
  The reader's STALE record no longer invalidates the Java model. Producer
  heartbeat (1.5 s), session, explicit-end and OEM gates are unchanged.
- A semantic decode fault rejects that message only; an unreadable route update
  invalidates route state. Envelope/order/overlap faults still fail the snapshot.
- `GuidanceEvidence` writes `guidance-evidence.txt` from the background thread.
- `reader.c` renews its three-attempt budget after `RESTART_WINDOW_MS`
  (600,000 ms) without a fault since the latest replacement, bounded by
  `MAX_TOTAL_RESTARTS` (64). Tests compile the same source with a 1.5 s window.
- v1.4.3-e controllers/payloads are archived under
  `tests/revisions/release-v1.4.3-e` and registered in `legacy-revisions.json`.

macOS temporary-file cleanup had emptied the previous `/private/tmp` JDK, venv
and host QNX sysroot. Reconstruct inputs in an ignored local directory:
JDK 8 (Zulu 8.0.412), ASM 9.7, the converted stock JAR, QNX headers copied from
the pinned `cpmap-qnx65-sdp` image (`93b565ff63ba`), `pyelftools` 0.31, the MU1367
J9 boot fixture (`port/build-qnx-final/j9`), a reader setup with MU1367 factory
libc/pipe, the firmware command set and the host-test OEM inputs/`verify.c`.
Verify unchanged-source rebuilds reproduce the published pins before changing
code: all six v1.4.3-e payloads and reader `b2d8d608…` were reproduced exactly.

```sh
python3 build.py --java-home "$JDK" --stock-jar "$STOCK" --asm-dir "$ASM" --toolchain "$QNX" --output "$RUNTIME"
python3 tools/build-reader.py --setup "$READER_SETUP" --output "$READER"
python3 tests/test-guidance.py --build "$RUNTIME" --java-home "$JDK" --stock-jar "$STOCK" --output "$GUIDANCE"
python3 tests/test-guidance-qnx.py --build "$RUNTIME" --java-home "$JDK" --stock-jar "$STOCK" --asm-dir "$ASM" --sysroot "$QNX" --j9-setup "$J9" --output "$J9_OUT"
python3 tests/test-reader.py --guidance "$RUNTIME/CarPlayMU1367Guidance.jar" --stock "$STOCK" --java "$JDK" --output reader-host.json
python3 tests/test-reader-qnx.py --build "$READER" --setup "$PIPE_SETUP" --reader-setup "$READER_SETUP" --output "$READER_QNX"
python3 package.py --runtime "$RUNTIME" --reader-build "$READER" --output "$PACKAGE"
python3 tests/test-actions-qnx.py --package "$PACKAGE" --reader-setup "$READER_SETUP" --toolchain "$QNX" --firmware "$K4525_FIRMWARE" --firmware-commands "$COMMANDS" --output "$ACTIONS"
```

Run `test-package.py`, `test-release-reader-transaction.py`, `test-p4521.py` and
`test-payload-checks.py` in the disposable Debian/ksh93 container without network,
then `verify.py` with every proof. The factory-J9 guidance run now includes
`TestQuietQnx`; the host programs include `TestQuietHold`.

## Experimental v1.5.2-e: v1.2.2 safe area and 2048-packet backlog

Comparison with the v1.2.2 toolbox (`VW_SKODA_ALL_CarPlay_Maps_VC_FULL_MQB_Toolbox_V4.2A_v1.2.2.zip`):
same bridge as the pre-v2 profiles (`c846e505…`, GCC 4.4.2, unstripped), whose transport and
recovery constants match ours (1024-packet limit, 30 ms fast write, PSI/PCR every 327 packets).
Its MU1367/791 core declares `maxFPS` 40, the plain `maps:/car/instrumentcluster/map` scene,
IDR 5 and safe area 160,20,480,440. v2.0 changed the bridge build and the safe area
(200,96,400,364) together.

- `src/runtime/card-core/source/display_settings.h`: the map-only `cpvc_display_area` returns
  160,20,480,440. Only `base/core.so` changes (`RUNTIME.json`); the card-tuning override keeps
  its layout table, so `tuning/core.so` is unchanged.
- `altscreen_most_bridge.c`: `TS_LOW_LATENCY_LIMIT_PACKETS` 2048 (was 1024) for every stream
  setting; the bridge logs `latency-limit packets=… reclaim-window-s=…` at start.
  `tests/android-auto/e2e/backlog_limit.py` (from `test-aa-host.py`) runs the 2048 build and a
  1024 build on the same bursts of 145 KB frames: about 1390 queued packets resets only with
  1024 (car: 1377), about 2650 resets with both.
- Published v1.5.1-e (`54dfbbab…`) is the base archive. Its main controllers are registered as
  `release-v1.5.1-e` (they own the bridge, so `@BRIDGE_VERSIONS@` also lists legacy owners) and
  its Android Auto layer is in `AA_PREVIOUS`. The first v1.5.1-e Android Auto fixture moved to
  `tests/revisions/release-v1.5.1-e-first`. Migration matrix: 88 combinations.

## Stable v1.5.2

Built from v1.5.2-e (published ZIP and verified package `718b9bb9…`, vehicle-tested).

- Default stream: `display_settings.h` (base and tuning) and `DisplaySettings.DEFAULT_STREAM`
  use stored value 1, 40 fps / IDR 5. The menu offers positions 25, 30, 40 fps (stored
  4, 2, 1). Stored 5 and 6 (20 and 27 fps) run at 40 fps natively and map to the 40 fps
  position in the menu. Guidance, audio, reader and both bridges are byte-identical to
  v1.5.2-e; only the base and tuning core and menu change (`RUNTIME.json`).
- P4521: `actions.sh` reports `MU1367_FIRMWARE_TYPE=P4521`; the manifest marks both
  trains non-experimental.
- Saved snapshots: `actions.sh` actions `snapshots`, `snapshot-next`, `snapshot-remove`
  and `snapshots-remove-all`, run through generated `Toolbox/scripts/cpmap_suite_*.sh`
  wrappers from a new **Tuning** section (`package.py` `SNAPSHOT_ENTRIES`). Listed:
  `/mnt/app/carplay-mu1367*.removed-<digits>`, `*.stale-<digits>`,
  `carplay-mu1367-oem-reset.completed-<digits>`, `carplay-mu1367-oem-reset` with
  `STATE` `complete`, and `/mnt/icab/persistent/cpmap-ui.saved-<digits>`; only real
  directories, never links or live layers. Sizes come from factory `ls -alR` + `awk`
  (the unit has no `du`). The selection is `/ramdisk/.cpmap-snapshot-selected`. Removal
  takes the installer lock, refuses while an install runs and renames the completed
  reset before deleting it. `parents()` assigns `D`, so the snapshot code uses `SD`.
  Tests: `test-package.py` `test_saved_snapshots_list_select_remove` and the
  factory-shell block in `test-actions-qnx.py` (`RELEASE_FACTORY_SNAPSHOTS_PASS`).
- Published v1.5.2-e controllers are `tests/revisions/release-v1.5.2-e` (registered,
  bridge owners); its Android Auto build `32e92312bde1` is in `AA_PREVIOUS`. Migration
  matrix: 96 combinations.


## Experimental v1.5.3-e: startup animation and bridge priority

Built on stable v1.5.2 (published ZIP and verified package `63e9f01b…`).

- Startup clip: `src/runtime/vc-runtime/intro/cp_intro_badge_baseline.h264` (800×480
  Constrained Baseline, 126 access units at 30 fps, one AUD each, IDR + SPS/PPS every
  14 frames). `tools/make-intro-header.py` turns it into `cpmap_intro_clip.h` (`--check`
  compares). The CarPlay bridge includes the header; the Android Auto build
  (`ALTSCREEN_AA_SINGLE_IDR`) compiles all intro code out, because an Android phone
  cannot answer the IDR request that ends the clip. Embedding avoids a new transaction
  file: the bridge is already a main-layer payload with an upstream "before" hash.
- `play_intro_clip()` is the upstream `play_intro_annexb()` reading the built-in clip
  instead of `$CARPLAY_CLUSTER_INTRO` (which the wrappers unset). After the clip the
  bridge skips the ring, requests an IDR and resumes on it (`intro-live-resume-idr`).
  Policy: `cpmap_intro_policy.h` reads the MU UI's `animation.state` (missing:
  once per boot, damaged: off); the once-per-boot marker is
  `/ramdisk/carplay-v725-intro-played`. When the clip does not play, the bridge starts as
  v1.5.2 did (first ring entry, no IDR request). Upstream's "skip the ring and wait for
  an IDR" branch for that case was never active in our builds and is gone.
- Menu: `IndependentMenuViewBridge` field 8 uses the existing `AnimationSettings` store
  and `AnimationMenuMessages` (English row name now "Startup animation"). Base rows
  `{0,1,3,6,8}`; tuning rows `{0,1,5,6,7,8}`: the page holds six 91 px rows, so
  animation replaces Wireless CarPlay (test), whose `wireless-carplay.state` nothing
  reads. Display fields are matched as 6/7 (`display()`), not `>=6`.
- Priority: `raise_bridge_priority()` sets the input and writer threads to
  `ALTSCREEN_BRIDGE_PRIORITY` (14) with `pthread_setschedparam`, never lowering a higher
  value. Heartbeat logs: nav `MR_JobManager`/`MR_OpenGL`/`ADAS::HP` 10, `MapPositioning`
  13, `AirPlayScreenReceiver` 17, `NvSS_VideoDecod` 19; `devp-iso-mmx` 16. A ring
  overrun needs the reader to miss 64 frames: past 2048 queued packets it discards
  rather than blocks, so a stalled writer alone cannot overrun the ring.
- Tests: `tests/android-auto/e2e/intro_clip.py` (15 checks: byte-exact clip in the TS,
  requested IDR, once per boot, off, every connection with a reconnect, Android Auto
  without clip); earlier CarPlay bridge host tests run with the marker present (v1.5.2
  start path). `test-aa-feeder-qnx.py` asserts `priority … target=14 status=0` for both
  bridges on the factory libc. `test-runtime.py` adds `TestAnimation.java` →
  `test_animation.c` (Java writer, C reader) and the 5-row base menu.
- Published v1.5.2 controllers are `tests/revisions/release-v1.5.2` (registered, bridge
  owners); its Android Auto build `74fd41b287c3` is in `AA_PREVIOUS`. Migration matrix:
  104 combinations.

## Stable v1.5.3

Built from the vehicle-tested v1.5.3-e (published ZIP and verified package
`28de02d3…`). `RUNTIME.json` pins and the clip are unchanged. One bridge fix:
`play_intro_clip()` no longer writes the IDR request; `intro_skip_and_request_idr()`
records the ring head first and requests the IDR afterwards (at start and on a
reconnect). Before, a fast answer could land between the request and the head read,
be skipped, and leave the bridge waiting for a key frame that had already passed
(found by `intro_clip.py` case A under host load: `drops=78`, no live frames). The
test now checks that the answer's ring sequence is above the skipped range (16
checks). The Android Auto bridge is rebuilt from the same source (intro code compiled
out). The controller header and banner change, so the layer build IDs are new.

- Published v1.5.3-e controllers are `tests/revisions/release-v1.5.3-e` (registered,
  bridge owners); its Android Auto build `95f7bc5f3cc4` is in `AA_PREVIOUS`. Migration
  matrix: 112 combinations.

## Stable v1.5.4

Built on stable v1.5.3 (published ZIP and verified package `011d37a7…`). Both menus,
audio and reader are unchanged; guidance and both `core.so` change. The bridge and feeder
sources are unchanged, but Xcode moved Apple clang from 17 to 21, so the CarPlay bridge,
the Android Auto bridge and the feeder are new binaries (`verify.py` pins their sources to
v1.5.3 and requires the rebuild); the host and QNX bridge proofs run against them.

- **Arrival time.** `ArrivalClock` reads the OEM choice from
  `NavigationService.getTimeToDestinationTimeInfo()` (datapool 1110059; 1 = arrival time),
  as the stock `TimeToDestination.setTimeInfo()` does. The stock arrival values come from
  the OEM route (ASL list 750), which CarPlay does not have, so the arrival time is the
  HMI clock (datapool `TIME__HOUR` 1640 / `TIME__MINUTE` 1641, written by
  `AslTargetSystemDate.dsiUpdateClockTime`, only while `TIME_VALID` 3572) plus the phone's
  remaining seconds rounded to the nearest minute, modulo 24 h. The datapool comes from the
  same OSGi lookup as `APIFactory.getService(ASLDatapool.class)`. `timeInfoType=1`,
  `navigationTimeFormat` as stock (system format 0 → 1), no day/month/year. Without the
  setting or a valid clock the output is exactly v1.5.3's. Guidance build
  `MU1367-guidance-v1.5.4`; `adapter-status.txt` adds `eta_setting`, `eta_clock_min`,
  `eta_arrivals`, `eta_fallbacks`. `TestLive` covers wrap, 12/24 h, invalid clock and
  setting changes.
- **Stream test.** `display_settings.h` reads `stream-test.conf` (exactly
  `fps=N\nidr=N\n`, fps 20–40, idr 5–15) next to `display.state`; when valid it overrides
  `cpvc_display_fps()` / `cpvc_display_idr()`. The core logs `stream-settings` after
  `maxFPS` and `stream-idr-interval` per video connection, and re-reads the IDR interval
  there. `actions.sh stream-*` (eight Toolbox entries in the diagnostics menu) write the
  file without the installer lock. The firmware has no `printf`, `sleep` or `tail`, its
  awk aborts on a regular expression passed in a variable, and its ksh aborts on `$(f)`
  when `f` runs `case "$(…)"`; the actions avoid all of these and are tested on the
  firmware shell (`RELEASE_FACTORY_STREAM_TEST_PASS`). `tests/diagnostics/test_stream_test.c`
  checks the parser for both cores.
- Published v1.5.3 controllers are `tests/revisions/release-v1.5.3` (registered, bridge
  owners); its Android Auto build `05631145bd45` is in `AA_PREVIOUS`. Migration matrix:
  120 combinations.
