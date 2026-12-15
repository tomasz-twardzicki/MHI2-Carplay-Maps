# Patch 1: home screen with CarPlay

Goal, while CarPlay is connected:

- **1a, audio tile.** Show the CarPlay audio app name and its now playing
  (title, artist, then artwork) instead of the generic CarPlay icon.
- **1b, big tile.** Show the CarPlay map instead of the OEM navigation map
  (the reference photo shows the same idea with Android Auto).

When CarPlay is disconnected, both tiles behave exactly as stock.

## What the firmware does (stock JAR, content `37bb839f…`)

### Home screen model

- `asl.internal.impl.homescreen.HomeScreenServiceFactory.createDescriptors`
  builds `Tile("BigTile")`, then `Tile("SmallTile")` twice. Two more small tiles
  exist only behind a feature flag.
- `TileInstallerImpl.retrieveAvailableApps` lists the candidate apps from the
  CIO dictionary filters `defaultBigTileConfiguration` and
  `defaultSmallTileConfiguration`. `findUserDefinedAppForTile` applies the
  saved user choice (`TileAppPersistence`); otherwise the app at `usageIndex`
  is used. `bindTileApp` binds it through `HostedAppBinder`.
- Each tile can be selected by the user (`TileSelectionServiceImpl`, list +
  500 ms commit). The big tile normally has a single candidate, the nav map.

### Audio tile (small)

- `appadapter.audiotiles.AudioTileSAdapter` is a host. For each entertainment
  context it stores the tile app that registered for it (CIO
  `RegisterEntertainmentTile`, usage `SmallTile`, params `EntertainmentContext`,
  `BindHostedApp`, `TileHeaderButtonAction`). It shows the one for the current
  context.
- For the smartphone contexts the registrant is App-Connect:
  `appconnecttiles.component.AppConnectTileSmallCioHandler`. Its model API
  (`AppConnectModelApiCallback`) carries only role, connection method
  (2 = CarPlay), device name and swap state. Hence the placeholder: the stock
  view has no now-playing data at all.
- The data exists: `DSICarplayListener.updateNowPlayingData(TrackData)` gives
  title/artist/album/duration, `updatePlaybackState(PlaybackInfo)` gives
  `playbackApp` (the app name) and status, and `updateCoverArtUrl` gives the
  artwork. CarPlay Maps' `com.cpmap.audio.TextBridge` already subscribes to
  this DSI for the cluster.

### Big tile

- App-Connect also has a big tile: `AppConnectTileBigCioHandler` registers
  `RegisterEntertainmentTile`/`BigTile` for entertainment contexts 7, 8, 9
  and 10. Its header text is the `App-Connect: <device>` seen in the reference
  photo. So the stock firmware can already put a projection tile in the big
  slot; this unit just does not offer it there.
- The nav map tile does not draw the map itself. The nav engine renders it in
  its own displayable, using the map `Rect` from `asl.internal.navmaptile`,
  and the HMI leaves that area transparent.
- Displayables are composed by the DisplayManager. The HMI controls it through
  `DSIDisplayManagement` (`declareContexts`, `switchContext`, `setPosition`,
  `setDimension`, `setCropping`, `setScaleMode`), wrapped by
  `asl.framework.internal.displaymanagement.ASLDisplayManagementTarget`.
  `/eso/bin/apps/dmdt` (gd/gc/gs/dc/sc/ts) is the matching debug tool.
- CarPlay Maps already decodes the CarPlay **cluster** (alt-screen) map
  stream. It publishes YUV 4:2:0 frames, 1264x640 in 2 slots, to
  `/dev/shmem/carplay_cluster_v1_yuv` (`carplay_yuv_shm.h`). That stream is
  map-only, which is what this tile should show. The main CarPlay screen can be
  on any app.

## Plan

**1a (Java only, HMI JAR).** Patch `AppConnectTileSmallCioHandler`'s
registration for the CarPlay context (connection method 2) so the audio host
binds a media-style tile view, fed from a DSICarplay listener: line 1 =
`playbackApp`, lines 2/3 = title / artist, play state from `PlaybackInfo.status`.
Artwork follows in a second step through the existing cover pipeline. The
view-side fields are still unknown, because the views live in the per-screen
`viewhandler.zip` JXEs (skin1/skin4). Next step: convert the media-tile view
JXE and list its datapool bindings.

