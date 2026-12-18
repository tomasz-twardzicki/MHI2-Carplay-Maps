# CarPlay Maps v1.7.0-e — MU1367 / 791

Experimental. CarPlay Maps v1.5.5 plus native wireless CarPlay, installed and removed through one set of actions.

## New

- **Native wireless CarPlay** with the open receiver (GPL-3.0, based on chrzanowy/mhi2-wireless-carplay, ported to
  MU1367): main screen, touch, sound, microphone, the CarPlay map on the AID, turn guidance in the AID, song title,
  artist and cover in the AID and on the home-screen media tile. The closed receiver of v1.6.x is not used.
- **One INSTALL** for everything. It installs over OEM, v1.3.0–v1.5.5 and v1.6.x, and over earlier open-receiver
  test builds and the v1.6.8-e test builds (test1 to test5-r3). Each run does the next step and asks for a restart where one is needed. The safety starts of the test
  builds (check start, radio test, trial start, keep) are part of it and need no separate menu.
- **One removal path**: *Remove latest update only* and *RESTORE OEM* take the wireless layer off first, then work as
  in v1.5.5 (or as in v1.6.7-e on a unit that still has a v1.6.x layer).

## Wireless settings, from the test drives

- Cluster map: a full picture every 5 frames (`alt_keyframe_frames = 5`), as the car's own navigation sends to the
  cluster. 20 was better but not perfect, 150 made the map start late and freeze.
- Cluster map: the program that forwards the map to the cluster stamps each frame from the car's own clock, a fixed
  0.1 s ahead, instead of from the phone's clock, as the car's navigation encoder does. It is CarPlay Maps' own
  bridge (v1.5.5 source) with that one change. The wireless layer puts it in place of the v1.5.5 bridge and puts the
  original back when it is removed, so while wireless CarPlay is installed it is also used on **cable**.
  Drive test (openwl-s3-r5, same layer): "almost perfect".
- The receiver's control loop runs at priority 13, its own default. At the template's 10 it waited behind the rest
  of the unit for up to 2.6 s, which made touch lag.

## Unchanged

The v1.5.5 installers, CarPlay layers and home tiles on the card are byte-identical to the published v1.5.5 (the
wireless layer swaps only the AID bridge on the unit, see above). The v1.6.7-e
`Custom/` folder is included unchanged, only to take a v1.6.x layer off. Only the Toolbox menus and the SD entry
scripts are new, plus the `carplay_mu1367_v170` step runner and the wireless layer.

## Known issues and limits

- Tested in one car (K4525, iPhone, Apple and Google Maps). P4521, the v1.6.x removal path on a real unit and
  installs from OEM have host and emulator tests only.
- AID 790 is not supported; a v1.6.x unit on the 790 profile goes back to 791.
- The CarPlay screen still renders at about 20 fps over Wi-Fi (the phone's choice); touch to picture is about 0.2 s.
- The home map tile can stay drawn over the parking-assist view (UI-Tune, open).
- The home map tile's helper crashes when the tile closes and leaves a core dump in `/mnt/ota/system/core`
  (UI-Tune, open, harmless so far).
- Day/night on the latest iOS releases: as in v1.5.5.
- Seen in the r5 drive: the home map tile once ignored touch until it was refreshed; CarPlay touch now and then reacts
  late; tapping the CarPlay home/menu button often starts Siri instead (a late "release" reads as a long press).
- Removing the wireless layer deletes its pairing records: pair the phone again after a reinstall.
