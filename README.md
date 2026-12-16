**MU1427 branch: [MU1427 / 791 v1.5.4-e pre-release](https://github.com/tomasz-twardzicki/MHI2-Carplay-Maps/releases/tag/MU1427-v1.5.4-e).** Wired CarPlay with a checked two-pass upgrade from the published MU1427 v1.2.0 bundle. [Installation and recovery](releases/MU1427/v1.5.4-e/START_HERE.md). Revision 2 adds the diagnostics collector and explicit snapshot restore/full OEM rollback entries. Update Toolbox from the rebuilt card. Settings use Toolbox; no v1.5.5 home-screen tiles or Android Auto. Vehicle testing is pending.

<div align="center">

# CarPlay Maps VC for MHI2: MU1367 / MU1427 / AID 791

**CarPlay maps and native navigation guidance on the Volkswagen Active Info Display, with firmware-matched adapters for MHI2 MU1367 and MU1427.**

[![License](https://img.shields.io/badge/license-GPL--3.0-blue?style=flat-square)](LICENSE)
![Platform](https://img.shields.io/badge/platform-MHI2%20%2F%20QNX%206.5-2f6f9f?style=flat-square)
![Firmware](https://img.shields.io/badge/firmware-MU1367%20%2F%20MU1427-green?style=flat-square)
![Cluster](https://img.shields.io/badge/cluster-791%20AID%2012.3-green?style=flat-square)

[Download](#download) · [Install](#installation) · [Display options](#display-options) · [Changelog](#changelog) · [Support](#support-this-project) · [Origin](#origin-and-upstream-project)

[![Support via PayPal](https://img.shields.io/badge/Support-PayPal-0070BA?style=for-the-badge&logo=paypal&logoColor=white)](https://paypal.me/ttomcio)

**MU1367 / MU1427 development: [tomasz-twardzicki](https://github.com/tomasz-twardzicki)** · Based on [CarPlay Maps VC](https://github.com/omonob/MHI2-Carplay-Maps) by **[omonob (汽车大玩家)](https://github.com/omonob)**

</div>

---

> [!WARNING]
> **Use entirely at your own risk.** This project modifies files on your car's infotainment unit. A failed or interrupted install can leave the unit unable to boot. All code, scripts and packages are provided as-is, without warranty of any kind. Neither the original author nor the contributors of this fork are responsible for any damage, malfunction, data loss, warranty or legal consequences, or anything else that results from using them. See [Disclaimer](#disclaimer).

## Overview

This fork extends CarPlay Maps VC on **MU1367** and ports it to **MU1427**, with the **791 AID 12.3** virtual cockpit. Each firmware has its own package and matched HMI adapters; use the installation guide for your exact version.

It combines the phone-rendered CarPlay map and optional turn card with the cockpit's own navigation graphics: native maneuver arrows, distance to the next turn, remaining route distance and travel time. MU1367 also includes native MU settings, road names, arrow progress, lane recommendations and music metadata/artwork; the user reports successful vehicle operation.

The baseline project is by **omonob (QCDWJ)**. **tomasz-twardzicki** developed the firmware adaptations and native guidance additions.

![MU1367 CarPlay map, native maneuver arrow, current road, lane guidance and route totals on AID, with guidance projected on the HUD](./assets/mu1367-native-guidance-collage.png)

*AID and HUD navigation — edited photo collage.*

## Latest MU1367 / 791 changes

**[MU1367 v1.5.5](https://github.com/tomasz-twardzicki/MHI2-Carplay-Maps/releases/tag/MU1367-v1.5.5)** is the stable release for K4525/P4521 MU1367 + AID 791.

### New features

![MU1367 home screen: the CarPlay map in the big navigation tile and the CarPlay track with its cover in the media tile](./assets/mu1367-home-screen-carplay.jpg)

*CarPlay on the MU1367 home screen: photo from the car, cropped and straightened.*

- **CarPlay map on the home screen:** the big tile shows the live CarPlay map in place of the OEM navigation map.
- **Tap the map to open CarPlay** instead of the OEM navigation.
- **Hold the map to choose its source:** a long press switches the tile between the CarPlay and the OEM map; the choice is kept.
- **CarPlay in the media tile:** title, artist and cover of the CarPlay track; play/pause, swipes and a tap control CarPlay.
- **Part of the normal install:** one pass from v1.5.4; the usual two-stage update from older releases. Everything else is v1.5.4, byte for byte.

Read the [v1.5.5 install/update/restore guide](releases/MU1367/v1.5.5/START_HERE.md).

> [!NOTE]
> **Known issue: day/night on the latest iOS releases.** The CarPlay map may not follow the car's day/night mode. A fix is in progress.
>
> **Native wireless CarPlay** is being actively worked on and the next wireless release will follow in the near future. v1.5.5 does not include it, and refuses to install over a v1.6.x wireless release (remove wireless with its own SD first).

### Native wireless line (v1.6.x)

**[MU1367 v1.6.1](https://github.com/tomasz-twardzicki/MHI2-Carplay-Maps/releases/tag/MU1367-v1.6.1)** is the existing native wireless release, a separate line without the home-screen tiles.

- **Native wireless CarPlay:** maps on the AID, native route/lane guidance and OEM RHD/LHD forwarding. The runtime is unchanged from the successful v1.6.1-e-test2 vehicle test.
- **Wireless tuning:** 40 FPS request, IDR8 and 150 ms adaptive smoothing by default, with independent GEM FPS/IDR/smoothing choices. Startup retains the receiver PID, keeps fallback IDR requests until its cadence is active, and recovers missing decoder configuration.
- **One install/update flow:** handles v1.5.3, v1.5.4 and known wireless candidates using saved snapshots and enforced reboot stages. Existing test2 installs are verified and adopted. The same SD can resume without the old candidate SD.
- **Complete OEM restore:** removes wireless first, then restores the factory base/Android Auto files and archives recovery snapshots. The standard diagnostics export now gathers wireless evidence as well.
- **Includes v1.5.4:** OEM ETA/arrival-time selection and wired stream-test controls, startup animation, bridge priority, native MU controls and existing wired features. Android Auto remains included with its prior testing limits; wireless media text/artwork remains pending.

Read the [v1.6.1 install/update/restore guide](releases/MU1367/v1.6.1/START_HERE.md). First uncached driving-side negotiation may need one reconnect after HMI startup. Endurance and every tuning combination are not claimed as tested.

Source is in `MU1367/wireless-native/stable`, with the v1.5.4 base retained in `MU1367/integration`.
[MU1367 v1.5.4](https://github.com/tomasz-twardzicki/MHI2-Carplay-Maps/releases/tag/MU1367-v1.5.4) is the previous stable release without the home-screen tiles.

**[MU1367 v1.4.3](https://github.com/tomasz-twardzicki/MHI2-Carplay-Maps/releases/tag/MU1367-v1.4.3)**
adds **experimental P4521 installation** with all current features, retaining the
v1.4.2 U-turn lane fix using the factory VW left/right direction bytes
(114/146), incorporating [PR #8](https://github.com/tomasz-twardzicki/MHI2-Carplay-Maps/pull/8).
It includes maps, native arrows with distance progress, current road in the ETA
bar, native lane recommendations, audio metadata/artwork and reconnect recovery.
Fresh MU settings default to **27 fps / IDR 5** with compressed album artwork. The base disables turn cards and
removes their MU controls; the **Tuning** submenu adds/removes both together.

The earlier P4521 experimental build has been confirmed working in a vehicle.
Separate P4521 experimental installations use the documented OEM reset + reboot
before installing the combined package; snapshots and settings are retained.

One install/update action supports stock, v1.4.0, v1.4.1/v1.4.2 and known test states.
An active integrated v1.4.1/v1.4.2 installation and the v3 test revisions use a checked, snapshot-preserving removal/reboot stage
before release installation. Settings reset archives old choices; Diagnostics
and Recovery have dedicated submenus, including independent matched OEM reset.
Normal map alignment is restored after the unsuccessful right-edge experiment.

**Known limits:** Mini Pico can still show its turn card. Supplied Mini firmware
contains fixed-URL scene handling; the precise Pico implementation remains
unverified and no adapter firmware patch is included. Blank unused-lane slots
match OEM behavior. Refined symbols, OEM recalculation messages, names above the
arrow, and Apple Maps/Waze support remain planned. See [known issues and TODOs](./MU1367/integration/KNOWN-ISSUES.md).

Use the [stable v1.5.5 installation and recovery guide](./releases/MU1367/v1.5.5/START_HERE.md)
and [maintained source/build guide](./MU1367/integration/DEVELOPMENT.md).
Earlier packages and tags remain unchanged. These changes apply to exact
**K4525 or P4521 MU1367 + AID 791**, separately from the MU1427 release below.

## Features (MU1427 / 791)

- **CarPlay map on the virtual cockpit.** MU1427's older AirPlay stack (210.81) keeps the cluster stream's AES key at a different offset. `core.so` is patched to match; without that, every frame decrypts to garbage.
- **Native arrows and maneuver distance on AID and HUD.** The add-on receives the phone's iAP2 guidance and supplies the factory navigation display. Distance uses the OEM formatter, rounding and unit switching; the earlier factor-of-ten error is fixed.
- **Remaining route distance and travel time on AID.** The time is a remaining duration, such as 12 minutes. Clock-time arrival ETA is outside this version.
- **Automatic guidance after boot.** Once installed, the add-on starts with the unit. No manual recorder, shadow check or five-minute test is needed. Guidance clears on route stop, disconnect or stale data; fresh updates restore it, and OEM navigation retains priority.
- **Turn-by-turn card.** The iPhone draws the next-maneuver card on the cockpit map. The default narrow and optional wide cards move **16 pixels lower** to leave room for the native distance/time bar. Map-only positioning is unchanged.
- **Smooth stream.** The cockpit stream requests 30 fps instead of 40, which removed the stutter and lag seen in the car.
- **Display options in the toolbox menu:** the default narrow turn card, a wide turn card, or map only.
- **Steering-wheel control:** short press to zoom the map, long press to switch map views (from the original project).
- **"Ignore navigation-active" for MU1427:** keeps the factory navigation map running in the cockpit while CarPlay navigates. The toolbox's generic patch stops CarPlay from starting on MU1427, so this package includes a build made from MU1427's own HMI classes. The install script picks it automatically.
- **Clean toolbox menu.** The original AUTO MU installers remain available, alongside separate MU1427 native guidance install, status, disable and removal options. A–D research/test entries are removed, and the menu credits both authors.
- **Bounded RAM operation.** Guidance uses a supervised reader and a fixed-size latest-state feed, without recording a route archive or writing navigation captures to SD automatically.
- **Status, diagnostics and restore** entries, including removal of native guidance while keeping the base map-video patch.

Music metadata, cover art, native street/lane graphics and clock-time arrival
ETA are outside this version. The phone-rendered turn card remains available.

**Validation:** D3 unit testing confirmed native AID/HUD arrows, corrected maneuver distance, route distance and travel duration. Reconnection, disconnect clearing and OEM navigation worked in the reported tests. The final package passes host and factory QNX/J9 checks, including installation and rollback. **Automatic startup, operation beyond five minutes and the lowered card position still need their first check on the unit.** See [D3 results](./MU1427/route-guidance/D3-RESULTS.md) and [release verification](./MU1427/route-guidance/RELEASE-VERIFICATION.json).

## Compatibility (MU1427)

| | Supported |
| --- | --- |
| Firmware | **MU1427** (`MHI2_ER_VWG11_K3342_MU1427`), identified by `/ifs/lsd.jxe` = **52,751,492 bytes** |
| Cluster | **791 AID 12.3** |
| Phone | iPhone over USB. Tested with iPhone19,2 on iOS build 24A437; the turn card needs a recent iOS. |

The native guidance installer requires the **MU1427/791 base profile** and checks the firmware and known driver/config sizes before installation. It accepts the factory pair or the tested B4 pair and retains the OEM backups. The 790 installer refuses MU1427; native guidance is not offered for other profiles.

MU1367 uses its separate [compatibility and installation guide](./MU1367/integration/INSTALL.md).
The original standalone profiles remain available ([see below](#origin-and-upstream-project)).

## Download

**MU1367 / AID 791 — v1.5.5 complete integration:**
[Release](https://github.com/tomasz-twardzicki/MHI2-Carplay-Maps/releases/tag/MU1367-v1.5.5) ·
[Full Toolbox ZIP](https://github.com/tomasz-twardzicki/MHI2-Carplay-Maps/releases/download/MU1367-v1.5.5/CarPlay_Maps_VC_MU1367_791_v1.5.5.zip) ·
[SHA-256](https://github.com/tomasz-twardzicki/MHI2-Carplay-Maps/releases/download/MU1367-v1.5.5/SHA256SUMS.txt).
Previous stable v1.5.4: [Release](https://github.com/tomasz-twardzicki/MHI2-Carplay-Maps/releases/tag/MU1367-v1.5.4).
Native wireless line v1.6.1: [Release](https://github.com/tomasz-twardzicki/MHI2-Carplay-Maps/releases/tag/MU1367-v1.6.1).
Read [installation, migration and recovery](./MU1367/integration/INSTALL.md).
Supports K4525 and P4521, both tested in vehicles.
The same SD includes the complete fresh-install path and independent OEM reset.

Previous [v1.4.6](https://github.com/tomasz-twardzicki/MHI2-Carplay-Maps/releases/tag/MU1367-v1.4.6),
[v1.4.5](https://github.com/tomasz-twardzicki/MHI2-Carplay-Maps/releases/tag/MU1367-v1.4.5),
[v1.4.4](https://github.com/tomasz-twardzicki/MHI2-Carplay-Maps/releases/tag/MU1367-v1.4.4),
[v1.4.3-1](https://github.com/tomasz-twardzicki/MHI2-Carplay-Maps/releases/tag/MU1367-v1.4.3-1),
[v1.4.2](https://github.com/tomasz-twardzicki/MHI2-Carplay-Maps/releases/tag/MU1367-v1.4.2),
[v1.4.1](https://github.com/tomasz-twardzicki/MHI2-Carplay-Maps/releases/tag/MU1367-v1.4.1),
[v1.4.0](https://github.com/tomasz-twardzicki/MHI2-Carplay-Maps/releases/tag/MU1367-v1.4.0)
and [v1.3.0](https://github.com/tomasz-twardzicki/MHI2-Carplay-Maps/releases/tag/MU1367-v1.3.0)
assets are preserved unchanged for historical installations.

**MU1427 v1.0.0 is the first
confirmed working MU1427 baseline**, rather than the earlier initial port.

## Changelog

| Release | Published | Changes | Previous tag |
| --- | --- | --- | --- |
| [MU1367 / 791 v1.5.5](https://github.com/tomasz-twardzicki/MHI2-Carplay-Maps/releases/tag/MU1367-v1.5.5) | 2026-12-15 | Stable release: v1.5.4 plus CarPlay on the home screen. CarPlay map in the big tile, a tap on it opens CarPlay instead of the OEM navigation, a long press switches between the CarPlay and the OEM map, CarPlay title/artist/cover and controls in the media tile; installed by the normal action and removed by uninstall / OEM restore. Refuses to run over a v1.6.x wireless layer. Known issue: day/night on the latest iOS releases (fix in progress). Native wireless not included. | [MU1367-v1.5.4](https://github.com/tomasz-twardzicki/MHI2-Carplay-Maps/releases/tag/MU1367-v1.5.4) |
| [MU1367 / 791 v1.6.1](https://github.com/tomasz-twardzicki/MHI2-Carplay-Maps/releases/tag/MU1367-v1.6.1) | 2026-11-19 | Stable native wireless CarPlay: vehicle-confirmed test2 runtime, AID maps/guidance, OEM RHD/LHD refresh/cache, 40 FPS / IDR8 / 150 ms tuning defaults. Unified saved-layer/reboot upgrades from v1.5.3/v1.5.4 and wireless candidates, complete OEM restore and combined diagnostics export. v1.5.4 wired features retained; wireless media and full Android Auto validation remain pending. | [MU1367-v1.5.4](https://github.com/tomasz-twardzicki/MHI2-Carplay-Maps/releases/tag/MU1367-v1.5.4) |
| [MU1367 / 791 v1.5.4](https://github.com/tomasz-twardzicki/MHI2-Carplay-Maps/releases/tag/MU1367-v1.5.4) | 2026-11-17 | Stable release on v1.5.3 (ZIP `c56fa518…`): the AID follows the OEM arrival-time setting during CarPlay guidance (unit clock plus remaining time), and a Toolbox stream test sets any fps 20–40 and key frame every 5–15 frames. Video bridges and feeder rebuilt from the v1.5.3 sources with a newer compiler. Verified off the unit, not yet tested in a car. |
| [MU1367 / 791 v1.5.3](https://github.com/tomasz-twardzicki/MHI2-Carplay-Maps/releases/tag/MU1367-v1.5.3) | 2026-11-16 | Stable release of the vehicle-tested v1.5.3-e build (ZIP `011d37a7…`): startup animation on the AID (once per boot by default, every connection or off) and video-bridge priority 14. Fix: after the clip, the bridge notes which frames to skip before requesting the key frame, so a fast answer is never skipped. Android Auto included, not yet fully tested. |
| [MU1367 / 791 v1.5.3-e](https://github.com/tomasz-twardzicki/MHI2-Carplay-Maps/releases/tag/MU1367-v1.5.3-e) (pre-release) | 2026-11-15 | Startup animation: a built-in 4.2 s App-Connect clip plays on the AID before the live CarPlay map (MU UI: once per boot by default, every connection, off; with Tuning it replaces the no-op Wireless CarPlay (test) row; not for Android Auto). Both video bridges run at priority 14 (was 10, the navigation renderer's) to keep the map fed while reversing. Everything else as v1.5.2 (ZIP `28de02d3…`). No vehicle result yet. | `MU1367-v1.5.2` |
| [MU1367 / 791 v1.5.2](https://github.com/tomasz-twardzicki/MHI2-Carplay-Maps/releases/tag/MU1367-v1.5.2) | 2026-11-14 | Stable release of the vehicle-tested v1.5.2-e build (ZIP `63e9f01b…`). 40 fps / IDR 5 is the default map stream (25/30/40 fps choices; saved 20 or 27 fps run as 40); P4521 no longer experimental; new Tuning entries list saved snapshots of earlier installations and remove them one at a time or all at once. Android Auto included, not yet fully tested. Guidance, audio, reader and video bridges byte-identical to v1.5.2-e; updates from v1.4.6/v1.5.x use the two-stage install. | `MU1367-v1.4.6` |
| [MU1367 / 791 v1.5.2-e](https://github.com/tomasz-twardzicki/MHI2-Carplay-Maps/releases/tag/MU1367-v1.5.2-e) (pre-release) | 2026-11-13 | Map-only view declares v1.2.2's taller safe area (160,20,480,440, was 200,96,400,364) for a closer, lighter map with smaller frames; video-bridge backlog limit 2048 TS packets (about 250 ms, was 1024) for every stream setting, so large frames at 27/5 no longer cause latency resets. Everything else as v1.5.1-e; updates from v1.5.x use the two-stage install. No vehicle result yet. | `MU1367-v1.5.1-e` |
| [MU1367 / 791 v1.5.1-e](https://github.com/tomasz-twardzicki/MHI2-Carplay-Maps/releases/tag/MU1367-v1.5.1-e) (pre-release) | 2026-11-10 | Android Auto on the AID, installed by the same action as CarPlay: Google Maps picture over the head unit's MOST path and native VW turn arrows with distance; menu entries to switch the Android Auto map off and on. Replaces v1.5.0-e (same day, withdrawn): its cluster map froze after a stream hiccup until a reconnect; Android Auto now uses its own bridge build that keeps showing frames, and the diagnostics export includes the Android Auto status files. Rebuilt the same day (ZIP `54dfbbab…`, replacing `444b4c2f…`): the CarPlay video bridge reclaims the MOST output from the factory encoder during boot instead of exiting (the map dropped out about 18 s after every boot) and is now built from source; updates from v1.5.0-e use the two-stage install. Based on stable v1.4.6. No vehicle result for this package yet. | `MU1367-v1.4.6` |
| [MU1367 / 791 v1.4.6](https://github.com/tomasz-twardzicki/MHI2-Carplay-Maps/releases/tag/MU1367-v1.4.6) | 2026-11-10 | Stable release of v1.4.6-e (ZIP `91d2530c…`). New defaults: 27 fps / IDR 5 map stream (20/25/27/30/40 fps choices kept) and compressed album artwork installed by default. Guidance, audio and reader byte-identical to v1.4.6-e. Known issue: wheel-arrow zoom over a wireless adapter also opens the factory menu. | `MU1367-v1.4.5` |
| [MU1367 / 791 v1.4.6-e](https://github.com/tomasz-twardzicki/MHI2-Carplay-Maps/releases/tag/MU1367-v1.4.6-e) (pre-release) | 2026-11-09 | Right U-turn lane arrows in left-hand traffic; Apple Maps guidance kept when the phone alternates app names; 25 fps / IDR 5 default with 20/25/27/30/40 fps choices; optional compressed album artwork. | `MU1367-v1.4.5` |
| [MU1367 / 791 v1.4.5](https://github.com/tomasz-twardzicki/MHI2-Carplay-Maps/releases/tag/MU1367-v1.4.5) | 2026-11-09 | Stable release of v1.4.5-e, byte-identical to its current ZIP (`aa2a3dce…`, with the optional artwork refresh test under Tuning). Known issues: U-turn lane arrows point left in left-hand traffic; Apple Maps on some phone languages updates arrows and lanes a few turns late; wheel-arrow zoom over a wireless adapter also opens the factory menu. | `MU1367-v1.4.4` |
| [MU1367 / 791 v1.4.5-e](https://github.com/tomasz-twardzicki/MHI2-Carplay-Maps/releases/tag/MU1367-v1.4.5-e) (pre-release) | 2026-11-05 | Show the factory calculating symbol during reroutes and keep distance, bar, road and arrival data; straight direction-to-destination placeholder; optional 25 fps / IDR 5 map stream. | `MU1367-v1.4.4` |
| [MU1367 / 791 v1.4.4](https://github.com/tomasz-twardzicki/MHI2-Carplay-Maps/releases/tag/MU1367-v1.4.4) | 2026-11-05 | Stable release of v1.4.4-e, byte-identical ZIP (`264c298f…`). Known issue: Apple Maps arrows and lanes were lost in one test whose phone switched source names; one other tester reports Apple Maps working. Waze has no vehicle result. | `MU1367-v1.4.3-1` |
| [MU1367 / 791 v1.4.4-e](https://github.com/tomasz-twardzicki/MHI2-Carplay-Maps/releases/tag/MU1367-v1.4.4-e) (pre-release) | 2026-11-04 | Hold quiet Apple Maps routes for up to 3 minutes of phone silence instead of resetting after 5 s. Reject a malformed phone message on its own. Add `guidance-evidence.txt` diagnostics. Renew the reader-recovery budget after 10 fault-free minutes (ceiling 64 per boot). Installer shows numbered progress and one final reboot request, and adds a **Reboot unit** menu entry. | `MU1367-v1.4.3-1` |
| [MU1367 / 791 v1.4.3-1](https://github.com/tomasz-twardzicki/MHI2-Carplay-Maps/releases/tag/MU1367-v1.4.3-1) | 2026-11-04 | Stable release of the vehicle-confirmed v1.4.3-e reader fix, byte-identical ZIP (`3ecb5304…`). A 2 h 30 min guided drive recorded two automatic worker recoveries. | `MU1367-v1.4.3` |
| [MU1367 / 791 v1.4.3-e](https://github.com/tomasz-twardzicki/MHI2-Carplay-Maps/releases/tag/MU1367-v1.4.3-e) (pre-release) | 2026-11-03 | Fix native guidance disappearing after extended operation: the capture showed the native guidance worker failing (`reason=3`). The reader now clears guidance, confirms the failed worker exited and starts a replacement, at most three times per boot after 1/2/4 s. It requires a fresh baseline and fresh phone data before guidance returns, and keeps a bounded first-failure record. Installed and rolled back with guidance in the same snapshot transaction; v1.4.3 runtime payloads unchanged. | `MU1367-v1.4.3` |
| [MU1367 / 791 v1.4.3](https://github.com/tomasz-twardzicki/MHI2-Carplay-Maps/releases/tag/MU1367-v1.4.3) | 2026-11-02 | Recognize P4521 firmware and allow all current integrated features, retaining the v1.4.2 VW U-turn fix. **P4521 installation remains experimental**, following confirmed vehicle success of the earlier experimental build. Separate P4521 bundles upgrade through retained OEM reset + reboot; integrated v1.4.2 migration is recognized. Runtime payloads unchanged. | `MU1367-v1.4.2` |
| [MU1367 / 791 v1.4.2](https://github.com/tomasz-twardzicki/MHI2-Carplay-Maps/releases/tag/MU1367-v1.4.2) | 2026-11-02 | Fix U-turn lane direction bytes with VW left/right symbols (114/146), from [PR #8](https://github.com/tomasz-twardzicki/MHI2-Carplay-Maps/pull/8). Rebuilt maintained guidance JAR; verified v1.4.1 update/reboot migration and retained snapshots. Factory MU1367 constants and serialization verified; U-turn vehicle result reported on MU1161 + AID 791, MU1367 rendering still awaits acceptance. | `MU1367-v1.4.1` |
| [MU1367 / 791 v1.4.1](https://github.com/tomasz-twardzicki/MHI2-Carplay-Maps/releases/tag/MU1367-v1.4.1) | 2026-10-31 | Consolidated single install/update; road names, progressing native arrows, lane recommendations, audio metadata/artwork and reconnect recovery; 30 fps/IDR5 defaults; map-only base with optional card runtime + MU controls; archived settings reset, grouped diagnostics/recovery and independent OEM reset. Known test revisions migrate through a checked reboot boundary with snapshots retained. Normal safe area restored; Ottocast card override remains unresolved. Inactive lane blanks are OEM behavior. | `MU1367-v1.4.0` |
| [MU1367 / 791 v1.4.0](https://github.com/tomasz-twardzicki/MHI2-Carplay-Maps/releases/tag/MU1367-v1.4.0) | 2026-10-28 | Native lane guidance: lane order, recommendations and branching exits through the factory renderer; turn cards OFF by default with App-Connect ON/OFF retained; saved preferences preserved; removable fourth layer with verified backups and no-SD rollback. Host/factory-runtime and full OEM-restore checks pass; successful user vehicle testing confirmed, promoted to regular release without changing the ZIP. | `MU1367-v1.3.0` |
| [MU1367 / 791 v1.3.0](https://github.com/tomasz-twardzicki/MHI2-Carplay-Maps/releases/tag/MU1367-v1.3.0) | 2026-10-28 | Exact MU1367 native guidance, audio text and navigation-active adapters; upstream v2 map/mirror UI; App-Connect FPS/IDR and card-layout settings; bounded logging and verified reverse-order recovery. Initial user testing passed, with 30 fps / IDR5 preferred over both 40 fps profiles. | — |
| [MU1427 v1.2.0](https://github.com/tomasz-twardzicki/MHI2-Carplay-Maps/releases/tag/MU1427-v1.2.0) | 2026-10-19 | Native AID/HUD maneuver arrows and OEM-formatted distance; remaining route distance/travel duration on AID; automatic reader/HMI adapter; separate install/removal; turn cards 16 pixels lower. Final-package startup/extended-operation/card-position checks remain pending as described above. | `mu1427-native-guidance` |
| [MU1367 / 790 v1.0.0-experimental](https://github.com/tomasz-twardzicki/MHI2-Carplay-Maps/releases/tag/MU1367-790-v1.0.0-experimental) | 2026-10-15 | Experimental 30 fps and turn cards for the 790 display, narrow/wide/map-only/lowered-card options and original-core fallback. Offline verified; not tested in a 790 car at publication. No native guidance add-on. | `mu1367-790-experimental` |
| [MU1427 v1.1.0](https://github.com/tomasz-twardzicki/MHI2-Carplay-Maps/releases/tag/MU1427-v1.1.0) | 2026-10-14 | Phone-rendered turn card, smoother 30 fps cluster stream, narrow/wide/map-only display options and active-option status. | `toolbox-plaintext-v1.3.0` |
| [MU1427 v1.0.0](https://github.com/tomasz-twardzicki/MHI2-Carplay-Maps/releases/tag/MU1427-v1.0.0) | 2026-10-13 | First on-car working MU1427/791 release: corrected cluster-stream AES key offset, firmware-matched Ignore navigation-active JAR and bootclasspath install/uninstall fixes. | `toolbox-plaintext-v1.2.0` |
| [MU1427 v0.1.0-experimental](https://github.com/tomasz-twardzicki/MHI2-Carplay-Maps/releases/tag/MU1427-v0.1.0-experimental) | 2026-10-09 | Historical initial MU1427 installer/bootclasspath support, verified offline only. Predates the working baseline's AES and Ignore navigation-active fixes; use v1.0.0 or later. | `toolbox-plaintext-v1.1.0` |

The older MU1427 entries reflect a release-tag reorganization: their original
commit targets, downloadable files, embedded build versions and checksums are preserved. In particular,
MU1427 v1.2.0 retains the original `Native_Guidance_v1.0.0.zip` filename and
internal payload version. Older Git tags remain as commit aliases; use the
versioned release links above for downloads.

## Installation

**MU1367:** follow the [complete v1.5.5 guide](./MU1367/integration/INSTALL.md). The steps below are
for **MU1427**.

Use the **full native-guidance MQB Toolbox bundle** described above. The [full installation guide](./MU1427/route-guidance/INSTALL.md) includes recovery commands and the first installation check.

1. **Upgrading from a D-series test:** remove the old test HMI adapter using its existing menu and fully reboot first. If it is already removed, start from that state. **Keep B4 installed** if present; a factory driver restore is unnecessary.
2. Extract the full bundle's contents **directly to the SD root**, then install or refresh the toolbox scripts and menus. Prefer a clean extraction, preserving existing `Log` folders separately. Check that **Customization → CarPlay Maps VC** shows the new author credits and no A–D test entries.
3. Disconnect the iPhone. Select **Install 791 AID 12.3 (AUTO MU)** and wait for `CPMAP_INSTALL_OK`. Existing users should rerun this to receive the lowered default turn card.
4. Select **Install full native guidance (MU1427 only)**. Expect `CPMAP_GUIDANCE_INSTALLED_REBOOT_REQUIRED` or `CPMAP_GUIDANCE_ALREADY_INSTALLED`. This installs the matched driver/config, HMI adapter and automatic reader, preserving unrelated HMI patches.
5. After both installations, exit the toolbox and **fully reboot the unit once**. Confirm the normal OEM cluster map loads before connecting the phone.
6. Connect the iPhone and start phone guidance. Check the CarPlay map/card, native AID/HUD arrows and maneuver distance, plus remaining route distance and travel duration on AID. Guidance should start automatically.
7. For the first full-package check, let guidance run **beyond five minutes**, check the lowered card position, stop guidance and disconnect/reconnect during another route. Confirm clearing, fresh guidance recovery and OEM navigation priority. Check automatic operation again after a full reboot.

For **video only**, use the existing 791 AUTO MU option and fully reboot; the native guidance installation is optional. With the older published video-only ZIP, its original card position remains in use.

Keep stable power during the whole process. Don't remove the card while the unit is writing, and never install or debug while driving.

Optional: **Customization → Navigation → Ignore navigation-active status from smartphone** keeps the factory navigation running in the cockpit while CarPlay navigates. Undo it with **Uninstall Ignore navigation-active** in the same menu.

## Display options

**MU1367 v1.4.5:** use **App-Connect → Virtual Cockpit settings** for stream/map/mirror
choices. Card controls appear only after installing optional card support through
**Tuning**. The base ignores old card-ON preferences. The options below apply to **MU1427**.

**Customization → CarPlay Maps VC → carplay-maps-vc-tuning** switches the cockpit view. Every option runs at 30 fps and needs a full reboot after switching.

| Option | Cockpit view |
| --- | --- |
| **Default** | Map with a narrow turn card, 16 pixels lower in the new bundle |
| **Map + wide turn card** | Same lowered position, wider card |
| **Map only, no turn card** | Map without the card |

The options are read from the SD card (`Custom/carplay_maps_vc/tuning/`), so keep the card available when switching. **Show CarPlay Maps VC status** displays the active option.

The iPhone decides the card's size, and it grows with the guidance content (for example lane guidance). The receiver can't limit it. Technical details and the in-car test history are in [`MU1427/791_AID12.3/tuning/`](./MU1427/791_AID12.3/tuning/).

## Diagnostics and restore

**MU1367 v1.4.5:** use its dedicated **Diagnostics** and **Recovery** submenus.
The independent OEM reset retains snapshots and restores matching firmware files
directly; see [MU1367 recovery](./MU1367/integration/RECOVERY.md). The descriptions
below refer to the **MU1427** package.

- **Collect diagnostics to SD:** writes `Log/cpmap-diag-<time>/` to the card, without modifying the unit. Run it before rebooting, because the runtime logs live in `/ramdisk` and are cleared on reboot.
- **Show CarPlay Maps VC status:** firmware, installed profile and active display option.
- **Show native guidance status:** installed build and reader/HMI counters. During active eligible phone guidance, expect `mode=2 context=0`, increasing ticks/writes and `failures=0 error=0`. The context changes when the phone disconnects or OEM guidance has priority.
- **Disable native guidance now (until reboot):** releases native output immediately and keeps ordinary CarPlay working. No reboot or SD payload is needed to disable; the add-on starts again after reboot.
- **Remove native guidance (reboot):** removes the add-on's startup entries/JAR and restores the OEM iAP2 driver/config. It preserves the base video patch, display choice and unrelated HMI patches. Fully reboot afterwards.
- **Restore factory files:** first removes native guidance if installed, then restores the base video files/runtime through the existing restore procedure. Fully reboot afterwards.

Native guidance does not create the earlier research captures. If the menu is unavailable, the saved MMX controller can disable or remove it without SD; see the [recovery instructions](./MU1427/route-guidance/INSTALL.md#disable-remove-or-restore).

## Repository layout

| Path | Contents |
| --- | --- |
| [`MU1367/lanes/`](./MU1367/lanes/) | Native lane decoder/adapter, card-OFF defaults, build tools, verification and fourth-layer recovery |
| [`MU1367/integration/`](./MU1367/integration/) | Maintained v1.4.5 sources, complete Toolbox, migration, diagnostics and OEM recovery |
| [`MU1367/settings-v2/`](./MU1367/settings-v2/) | Native App-Connect settings, paired map/mirror runtime and v1.3.0 user results |
| [`MU1367/port/`](./MU1367/port/) | Exact MU1367 native guidance/audio/NAI adapters and integration tooling |
| [`releases/MU1367/`](./releases/MU1367/) | Versioned ready-to-use MU1367 bundles, checksums and validation records |
| [`MU1427/`](./MU1427/) | MU1427 notes: the `core.so` AES fix, the display settings, and offline verification against the factory package |
| [`MU1427/791_AID12.3/`](./MU1427/791_AID12.3/) | Standalone MU1427/791 profile: installer, payload, `patch-core-mu1427.py` |
| [`MU1427/791_AID12.3/tuning/`](./MU1427/791_AID12.3/tuning/) | `core.so` display patches, `build-mu1427-cores.sh` (rebuild and verify), test history |
| [`MU1427/NavActiveIgnore/`](./MU1427/NavActiveIgnore/) | MU1427 "Ignore navigation-active" build tooling and jar |
| [`MU1427/route-guidance/`](./MU1427/route-guidance/) | iAP2 driver patches, native HMI adapter/reader, build tools, tests/results and full installation/recovery guide |
| [`releases/CarPlay_Maps_VC_Full_Toolboxes/`](./releases/CarPlay_Maps_VC_Full_Toolboxes/) | Source tree of the full MQB Toolbox package and its SHA-256 manifest |
| [`tests/`](./tests/) | Offline mock-install test |

## Origin and upstream project

CarPlay Maps VC was created by **[omonob (汽车大玩家 / QCDWJ)](https://github.com/omonob)**: the map-video runtime, the steering-wheel controls, the installers and the original toolbox integration. The original project lives at **[github.com/omonob/MHI2-Carplay-Maps](https://github.com/omonob/MHI2-Carplay-Maps)**.

The original release supports these firmware and cluster combinations:

| Firmware | Exact `lsd.jxe` size | 791/794 AID 12.3 | 790 AID 10.5 |
| --- | ---: | :---: | :---: |
| MU1102 | 55,915,411 bytes | ✅ | ✅ |
| MU1367 | 55,840,541 bytes | ✅ | ✅ |
| MU1440 Škoda | 55,840,933 bytes | ❌ | ✅ |

Those original standalone profiles are retained. MU1367/791 also has the
separate integration/settings/lane packages described above. For the other
original profiles, use the upstream project and its releases.

## Thanks and sources

- **[omonob (汽车大玩家 / QCDWJ)](https://github.com/omonob)**: the original [CarPlay Maps VC](https://github.com/omonob/MHI2-Carplay-Maps).
- **[luka-dev](https://github.com/luka-dev)**: CarPlay route guidance research ([mib2q-carplay-rgi](https://github.com/luka-dev/mib2q-carplay-rgi)).
- **[chrzanowy](https://github.com/chrzanowy)**: Android Auto cluster feeder and route translation ([mhi2-aid-carplay](https://github.com/chrzanowy/mhi2-aid-carplay)).
- **[MacsInSpace](https://github.com/MacsInSpace)**: the `gal` cluster-map hook used for Android Auto ([mib-cluster-map](https://github.com/MacsInSpace/mib-cluster-map)).
- **[Mr-MIBonk](https://github.com/Mr-MIBonk)**: M.I.B. (More Incredible Bash), the MIB2 toolbox.
- **Jille & Olli**: the [MIB2 Toolbox](https://github.com/jilleb/mib2-toolbox) whose GEM menus and scripts the SD packages are built on.
- **[Karan](https://t.me/karanldn)**: valuable road tests and feedback.
- Research references: perkthefox/mst2-cluster-nav, fifthBro/mh2p-cluster and brisoleg/e-golf-mib2.

## Support this project

If this project is useful to you and you'd like to support the MU1427 development, you can make an optional contribution via [PayPal](https://paypal.me/ttomcio). Contributions help support the time spent developing, testing and documenting these features. The project remains free and open source; support is entirely optional.

[![Support via PayPal](https://img.shields.io/badge/Support-PayPal-0070BA?style=for-the-badge&logo=paypal&logoColor=white)](https://paypal.me/ttomcio)

## Open-source notice

- Original author of CarPlay Maps VC: **omonob (QCDWJ)**. MU1427 adaptation, native guidance features, display options and documentation in this fork: **tomasz-twardzicki**. Protocol/maneuver adaptations retain **LuKa's** attribution and GPL notices in the source; see the [route guidance research](./MU1427/route-guidance/README.md).
- The integration scripts, build logic and documentation are licensed under the [GNU GPL v3](LICENSE). Redistribution must keep the attribution and license terms and provide the corresponding source as GPLv3 requires.
- MQB Toolbox, Volkswagen, Škoda, Apple, CarPlay, Apple Maps and other third-party components, names and trademarks belong to their respective owners. GPLv3 does not relicense third-party firmware, toolbox or vendor components.
- The full toolbox is bundled only to provide a ready-to-use SD-card layout; upstream files and license notices are kept intact.
- No unit-specific passwords, private keys, K1/K2, `shadow`, NAVDB ciphertext or vehicle-bound data are published.
- This is an independent community project. It is not affiliated with or endorsed by Volkswagen AG, Škoda Auto, Harman or Apple Inc.

## Disclaimer

**All use of this code, these scripts and these packages is at your own risk.**

- Modifying infotainment software can make the unit fail to boot, disable functions, void warranties, or conflict with local regulations.
- Confirm your exact firmware and cluster, keep stable power, and have a tested recovery route before installing.
- Never install, configure or debug while driving, and never let the cockpit display distract you from the road.

The software is provided "as is", without warranty of any kind, express or implied. In no event shall the original author, the maintainers or any contributor be liable for any claim, damage or other liability arising from, out of, or in connection with the software or its use. This applies to anything that comes out of it, including damage to vehicles, hardware, software or data, and any personal injury, financial loss or legal consequences.

---

<div align="center">

MU1427 / AID 791 fork by **[tomasz-twardzicki](https://github.com/tomasz-twardzicki)** · Based on the free, open-source CarPlay Maps VC by **[omonob (QCDWJ)](https://github.com/omonob)** · GPL-3.0

</div>