### 1a views (skin1 `viewhandler.zip`, 2026-12-10)

How these were read: each view JXE was converted with `luka-dev/jxe2jar`
`9eeb45bb`, with one local fix in `jxe.py`. The converter passes the image's
class count as the bound for constant-pool reference indexes. In a one-class
view JXE that count is 1, so every reference was dropped and javap failed on
`Acms` and `Mvs`. Passing `None` there fixes it. The converted views were then
read with `javap -c`.

| View | Package | Name | Content |
|---|---|---|---|
| `Acms` | appconnecttilesmedia | `AppConnect_Main_S` | `Button_Logo` (source plate, chosen by datapool int 10766 = connection method), `DeviceName` text (datapool string **45848**), `InfoTextArea` (fixed i18n text), `TouchArea` |
| `Acls` | appconnecttilesmedia | large variant | same model |
| `Mvs` | mediatiles | `MEDIATILE_VIEW_SMALL` | `CoverImage`, blurred cover background, `Label_Track`, `Label_Artist`, `StatusText`, source `Icon` |

- String 45848 is written only through
  `AppConnectModelApiCallback._update_getCurrentActiveDeviceName`, which goes
  to the App-Connect tile app's own proxy
  (`proxy.appconnecttilesmedia.AppConnectModelApiCallbackProxy`). The caller is
  `AppConnectTileApiListener.updateCurrentDeviceName`, and
  `updateCurrentConnectionMethod` arrives next to it. Overriding the text there
  changes the App-Connect tiles only, not other device-name users.
- `MediaTileSAdapter` registers `BindMediaTileS` for entertainment context 2
  only. Its labels come from the media app's datapool, so showing it for
  CarPlay would mean writing values that the media app owns.

**1a step 1 (smallest).** Use a patched `AppConnectTileApiListener`. With
connection method 2 and a known track, publish `Title – Artist` in place of
the device name. Otherwise, publish the real device name. The CarPlay plate
and the tile stay stock. Limits: one line of text, and no artwork.

**1a step 2.** A media-style layout (`Mvs`: cover, track, artist) for the
CarPlay context, fed without touching the media app's own datapool values.
Not designed yet.

Both steps load through `-Xbootclasspath/p:`, layered on CarPlay Maps' line
(`docs/framework.md`, not published).

**Step 1 build** (`audio-tile/`, host-tested only, not yet run on the car):
- `tools/PatchApiListener.java` (ASM). Adds two hooks at the start of the
  factory `AppConnectTileApiListener` (class SHA `2682fa31…`, gated). The
  device-name argument goes through `NowPlayingTile.name`, and the raw
  connection method goes to `NowPlayingTile.method` (4 = CarPlay).
- `src/.../NowPlayingTile.java`. A daemon thread reads
  `/ramdisk/pps/iap2/nowplaying` once a second (the same PPS CarPlay Maps'
  artwork reads). With CarPlay connected and not stopped, it shows
  `Title – Artist`; otherwise the device name. On any error it falls back to
  the device name. It re-sends through the stock method, so updates take the
  stock up-event path.
- `build.py` pins the factory class. It writes class version 46 and fails if
  any class references something missing from the J9 library (this J9 has no
  `java.lang.StringBuilder`, so the helper uses `StringBuffer`).
- `control.sh`: status, install, uninstall and recover. Tested by
  `test-control.sh`, which also checks that a later VCMenu token survives
  uninstall.

    python3 patches/01-home-carplay/audio-tile/build.py --java-home <JDK8> --stock-jar <stock.jar> --asm-dir <asm 9.7> --output build/audio-tile
    sh patches/01-home-carplay/audio-tile/test-control.sh build/audio-tile/UITuning.jar
    sh toolbox/test-host.sh && sh toolbox/build.sh dist/p1a-1 build/audio-tile/UITuning.jar

