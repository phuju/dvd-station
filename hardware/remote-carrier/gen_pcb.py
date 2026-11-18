"""Build discstation-carrier.kicad_pcb from design.py (placement only; routing is in build.sh).

Run inside KiCad's Python from this folder:  flatpak run --command=python3 org.kicad.KiCad gen_pcb.py
Board coordinates are mm from the board's top-left corner. The outline, holes and front panel
match ../remote-pcb (r1); the DevKit sits on the back where the old EasyEDA board had it.
"""
import json
import math
import sys
from pathlib import Path

import pcbnew

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(1, str(HERE.parent / "remote-pcb"))
from design import PARTS, PROJECT, nets as design_nets  # noqa: E402
from gen_sch import sym_uuid, ROOT  # noqa: E402
from sexpr import parse, find, first  # noqa: E402

FPLIB = "/app/extensions/Library/footprints"
OUT = HERE / f"{PROJECT}.kicad_pcb"
NETLIST = HERE / f"{PROJECT}.net"  # kicad-cli sch export netlist
OX, OY = 100.0, 100.0
W, H = 72.0, 64.0
DEVKIT_ROW_B_X, DEVKIT_ROW_A_X, DEVKIT_PIN1_Y = 7.75, 7.75 + 24.77, 18.38  # from the EasyEDA footprint
DEVKIT = (5.98, 12.2, 34.29, H)        # the DevKit board itself (28.3 mm wide, USB at the bottom edge)
EYE_ART = (40.0, 51.0, 62.0, H)        # back-side area kept free of parts for the eye silkscreen art

# ref: (x, y, rotation, side, anchor) - anchor "center" = pad-bbox centre, "origin" = footprint origin
FIXED = {
    # Key switches: footprint origin is pin 1, the switch centre is at (-2.54, +5.08) from it.
    "SW1": (20.1 + 2.54, 15.6 - 5.08, 0, "F", "origin"),   # PLAY/PAUSE
    "SW2": (20.1 + 2.54, 34.1 - 5.08, 0, "F", "origin"),   # HOME/BACK
    "SW3": (20.1 + 2.54, 52.3 - 5.08, 0, "F", "origin"),   # EJECT
    "J2": (47.1, 7.6, 90, "F", "origin"),      # OLED header, pin 1 (GND) on the left
    "ENC1": (54.0, 47.5, 0, "F", "center"),
    "D2": (67.8, 39.3, 0, "F", "center"),      # power LED
    "D3": (67.8, 45.5, 0, "F", "center"),      # charge LED
    "D4": (55.6, 58.4, 0, "B", "center"),      # eye LED in the artwork's pupil, back side
    "H1": (3.5, 4.2, 0, "F", "origin"), "H2": (68.7, 4.2, 0, "F", "origin"),
    "H3": (3.5, 59.8, 0, "F", "origin"), "H4": (68.7, 59.8, 0, "F", "origin"),
    "H5": (39.3, 8.1, 0, "F", "origin"), "H6": (62.4, 8.1, 0, "F", "origin"),     # OLED module standoffs
    "H7": (39.3, 31.8, 0, "F", "origin"), "H8": (62.4, 31.8, 0, "F", "origin"),
    # DevKit female headers on the back, pin 1 at the antenna end (as on the EasyEDA board)
    "J4": (DEVKIT_ROW_B_X, DEVKIT_PIN1_Y, 0, "B", "origin"),   # D23..3V3 row
    "J1": (DEVKIT_ROW_A_X, DEVKIT_PIN1_Y, 0, "B", "origin"),   # EN..VIN row
    "SW4": (68.5, 16.5, 90, "B", "origin"),    # power slide switch, right edge, lever out of the back
    "J3": (68.5, 27.5, 90, "B", "center"),     # battery JST-PH, right edge
}

# Free back-side parts: (anchor x, y). A spiral search finds the nearest free spot.
ANCHORS = {
    "U3": (44, 14), "R3": (41, 14), "C1": (44, 18), "C2": (47, 18), "R4": (41, 18),   # charger
    "D1": (52, 14), "D5": (52, 19), "C3": (57, 14), "U2": (57, 19), "C4": (60, 14), "C5": (60, 19),
    "R6": (40, 23), "R7": (40, 26), "C6": (40, 29),
    "R15": (38, 36), "R16": (38, 38.5), "R17": (38, 41), "R18": (38, 43.5), "R19": (38, 46), "R20": (38, 48.5),
    "C12": (42, 44), "C13": (42, 47), "R21": (44, 10), "R22": (42, 10),
    "R23": (65, 36), "R24": (64, 52),
}

POWER_NETS = ["VIN", "SYS", "VBAT", "BAT_SW", "+3V3"]


