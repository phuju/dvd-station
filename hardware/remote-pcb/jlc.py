"""Rewrite KiCad's position and BOM CSVs in the column format JLCPCB's assembly upload expects.

fab/discstation-remote-cpl-jlcpcb.csv: Designator, Mid X, Mid Y, Layer, Rotation
fab/discstation-remote-bom-jlcpcb.csv: Comment, Designator, Footprint, LCSC Part #
Only surface-mount parts (what JLCPCB places); through-hole parts are hand-soldered.
"""
import csv
import os
import sys
from pathlib import Path

sys.path.insert(0, os.getcwd())  # run from the board's folder
import design  # noqa: E402

FAB = Path.cwd() / "fab"

# LCSC part numbers, checked against lcsc.com / JLCPCB's own match (Nov 2026). Key = BOM value
# (LEDs match on the part name at the start of the value).
LCSC = {
    "4.7uF": "C1779", "10uF": "C15850", "1uF": "C15849", "100nF": "C14663", "10nF": "C57112",
    "5.1k": "C23186", "2k": "C22975", "1k": "C21190", "100k": "C25803", "10k": "C25804",
    "22k": "C31850", "47k": "C25819", "4.7k": "C23162", "220": "C22962", "100": "C22775",
    "SS14": "C2480", "XL-1608UBC-04": "C965807", "MMBT3904": "C20526", "AO3401A": "C15127",
    "ESP32-WROOM-32E-N4": "C701341", "AP2112K-3.3": "C51118", "MCP73831-2-OT": "C424093",
    "CP2102N-A02-GQFN24": "C1550551", "USB-C": "C165948",                 # HRO TYPE-C-31-M-12
    "Power": "C221841",                                                    # C&K PCM12SMTR slide switch
    "RESET": "C318884", "BOOT": "C318884",                                 # XKB TS-1187A-B-A-B
}


def lcsc_for(value):
    return LCSC.get(value) or next((c for k, c in LCSC.items() if value.startswith(k)), "")


N = getattr(design, "PROJECT", "discstation-remote")


def main():
    with open(FAB / f"{N}-pos.csv", newline="") as f:
        pos = list(csv.DictReader(f))
    with open(FAB / f"{N}-cpl-jlcpcb.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
        for p in pos:
            w.writerow([p["Ref"], f'{float(p["PosX"]):.4f}mm', f'{float(p["PosY"]):.4f}mm',
                        p["Side"].capitalize(), f'{float(p["Rot"]):g}'])
    smd = {p["Ref"] for p in pos}

    with open(FAB / f"{N}-bom.csv", newline="") as f:
        bom = list(csv.DictReader(f))
    rows = 0
    with open(FAB / f"{N}-bom-jlcpcb.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Comment", "Designator", "Footprint", "LCSC Part #"])
        for b in bom:
            refs = [r for r in expand_refs(b["Designator"]) if r in smd]
            if refs:
                part = lcsc_for(b["Value"])
                assert part, f"no LCSC part for {b['Value']} ({b['Designator']})"
                w.writerow([b["Value"], ",".join(refs), b["Footprint"].split(":")[-1], part])
                rows += 1
    with open(FAB / f"{N}-shopping-list.csv", "w", newline="") as f:  # for building by hand
        w = csv.writer(f)
        w.writerow(["Value", "Qty", "Designators", "Footprint", "LCSC Part #"])
        for b in bom:
            w.writerow([b["Value"], b["Qty"], b["Designator"], b["Footprint"].split(":")[-1], lcsc_for(b["Value"])])
    print(f"JLCPCB CPL: {len(pos)} parts, BOM: {rows} lines -> fab/{N}-cpl-jlcpcb.csv, fab/{N}-bom-jlcpcb.csv, fab/{N}-shopping-list.csv")


def expand_refs(field):
    """'R5-R7,R9' -> ['R5', 'R6', 'R7', 'R9'] (KiCad groups consecutive references)."""
    out = []
    for part in field.split(","):
        part = part.strip()
        if "-" in part:
            a, b = part.split("-")
            prefix = a.rstrip("0123456789")
            out += [f"{prefix}{i}" for i in range(int(a[len(prefix):]), int(b[len(prefix):]) + 1)]
        elif part:
            out.append(part)
    return out


if __name__ == "__main__":
    assert expand_refs("R5-R7,R9") == ["R5", "R6", "R7", "R9"]
    main()