Not covered yet: `PlaybackAppName` (the app name; one text line only) and
artwork (step 2).

**Step 1 on the car (2026-12-10): works.** The tile shows `Title – Artist`.
It stays while paused and goes back when another media source takes over.
Long text is shortened with "…".

**Step 2 build, P1a-2 (2026-12-10, host-tested only):**
- Header: `PatchApiListener` also hooks `_mda_setHeaderVisualization` (records
  the header type) and every return of
  `AppConnectTileSmediaCioVisualizationService.getVisualizationByIndex`
  (class SHA `287156c5…`, gated, 8 returns). Indices 1 and 3 come back wrapped
  in `HeaderVisualization`. That wrapper delegates everything, except that
  `getText()` gives `PlaybackAppName` while CarPlay is connected and playing or
  paused. When the app changes, the thread calls
  `_mda_setHeaderVisualization(<same type>)`, which re-registers the header CIO.
  Stock code uses only the interface, so wrapping is safe.
- Diagnostic for the artwork step (removed again in P1a-3 once answered):
  the loaders of `SkinLiteralPool` and `Acms` as seen from the system loader.
  `/ramdisk/uitune-p1a.status` (hook counters) stays; `control.sh status`
  prints it and copies it to `<sd>/Log/uitune-p1a-status-<n>.txt`.
- No class literals in helpers: `ldc Class` needs class version 49, and the
  JAR is written at 46. The host test under `-Xverify:all` caught this.

    javac -cp build/audio-tile/patched:<stock.jar> -d build/audio-tile-test patches/01-home-carplay/audio-tile/test/com/uitune/tile/NowPlayingTileTest.java
    java -Xverify:all -cp build/audio-tile-test:build/audio-tile/patched:<stock.jar> com.uitune.tile.NowPlayingTileTest
    sh toolbox/build.sh dist/p1a-2 build/audio-tile/UITuning.jar

**Step 2 on the car (2026-12-10): works.** The header shows the app the
iPhone reports: "Spotify", and "Muzyka" for Apple Music (the phone's
language). The name line still works. Status: `header_refreshes=2`,
`errors=0`. Diagnostic: our classes and `AppConnectTileApiListener` are on the
boot loader (`null`). The system loader (`URLAppClassLoader`) can find
neither `SkinLiteralPool` nor `Acms`, so both exist only in the skin JXE
loader. A boot-classpath copy of `Acms` therefore cannot link against
`SkinLiteralPool`. Artwork has to be done at runtime from boot classes,
not by replacing the view.

**Step 3 build, P1a-3 (2026-12-10, host-tested only): cover in place of the logo.**
- `CommonScript.runScriptAppConnectMainSContentShowLogo…` (class SHA
  `cfebf21f…`, gated). Entry hook: the CarPlay image argument (local 4, picked
  for model value 2) goes through `Artwork.logo`. While CarPlay plays and a
  cover is loaded, it returns that cover for every state.
- The cover image is a marker skin `Image`
  (`ScaleImage("uitune-art-<n>", Insets 0, SCALEMODE_INTERPOLATE)`).
  `CachingImageManager.getImageFromCurrentSkin(ScaleImage)` (SHA `be23500e…`,
  gated) gets an entry hook, `Artwork.skin`, that returns the loaded
  `BufferImage` for the marker and null (the stock path) for anything else.
  Both `Image` entry points of the manager go through this method. The logo is
  the `LogoImage` StaticImage. Its UI sizes the drawable to the widget, so
  INTERPOLATE scales the 256 px cover down.
- Source: CarPlay Maps' artwork add-on keeps the current cover as
  `com.cpmap.audio.CoverBridge.picture.path` (same names in every release; on
  the boot loader, like us). It is read by reflection once a second. The cover
  is loaded with `ServiceManager.imageManager.getImageFromResource(path, …, false)`,
  as `DynamicImage` does, retrying once with `file://` on error. The status file
  records which form worked (`art_form`).
- Reference counts: drawables reference and dispose the images they hold
  (`SharedCompositeImageDrawable.setImage`). We pin the last 4 covers and
  release older ones inside `Artwork.skin`, on the thread that updates
  drawables.
