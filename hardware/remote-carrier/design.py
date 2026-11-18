"""DiscStation remote, hand-buildable carrier: an ESP32 DevKit V1 (30-pin) on female headers.

Same front panel and outline as hardware/remote-pcb (r1), without the bare ESP32 / CP2102N /
USB-C. GPIOs match arduino/DiscStation/DiscStation.ino exactly (no firmware change).
Each part: ref -> (lib_id, value, footprint, {symbol pin number: net}, block). Unlisted pins are
no-connects. The shared generators in ../remote-pcb read this file from the current directory.
"""

PROJECT = "discstation-carrier"
TITLE = "DiscStation remote - DevKit carrier"
BLOCKS = [("devkit", "ESP32 DevKit V1 (30-pin, on female headers)"), ("power", "Li-ion charger, diode-OR, 3.3 V"),
          ("controls", "Pull-ups"), ("front", "Front panel"), ("mech", "Mounting holes"), ("flags", "Power flags")]

R0603 = "Resistor_SMD:R_0603_1608Metric"
C0603 = "Capacitor_SMD:C_0603_1608Metric"
C0805 = "Capacitor_SMD:C_0805_2012Metric"
SOT235 = "Package_TO_SOT_SMD:SOT-23-5"
SOCKET = "Connector_PinSocket_2.54mm:PinSocket_1x15_P2.54mm_Vertical"
LED = "LED_SMD:LED_0603_1608Metric"

PARTS = {}


def part(ref, lib_id, value, fp, pins, block):
    assert ref not in PARTS, ref
    PARTS[ref] = (lib_id, value, fp, pins, block)


def R(ref, value, a, b, block):
    part(ref, "Device:R", value, R0603, {"1": a, "2": b}, block)


def C(ref, value, a, b, block, fp=C0603):
    part(ref, "Device:C", value, fp, {"1": a, "2": b}, block)


# ---- DevKit headers (pin 1 at the antenna end; USB at the other end) ------------
# J1: EN, VP, VN, D34, D35, D32, D33, D25, D26, D27, D14, D12, D13, GND, VIN
part("J1", "Connector_Generic:Conn_01x15", "DevKit EN..VIN row", SOCKET,
     {"4": "VBAT_SENSE",   # IO34
      "6": "ENC_A",        # IO32
      "7": "ENC_B",        # IO33
      "11": "BTN_EJECT",   # IO14
      "13": "BTN_HOME",    # IO13
      "14": "GND", "15": "VIN"}, "devkit")
# J4: D23, D22, TX0, RX0, D21, D19, D18, D5, TX2, RX2, D4, D2, D15, GND, 3V3
part("J4", "Connector_Generic:Conn_01x15", "DevKit D23..3V3 row", SOCKET,
     {"2": "SCL",          # IO22
      "5": "SDA",          # IO21
      "11": "ENC_SW",      # IO4
      "13": "BTN_PLAY",    # IO15 (strapping pin, idles high)
      "14": "GND", "15": "+3V3"}, "devkit")

# ---- Li-ion charger (fed by the DevKit's USB 5 V on VIN) ------------------------
part("U3", "Battery_Management:MCP73831-2-OT", "MCP73831-2-OT", SOT235,
     {"1": "CHG_STAT", "2": "GND", "3": "VBAT", "4": "VIN", "5": "PROG"}, "power")
R("R3", "2k", "PROG", "GND", "power")                # charge current 1000/2k = 500 mA
C("C1", "4.7uF", "VIN", "GND", "power", C0805)
C("C2", "4.7uF", "VBAT", "GND", "power", C0805)
R("R4", "1k", "VIN", "CHG_LED_A", "power")
part("D3", "Device:LED", "XL-1608UBC-04 (charging)", LED, {"1": "CHG_STAT", "2": "CHG_LED_A"}, "front")
part("J3", "Connector_Generic:Conn_01x02", "Battery 1S Li-ion", "Connector_JST:JST_PH_B2B-PH-K_1x02_P2.00mm_Vertical",
     {"1": "VBAT", "2": "GND"}, "power")
part("SW4", "Switch:SW_SPDT", "OS102011MS2Q slide switch (power)", "Button_Switch_THT:SW_Slide_SPDT_Straight_CK_OS102011MS2Q",
     {"1": "VBAT", "2": "BAT_SW"}, "power")

# ---- System supply: diode-OR of USB (VIN) and battery, then 3.3 V into the DevKit -------
# Two Schottkys, not r1's P-FET path: on battery the DevKit's own AMS1117 leaks 3V3 back
# into VIN, which would half-turn-on a P-FET whose gate sits on VIN.
part("D1", "Diode:SS14", "SS14", "Diode_SMD:D_SMA", {"1": "SYS", "2": "VIN"}, "power")
part("D5", "Diode:SS14", "SS14", "Diode_SMD:D_SMA", {"1": "SYS", "2": "BAT_SW"}, "power")
C("C3", "10uF", "SYS", "GND", "power", C0805)
part("U2", "Regulator_Linear:AP2112K-3.3", "AP2112K-3.3", SOT235,
     {"1": "SYS", "2": "GND", "3": "SYS", "5": "+3V3"}, "power")
