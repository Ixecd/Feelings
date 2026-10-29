#!/usr/bin/env python3
"""Build t1_frontend.kicad_pcb from t1.net: outline + placement + net assignment.
Run with KiCad's bundled python:
  /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 build_pcb.py
"""
import re, sys, os
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
FPBASE = "/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints"
mm = pcbnew.FromMM

W, H = 110.0, 85.0

# block -> (x, y, w, h) in mm, inside the 6mm margin
BLOCKS = {
    "power_in": (10, 8, 40, 26),
    "power":    (10, 36, 40, 40),
    "logic":    (54, 8, 20, 16),
    "bridge":   (54, 26, 20, 26),
    "safety":   (54, 54, 20, 22),
    "protect":  (78, 8, 22, 22),
    "sink":     (78, 32, 22, 22),
    "sense":    (78, 58, 22, 19),
}
GAP = 2.0


def size_of(fp):
    """courtyard bbox if present, else pad+body bbox; in mm"""
    cy = fp.GetCourtyard(pcbnew.F_CrtYd)
    if cy.OutlineCount():
        bb = cy.BBox()
        if bb.GetWidth() > 0:
            return bb.GetWidth() / 1e6, bb.GetHeight() / 1e6
    bb = fp.GetBoundingBox(False, False)
    return bb.GetWidth() / 1e6, bb.GetHeight() / 1e6
GROUPS = {
    "power_in": ["J1", "J4", "F1", "F2", "D7", "TP1", "TP4"],
    "power":    ["U9", "L1", "D5", "R27", "R28", "R29", "R30", "C9", "C10", "C11",
                 "U10", "L2", "D6", "C12", "C13", "C14", "U11", "C15", "C16"],
    "logic":    ["U1", "U2", "TP2", "C3", "C4"],
    "bridge":   ["Q1", "Q2", "Q3", "Q4", "Q5", "Q6", "R1", "R2", "R3", "R4", "R5", "R6",
                 "D1", "D2", "R21", "R22", "R23", "R24"],
    "safety":   ["U4", "U5", "U6", "U7", "R16", "R17", "R18", "R19", "R20",
                "C5", "C6", "C7", "C8"],
    "protect":  ["C2", "D3", "D4", "J2"],
    "sink":     ["U3", "Q7", "Q8", "Q9", "R7", "R8", "R9", "R10", "R11", "R12",
                 "R13", "R14", "R15", "C1", "RV1"],
    "sense":    ["U12", "R31", "R32", "R33", "R34", "R35", "R36", "R37",
                 "C17", "C18", "C19", "C20", "C21", "TP3", "TP5", "J3"],
}
FIXED = {"H1": (5, 5), "H2": (105, 5), "H3": (5, 80), "H4": (105, 80),
         "FID1": (35, 3.2), "FID2": (75, 3.2), "FID3": (3.2, 45)}

txt = open(os.path.join(HERE, "t1.net"), encoding="utf-8").read()
comps = re.findall(r'\(comp\s+\(ref "([^"]+)"\)\s+\(value "([^"]*)"\)\s+\(footprint "([^"]*)"\)', txt)
nets = []
for m in re.finditer(r'\(net\s+\(code "(\d+)"\)\s+\(name "([^"]*)"\)(.*?)\n\t\t\)', txt[txt.find("(nets"):], re.S):
    name, body = m.group(2), m.group(3)
    nodes = re.findall(r'\(node\s+\(ref "([^"]+)"\)\s+\(pin "([^"]+)"\)', body)
    if nodes:
        nets.append((name, nodes))

board = pcbnew.BOARD()
board.SetCopperLayerCount(4)

# ---- edge cuts ----
def seg(p1, p2):
    s = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_SEGMENT)
    s.SetStart(pcbnew.VECTOR2I(mm(p1[0]), mm(p1[1])))
    s.SetEnd(pcbnew.VECTOR2I(mm(p2[0]), mm(p2[1])))
    s.SetLayer(pcbnew.Edge_Cuts)
    s.SetWidth(mm(0.1))
    board.Add(s)
for a, b in [((0, 0), (W, 0)), ((W, 0), (W, H)), ((W, H), (0, H)), ((0, H), (0, 0))]:
    seg(a, b)

# ---- nets ----
netmap = {}
for name, _ in nets:
    n = pcbnew.NETINFO_ITEM(board, name)
    board.Add(n)
    netmap[name] = n

# ---- footprints ----
fps = {}
for ref, val, fpath in comps:
    if not fpath:
        continue
    lib, mod = fpath.split(":")
    fp = pcbnew.FootprintLoad(os.path.join(FPBASE, lib + ".pretty"), mod)
    if fp is None:
        print("!! missing footprint", fpath, "for", ref); sys.exit(1)
    fp.SetReference(ref)
    fp.SetValue(val)
    fp.SetPosition(pcbnew.VECTOR2I(0, 0))
    board.Add(fp)
    fps[ref] = fp

# ---- placement: greedy row pack per block, holes/fids pinned ----
def place(ref, cx, cy):
    fp = fps[ref]
    bb = fp.GetBoundingBox(False, False)
    off = bb.Centre() - fp.GetPosition()
    fp.SetPosition(pcbnew.VECTOR2I(mm(cx) - off.x, mm(cy) - off.y))

for ref, (x, y) in FIXED.items():
    if ref in fps:
        place(ref, x, y)

for blk, refs in GROUPS.items():
    x0, y0, w, h = BLOCKS[blk]
    cx, cy, rowh = x0, y0, 0.0
    for ref in refs:
        if ref not in fps:
            continue
        bw, bh = size_of(fps[ref])
        if cx + bw > x0 + w and cx > x0:
            cx, cy, rowh = x0, cy + rowh + GAP, 0.0
        place(ref, cx + bw / 2, cy + bh / 2)
        cx += bw + GAP
        rowh = max(rowh, bh)

# ---- assign nets ----
miss = []
for name, nodes in nets:
    for ref, pin in nodes:
        fp = fps.get(ref)
        if fp is None:
            miss.append((name, ref, pin)); continue
        pad = fp.FindPadByNumber(pin)
        if pad is None:
            miss.append((name, ref, pin)); continue
        pad.SetNet(netmap[name])
if miss:
    print("!! unassigned pads:", miss[:10])

pcbnew.SaveBoard(os.path.join(HERE, "t1_frontend.kicad_pcb"), board)
print("saved: %d footprints, %d nets, %d unassigned" % (len(fps), len(nets), len(miss)))
