"""One-off board edit: RESET/BOOT become XKB TS-1187A (JLCPCB stocks no TL3342), the
VBUS divider becomes 22k/47k. Keeps placement, routing and art; track ends that sat on an
old switch pad are moved onto the matching new pad (they differ by <= 0.15 mm).
Run inside KiCad's Python: flatpak run --command=python3 org.kicad.KiCad art/swap_parts.py
"""
from pathlib import Path

import pcbnew

PCB = Path(__file__).resolve().parent.parent / "discstation-remote.kicad_pcb"
FPLIB = "/app/extensions/Library/footprints/Button_Switch_SMD.pretty"
NEW_FP = "SW_Push_1P1T_XKB_TS-1187A"


def main():
    b = pcbnew.LoadBoard(str(PCB))
    b.FindFootprintByReference("R10").SetValue("22k")
    b.FindFootprintByReference("R11").SetValue("47k")
    moved = 0
    for ref in ("SW5", "SW6"):
        old = b.FindFootprintByReference(ref)
        old_pads = [(p.GetNumber(), p.GetPosition(), p.GetNet()) for p in old.Pads()]
        new = pcbnew.FootprintLoad(FPLIB, NEW_FP)
        new.SetFPID(pcbnew.LIB_ID("Button_Switch_SMD", NEW_FP))
        new.SetReference(ref)
        new.SetValue(old.GetValue())
        new.SetPath(old.GetPath())
        new.Reference().SetVisible(old.Reference().IsVisible())
        b.Add(new)  # must be on the board before Flip (KiCad segfaults otherwise)
        if old.IsFlipped():
            new.Flip(new.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
        new.SetPosition(old.GetPosition())

        def mismatch():  # how far each new pad is from the old pad with the same number
            return sum(min((p.GetPosition() - pos).EuclideanNorm() for p in new.Pads() if p.GetNumber() == num)
                       for num, pos, _ in old_pads)
        best = None
        for deg in (0, 90, 180, 270):  # pick the rotation that lines pins up with the old ones
            new.SetOrientationDegrees(deg)
            new.SetPosition(old.GetPosition())
            if best is None or mismatch() < best[0]:
                best = (mismatch(), deg)
        new.SetOrientationDegrees(best[1])
        new.SetPosition(old.GetPosition())
        assert best[0] < pcbnew.FromMM(1.0), f"{ref}: no rotation lines the pads up ({pcbnew.ToMM(best[0]):.2f} mm)"
        new_pads = list(new.Pads())
        for num, pos, net in old_pads:
            target = min((p for p in new_pads if p.GetNumber() == num), key=lambda p: (p.GetPosition() - pos).EuclideanNorm())
            target.SetNet(net)
            for t in b.GetTracks():
                if isinstance(t, pcbnew.PCB_VIA):
                    continue
                if t.GetStart() == pos:
                    t.SetStart(target.GetPosition()); moved += 1
                if t.GetEnd() == pos:
                    t.SetEnd(target.GetPosition()); moved += 1
        b.Remove(old)
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    b.Save(str(PCB))
    print(f"swapped SW5/SW6 to {NEW_FP}, moved {moved} track ends; R10=22k R11=47k")


if __name__ == "__main__":
    main()
