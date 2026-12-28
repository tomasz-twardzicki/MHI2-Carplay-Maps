# CarPlay Maps v1.7.3 — MU1367 / 791

Stable release. CarPlay Maps v1.5.5 plus native wireless CarPlay, installed and removed through one set of actions.
This release is v1.7.2-e with the car's GPS over wireless and five stability fixes.

**Thanks to Karan**, who found the causes in extensive tests on their own car (K4525, AID 791), wrote or adapted every
change below, and sent the logs, source and test builds this release is made from.

## Changed

| What | Karan's test in the car |
| --- | --- |
| Wireless: the phone gets the car's GPS position, as on cable | driven, 36 minutes in Waze and Google Maps |
| Cluster map comes back after a reconnect | the hang came back twice and was caught both times |
| Cluster no longer sticks on its loading screen after a short ignition off | three ignition changes, all fine |
| First wireless connection after a restart no longer drops | one restart, fine |
| CarPlay no longer stays frozen for minutes when the phone stops answering | installed, the freeze has not come back yet |
| Going from cable to wireless connects at the first try | cause found in the logs (4 of 7 switches failed); the new wait is not tried in a car yet |

- **Car GPS over wireless.** On cable, the phone always got the position from VW's navigation. Over wireless it had to use
  its own GPS. Now it gets the car's position about once a second, and Karan reports that the arrow sits better on the road.
  A position that is stuck or lags behind is not sent. You can switch it off in the Wireless menu.
- **Cluster map after a reconnect.** The unit's display command sometimes never returned, and the cluster then stayed on
  VW's map until a restart. The command is now ended after 3 seconds and tried again. This also applies on cable.
- **Cluster and ignition.** The cluster restarts with the ignition. In one case it hung on its loading screen until the car
  went to sleep, most likely because the picture source changed while it was starting. Now VW's map takes over as soon as
  the ignition goes off, and CarPlay's map returns 15 seconds after it goes on at the earliest. This also applies on cable.
- **First connection after a restart.** The phone asks the hotspot for its old address, got no answer, and dropped the
  connection a few seconds later. The hotspot now answers. This is chrzanowy's fix from the open receiver, which v1.7.2-e
  still had switched off. You can switch it off in the Wireless menu.
- **Frozen CarPlay.** Taps and zoom could stay dead for minutes while picture and sound went on, because the phone had
  stopped answering. The session now ends after about 13 seconds so that the phone can reconnect. During a call it waits
  until the call is over. Why the phone stops answering is not known.
- **From cable to wireless.** About 8 to 15 seconds after the cable comes out, the unit's Apple authentication chip does not
  answer. Wireless came back after 6 seconds, so the phone often connected in that gap and was dropped, and CarPlay took 35
  to 75 seconds to return. Wireless now waits 16 seconds. The switch should take about 25 seconds every time. A lucky switch
  used to take 13.

## Also confirmed

Karan also tested the change that v1.7.2-e shipped with bench tests only: the higher priority for the cable's cluster map.
Gaps of more than 150 ms between frames went from 22% to none.

## Update

INSTALL updates **v1.7.2-e, v1.7.1-e and v1.7.0-e** directly and keeps the phone pairing: three INSTALL runs with two
restarts. It also updates Karan's local test builds, and still installs over stock units, v1.3.0 to v1.5.5, v1.6.x wireless
and the v1.6.8-e test builds. See *It installs over* in START_HERE.md.

## Known issues and limits

- This exact package has host and emulator tests only. Karan tested the changes as local builds on top of v1.7.2-e. The
  drives were with the GPS part; the first four fixes were tested
  parked, and the longer wait after the cable has not been tried in a car.
- Not in a car yet: sending the first position at once when the car sets off.
- The speed shown in the map app follows slowly and may read about 4% low over wireless. The GPS has not been compared with
  cable on the same road yet.
- An ignition off of only a few seconds can be over before VW's map has taken over. It was fine in Karan's test.
- The cluster map path reset itself in two of Karan's earlier runs: once briefly on cable, and once for longer on wireless
  while CarPlay was in the background. The cause is not known.
- Apple Maps draws the cluster map at about 15 fps by itself.
- **Overnight Bluetooth loss** (tester, 2026-12-19): the car's Bluetooth trusted list was empty after a night. The cause is
  not known yet. If it happens: pair the phone again, then send *Save wireless logs* from the first start where it fails.
- Whether the phone's Bluetooth audio comes back by itself after a wireless session ends is not confirmed.
- The diagnostics stream test on cable still accepts keyframe intervals from 5 to 15 only.
- AID 790 is not supported; a v1.6.x unit on the 790 profile goes back to 791.
- The main CarPlay screen runs at about 20 fps over Wi-Fi (the phone's choice).
- Home map tile issues as in v1.7.0-e.

## Credits

- **Karan**: all changes in this release, the analysis behind them and the car tests.
- **devkapa**, [mib2-wireless-carplay](https://github.com/devkapa/mib2-wireless-carplay) (GPL-3.0): the idea and message
  layout for sending the car's GPS over wireless.
- **chrzanowy**: the open wireless receiver, and the fix for the first connection after a restart.

## Unchanged

The v1.5.5 installers, CarPlay layers and home tiles on the card are byte-identical to the published v1.5.5. On the unit the
wireless layer replaces three CarPlay Maps files: the AID bridge, the CarPlay core and, new in this release, the program that
switches the cluster map. Removing the wireless layer puts all three back. A core or switching program that is not the v1.5.5
one is left alone.
