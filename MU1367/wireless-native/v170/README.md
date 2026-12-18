# CarPlay Maps v1.7.0-e (MU1367/791): build and test

v1.7.0-e is built from published packages, without rebuilding them:

- the published **v1.5.5** ZIP, used as the whole card with unchanged installers;
- the **v1.6.7-e** ZIP, whose `Custom/` is nested at `Custom/carplay_mu1367_v16_removal/Custom/` and used only to
  take a v1.6.x wireless layer off;
- the wireless layer from `../openwl-s2/assemble.py` (VERSION `v1.7.0-e`; keyframes 20, loop priority 13);
- the step runner `actions.sh` (`Custom/carplay_mu1367_v170/`), with new SD entry scripts and Toolbox menus.

`package.py` pins both ZIPs by SHA-256. It checks that every installer on the card is byte-identical to its input.

```sh
W=MU1367/wireless-native; TC=../MHI2-unit-captures/toolchain; S=$(mktemp -d)
python3 $W/openwl-s2/assemble.py $TC $W/dist/v1.6.8-e-test5-r3/CarPlay_Maps_VC_MU1367_790_791_v1.6.8-e-test5-r3.zip $S/owl
python3 $W/v170/package.py ../MHI2-Carplay-Maps-v155e/MU1367/integration/build-v155/final/CarPlay_Maps_VC_MU1367_791_v1.5.5.zip \
  $W/dist/v1.6.7-e/CarPlay_Maps_VC_MU1367_790_791_v1.6.7-e.zip $S/owl $S/v170
T5=$W/dist/v1.6.8-e-test5-r3/CarPlay_Maps_VC_MU1367_790_791_v1.6.8-e-test5-r3.zip; FW=$W/build-v162next-pf-r4
python3 $W/openwl-s2/test-host.py $S/owl $T5 $FW                      # wireless layer, 9 tests
python3 $W/v170/test-host.py $S/v170 $S/owl $T5 $FW                   # step runner with the real wireless layer, 12 tests
python3 $W/openwl-s2/test-qnx.py $S/owl $T5 --setup $FW --toolchain $TC/qnxtc --output $W/build-openwl-qnx-NEW
python3 $W/v170/test-qnx.py $S/v170 --setup $FW --toolchain $TC/qnxtc --output $W/build-v170-runner-qnx-NEW
```

The step-runner tests use stand-ins for the v1.5.5 and v1.6.7-e installers. Those installers are tested in their
own releases and are byte-identical on this card.
