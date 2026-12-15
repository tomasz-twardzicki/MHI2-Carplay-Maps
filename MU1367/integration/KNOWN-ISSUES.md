# Known issues and planned work

## Day/night and native wireless (v1.5.5)

- **Day/night on the latest iOS releases.** The CarPlay map on the AID, and so on the home
  screen, may not follow the car's day/night mode. A fix is in progress; it is not in v1.5.5.
- **Native wireless CarPlay** is not part of v1.5.5. It is being actively worked on and the
  next wireless release will follow in the near future.
  v1.5.5 refuses to change a unit that has a v1.6.x wireless layer installed.

## Arrival time and stream test (since v1.5.4)

- Not yet tested in a car. If the AID still shows a duration with **arrival time**
  selected, or a wrong time, send a diagnostics export: `adapter-status.txt` shows the
  setting (`eta_setting=`) and the clock (`eta_clock_min=`) the guidance bridge saw.
- Arrival time sends the time of day only. An arrival on a later day shows as a clock
  time without the date.
- The stream test sets what the core asks of the phone. The phone may deliver fewer frames
  than asked, especially at the higher rates.

## Startup animation and bridge priority (since v1.5.3-e)

- Tested in a car with v1.5.3-e. At the end of the clip, the AID decoder switches from
  the clip's stream (Constrained Baseline, 800×480) to the phone's stream on a key frame
  the bridge requests. v1.5.3 fixes a rare case where that key frame was skipped and the
  clip's last frame stayed on the AID. If the map ever stays grey or blocky after the clip, set
  **Startup animation > Off** (which starts exactly as v1.5.2) and send a diagnostics
  export.
- The clip adds about 4.2 s before the first live map frame on the connections where it
  plays. Android Auto has no clip.
- With Tuning installed, **Wireless CarPlay (test)** is no longer in the MU UI. It only
  saved a value that nothing read; wireless CarPlay is unaffected.
- The bridge runs at priority 14 (was 10, like the navigation renderer), to shorten the
  stalls while reversing. Reports from more drives are welcome. If a reverse still
  stalls, the bridge log's `drops`, `write_us_max` and `latency-reset` values around the
  `RVC active` line in sloginfo show whether the bridge or the MOST link was waiting.

## isoTX2 open/close flood in sloginfo (under investigation)

- After CarPlay takes the AID map at boot, the factory video encoder keeps trying to
  open the MOST video output about 20 times a second, for the whole drive. Each attempt
  logs two `devp-iso-mmx[isoTX2]` lines. This fills the slog buffer: a normal export
  covers only about the last 6 minutes. Each attempt costs very little CPU; the main
  cost is the lost log history.
- A tester's v1.5.2-e boot without the flood had CarPlay take the map before the
  navigation created its cluster window. The factory encoder then never started.
  Whether CarPlay wins depends mostly on when the phone appears during boot: the
  supervisor already takes the map as soon as the CarPlay video stream is ready. There
  is no video to show earlier, when the phone is only detected. Handing back to the
  VW map on disconnect stays as it is.

## Stream default and saved snapshots (v1.5.2)

- 40 fps / IDR 5 is the default; the MU UI offers 40, 30 and 25 fps. A saved 20 or
  27 fps choice from v1.4.5-e to v1.5.2-e runs and shows as 40 fps. Before rolling back
  to v1.4.5 or older, select 30 or 40 fps again (see INSTALL.md).
- **Tuning > Saved snapshots** deletes old copies for good. The installed layers keep
  their own snapshots, so rollback and the OEM reset still work, but an older state
  kept only in a removed snapshot cannot be restored afterwards. Copy snapshots off the
  unit first if you may need them.

## Map safe area and bridge backlog (since v1.5.2-e)

- The map-only view uses v1.2.2's taller safe area (160,20,480,440). The phone app
  decides how to frame the map. v1.5.2-e car tests showed very good results; parts of
  the map near the top edge or next to the dials can sit under the cluster graphics.
- The bridge waits for 2048 queued TS packets (about 250 ms) before it drops the
  backlog and asks for a key frame (was 1024, about 125 ms). During a real stall the
  picture can lag by up to about 250 ms before it resets.

