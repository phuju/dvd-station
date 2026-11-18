# DiscStation Remote: DevKit Carrier (r1)

A hand-buildable version of the remote. Your **ESP32 DevKit V1 (30-pin)** plugs into two
female headers on the back, so there's no bare ESP32, USB chip or USB-C to solder. It has the
same 72 × 64 mm outline, mounting holes, front panel, art and test pads as the custom board in
[`../remote-pcb`](../remote-pcb). The GPIOs are unchanged, so the firmware and host need no
changes. The DevKit's own USB is the link to DiscStation, as now.

| File | What it is |
|---|---|
| `discstation-carrier-schematic.pdf` | Schematic |
| `discstation-carrier-gerbers.zip` | Gerbers + drill files (upload to JLCPCB, bare boards) |
| `fab/discstation-carrier-shopping-list.csv` | Every part, with LCSC numbers for the SMD ones |
| `preview-top.png`, `preview-bottom.png` | 3D renders |
| `discstation-carrier.kicad_pro/.kicad_sch/.kicad_pcb` | KiCad 10 project |

## What's on it

- **Front:** three MX key switches (PLAY, HOME, EJECT), EC11 encoder, 4-pin OLED header with
  M2 standoffs, power and charging LEDs, disc and "DISCSTATION" art, GND heart and 3V3 test
  pads.
- **Back:** two 1×15 female headers for the DevKit (rows 24.77 mm apart, pin 1 at the antenna
  end, USB at the bottom edge). Also the Li-ion charger (MCP73831), two Schottky diodes,
  AP2112K 3.3 V regulator, JST-PH battery connector and power slide switch on the right edge,
  plus the eye art with its LED.

## Power

- With USB plugged into the DevKit, its 5 V (VIN pin) charges the battery and runs the board.
- On battery: the power switch → Schottky → AP2112K → the DevKit's 3V3 pin.
- The two supplies are joined by diodes, so neither feeds the other. The battery works down to
  about 3.5 V. With USB connected, the DevKit's own regulator and ours share the 3.3 V rail,
  which is fine.

## Before ordering

- **Measure your DevKit:** the two pin rows are 24.77 mm apart here, taken from your EasyEDA
  footprint. Common DevKits are 25.4 mm or 22.86 mm. If yours differs, change
  `DEVKIT_ROW_A_X` in `gen_pcb.py` and rebuild.
- **Battery polarity:** pin 1 of J3 is `+`. Check your battery's plug before connecting it.
- **Autorouted:** look over the power traces in KiCad.

## Rebuild

```bash
FREEROUTING=/path/to/freerouting-1.9.0.jar ./build.sh   # everything, ~10-25 min (routing)
./build.sh fab                                            # only DRC + fabrication files
```

The schematic, routing, art and BOM scripts are shared with `../remote-pcb` and run from this
folder. The parts list is `design.py`, and the placement is `gen_pcb.py`.
