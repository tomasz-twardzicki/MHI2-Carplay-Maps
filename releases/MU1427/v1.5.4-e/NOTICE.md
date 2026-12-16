# Sources and credits

GPL-3.0-or-later unless an individual retained file states otherwise. See `LICENSE`.

- omonob / QCDWJ: CarPlay Maps VC base and cluster transport.
- tomasz-twardzicki: native guidance integration and MU1427 firmware port.
- LuKa / luka-dev: iAP2 route-guidance research, maneuver/protocol work, JXE converter
  and QNX toolchain.
- perkthefox/mst2-cluster-nav: lane protocol documentation.
- brisoleg/e-golf-mib2: Volkswagen picture-service approach.
- Jille and Olli / MIB2 Toolbox: base Toolbox distribution.
- Retained artwork decoder: stb_image, Sean Barrett and contributors, under its
  original dual-license notice in the source.

Base source revision: `97bcb0434bff804fadf7910deadf7364d2a63273` (MU1367 v1.5.4).
Base archive SHA-256: `c56fa5187ad11895d29ac5c61ae9b29a963bf4b1fc552ea14fe06f23e4e48ba0`.
MU1427 adaptation and reproducible build recipe: `MU1427/integration/`.
Native payloads unchanged by the port are reused from the pinned archive; the driver
retains identical patched executable content with MU1427's non-loaded build metadata.

The source companion contains the exact exported v1.5.4 integration source, port
tools, shared MU1427 patch dependencies and license notices. OEM firmware, converted
factory classes, raw captures and private build inputs are excluded.


Revision 3 adds the opt-in display-property response and its host/QNX tests in
MU1427/integration. The tests use reference-counted CF and stock-function doubles;
OEM firmware libc/socket remain private and are not distributed. The design is
informed by chefranov/mhi2-au37x-carplay issue #25 and the request in this project's
issue #12. No chefranov binary offsets or adapter firmware are installed.


Revision 4's independent MU1427 v1.2.0 companion and controller are GPL-3.0-or-later.
They reuse the unchanged legacy core's descriptor and stream handling at runtime.
The legacy firmware/core binaries and OEM firmware are not included in the source
companion. New source, build recipe, host installer checks and QNX harness are in
MU1427/integration/legacy* and test-legacy*.