## CarPlay video bridge at boot (since v1.5.1-e)

- On every boot the factory video encoder briefly takes the MOST video output about
  15 s after the CarPlay bridge has started. v1.5.1-e's bridge takes it back
  (`most-reclaim` in the bridge log) instead of exiting. The reclaim is tested off-unit
  with a simulated failure; v1.5.2-e then ran in cars with very good results. The cause is read from one complete boot log and matches all
  three boots in the 2026-11-10 exports. A short picture hiccup during the reclaim is
  expected. If the reclaim fails, the bridge exits and the supervisor restarts it as in
  earlier releases.
- The boot itself runs the head unit at 92–98% CPU for about the first minute (factory
  navigation, speech, HMI and radio services starting together). After that it is about
  16–25% parked and 25–60% while driving. The CPU load did not cause the bridge exit.
- The bridge is now built here (clang with the pinned QNX 6.5 SDK linker) instead of
  the upstream GCC 4.9.4 binary. Report any change in CarPlay map smoothness against
  v1.4.6.

## Android Auto (since v1.5.0-e, not fully tested)

- **Android Auto support is included but not yet fully tested on MU1367.** CarPlay is
  the tested path; please report Android Auto results with a diagnostics export. The hook's P4521 profile matches both MU1367
  trains' factory `gal` exactly and was car-tested upstream; the hook + feeder +
  route path was car-tested on MU1161 / AID 791 by chrzanowy/mhi2-aid-carplay.
- The stream starts about 5 s after the phone connects. The phone sends one key
  frame per session and asking for another breaks its session. v1.5.1-e's Android
  Auto bridge therefore keeps showing frames after a gap or MOST backlog instead of
  waiting for a key frame (v1.5.0-e froze there until a reconnect); such a moment may
  show brief artifacts instead. A dark start still needs a reconnect.
- First car test (Huawei VOG-L29): USB `CRC_ERR|STALL` disconnects and 13–17 fps on
  the main screen. A weak USB link limits both Android Auto video streams.
- No VW arrow for the first ("depart") step; no remaining distance, arrival time,
  lanes or road name from Android Auto. Track title and artwork stay CarPlay-only.
- The MU menu frame-rate and turn-card settings do not apply to Android Auto
  (30 fps, map only). The cluster map on/off setting does.
- The menu's **RESTORE OEM** removes Android Auto first. The independent reset run
  without the menu (`RUN_RESTORE.sh`) predates it and leaves the `gal` wrapper (which
  then runs the factory `gal`); run the saved Android Auto `uninstall` (see INSTALL.md).
- Wireless Android Auto adapters are untested.

## Ottocast Mini Pico turn card

The base requests a map-only scene with ETA/card/speed-limit overlays disabled.
Cable behavior follows this request. The Mini Pico may continue displaying its
own turn card, and the MU card setting does not reliably control it.

Offline analysis of the supplied **Mini** firmware found a show-UI handler that
substitutes a fixed `maps:/car/instrumentcluster` URL, plus a separate request-UI
handler that ignores the incoming URL. This is the leading explanation for the
Pico result; the supplied image is a different model/build, so the precise Pico
implementation remains unverified. See `evidence/MINI-FIRMWARE-2026-10-31.md` in
the source tree. No adapter firmware patch is included.

The right-edge safe-area experiment moved part of the card out of view but also
moved the map/car position off-center. v1.4.1 restores the normal safe area. A
safe-area hint does not discard an overlay already encoded into a video frame.
Further suppression work should target the adapter's URL/scene forwarding or a
verified adapter firmware patch rather than compromise the map layout.

## Lane rendering

The user confirmed that blank slots for unused lanes match OEM navigation.
Lane directions/recommendations are retained in the data path and diagnostics,
but drawing outline arrows for every unused lane would require further rendering
work. It is not a missing-data fix or a release acceptance requirement.

## Navigation TODO

- Refine native maneuver symbols for the initial guidance phase. The fallback
  with no maneuver is now the straight DIRECTION_TO_DESTINATION arrow. It cannot
  point at the destination: iAP2 supplies no destination position or bearing.
