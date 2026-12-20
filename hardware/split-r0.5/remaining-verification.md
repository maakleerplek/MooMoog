# Remaining verification — only parts used by R0.5

## Missing reliable mechanical information

| Part | Missing information |
|---|---|
| Both RK097N pot variants | Exact three-terminal and mounting-tab coordinates relative to shaft; terminal sections; shaft/bushing heights from PCB. The published Ø6 × 15-mm shaft dimension alone is insufficient. |
| RUNCCI 3-pin switches | Pin-centre pitch/sections, actuator thickness and full travel. Printed cap variants are trial fits. |
| ARCELI ESP32-S3 | Actual row spacing and header-to-edge coordinates for this clone; USB connector face/height. The official DevKit drawing is not proof for the clone. |
| MCP23017 modules | Footprint made from the vendor dimension photo (see footprint-status.md). Optional caliper check of the 8.89 mm row-to-block gap; set the 0 Ω A0–A2 straps for 0x20/0x21/0x22. |
| EC11 | Which of the two mounting-tab variants is supplied; electrical contact geometry has been found and used. |
| Main output jack | Standard 6.35 mm mono panel jack assumed (3/8" bushing, Ø9.7 mm hole, ~16 × 26 mm body). Check your jack against this. |
| USB-C plugs | Both ESP32 ports share one 24 × 10 mm rear slot; check that your two cable plugs fit side by side (ports 10.1 mm apart). |

There is no longer any need to measure a PCM1808, external-input jack, MAX98357, or separate USB-A module for this proposed architecture. USB host-power verification can still force a change to the connector solution.

## Electrical work still needed

- Verify ARCELI USB-C roles, 5-V paths and keyboard VBUS sourcing/current capability. A bus-powered keyboard is not yet proven to work directly from the native port.
- Establish the keyboard's USB-MIDI compatibility and current requirement.
- Confirm available 3.3-V regulator current and thermal margin for ESP, control board and headphone amplifier.
- Confirm existing module I²C pulls, reset circuitry, audio coupling/gain and DAC mute strap before adding/removing matching parts.
- Finalize physical footprints, copper/return paths, power widths, nonplated-via assembly if CNC-milled, and complete hardware/firmware tests.

The detailed 3D models do not resolve these missing measurements. DRC covers only the pads that are present; it cannot detect absent module connections (the completion audit does). Placement is done (footprint-status.md). The remaining DRC error is the documented 0.3 mm courtyard overlap of H4 and S4. Schematic-to-PCB parity is not set up yet: the generated schematics carry no footprint fields and use local net labels, so KiCad's parity check reports mismatches. Fix that before routing.
