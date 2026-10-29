import subprocess, re, os
import pcbnew
HERE = os.path.dirname(os.path.abspath(__file__))
BOARD = os.path.join(HERE, "t1_frontend.kicad_pcb")
CLI = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
MM = 1e6
KEYS = ("clearance", "shorting_items", "tracks_crossing", "hole_clearance", "copper_edge_clearance")
subprocess.run([CLI, "pcb", "drc", "--severity-error", "-o", "/tmp/clean.rpt", BOARD], capture_output=True)
txt = open("/tmp/clean.rpt").read()
pts = []
cur = None
for line in txt.splitlines():
    m = re.match(r"^\[(\w+)\]", line)
    if m:
        cur = m.group(1) in KEYS
    if cur:
        for mm in re.finditer(r"@\(([\d.]+) mm, ([\d.]+) mm\)", line):
            pts.append((float(mm.group(1)), float(mm.group(2))))
if not pts:
    print("0")
    raise SystemExit
b = pcbnew.LoadBoard(BOARD)
removed = 0
for t in list(b.GetTracks()):
    if t.Type() != pcbnew.PCB_TRACE_T:
        continue
    a = (t.GetStart().x / MM, t.GetStart().y / MM)
    z = (t.GetEnd().x / MM, t.GetEnd().y / MM)
    dx, dy = z[0]-a[0], z[1]-a[1]
    L2 = dx*dx + dy*dy
    for p in pts:
        if L2 == 0:
            d = ((a[0]-p[0])**2 + (a[1]-p[1])**2) ** .5
        else:
            tt = max(0.0, min(1.0, ((p[0]-a[0])*dx + (p[1]-a[1])*dy) / L2))
            d = ((p[0]-(a[0]+tt*dx))**2 + (p[1]-(a[1]+tt*dy))**2) ** .5
        if d < 0.55:
            b.Remove(t); removed += 1; break
pcbnew.SaveBoard(BOARD, b)
print(removed)
