# CarPlay Maps v1.7.1-e (MU1367/791): build and test

v1.7.1-e is built from published packages, without rebuilding them:

- the published **v1.5.5** ZIP, used as the whole card with unchanged installers;
- the **v1.6.7-e** ZIP, whose `Custom/` is nested at `Custom/carplay_mu1367_v16_removal/Custom/` and used only to
  take a v1.6.x wireless layer off;
- the wireless layer from `../openwl-s2/assemble.py` (VERSION `v1.7.1-e`; keyframes 5, loop priority 13, map control
  port 7032, tap guard 150 ms), with the steady-PTS AID bridge from `../openwl-s2/build-bridge.py` (v1.5.5 bridge source
  + `-DALTSCREEN_STEADY_PTS`, now with the link-time floor);
- the receiver binaries and the HMI package from `$TC/wlcp-v171` (branch `mu1367-v171`: the MU1367 port merged with
  upstream WL `96de83c`, release v2.2.2): `airplayd/build.sh`, `wlcpd/build.sh`, `bonjour/build.sh`, `bthook/build.sh`
  into `prebuilt/` (pins in `card/wlcp_card.py`), and `hmi/build.sh fw/K4525/lsd.jar out/v171-hmi`;
- the step runner `actions.sh` (`Custom/carplay_mu1367_v171/`), with new SD entry scripts and Toolbox menus.

`package.py` pins both ZIPs by SHA-256. It checks that every installer on the card is byte-identical to its input.

```sh
W=MU1367/wireless-native; TC=../MHI2-unit-captures/toolchain; S=$(mktemp -d)
# the bridge needs pyelftools and the colima VM cpmap-rgi; its output must be under $HOME (the VM's share)
python3 $W/openwl-s2/build-bridge.py ../MHI2-Carplay-Maps-v155e/MU1367/integration ../MHI2_ER_VWG13_K4525_1_AIO_MU1367_20230318 $W/build-bridge-NEW   # STEADY_SHA eb3b5172
python3 $W/openwl-s2/test-bridge.py ../MHI2-Carplay-Maps-v155e/MU1367/integration $W/build-bridge-host-NEW   # BRIDGE_STEADY_PASS
python3 $W/openwl-s2/assemble.py $TC $W/dist/v1.6.8-e-test5-r3/CarPlay_Maps_VC_MU1367_790_791_v1.6.8-e-test5-r3.zip $S/owl $W/build-bridge-NEW/altscreen-most-bridge
python3 $W/v171/package.py ../MHI2-Carplay-Maps-v155e/MU1367/integration/build-v155/final/CarPlay_Maps_VC_MU1367_791_v1.5.5.zip \
  $W/dist/v1.6.7-e/CarPlay_Maps_VC_MU1367_790_791_v1.6.7-e.zip $S/owl $S/v171
T5=$W/dist/v1.6.8-e-test5-r3/CarPlay_Maps_VC_MU1367_790_791_v1.6.8-e-test5-r3.zip; FW=$W/build-v162next-pf-r4
python3 $W/openwl-s2/test-host.py $S/owl $T5 $FW                      # wireless layer, 11 tests
python3 $W/v171/test-host.py $S/v171 $S/owl $T5 $FW                   # step runner with the real wireless layer, 17 tests
python3 $W/openwl-s2/test-qnx.py $S/owl $T5 --setup $FW --toolchain $TC/qnxtc --output $W/build-openwl-qnx-NEW
python3 $W/v171/test-qnx.py $S/v171 --setup $FW --toolchain $TC/qnxtc --output $W/build-v171-runner-qnx-NEW
```

The step-runner tests use stand-ins for the v1.5.5 and v1.6.7-e installers. Those installers are tested in their
own releases and are byte-identical on this card.
