import subprocess, re, sys, os
import pcbnew
HERE = os.path.dirname(os.path.abspath(__file__))
BOARD = os.path.join(HERE, "t1_frontend.kicad_pcb")
CLI = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
MM = 1e6
KEYS = ("[clearance]", "[shorting_items]", "[tracks_crossing]", "[hole_clearance]", "[copper_edge_clearance]")

for it in range(8):
    subprocess.run([CLI, "pcb", "drc", "--severity-error", "-o", "/tmp/clean.rpt", BOARD],
                   capture_output=True)
    txt = open("/tmp/clean.rpt").read()
    pts = []
    for blk in txt.split("\n["):
        if not any(k.strip("[") in blk[:40] for k in KEYS):
            continue
        if not any(blk.startswith(k[1:]) for k in KEYS):
            continue
        for mm in re.finditer(r"@\(([\d.]+) mm, ([\d.]+) mm\)", blk):
            pts.append((float(mm.group(1)), float(mm.group(2))))
    if not pts:
        print("iteration", it, ": clean")
        break
    b = pcbnew.LoadBoard(BOARD)
    removed = 0
    for t in list(b.GetTracks()):
        if t.Type() != pcbnew.PCB_TRACE_T:
            continue
        a = (t.GetStart().x / MM, t.GetStart().y / MM)
        z = (t.GetEnd().x / MM, t.GetEnd().y / MM)
        for p in pts:
            d = min(((a[0]-p[0])**2 + (a[1]-p[1])**2) ** .5, ((z[0]-p[0])**2 + (z[1]-p[1])**2) ** .5)
            if d < 0.9:
                b.Remove(t); removed += 1
                break
    pcbnew.SaveBoard(BOARD, b)
    print("iteration", it, ": violations", len(pts), "removed tracks", removed)
    if removed == 0:
        break
