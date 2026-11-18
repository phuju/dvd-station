"""Specctra round trip for Freerouting (run from the board folder): `route.py export` writes the .dsn, `route.py import`
reads the .ses back, adds the ground pours and saves the board.
Run inside KiCad's Python (flatpak run --command=python3 org.kicad.KiCad route.py ...).
"""
import os
import sys
from pathlib import Path

import pcbnew

sys.path.insert(0, os.getcwd())  # run from the board's folder; its design.py names the project
import design  # noqa: E402

N = getattr(design, "PROJECT", "discstation-remote")
PCB, DSN, SES = (Path.cwd() / f"{N}.{ext}" for ext in ("kicad_pcb", "dsn", "ses"))
OX, OY, W, H = 100.0, 100.0, 72.0, 64.0


def ground_pour(board, layer):
    z = pcbnew.ZONE(board)
    z.SetLayer(layer)
    z.SetNet(board.FindNet("GND"))
    z.SetLocalClearance(pcbnew.FromMM(0.3))
    z.SetMinThickness(pcbnew.FromMM(0.25))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THT_THERMAL)  # SMD pads solid, through-hole pads spoked
    z.SetThermalReliefGap(pcbnew.FromMM(0.3))
    z.SetThermalReliefSpokeWidth(pcbnew.FromMM(0.4))
    ol = z.Outline()
    ol.NewOutline()
    for x, y in ((0, 0), (W, 0), (W, H), (0, H)):
        ol.Append(pcbnew.VECTOR2I(pcbnew.FromMM(OX + x), pcbnew.FromMM(OY + y)))
    board.Add(z)


def remove_pours(board):
    """Drop the GND pours so a repeat routing pass sees only tracks (pours are re-added on import)."""
    for z in list(board.Zones()):
        if not z.GetIsRuleArea():
            board.Remove(z)


def main(cmd):
    board = pcbnew.LoadBoard(str(PCB))
    if cmd == "export":
        remove_pours(board)
        assert pcbnew.ExportSpecctraDSN(board, str(DSN)), "DSN export failed"
        print("exported", DSN.name)
        return
    assert pcbnew.ImportSpecctraSES(board, str(SES)), "SES import failed"
    have = {z.GetLayer() for z in board.Zones() if not z.GetIsRuleArea()}
    for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
        if layer not in have:  # first pass adds the pours; repeat passes keep and refill them
            ground_pour(board, layer)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    board.Save(str(PCB))
    print("routed board saved:", len(board.GetTracks()), "track/via items")


if __name__ == "__main__":
    main(sys.argv[1])
