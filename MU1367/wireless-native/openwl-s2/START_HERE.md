# Wireless CarPlay layer for MU1367 (v1.7.3-e)

For MU1367 (K4525 or P4521) with CarPlay Maps v1.5.5 and profile **791**. The installer refuses anything else.

This is the wireless layer of CarPlay Maps v1.7.3-e. Normally the CarPlay Maps INSTALL action runs it for you; see that
package's START_HERE.md. Its own menu (Customization > OpenWL-Wireless-Test) is for development only.

## What it does

- **INSTALL** (phones off, then restart): saves every file it changes, then installs the open receiver, the HMI package
  and the Bluetooth start wrapper. Wireless CarPlay is on from the next start. If an install step fails, it undoes the
  changes by itself.
- **UNINSTALL** (phones off, then restart): puts every saved original back and deletes the receiver's files, including
  its identity and the phone pairing.
- **RECOVER**: finishes an install or uninstall that was interrupted.
- **LOGS**: copies the receiver logs to `Log/openwl-s2/` on the SD. No pairing keys, no hotspot password, no song or
  route data, except the guidance counters.
- **Status**: read only.

CarPlay Maps' INSTALL also uses a sixth action, `upgrade`. It takes an earlier build off like UNINSTALL but keeps
`/mnt/persist/wlcp` (identity and pairing) for the next install.

There are no trial starts any more. What protects the unit:
- the receiver's own Bluetooth crash guard: a Bluetooth restart while wireless runs falls back to the factory Bluetooth
  stack for that start;
- UNINSTALL from this menu or from the CarPlay Maps menu;
- over SSH: `/bin/ksh /mnt/app/carplay-mu1367-openwl-s2/actions.sh uninstall /mnt/app/carplay-mu1367-openwl-s2`,
  then restart.

## Settings it sets

- Switch files in `/mnt/persist/wlcp`: `ENABLED`, `BT_CLIENT_ON`, `BT_RELEASE_ON` (upstream's
  defaults), and `HFP_DROP_ON` (the phone's Bluetooth calls link is dropped during a wireless session; A2DP is dropped
  without a switch). An install removes `DNSMASQ_AUTH_OFF`, which earlier builds created: the hotspot address fix is on.
- Off switches, set by hand: `CAR_GPS_OFF` (actions `gps-off`, `gps-on`), `DNSMASQ_AUTH_OFF` (`address-off`, `address-on`) and
  `IGNITION_HANDBACK_OFF` (a file only: the dash no longer follows the ignition).
- `wlcpd.conf`: `car_gps = yes`. The phone gets the car's position on the wireless session.
- Receiver: cluster map on, `alt_keyframe_frames = 3`, `alt_fps = 40`, the cluster safe area and size of the cable,
  `prio_main = 13`, `map_control_port = 7032` (steering-wheel zoom
  from the HMI during a session), `tap_guard_ms = 150`.
- At every daemon start the supervisor appends `name = Volkswagen` to every daemon's config. For airplayd it also appends
  the unit's own icon `/etc/eso/media/carplay_oemicon.png` (only up to 8 KB) and `right_hand_drive` from CarPlay Maps'
  `cpmap-driver-side.state`.
- The AID bridge of CarPlay Maps is replaced by the steady-PTS build (also used on cable), and its
  `core.so` by the same file with a cable keyframe interval of 4 instead of 5 and its
  dash receiver thread at priority 13 instead of 10. Its cluster supervisor is replaced by the same source with Karan's
  `cluster-supervisor.patch`. A core or supervisor that is not v1.5.5's is kept. UNINSTALL puts every original back.

Source: `source/` in this folder (GPL-3.0): the port patch against upstream WL `96de83c`, this layer's scripts and the
bridge source.