- Redraw: the logo script runs when its inputs change (connection type, the
  name string). On each cover change the name text gets a trailing space
  toggled, so the datapool fires and the script re-reads the logo.
- No CarPlay Maps JAR (any release in `releases/` or `dist/`) ships any of the
  four classes we patch.

**P1a-3 car result (2026-12-11): black screen after the reboot.** CarPlay and
other background services kept running. Rolled back with the autostarting
rescue card (`../../rescue/p1a-3-rollback`: a `Swdlautorun.txt` SWDL whose
FinalScript runs the saved uninstall on MMX). Likely cause: the JAR replaced
`CommonScript` (786 KB, every view script) and `CachingImageManager` (every
skin image). `build.py` now refuses any patched class over 64 KB.

**Step 4 build, P1a-4 (2026-12-12, host-tested only): the stock media tile for
CarPlay.** No drawing-path classes. Hooks (all shape-checked, all fall back to
stock on error):
- `AudioTileSAdapter.showEntertainmentTile(int)` (class `94ddd736…`, v49 kept).
  At entry, `MediaTile.context(ctx)`. The tile-view lookup
  `showInteralTileCios.get(ctx)` becomes `MediaTile.tile(map, ctx)`: context 7
  (CarPlay) gets context 2's media tile when it is registered. The header-action
  lookup stays per context, so the header still opens CarPlay.
- `MediaTileSActivity.performInternalTransitionAction0(int)` (`8301155d…`, v46).
  At entry, `MediaTile.action(index)`. While the context is 7, it handles:
  - 1 play/pause: CarPlay `BUTTON_PLAY_PAUSE` (stock sends `SET_PLAYER_STATE`
    to the OEM player);
  - 2 and 3 swipes: CarPlay skip forward/back (direction not verified);
  - 4: `requestUI(UI_MEDIA_NOWPLAYING)`. Stock fires `CURRENT_AUDIO_COMPONENT`,
    which would switch the audio to OEM media.
- `HsmTarget.initializeDSI` (`aa0af288…`, v49). `DUP` and
  `CarPlayDsi.set(Object)` before the `dsiCarplay` store. That class has no
  stock references, so CarPlay's start-up cannot fail on it.
- Data, from the NowPlayingTile thread while the context is 7:
  - the list (all of it is saved first):
    - list 58 (`AVDC_AUDIO_CURRENT_TRACK_INFO`) gets a new collector with
      title, artist, album and a `ResourceLocator(path)` cover, the CarPlay
      Maps `CoverBridge` file;
  - view datapool values, through `ServiceManagerCommon.modelDatapool`:
    - `67672` (source type) = 7, the iPod plate;
    - `33149` (source state) = 0, so status index 0 and the labels show;
    - `46278` (play state) = 1 or 2.
  - On leaving context 7, only values still ours are restored. The media app
    reuses one collector (`TrackInfo.mMetaInfos[0]`), so the identity check
    tells whether it wrote since.
  - Stock calls never run under `MediaTile`'s lock.

**P1a-4 car result (2026-12-13): CarPlay stopped starting.** In sloginfo,
`DSICarplay` registered, then unregistered 10–12 s later, again and again. The
HMI was fine. Cause: `UITuning.jar` is first on the boot class path, and its
copy of `HsmTarget` (made from the factory class) shadowed the `HsmTarget` in
CarPlay Maps' `CarPlayMU1367Audio.jar`. That removed CarPlay Maps' CarPlay
hooks.

**P1a-5** drops the `HsmTarget` patch. `MediaTile.dsi()` reads CarPlay Maps'
`com.cpmap.audio.TextBridge.source.service` by reflection; the field names are
the same in the base and artwork layers. `build.py --carplay-maps <Custom dir>`
fails if any class is shared with a CarPlay Maps JAR.

**P1a-5 car result (2026-12-13): blank audio tile.** Status: `media_context=-1`,
`header_wraps=0`, `media_dsi=true`. `MediaTile` loaded, but the
`AudioTileSAdapter` hook never ran. `AudioTileSAdapter` had been written at class
version 49; every CarPlay Maps class is 46 or 48, so the J9 on the unit most
likely refused it and the tile host died. Uninstall also failed with a read-only
`/mnt/app`: `control.sh` wrote `boot.remove` before `remount` (a bug since P1a-1).

