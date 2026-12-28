# CarPlay Maps v1.7.2-e — MU1367 / 791

Experimental. CarPlay Maps v1.5.5 plus native wireless CarPlay, installed and removed through one set of actions.
This release is v1.7.1-e with a smoother and more stable map on the cluster, on wireless and on cable.

**Thanks to Karan**, who found, built and measured these changes, and drove most of them on his own car (K4525,
AID 791). All the tuning below is his work.

## Changed

| What | v1.7.1-e | v1.7.2-e | Tested by Karan |
| --- | --- | --- | --- |
| Wireless: keyframe request after this many frames | 5 | 3 | in the car |
| Wireless: cluster map frame rate, up to | 30 fps | 40 fps | in the car |
| Wireless: cluster map position and size | receiver defaults | same as on cable | in the car |
| Both: time between sending a frame and showing it | 100 ms | 200 ms | in the car |
| Cable: one keyframe in this many frames | 5 | 4 | in the car |
| Wireless: keyframe requests while the phone is behind | always sent | periodic ones pause | not yet |
| Cable: priority of the part that collects map frames | 10 | 13, as on wireless | not yet |

- **Far fewer broken frames on fast zoom and turns.** The breakups come from the cluster's own decoder, and each one stays
  visible until the next full picture (keyframe). Keyframes now come more often: about every 4th frame on wireless and on
  cable. The data rate stays well under half of what the link can carry.
- **Smoother map.** Wireless may now draw up to 40 fps, as cable does. The cluster also gets 200 ms instead of 100 ms to
  receive and decode each frame. Waze gains the most. Karan's logs show no late frames, and the extra 0.1 s of delay
  was not noticeable.
- **Steadier cable map when the unit is busy.** On cable, the part that collects map frames had the same priority as VW's
  navigation and menus. Frames sometimes waited up to 0.3 s and then came in a bunch. It now has the priority that
  wireless already had. **Bench tests only, not yet driven.**
- **The wireless map is centred again.** After an iOS update it sat off centre on wireless while cable was fine. Wireless
  now asks for the same map area as cable, without the ETA, manoeuvre and speed limit cards.
- **Touch and zoom should no longer lag for minutes after a reroute.** On one drive the phone fell 30 to 47 commands behind
  after Google Maps rerouted. Taps and steering-wheel zoom arrived 4 to 6 s late until a reconnect, because the receiver
  kept asking for keyframes. It now pauses the routine requests while the phone is 5 or more commands behind. Requests the
  map needs to recover are still sent. The wireless log counts the skipped ones as `kfskip`. **This one has bench tests
  only.** If touch still lags on a drive, please send *Save wireless logs*.

## Update

INSTALL updates **v1.7.1-e and v1.7.0-e** directly and keeps the phone pairing: three INSTALL runs with two restarts. It
also takes off local test builds made on top of v1.7.1-e. See *Update* in START_HERE.md.

Installer changes since v1.7.1-e:

- INSTALL can now take off two v1.6.x wireless layers that were installed on top of each other. Before, it stopped with
  `MULTIPLE_ACTIVE_WIRELESS_LAYERS_PRESERVED`.
- If a TPMS temperature mod's entry in `lsd.sh` blocks that removal, INSTALL takes the entry out and saves a copy. Put the
  mod back after `V172_COMPLETE`.
- INSTALL also notices a restart that an older card still waits for.

## Unchanged

The v1.5.5 installers, CarPlay layers and home tiles on the card are byte-identical to the published v1.5.5. On the unit the
wireless layer replaces the AID bridge and, new in this release, the CarPlay core (`core.so`, patched for the two cable changes). Removing
the wireless layer puts both originals back. A core that is not the v1.5.5 one is left alone. Everything else in the
wireless layer is as in v1.7.1-e.

## Known issues and limits

- This exact package has host and emulator tests only. Karan drove the changes marked
  "in the car" as local builds on v1.7.1-e.
- The cluster map path reset itself in two of Karan's runs: once briefly on cable, and once for longer on wireless while
  CarPlay was in the background. The cause is not known.
- Apple Maps draws the cluster map at about 15 fps by itself. A way to get 30 is known but not included.
- **Overnight Bluetooth loss** (tester, 2026-12-19): the car's Bluetooth trusted list was empty after a night. The cause is
  not known yet. If it happens: pair the phone again, then send *Save wireless logs* from the first start where it fails.
- Whether the phone's Bluetooth audio comes back by itself after a wireless session ends is not confirmed.
- The diagnostics stream test on cable still accepts keyframe intervals from 5 to 15 only.
- AID 790 is not supported; a v1.6.x unit on the 790 profile goes back to 791.
- The main CarPlay screen runs at about 20 fps over Wi-Fi (the phone's choice).
- Home map tile issues as in v1.7.0-e.
