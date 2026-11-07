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
    "pwr_in":  (10, 8, 16, 12),
    "logic":   (30, 6, 20, 28),
    "safety":  (30, 38, 20, 26),
    "boost":   (52, 6, 22, 18),
    "buck":    (52, 26, 22, 18),
    "bridge":  (76, 6, 21, 20),
    "protect": (98, 10, 10, 16),
    "sense":   (76, 32, 24, 20),
    "dac":     (54, 56, 20, 18),
    "sink":    (76, 54, 24, 20),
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
    "pwr_in":  ["F1", "F2", "D7", "TP4"],
    "logic":   ["U13", "R40", "R41", "R42", "C22", "U1", "U2", "C3", "C4"],
    "safety":  ["U5", "U6", "U7", "R17", "R18", "R19", "R20", "C23", "C5", "C6", "C7", "C8"],
    "boost":   ["C10", "L1", "U9", "D5", "C11", "R27", "R28", "R29", "C9", "R30", "TP1"],
    "buck":    ["C13", "U10", "R38", "R39", "L2", "D6", "C12", "C14", "U11", "C15", "C16", "TP2"],
    "bridge":  ["Q1", "R1", "D1", "Q5", "R3", "R5", "R21", "R23", "Q3",
                "Q2", "R2", "D2", "Q6", "R4", "R6", "R22", "R24", "Q4"],
    "protect": ["C2", "D3", "D4"],
    "sense":   ["R31", "R32", "R33", "R34", "U12", "R35", "R36", "R37", "R43",
                "C17", "C18", "C19", "C20", "C21", "C24", "TP3", "TP5"],
    "dac":     ["U14", "R44", "R45", "R46", "C25", "J5", "J6"],
    "sink":    ["R9", "U4", "R16", "Q7", "D8", "Q9", "U3", "R7", "R8", "RV1",
                "R13", "R14", "R15", "C1", "R10", "R11", "R12", "Q8"],
}
FIXED = {"H1": (5, 5), "H2": (105, 5), "H3": (5, 80), "H4": (105, 80),
         "FID1": (35, 3.2), "FID2": (75, 3.2), "FID3": (3.2, 45),
         "J1": (10, 46), "J4": (24, 24), "J2": (105, 32), "J3": (105, 66)}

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