def mm(v):
    return pcbnew.FromMM(v)


def V(x, y):
    return pcbnew.VECTOR2I(mm(OX + x), mm(OY + y))


def rect_of(box, pad=0.0):
    return (pcbnew.ToMM(box.GetLeft()) - OX - pad, pcbnew.ToMM(box.GetTop()) - OY - pad,
            pcbnew.ToMM(box.GetRight()) - OX + pad, pcbnew.ToMM(box.GetBottom()) - OY + pad)


def overlaps(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def expand(pin):
    return pin.strip("[]").split(",") if pin.startswith("[") else [pin]


def schematic_nets():
    """{(ref, pad): net} from the schematic's own netlist, so the board matches it exactly."""
    out = {}
    for net in find(first(parse(NETLIST.read_text()), "nets"), "net"):
        name = first(net, "name")[1].lstrip("/")
        for node in find(net, "node"):
            for pad in expand(first(node, "pin")[1]):
                out[(first(node, "ref")[1], pad)] = name
    for name, members in design_nets().items():
        for ref, pin in members:
            for pad in expand(pin):
                assert out.get((ref, pad)) == name, (ref, pad, name, out.get((ref, pad)))
    return out


def courtyard(fp):
    layer = pcbnew.B_CrtYd if fp.IsFlipped() else pcbnew.F_CrtYd
    cy = fp.GetCourtyard(layer)
    return rect_of(cy.BBox()) if cy.OutlineCount() else rect_of(fp.GetBoundingBox(False))


def orient(fp, rot, side):
    fp.SetOrientationDegrees(rot)
    if side == "B":
        fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)


def move_to(fp, x, y, anchor):
    if anchor == "origin":
        fp.SetPosition(V(x, y))
        return
    pads = list(fp.Pads())
    xs = [p.GetPosition().x for p in pads]
    ys = [p.GetPosition().y for p in pads]
    cx, cy = (min(xs) + max(xs)) // 2, (min(ys) + max(ys)) // 2
    pos = fp.GetPosition()
    fp.SetPosition(pcbnew.VECTOR2I(pos.x + V(x, y).x - cx, pos.y + V(x, y).y - cy))


def silk_rect(board, rect, layer):
    x0, y0, x1, y1 = rect
    r = pcbnew.PCB_SHAPE(board)
    r.SetShape(pcbnew.SHAPE_T_RECT)
    r.SetStart(V(x0, y0))
    r.SetEnd(V(x1, y1))
    r.SetLayer(layer)
    r.SetWidth(mm(0.15))
    board.Add(r)


