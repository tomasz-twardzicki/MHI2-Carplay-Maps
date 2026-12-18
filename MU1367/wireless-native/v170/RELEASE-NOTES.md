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

- Cluster map: a full picture every 20 frames (`alt_keyframe_frames = 20`). 10 left the map smudged, 150 made it
  start late and freeze.
- The receiver's control loop runs at priority 13, its own default. At the template's 10 it waited behind the rest
  of the unit for up to 2.6 s, which made touch lag.

## Unchanged

The v1.5.5 installers, CarPlay layers and home tiles are byte-identical to the published v1.5.5. The v1.6.7-e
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
- Removing the wireless layer deletes its pairing records: pair the phone again after a reinstall.