**P1a-6** writes all patched classes at 46 (`build.py` asserts it) and remounts
before the first uninstall write.

Unverified on the car:
- the tile header text: the media tile's own header;
- the swipe direction;
- that view-id datapool writes reach the tile without the ASL mapping;
- the restore when going back to USB/SD/Bluetooth.

### 1b map tile (`map-tile/`, P1b test, host-tested only)

**P1a-6 car result (2026-12-13): media tile works; map never started.** Status:
`map_enabled=true`, `map_runs=0`, `method=4` (CarPlay). That leaves the ring
gate. `MapTile` read the ring header with `FileInputStream`, while the producer
writes it through `mmap`. On QNX a plain `read()` most likely does not see
those writes (not proven). The cptile menu test (mmap) did see the ring move. **P1a-7**
removes the Java ring check. `cptile show 0` now checks the ring through mmap
before it touches the display and exits 7 if it did not move within 1 s.
`MapTile` counts exit 7 as `map_stream_idle` (no failure, retry in 2 s) and
reports `map_last_error`.

**Tap and hold on the map tile (2026-12-15, confirmed on the car with CarPlay Maps v1.5.5-e2).**
v1.5.5-e hooked `NavMapTileActivity` and only while cptile was drawing. On the car the tile
still opened the OEM navigation. Two gaps found in the factory code: the tile header does not
use that activity (`NavMapTileAdapter.execute`, CIO action 1), and the first 2-4 s after a
return to the home screen fell through to stock. Which one the car hit is not known.

- Tap: `NavMapTileAdapter` (`e11695d0…`, v46) is the end of both paths (header, and body
  through model API event 21). `MapTile.open` calls `DSICarplay.requestUI(UI_NAVIGATION)`
  while the CarPlay map is chosen and the last cptile run drew; one touch arrives twice
  (`released` and `clicked`), so a second call within 1 s is swallowed.
- Hold: the tile's view (skin `viewhandler.zip`, `Nm`) has a `TouchArea` that maps `clicked`
  and `released` to event 1234003311, used by no other view. An entry hook on
  `DefaultTouchAreaController.fireEvent` (`432ed30b…`, v46) times the touch for that
  mapping only. 0.8 s or longer switches CarPlay/OEM map on release and swallows the event.
  Every other touch area in the HMI runs the stock code.
- The choice is the file `/mnt/icab/persistent/cpmap-ui/home-map.oem` (present: OEM map).
  Choosing the OEM map ends a running cptile with SIGTERM through `/ramdisk/uitune-map.pid`.
- Status: `map_source`, `map_switches`, `map_taps`.

CarPlay Maps installs both tiles from its own install action since v1.5.5; the
control scripts take the payload from a CarPlay Maps SD path as given.

- `src/cptile.c`: prototype 3 plus `show 0` (no time limit). It stops when the
  HMI leaves the home screen or the ring stops moving for 3 s, and logs once a
  minute in that mode.
- Started by `MapTile` in the P1a-3 JAR (no `lsd.sh` change, no boot script).
  Every 2 s: if `/mnt/app/ui-tuning/02-map-tile/ENABLED` exists, CarPlay is the
  App-Connect connection, it runs
  `run.sh` (`cptile show 0 annexb0`, output to `/ramdisk/uitune-map.run.log`)
  and waits. Off the home screen cptile exits 3 at once, so this polls one
  short process every 2 s while CarPlay streams. Five setup failures in a row
  (exit 4–6) stop it until reboot. A crash after the map was on screen counts
  as a normal run. `run.sh` keeps the last log that is not "not home" in
  `/ramdisk/uitune-map.last.log`.