C("C4", "1uF", "SYS", "GND", "power")
C("C5", "10uF", "+3V3", "GND", "power", C0805)
# battery gauge for later firmware use (IO34, ADC1)
R("R6", "100k", "VBAT", "VBAT_SENSE", "power")
R("R7", "100k", "VBAT_SENSE", "GND", "power")
C("C6", "100nF", "VBAT_SENSE", "GND", "power")

# ---- controls (front) --------------------------------------------------------------
for ref, net in (("SW1", "BTN_PLAY"), ("SW2", "BTN_HOME"), ("SW3", "BTN_EJECT")):
    # Cherry MX-style key switch; the PCB-mount footprint also takes 3-pin (plate) switches
    part(ref, "Switch:SW_Push", net.split("_")[1], "Button_Switch_Keyboard:SW_Cherry_MX_1.00u_PCB", {"1": net, "2": "GND"}, "front")
part("ENC1", "Device:RotaryEncoder_Switch", "EC11 encoder", "Rotary_Encoder:RotaryEncoder_Alps_EC11E-Switch_Vertical_H20mm",
     {"A": "ENC_A", "B": "ENC_B", "C": "GND", "S1": "ENC_SW", "S2": "GND"}, "front")
for i, net in enumerate(("BTN_PLAY", "BTN_HOME", "BTN_EJECT", "ENC_A", "ENC_B", "ENC_SW"), start=15):
    R(f"R{i}", "10k", "+3V3", net, "controls")
C("C12", "10nF", "ENC_A", "GND", "controls")
C("C13", "10nF", "ENC_B", "GND", "controls")
R("R21", "4.7k", "+3V3", "SDA", "controls")
R("R22", "4.7k", "+3V3", "SCL", "controls")
part("J2", "Connector_Generic:Conn_01x04", "OLED 0.96in I2C (GND VCC SCL SDA)", "Connector_PinHeader_2.54mm:PinHeader_1x04_P2.54mm_Vertical",
     {"1": "GND", "2": "+3V3", "3": "SCL", "4": "SDA"}, "front")
R("R23", "220", "+3V3", "PWR_LED_A", "front")
part("D2", "Device:LED", "XL-1608UBC-04 (power)", LED, {"1": "GND", "2": "PWR_LED_A"}, "front")
# decorative: lights the eye artwork on the back, always on while powered (~5 mA; lower R24 for brighter)
R("R24", "100", "+3V3", "EYE_LED_A", "front")
part("D4", "Device:LED", "XL-1608UBC-04 (eye)", LED, {"1": "GND", "2": "EYE_LED_A"}, "front")

# ---- mechanical ---------------------------------------------------------------------
for i in range(1, 5):
    part(f"H{i}", "Mechanical:MountingHole", "M3", "MountingHole:MountingHole_3.2mm_M3", {}, "mech")
for i in range(5, 9):
    part(f"H{i}", "Mechanical:MountingHole", "M2 (OLED)", "MountingHole:MountingHole_2.2mm_M2", {}, "mech")

# Nets driven only by passives (connector pins, diodes) need a PWR_FLAG in the schematic.
PWR_FLAGS = ["GND", "VIN", "SYS"]

# GPIO contract with the firmware: #define name -> net, and where each GPIO lands on the DevKit
FIRMWARE_PINS = {"BTN_EJECT_PIN": "BTN_EJECT", "BTN_HOME_PIN": "BTN_HOME", "BTN_PLAYPAUSE_PIN": "BTN_PLAY",
                 "ENC_CLK_PIN": "ENC_A", "ENC_DT_PIN": "ENC_B", "ENC_SW_PIN": "ENC_SW"}
DEVKIT_GPIO = {4: ("J4", "11"), 13: ("J1", "13"), 14: ("J1", "11"), 15: ("J4", "13"),
               21: ("J4", "5"), 22: ("J4", "2"), 32: ("J1", "6"), 33: ("J1", "7"), 34: ("J1", "4")}


def nets():
    out = {}
    for ref, (_, _, _, pins, _) in PARTS.items():
        for pin, net in pins.items():
            out.setdefault(net, []).append((ref, pin))
    return out


if __name__ == "__main__":
    import re
    from pathlib import Path
    n = nets()
    lonely = {k: v for k, v in n.items() if len(v) < 2}
    assert not lonely, lonely
    ino = (Path(__file__).resolve().parents[2] / "arduino/DiscStation/DiscStation.ino").read_text()
    for define, net in FIRMWARE_PINS.items():
        gpio = int(re.search(rf"#define {define}\s+(\d+)", ino).group(1))
        ref, pin = DEVKIT_GPIO[gpio]
        assert PARTS[ref][3][pin] == net, (define, gpio, net)
    for gpio, net in ((21, "SDA"), (22, "SCL"), (34, "VBAT_SENSE")):
        ref, pin = DEVKIT_GPIO[gpio]
        assert PARTS[ref][3][pin] == net, (gpio, net)
    print(f"{len(PARTS)} parts, {len(n)} nets; firmware GPIO contract OK")
