# MU1427 v1.5.4-e pre-release limits

- Revision 3 adds **Adapter cluster compatibility** in CarPlay-Tuning, disabled
  by default. It affects display advertising, not the adapter's stream relay.
  No physical adapter/car test has been performed; support depends on the adapter
  actually requesting type 111 and forwarding valid video. Reconnect after changes.
- Existing revision-1/2 v1.5.4-e installations have a pinned one-pass core update;
  unknown core modifications and damaged snapshots are refused before writes.
- Package revision 2 adds the CarPlay diagnostic collector and explicit snapshot
  restore/full OEM rollback entries. Update the Toolbox from this revised card;
  existing unit menu scripts do not refresh just by replacing files on the SD.

- First MU1427 package: no vehicle test. Check normal HMI startup, USB CarPlay, the
  cluster map and controls, OEM navigation priority, route stop/reconnect, lanes,
  arrival time, audio/artwork and Toolbox settings before relying on it.
- Settings use Toolbox. MU1367's on-screen menu references widget IDs absent from
  MU1427, so its view override is excluded from this first package.
- v1.5.5 home-screen tiles and the uncommitted MU1367 day/night experiments are excluded.
  Day/night behavior on recent iOS remains unverified.
- Android Auto is excluded. Its MU1367 hook offsets do not establish MU1427 compatibility.
- Default 40 fps / IDR 5 follows v1.5.4. Older MU1427 vehicle testing favored 30 fps.
- The observe-only security bridge may log a fingerprint mismatch on MU1427 and
  pass through unchanged, as the original MU1427 release did.
- The published MU1427 v1.2.0 bundle has a checked two-pass upgrade with a full reboot
  between passes. Unknown test add-ons and unrelated boot modifications are refused.
  The new suite's removal restores OEM; the old installation remains archived.
- Rollback restores the exact pre-install OEM script. Do not install other boot-script
  modifications between this installation and rollback.
- The rescue card uses the known Toolbox SWDL autorun mechanism, with a new MU1427
  recovery script. It has not been exercised on an MU1427 unit.


Revision 4 includes an independent, default-off v1.2.0 companion. Enable/remove it
only through the explicitly labelled v1.2.0 tuning entries and fully reboot. It
requires the exact published legacy runtime and valid OEM backups; it cannot attach
to modified cores or the v1.5.4-e suite. Remove and reboot before a full upgrade.
It advertises a separate display; adapter-side stream 111 forwarding remains
unverified. Actual legacy cores were exercised locally under QNX with CF/stock
callback doubles, not a complete factory receiver, physical adapter or car.