- `control.sh`: status, install (also replaces an older version), uninstall.
  It needs the P1a-3 JAR installed; the hash is baked in at packaging.
  Tested by `test-control.sh`.

    sh patches/01-home-carplay/map-tile/build.sh <qnx-toolchain> <CarPlay Maps integration/src/runtime/vc-runtime/runtime> build/map-tile
    sh patches/01-home-carplay/map-tile/test-control.sh build/map-tile/cptile
    sh toolbox/build.sh dist/p1a-3 build/audio-tile/UITuning.jar build/map-tile/cptile

### Earlier plan: app name in the header, artwork in place of the logo

- **Header.** The header text ("App-Connect") is not in the tile view. The
  audio host (`AudioTileSAdapter.showEntertainmentTile`) wraps App-Connect's
  `TileHeaderButtonAction` intent in a forwarding CIO, and the frame shows
  that intent's visualization. That comes from
  `AppConnectTileSmediaCioVisualizationService.getVisualizationByIndex`, a
  fixed table: 1 = AppConnectTileHeader, 3 = CarPlayTileHeader, …. The index
  is switched by `AppConnectTileApiListener._mda_setHeaderVisualization` →
  `AppConnectTileComponentHandler.updateHeadervisualization`. Plan: return a
  visualization whose `getText()` is `PlaybackAppName` (PPS) for the CarPlay
  header, and re-set the index when the app changes so the frame redraws.
  Unknown: whether the frame re-reads the text. Needs a car test.
- **Artwork.** `Acms` has no dynamic image widget. `Button_Logo` takes skin
  `Image[]` only. Dynamic pictures use `DynamicImage` + `ResourceLocator`
  (the media tile's `CoverImage`, through
  `ImageManager.getImageFromResource`). The cover file already exists:
  CarPlay Maps' `CoverBridge` fetches it to `/var/app/icab/tmp/cpmap-art-*`
  and serves `new ResourceLocator(path)` to the cluster. Adding the widget
  means overriding the view class `generated…appconnecttilesmedia.view.internal.Acms`.
  View classes load through `JxeSkinClassLoader` → `FileManager.loadClass`
  from the viewhandler JXE, so whether a boot-classpath copy wins is unknown.
  Static reading of `XIPClassLoader` says a boot copy wins (parent first).
  But `SkinLiteralPool` lives only in the skin's CommonClasses JXE, so a boot
  copy of `Acms` could not resolve it. An unchanged override would break the
  tile, so P1a-2 ships the read-only diagnostic above instead. The override
  (P1a-3) must reach `SkinLiteralPool` by reflection and match the active
  skin.


**1b (native + Java).** A small renderer, derived from the CarPlay Maps mirror
receiver's shm → GLES path, creates a new displayable on display 0 and draws
the shm frames, cropped to the map area. A Java hook places that displayable
over the big-tile rect only while the home screen is active and CarPlay is
connected:

1. When the home context is active and CarPlay is connected, swap the nav-map
   displayable for ours in that context (or add ours to it), via
   `declareContexts` / `switchContext`.
2. Call `setPosition` / `setDimension` to the big-tile rect.
3. Restore the stock context on disconnect, on leaving the home screen, and on
   HMI start.

Touch on the tile opens CarPlay full screen (stock App-Connect header
action). No touch is forwarded into the tile map.

## Unknowns that probe 1 answers

| Needed for | Question | Probe output |
|---|---|---|
| 1b | Displayable IDs, sizes and types on display 0 (HMI, nav map, CarPlay video) | `dmdt-gd.txt` |
| 1b | Context IDs and their displayable lists: home vs CarPlay full screen vs nav | `dmdt-gc.txt` |
| 1b | Big-tile rect in pixels | `screen-*.png` (home) |
| 1b | Does the cluster stream keep running while the MU shows the home screen? | `shm.txt` timeline (inconclusive, see results) |
| all | Exact firmware and CarPlay Maps build/state, current `lsd.sh` boot line | `identity.txt` |

The probe changes nothing on the unit. (The probe toolbox is not published.)

## Probe 1 results (car, 2026-12-08)

Unit: JXE `09167f1d…` (exact gate), profile MU1367/791, CarPlay Maps
`MU1367-integration-7262b3242a11` plus its overlays. `lsd.sh:452` is the single
CarPlay Maps `-Xbootclasspath/p:` line.

