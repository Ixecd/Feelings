import pcbnew, math
MM = 1e6
B = "t1_frontend.kicad_pcb"
b = pcbnew.LoadBoard(B)

# 1) hide values, shrink refs
for fp in b.GetFootprints():
    v = fp.Value(); v.SetVisible(False)
    r = fp.Reference()
    r.SetVisible(True)
    r.SetTextSize(pcbnew.VECTOR2I(int(0.8*MM), int(0.8*MM)))
    r.SetTextThickness(int(0.15*MM))
    r.SetKeepUpright(True)

# 2) place refs above footprint, nudge if they hit pads or other refs
pads = []
for fp in b.GetFootprints():
    for p in fp.Pads():
        bb = p.GetBoundingBox()
        pads.append((bb.GetX(), bb.GetY(), bb.GetRight(), bb.GetBottom()))

def hit(rect, others):
    x0, y0, x1, y1 = rect
    for (a0, b0, a1, b1) in others:
        if x0 < a1 and x1 > a0 and y0 < b1 and y1 > b0:
            return True
    return False

placed = []
for fp in b.GetFootprints():
    ref = fp.Reference()
    bb = fp.GetBoundingBox(False, False)
    cx = (bb.GetX() + bb.GetRight()) / 2
    top = bb.GetY()
    bottom = bb.GetBottom()
    left = bb.GetX()
    right = bb.GetRight()
    cands = [(cx, top - int(0.85*MM)), (cx, bottom + int(0.85*MM)),
             (left - int(2.2*MM), (bb.GetY()+bb.GetBottom())//2),
             (right + int(2.2*MM), (bb.GetY()+bb.GetBottom())//2),
             (cx, top - int(2.0*MM)), (cx, bottom + int(2.0*MM))]
    chosen = cands[0]
    for pos in cands:
        ref.SetPosition(pcbnew.VECTOR2I(int(pos[0]), int(pos[1])))
        rb = ref.GetBoundingBox()
        rect = (rb.GetX()-int(0.15*MM), rb.GetY()-int(0.15*MM), rb.GetRight()+int(0.15*MM), rb.GetBottom()+int(0.15*MM))
        if not hit(rect, pads) and not hit(rect, placed):
            chosen = pos
            break
    ref.SetPosition(pcbnew.VECTOR2I(int(chosen[0]), int(chosen[1])))
    rb = ref.GetBoundingBox()
    placed.append((rb.GetX(), rb.GetY(), rb.GetRight(), rb.GetBottom()))

pcbnew.SaveBoard(B, b)
print("refs placed")
