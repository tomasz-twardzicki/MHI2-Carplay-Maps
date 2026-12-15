# Home-screen tiles and rescue card (MU1367 / AID 791)

Source of the CarPlay home-screen tiles that CarPlay Maps installs since v1.5.5, and of the
rescue card that removes them. GPL-3.0-or-later, like the rest of this repository.

| Folder | Contents |
| --- | --- |
| [`patches/01-home-carplay/audio-tile`](patches/01-home-carplay/audio-tile) | `UITuning.jar`: media tile, map starter, tap and hold on the map tile |
| [`patches/01-home-carplay/map-tile`](patches/01-home-carplay/map-tile) | `cptile`: draws the CarPlay map in the big tile |
| [`rescue/p1a-3-rollback`](rescue/p1a-3-rollback) | SD card that removes both tiles without using the screen |

[patches/01-home-carplay/README.md](patches/01-home-carplay/README.md) is the development
log. It also describes earlier test builds, and it names a probe toolbox (`toolbox/`) and
planning notes (`docs/`) that are not published here.

## Build

`UITuning.jar` needs JDK 8, ASM 9.7 and the HMI classes converted from your own unit's
`lsd.jxe` with [jxe2jar](https://github.com/luka-dev/jxe2jar). No factory files are included.

```sh
python3 patches/01-home-carplay/audio-tile/build.py --java-home JDK8 --stock-jar stock.jar \
  --asm-dir ASM_DIR --carplay-maps V154_SD/Custom --output NEW_DIR
sh patches/01-home-carplay/map-tile/build.sh QNX_TOOLCHAIN ../integration/src/runtime/vc-runtime/runtime NEW_DIR
sh rescue/p1a-3-rollback/build.sh NEW_DIR
```

For `--carplay-maps` use the v1.5.4 package, which does not contain the tiles yet. To build
the release, pass this folder as `--ui-tune` to
[`package-v155.py`](../integration/package-v155.py).

## Test

```sh
sh patches/01-home-carplay/audio-tile/test-control.sh UITuning.jar
sh patches/01-home-carplay/map-tile/test-control.sh cptile
sh rescue/p1a-3-rollback/test-rescue.sh
```