def main():
    board = pcbnew.BOARD()
    board.SetCopperLayerCount(2)
    board.GetDesignSettings().SetCopperLayerCount(2)

    padnets = schematic_nets()
    netinfo = {}
    for net in sorted(set(padnets.values())):
        netinfo[net] = pcbnew.NETINFO_ITEM(board, net)
        board.Add(netinfo[net])

    fps = {}
    for ref, (lib_id, value, fpid, pins, _) in PARTS.items():
        lib, name = fpid.split(":")
        fp = pcbnew.FootprintLoad(f"{FPLIB}/{lib}.pretty", name)
        assert fp, fpid
        fp.SetReference(ref)
        fp.SetValue(value)
        fp.SetFPID(pcbnew.LIB_ID(lib, name))
        fp.SetPath(pcbnew.KIID_PATH(f"/{ROOT}/{sym_uuid(ref)}"))
        for pad in fp.Pads():
            net = padnets.get((ref, pad.GetNumber())) if pad.GetNumber() else None
            if net:
                pad.SetNet(netinfo[net])
            if net == "GND" and pad.HasHole() and (ref, pad.GetNumber()) == ("J2", "1"):
                pad.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)  # one thermal spoke only fits here
            if ref[0] in "RCD" and not pad.HasHole():
                fp.Reference().SetVisible(False)  # small parts: refs stay on the fab layer
        board.Add(fp)
        fps[ref] = fp

    placed = [DEVKIT, EYE_ART]   # obstacle rectangles in board mm
    for ref, (x, y, rot, side, anchor) in FIXED.items():
        fp = fps[ref]
        orient(fp, rot, side)
        move_to(fp, x, y, anchor)
        if side == "B":
            placed.append(courtyard(fp))
        for pad in fp.Pads():
            if pad.HasHole():  # through-hole pins and holes block the back side too
                placed.append(rect_of(pad.GetBoundingBox(), 0.4))
        if ref.startswith("H"):
            placed.append(rect_of(fp.GetBoundingBox(False), 0.5))

    for ref, (ax, ay) in ANCHORS.items():
        fp = fps[ref]
        best = None
        for rot in (0, 90):
            orient(fp, rot, "B") if not fp.IsFlipped() else fp.SetOrientationDegrees(rot)
            for r in [i * 0.25 for i in range(0, 120)]:
                steps = max(1, int(r * 8))
                for k in range(steps):
                    x = ax + r * math.cos(2 * math.pi * k / steps)
                    y = ay + r * math.sin(2 * math.pi * k / steps)
                    move_to(fp, x, y, "center")
                    box = courtyard(fp)
                    box = (box[0] - 0.15, box[1] - 0.15, box[2] + 0.15, box[3] + 0.15)
                    if box[0] < 0.6 or box[1] < 0.6 or box[2] > W - 0.6 or box[3] > H - 0.6:
                        continue
                    if any(overlaps(box, o) for o in placed):
                        continue
                    if best is None or r < best[0]:
                        best = (r, rot, x, y, box)
                    break
                if best and best[1] == rot:
                    break
        assert best, f"no room for {ref}"
        _, rot, x, y, box = best
        fp.SetOrientationDegrees(rot)
        move_to(fp, x, y, "center")
        placed.append(box)

    corners = [(0, 0), (W, 0), (W, H), (0, H)]
    for (x0, y0), (x1, y1) in zip(corners, corners[1:] + corners[:1]):
        seg = pcbnew.PCB_SHAPE(board)
        seg.SetShape(pcbnew.SHAPE_T_SEGMENT)
        seg.SetStart(V(x0, y0))
        seg.SetEnd(V(x1, y1))
        seg.SetLayer(pcbnew.Edge_Cuts)
        seg.SetWidth(mm(0.1))
        board.Add(seg)

    silk_rect(board, (DEVKIT[0], DEVKIT[1], DEVKIT[2], H - 0.4), pcbnew.B_SilkS)  # where the DevKit sits

    for text, x, y, layer, size in (("PLAY", 20.1, 23.0, pcbnew.F_SilkS, 1.0), ("HOME", 20.1, 41.5, pcbnew.F_SilkS, 1.0),
                                    ("EJECT", 20.1, 59.7, pcbnew.F_SilkS, 1.0),
                                    ("ESP32 DEVKIT", 20.1, 24.3, pcbnew.B_SilkS, 1.5),
                                    ("USB this end", 20.1, 61.5, pcbnew.B_SilkS, 1.0),
                                    ("DiscStation carrier r1", 52, 4.5, pcbnew.B_SilkS, 1.0),
                                    ("PWR", 64.0, 16.5, pcbnew.B_SilkS, 0.8),
                                    ("BAT", 64.0, 27.5, pcbnew.B_SilkS, 0.8)):
        t = pcbnew.PCB_TEXT(board)
        t.SetText(text)
        t.SetPosition(V(x, y))
        t.SetLayer(layer)
        t.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size)))
        t.SetTextThickness(mm(size * 0.15))
        if layer == pcbnew.B_SilkS:
            t.SetMirrored(True)
        board.Add(t)

    board.Save(str(OUT))

    netclass = dict(clearance=0.2, via_diameter=0.6, via_drill=0.3, diff_pair_width=0.2, diff_pair_gap=0.25,
                    microvia_diameter=0.3, microvia_drill=0.1, wire_width=6, bus_width=12, line_style=0,
                    schematic_color="rgba(0, 0, 0, 0.000)", pcb_color="rgba(0, 0, 0, 0.000)")
    pro = {"board": {"design_settings": {"rules": {"min_clearance": 0.2, "min_track_width": 0.2,
                                                    "min_via_diameter": 0.6, "min_through_hole_diameter": 0.3}}},
           "net_settings": {"classes": [dict(netclass, name="Default", track_width=0.25, priority=2147483647),
                                        dict(netclass, name="Power", track_width=0.5, via_diameter=0.8, via_drill=0.4,
                                             priority=0)],
                            "meta": {"version": 4},
                            "netclass_patterns": [{"netclass": "Power", "pattern": n} for n in POWER_NETS]},
           "meta": {"filename": f"{PROJECT}.kicad_pro", "version": 3}}
    (HERE / f"{PROJECT}.kicad_pro").write_text(json.dumps(pro, indent=2))

    for ref in ("J1", "J4", "SW4", "J3"):
        fp = fps[ref]
        print(ref, [(p.GetNumber(), round(pcbnew.ToMM(p.GetPosition().x) - OX, 2), round(pcbnew.ToMM(p.GetPosition().y) - OY, 2))
                    for p in fp.Pads()][:3])
    print(f"placed {len(fps)} footprints -> {OUT.name}")


if __name__ == "__main__":
    main()
