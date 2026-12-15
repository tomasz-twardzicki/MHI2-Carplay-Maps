# MU1367 / AID 791

**Current stable: [v1.5.5](../releases/MU1367/v1.5.5/README.md)** for K4525/P4521
MU1367 and the 12.3-inch AID 791: AID maps and native guidance, CarPlay on the home
screen, OEM ETA/arrival selection and Android Auto (not yet fully tested). Use the
[install/update/restore guide](../releases/MU1367/v1.5.5/START_HERE.md); its source is in
[integration](integration/).

**Native wireless CarPlay** is being actively worked on and the next wireless release will
follow in the near future. The existing [v1.6.1](../releases/MU1367/v1.6.1/README.md)
wireless package stays available ([guide](../releases/MU1367/v1.6.1/START_HERE.md)). It is a
separate line without the home-screen tiles; v1.5.5 refuses to install over it.

Wireless packaging/recovery code is in [wireless-native/stable](wireless-native/stable/).
It builds on the published v1.5.4 base.
The native runtime and its prior validation are in [wireless-native/v161](wireless-native/v161/).
Exact firmware JXE hashes are required; firmware size alone is insufficient.

The standalone profiles below are historical display baselines, not complete
Toolbox distributions. AID 790 is outside the current complete stable package.

| Cluster | Historical profile files | Display baseline |
| --- | --- | --- |
| 791 AID 12.3 | [791_AID12.3](791_AID12.3/) | Navigation centered |
| 790 AID 10.5 | [790_AID10.5](790_AID10.5/) | Navigation right |
