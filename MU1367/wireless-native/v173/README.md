# CarPlay Maps v1.7.3 (MU1367/791): build and test

v1.7.3 is built from published packages, without rebuilding them:

- the published **v1.5.5** ZIP, used as the whole card with unchanged installers;
- the **v1.6.7-e** ZIP, whose `Custom/` is nested at `Custom/carplay_mu1367_v16_removal/Custom/` and used only to
  take a v1.6.x wireless layer off;
- the wireless layer from `../openwl-s2/assemble.py` (VERSION `v1.7.3`; `car_gps = yes`, keyframes 3, 40 fps and the cluster area of the cable, loop priority 13, map control
  port 7032, tap guard 150 ms, back 16 s after the cable), with the steady-PTS AID bridge from `../openwl-s2/build-bridge.py` (v1.5.5 bridge source
  + `-DALTSCREEN_STEADY_PTS`, with the link-time floor and a 200 ms lead), and v1.5.5's `core.so` with cable keyframe interval 4 and dash thread priority 13 (patched in place);
- v1.5.5's cluster supervisor with Karan's `../openwl-s2/cluster-supervisor.patch` (`build-supervisor.sh`), and the guidance
  JAR of v1.6.8-e-test5-r3 with Karan's `CarPosition` (`build-guidance.py`);
- the receiver binaries and the HMI package from `$TC/wlcp-v173` (branch `mu1367-v173`: the MU1367 port merged with
  upstream WL `96de83c`, release v2.2.2, plus the keyframe pause, Karan's car position and silent-phone check, and the
  dnsmasq block of upstream `a1b9937` in `unit/wlcp-guard.sh`): `airplayd/build.sh`, `wlcpd/build.sh`, `bonjour/build.sh`, `bthook/build.sh`
  into `prebuilt/` (pins in `card/wlcp_card.py`), and `hmi/build.sh fw/K4525/lsd.jar out/v171-hmi`;
- the step runner `actions.sh` (`Custom/carplay_mu1367_v173/`), with new SD entry scripts and Toolbox menus.

`package.py` pins both ZIPs by SHA-256. It checks that every installer on the card is byte-identical to its input.

```sh
W=MU1367/wireless-native; TC=../MHI2-unit-captures/toolchain; S=$(mktemp -d)
# the bridge needs pyelftools and the colima VM cpmap-rgi; its output must be under $HOME (the VM's share)
python3 $W/openwl-s2/build-bridge.py ../MHI2-Carplay-Maps-v155e/MU1367/integration ../MHI2_ER_VWG13_K4525_1_AIO_MU1367_20230318 $W/build-bridge-NEW   # STEADY_SHA 6d26a8fa
python3 $W/openwl-s2/test-bridge.py ../MHI2-Carplay-Maps-v155e/MU1367/integration $W/build-bridge-host-NEW   # BRIDGE_STEADY_PASS
# both outputs under $HOME as well; the results go to $TC/wlcp-v173/out/v173-supervisor and out/v173-guidance
bash $W/openwl-s2/build-supervisor.sh $TC/wlcp-v173/out/v173-supervisor   # e04a6c54
python3 $W/openwl-s2/build-guidance.py $TC CarPlayMU1367Guidance.jar $TC/wlcp-v173/out/v173-guidance   # 53674a91; the JAR of the test5-r3 ZIP (98b42bf4)
python3 $W/openwl-s2/assemble.py $TC $W/dist/v1.6.8-e-test5-r3/CarPlay_Maps_VC_MU1367_790_791_v1.6.8-e-test5-r3.zip $S/owl $W/build-bridge-NEW/altscreen-most-bridge
python3 $W/v173/package.py ../MHI2-Carplay-Maps-v155e/MU1367/integration/build-v155/final/CarPlay_Maps_VC_MU1367_791_v1.5.5.zip \
  $W/dist/v1.6.7-e/CarPlay_Maps_VC_MU1367_790_791_v1.6.7-e.zip $S/owl $S/v173
T5=$W/dist/v1.6.8-e-test5-r3/CarPlay_Maps_VC_MU1367_790_791_v1.6.8-e-test5-r3.zip; FW=$W/build-v162next-pf-r4
python3 $W/openwl-s2/test-host.py $S/owl $T5 $FW                      # wireless layer, 12 tests
python3 $W/openwl-s2/test-supervisor.py                                # SUPERVISOR_PASS: hung display command, ignition off and on
python3 $W/v173/test-host.py $S/v173 $S/owl $T5 $FW                   # step runner with the real wireless layer, 22 tests, with upgrades from the published v1.7.0-e, v1.7.1-e and v1.7.2-e (in dist/); EXTRA_OLD_ZIP=a.zip:b.zip adds more
python3 $W/openwl-s2/test-qnx.py $S/owl $T5 --setup $FW --toolchain $TC/qnxtc --output $W/build-openwl-qnx-NEW
python3 $W/v173/test-qnx.py $S/v173 --setup $FW --toolchain $TC/qnxtc --output $W/build-v173-runner-qnx-NEW
```

The step-runner tests use stand-ins for the v1.5.5 and v1.6.7-e installers. Those installers are tested in their
own releases and are byte-identical on this card.