| State | Display 0 context | Displayables |
|---|---|---|
| Home, no phone | 1 | 16 HMI over 19 MAPVIEWER (both 1280x640 windows) |
| Home, CarPlay connected | 1 | same; 59 does not exist yet |
| CarPlay full screen | 71 | 16 HMI over 59 EXTERNAL_SMARTPHONE (`stream`, 0x0) |

- The home map tile is not its own displayable. It is a transparent hole in
  the HMI layer over the full-screen MAPVIEWER, in context 1. That same
  context is used by the full-screen nav map, so 1b may only change it while
  the home screen is up.
- Big-tile rect, measured from the screenshots: **x 20–874, y 75–619
  (855x545)**. The CarPlay frame is 1264x640, so a center crop to 1004x640
  scaled by 0.852 fills it.
- Displayable 59 only exists while CarPlay is in the foreground. The CarPlay
  main video cannot be reused at home, so 1b has to draw the cluster stream.
- With CarPlay connected the audio tile shows the stock placeholder icon and
  the device name. That confirms the 1a target.
- `dmdt ts` does not capture `stream` displayables (CarPlay full screen saves
  as white), so screenshots can't confirm CarPlay pixels.
- **Still open:** whether `/dev/shmem/carplay_cluster_v1_yuv` updates on the
  home screen. `ls -l` shows a fixed mtime (shm writes don't touch it); only
  the link count changed (2 to 3) once CarPlay connected. Probe 2 answers it
  from the shm tap's own log (`/ramdisk/cpvc-mirror-tap.log`, one `progress`
  line per 300 published frames). The tap publishes only with the cluster in
  mirror mode (`vc_map_mask` bit 0 clear, `vc_mirror_mask` bit 0 set), and
  only frames that pass through the stock CarPlay video mixer, so if the phone
  stops the main stream while the MU shows the home screen, the tile has no
  source from this path.

## Acceptance (vehicle)

- CarPlay off: home screen identical to stock (tile choice, map, audio tile).
- CarPlay on, audio playing: the audio tile shows the app and track within 1 s
  of a track change; pause/resume updates it.
- CarPlay on, home screen: the big tile shows the CarPlay map, with no black
  flash when entering or leaving it and no leftover video on other screens.
- Reverse camera, popups, CarPlay full screen and nav full screen all look
  stock.
- Rollback restores identical bytes; after a reboot the unit is stock.

## Probe 2 results (car, 2026-12-08)

The cluster was in CarPlay **map** mode (the mirror tap logged `active=0,
frames=0` throughout). The `prefs.txt` capture failed: QNX `grep` has no `-H`.
That is fixed in the probe source.

| Stream | CarPlay full screen | Home screen |
|---|---|---|
| Main 1264x640 (`cpvc-mirror-tap.log`) | configured | **closed** when leaving CarPlay (`close` at t=376.3 s) |
| Alt screen 800x480 H.264 (`carplaymaps-video.log`, `alt-*-frame`) | 2986→3681 in 31.9 s, **21.8 fps** | 5222→5921 in 31.6 s, **22.1 fps** |

- The main CarPlay stream stops when the MU leaves CarPlay, so the shm path
  can't feed the tile.
- The CarPlay instrument-cluster stream (alt screen, 800x480 H.264, the one
  `altscreen-most-bridge` sends to the cluster) keeps running unchanged on the
  home screen. **That is the 1b source.**

### 1b, revised

A native tile renderer decodes a second copy of the alt-screen H.264 stream on
the MU and draws it into a new displayable on display 0, at the big-tile rect.
The main-video decoder is idle while the home screen is up. Scale: 800x480 to
fill 855x545 is x1.135 (908x545), cropping 26 px per side. Open questions for
the next probe/prototype:

1. Where to tee the H.264 access units: in the existing `carplaymaps-video`
   hook, before the MOST bridge, as a second ring next to the bridge ring.
2. Whether NvMedia/NvSS allows a second decoder instance while the cluster
   path is active, and its cost on the MU (CPU, memory).
3. The stream only exists in map mode. In mirror mode the tile falls back to
   stock.