- v1.4.5 reroute handling awaits a vehicle check: a reroute (captured as states
  1, 5, 0, 3, 1) shows CALC_ROUTE and holds the distance, bar, road and route totals
  until the phone reports a nonzero distance. That wait is capped at 20 s, or 5 s of
  phone silence, so the calculating text can outlast the phone's real calculation.
  Whether the AID draws the bar on that symbol and how Apple Maps reroutes are both
  unconfirmed.
- Show the road/intersection name above the native arrow when supplied. The
  existing current-road name in the ETA bar is a separate implemented feature.
- Validate Apple Maps and Waze. See the section below.
- **Wheel-arrow zoom over a wireless adapter also opens the factory cluster menu.**
  The zoom bridge only observes the up/down keys, so the factory HMI still receives
  every press. Holding back short presses is only safe while the CarPlay map tab is
  showing; which cluster context identifies that tab has not been captured yet.
- Consider custom unused-lane outlines after the OEM rendering path is settled.

## Apple Maps and Waze (to be validated)

With some phone languages Apple Maps alternates between two app names within a
session, for example "Apple Maps" and "Mapy Apple". Up to v1.4.5 each change was taken
as a switch to another app and cleared the stored maneuvers; Apple Maps does not resend
them, so arrows and lanes started updating a few turns late. v1.4.6-e treats any name
containing the word "Apple" as the same app. A language whose name for the app lacks
that word would still clear; `guidance-evidence.txt` reports `route_clears` by cause
and the first and latest `source_flips` with their timing.

Apple Maps sends sparse deltas; v1.4.3-e and earlier reset the route after 5 s
of silence and lost the maneuver until the next one. v1.4.4-e holds the route
for up to 3 minutes of silence. A phone app that stops guiding without sending
a route-end state can therefore leave the last maneuver visible for at most
that time; explicit end, disconnect and OEM navigation still clear immediately.

Captured Waze sessions supplied only 2–3 iAP2 guidance messages in about
7 minutes. v1.4.4-e no longer lets a malformed first message hide them, but if
Waze does not send an active route and maneuvers, native cluster guidance is
not possible for it through this path. `guidance-evidence.txt` will show this.

Video: all captures deliver about 17–19 fps against the requested 30 fps, and
each forced keyframe is followed by an 80–130 ms frame gap. The user reports
Waze as slightly laggier than Google Maps at 30 fps / IDR 5. A 30 fps / IDR 20
comparison has not been made yet. v1.4.6-e makes 25 fps / IDR 5 the default and
offers 20, 27, 30 and 40 fps, all with IDR 5. Requesting less may not help: two captures requesting 40 fps reached about
27, so the delivered rate may follow the request.

## Validation scope

The user has confirmed road names, progressing arrows, placeholders, native
lanes, music text/artwork over cable and wireless, and successful adapter guidance
in subsequent tests. This release consolidates those runtimes with normal map
alignment. It does not claim that every app, route, endurance scenario or adapter
firmware has passed. The newly consolidated package/migration is verified
separately off-unit; physical storage durability and AID rasterization cannot
be established by host/QNX emulation.

## U-turn lane acceptance

v1.4.2 uses the MU1367 factory U-turn defaults 114 (left) and 146 (right).
The matching firmware constants, decoder, factory builder and serialization
are verified off-unit. PR #8 reports a successful vehicle test on MU1161 +
AID 791; MU1367 vehicle rendering is still awaiting a targeted check. The
reviewed ranges are −180…−170° and 170…179°; exactly +180° selects left
for right-hand traffic. ±169° remains unchanged at 128. This fixes lane
encoding and does not change the main maneuver symbols or Mini Pico card URLs.

## P4521 installation

P4521 has been tested in vehicles, first with the separate experimental build
(2026-11-02) and later with the integrated package. It is no longer marked experimental (v1.5.2); the
installer reports `MU1367_FIRMWARE_TYPE=P4521`. Use the OEM
reset/reboot path in INSTALL.md when moving from the separate experimental
bundle or dormant upstream menu files; all old layers and snapshots are retained.
