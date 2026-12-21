# CarPlay Maps v1.7.1-e — MU1367 / 791

Experimental. CarPlay Maps v1.5.5 plus native wireless CarPlay, installed and removed through one set of actions.
This release is v1.7.0-e with the tester feedback from the 2026-12-19 drives. The items below are new and have host and
emulator tests only; none has been tried in a car yet.

## Changed

- **Wireless CarPlay is on from the first start after INSTALL.** The safety steps of the test builds are gone: the
  one-time check start, the radio test, the trial start, KEEP, and the switch-off after three short starts. The
  *New wireless trial start* menu entry is gone too. They made it too easy to end up with wireless switched off, and the
  layer has started safely in every test so far. What stays: the receiver's own Bluetooth crash guard (a Bluetooth
  restart during wireless continues on the factory Bluetooth stack for that start), *Remove wireless CarPlay*, the
  Recovery menu paths, and the SSH uninstall.
- **Upgrade from v1.7.0-e keeps the phone pairing.** INSTALL takes the v1.7.0-e wireless layer off from its own
  snapshot, but keeps `/mnt/persist/wlcp` (the receiver's identity and phone pairing), then installs v1.7.1-e. The
  phone reconnects without pairing again. *Remove wireless CarPlay* and the Recovery paths still delete the pairing.

## New

- **The phone's Bluetooth link is dropped during a wireless session.** The hotspot is on 2.4 GHz and shares the radio
  with Bluetooth on both the unit and the iPhone. Turning Bluetooth off on the phone made picture and touch better.
  - Bluetooth audio (A2DP) is dropped by the HMI package, from the upstream receiver release v2.2.1.
  - The Bluetooth calls link (HFP) is dropped too: the install sets upstream's `HFP_DROP_ON` switch. Calls go
    through CarPlay.
- **Volkswagen icon and name.** At every daemon start the receiver reads the unit's own icon,
  `/etc/eso/media/carplay_oemicon.png`, and labels it "Volkswagen". If the file is missing or bigger than 8 KB, the
  generic icon stays: it travels inside the receiver's info answer, which has a size limit. The receiver shows up as
  "Volkswagen" on the phone. Nothing from VW is in the package.
- **Right-hand drive.** The CarPlay dock moves to the right when CarPlay Maps has detected a right-hand-drive car
  (`cpmap-driver-side.state`, the same file the v1.6.x receiver read).
- **Steering-wheel zoom on the cluster over wireless.** The HMI sends zoom-in/zoom-out to UDP 127.0.0.1:7032, the
  port of the cable hook. During a wireless session the receiver now listens there and turns them into CarPlay map
  zoom. It binds the port only while a session runs, so the cable hook keeps it otherwise.
- **Tap guard.** A tap that does not move is held for up to 150 ms and sent as a quick down/up pair. A late "release"
  can no longer turn a tap into a long press (the home button started Siri instead). Drags, scrolling and a real long
  press go through unchanged after at most 150 ms.
- **Cluster frames no longer arrive cut off.** The AID bridge now stamps each frame no earlier than the time the frames
  already queued and this frame need on the 12.288 Mbit/s link, plus 25 ms. Before, a 116 KB frame behind a full
  queue could arrive after its time and show cut off. This also applies on **cable** while the wireless layer is
  installed.
- **Upstream receiver v2.2.2** (chrzanowy/mhi2-wireless-carplay, tag `wl-202612201429`), merged into the MU1367 port:
  - the unit's Wi-Fi client is switched off while wireless runs;
  - the dnsmasq fix;
  - a new phone can be picked up by the Bluetooth part;
  - picture, sound and microphone no longer have switches (always on).

## Unchanged

The v1.5.5 installers, CarPlay layers and home tiles on the card are byte-identical to the published v1.5.5. The
wireless layer swaps only the AID bridge on the unit. The v1.6.7-e `Custom/` folder is included unchanged, only to
take a v1.6.x layer off. The installer fixes of v1.7.0-e (home media tile, boot-file check, recover on a removed
record) are kept.

## Known issues and limits

- Tested in one car (K4525, iPhone) up to v1.7.0-e. Everything new here has host and emulator tests only.
- **Overnight Bluetooth loss** (tester, 2026-12-19): after the car stood overnight, the car's Bluetooth trusted list was
  empty. The phone neither linked over Bluetooth nor started wireless CarPlay, and Bluetooth music stopped too. The
  cause is not known yet. The logs of those starts are not in the shared log set. If it happens again: pair the phone
  again, then send *Save wireless logs* output from the first start where it fails.
- A stall of about 1 s in the receiver's main loop right after the phone switches the screen to the car was seen once.
  Not looked into yet.
- Whether the phone's Bluetooth audio comes back by itself after a wireless session ends has not been tried.
- AID 790 is not supported; a v1.6.x unit on the 790 profile goes back to 791.
- The CarPlay screen renders at about 20 fps over Wi-Fi (the phone's choice).
- Home map tile issues as in v1.7.0-e (UI-Tune, open).
