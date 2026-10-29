#!/usr/bin/env python3
"""Route t1_frontend.kicad_pcb (v2): obstacle spatial index + L/Z candidates + capped A*."""
import os, math, heapq, itertools
import os as _os
from collections import defaultdict
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
BOARD = os.path.join(HERE, "t1_frontend.kicad_pcb")
MM = 1e6
def mm(v): return v / MM
def nm(v): return int(round(v * MM))

b = pcbnew.LoadBoard(BOARD)

# ---------- nets / pads ----------
nets = {}
for code in range(b.GetNetCount()):
    net = b.FindNet(code)
    if net is None or not net.GetNetname():
        continue
    nets[code] = {"name": net.GetNetname(), "net": net, "pads": []}
for fp in b.GetFootprints():
    for pad in fp.Pads():
        if pad.GetNetCode() in nets:
            bb = pad.GetBoundingBox()
            nets[pad.GetNetCode()]["pads"].append({
                "pos": (mm(pad.GetPosition().x), mm(pad.GetPosition().y)),
                "rect": (mm(bb.GetX()), mm(bb.GetY()), mm(bb.GetRight()), mm(bb.GetBottom()))})

def cls_of(name):
    if name in ("/VS", "/VS_IN", "/MID1", "/MID2", "/EL1", "/B"):
        return ("HV30", 0.5, 0.30)
    if name == "/GND":
        return ("Default", 0.4, 0.20)
    if name.startswith(("/VBAT", "/+5V", "/VDDA", "/BOOST", "/BUCK")):
        return ("POWER", 0.4, 0.20)
    if name.startswith(("/VZ", "/VREF", "/ADC")):
        return ("SENSE", 0.2, 0.25)
    return ("Default", 0.2, 0.20)

# ---------- spatial index ----------
CS = 2.0
rects = {}   # id -> (rect, netcode)
segs = {}    # id -> (a, c, w, netcode, layer)
vias = {}    # id -> (pos, r, netcode)
bucket = defaultdict(set)
_uid = itertools.count(1)

def bkey(p):
    return (int(math.floor(p[0] / CS)), int(math.floor(p[1] / CS)))

def register_rect(i, r):
    x0, y0, x1, y1 = r
    for ix in range(int(math.floor(x0 / CS)), int(math.floor(x1 / CS)) + 1):
        for iy in range(int(math.floor(y0 / CS)), int(math.floor(y1 / CS)) + 1):
            bucket[(ix, iy)].add(("r", i))

def register_point(i, p, r):
    for ix in range(int(math.floor((p[0] - r) / CS)), int(math.floor((p[0] + r) / CS)) + 1):
        for iy in range(int(math.floor((p[1] - r) / CS)), int(math.floor((p[1] + r) / CS)) + 1):
            bucket[(ix, iy)].add(("v", i))


def register_seg(i, a, c, w):
    x0, y0 = min(a[0], c[0]) - w, min(a[1], c[1]) - w
    x1, y1 = max(a[0], c[0]) + w, max(a[1], c[1]) + w
    for ix in range(int(math.floor(x0 / CS)), int(math.floor(x1 / CS)) + 1):
        for iy in range(int(math.floor(y0 / CS)), int(math.floor(y1 / CS)) + 1):
            bucket[(ix, iy)].add(("s", i))

for code, n in nets.items():
    for p in n["pads"]:
        i = next(_uid); rects[i] = (p["rect"], code); register_rect(i, p["rect"])
for fp in b.GetFootprints():
    for pad in fp.Pads():
        if pad.GetNetCode() not in nets:
            bb = pad.GetBoundingBox()
            r = (mm(bb.GetX()), mm(bb.GetY()), mm(bb.GetRight()), mm(bb.GetBottom()))
            i = next(_uid); rects[i] = (r, -1); register_rect(i, r)

def candidates_near(a, c, w, clr):
    x0, y0 = min(a[0], c[0]) - w - clr, min(a[1], c[1]) - w - clr
    x1, y1 = max(a[0], c[0]) + w + clr, max(a[1], c[1]) + w + clr
    out = set()
    for ix in range(int(math.floor(x0 / CS)), int(math.floor(x1 / CS)) + 1):
        for iy in range(int(math.floor(y0 / CS)), int(math.floor(y1 / CS)) + 1):
            out |= bucket.get((ix, iy), set())
    return out

# ---------- geometry ----------
def d_pt_seg(p, a, c):
    ax, ay = a; dx, dy = c[0] - ax, c[1] - ay
    L2 = dx * dx + dy * dy
    if L2 == 0: return math.hypot(p[0] - ax, p[1] - ay)
    t = max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / L2))
    return math.hypot(p[0] - (ax + t * dx), p[1] - (ay + t * dy))

def orient(p, q, r):
    return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])

def on_seg(p, q, r):
    return min(p[0], r[0]) - 1e-9 <= q[0] <= max(p[0], r[0]) + 1e-9 and \
           min(p[1], r[1]) - 1e-9 <= q[1] <= max(p[1], r[1]) + 1e-9

def cross(a, c, p, q):
    o1, o2 = orient(a, c, p), orient(a, c, q)
    o3, o4 = orient(p, q, a), orient(p, q, c)
    if ((o1 > 0) != (o2 > 0)) and ((o3 > 0) != (o4 > 0)): return True
    if abs(o1) < 1e-9 and on_seg(a, p, c): return True
    if abs(o2) < 1e-9 and on_seg(a, q, c): return True
    if abs(o3) < 1e-9 and on_seg(p, a, q): return True
    if abs(o4) < 1e-9 and on_seg(p, c, q): return True
    return False

def d_seg_seg(a, c, p, q):
    if cross(a, c, p, q): return 0.0
    return min(d_pt_seg(a, p, q), d_pt_seg(c, p, q), d_pt_seg(p, a, c), d_pt_seg(q, a, c))

def d_seg_rect(a, c, r):
    x0, y0, x1, y1 = r
    for p in (a, c):
        if x0 <= p[0] <= x1 and y0 <= p[1] <= y1: return 0.0
    for e in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
        if cross(a, c, e[0], e[1]): return 0.0
    return min(d_pt_seg((x0, y0), a, c), d_pt_seg((x1, y0), a, c),
               d_pt_seg((x0, y1), a, c), d_pt_seg((x1, y1), a, c))

BX0, BY0, BX1, BY1 = 1.0, 1.0, 109.0, 84.0
HOLES = [(5, 5, 3.6), (105, 5, 3.6), (5, 80, 3.6), (105, 80, 3.6)]

def clr_of_code(code):
    n = nets.get(code)
    return cls_of(n["name"])[2] if n else 0.20


def clear(a, c, w, netcode, clr, layer):
    for kind, i in candidates_near(a, c, w / 2 + clr, clr):
        if kind == "r":
            r, code = rects[i]
            if code == netcode: continue
            cc = max(clr, clr_of_code(code))
            if d_seg_rect(a, c, (r[0] - cc - w / 2 - 0.05, r[1] - cc - w / 2 - 0.05,
                                 r[2] + cc + w / 2 + 0.05, r[3] + cc + w / 2 + 0.05)) < 1e-6:
                return False
        elif kind == "s":
            p, q, w2, code, lay = segs[i]
            if code == netcode or lay != layer: continue
            cc = max(clr, clr_of_code(code))
            if d_seg_seg(a, c, p, q) < (w + w2) / 2 + cc + 0.05:
                return False
        else:
            pos, r, code = vias[i]
            if code == netcode: continue
            cc = max(clr, clr_of_code(code))
            if d_pt_seg(pos, a, c) < r + w / 2 + cc + 0.05:
                return False
    for p in (a, c):
        if not (BX0 <= p[0] <= BX1 and BY0 <= p[1] <= BY1): return False
    for hx, hy, hr in HOLES:
        if d_pt_seg((hx, hy), a, c) < hr + w / 2 + clr: return False
    return True

def add_seg(a, c, w, net, layer):
    t = pcbnew.PCB_TRACK(b)
    t.SetStart(pcbnew.VECTOR2I(nm(a[0]), nm(a[1])))
    t.SetEnd(pcbnew.VECTOR2I(nm(c[0]), nm(c[1])))
    t.SetWidth(nm(w)); t.SetLayer(layer); t.SetNet(net)
    b.Add(t)
    i = next(_uid); segs[i] = (a, c, w, net.GetNetCode(), layer)
    register_seg(i, a, c, w + 1.0)

VIA_POS = [(v.GetPosition().x / MM, v.GetPosition().y / MM) for v in b.GetTracks() if v.Type() != pcbnew.PCB_TRACE_T]
def via_ok(pos):
    return all(math.dist(pos, q) > 0.85 for q in VIA_POS)


def add_via(pos, net):
    if not via_ok(pos):
        return False
    VIA_POS.append(pos)
    v = pcbnew.PCB_VIA(b)
    v.SetPosition(pcbnew.VECTOR2I(nm(pos[0]), nm(pos[1])))
    v.SetWidth(nm(0.6)); v.SetDrill(nm(0.3))
    v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu); v.SetNet(net)
    b.Add(v)
    i = next(_uid); vias[i] = (pos, 0.3, net.GetNetCode())
    register_point(i, pos, 1.0)
    return True

# index tracks already on the board (from previous passes)
for t in b.GetTracks():
    if t.Type() == pcbnew.PCB_TRACE_T:
        i = next(_uid)
        segs[i] = ((t.GetStart().x / MM, t.GetStart().y / MM), (t.GetEnd().x / MM, t.GetEnd().y / MM),
                   t.GetWidth() / MM, t.GetNetCode(), t.GetLayer())
        register_seg(i, segs[i][0], segs[i][1], t.GetWidth() / MM + 1.0)
    else:
        i = next(_uid)
        pos = (t.GetPosition().x / MM, t.GetPosition().y / MM)
        vias[i] = (pos, t.GetWidth() / MM / 2, t.GetNetCode())
        register_point(i, pos, 1.0)

# ---------- GND: thermal pad + stub/via ----------
gnd = b.FindNet("/GND")
gcode = gnd.GetNetCode()
for fp in b.GetFootprints():
    if fp.GetReference() == "U9":
        for pad in fp.Pads():
            if pad.GetNumber() == "7":
                pad.SetNet(gnd)
for p in (nets[gcode]["pads"] if _os.environ.get("GNDSTUB", "0") == "1" else []):
    cx, cy = p["pos"]; best = None
    for ang in range(0, 360, 30):
        x, y = cx + 1.4 * math.cos(math.radians(ang)), cy + 1.4 * math.sin(math.radians(ang))
        if clear(p["pos"], (x, y), 0.4, gcode, 0.25, pcbnew.F_Cu) and \
           clear(p["pos"], (x, y), 0.4, gcode, 0.25, pcbnew.B_Cu):
            best = (x, y); break
    if best:
        add_seg(p["pos"], best, 0.4, gnd, pcbnew.F_Cu)
        add_via(best, gnd)

# ---------- routing ----------
def mst(pads):
    if len(pads) < 2: return []
    used = {0}; edges = []
    while len(used) < len(pads):
        best = None
        for i in used:
            for j in range(len(pads)):
                if j in used: continue
                d = math.dist(pads[i]["pos"], pads[j]["pos"])
                if best is None or d < best[0]: best = (d, i, j)
        edges.append((best[1], best[2])); used.add(best[2])
    return edges

def cands(a, c):
    (x1, y1), (x2, y2) = a, c
    out = [[a, c], [a, (x2, y1), c], [a, (x1, y2), c]]
    for off in (1.0, 2.0, 3.5, 5.0, 7.0, -1.0, -2.0, -3.5, -5.0, -7.0):
        m = ((x1 + x2) / 2 + off, y1)
        out.append([a, m, (m[0], y2), c])
        m2 = (x1, (y1 + y2) / 2 + off)
        out.append([a, m2, (x2, m2[1]), c])
    return out

def path_clear(path, w, code, clr, layer):
    return all(clear(path[i], path[i + 1], w, code, clr, layer) for i in range(len(path) - 1))

def emit(path, w, net, layer):
    for i in range(len(path) - 1):
        add_seg(path[i], path[i + 1], w, net, layer)

def astar(a, c, w, code, clr, grid=0.5, margin=6.0, maxexp=8000):
    x0 = max(BX0, min(a[0], c[0]) - margin); x1 = min(BX1, max(a[0], c[0]) + margin)
    y0 = max(BY0, min(a[1], c[1]) - margin); y1 = min(BY1, max(a[1], c[1]) + margin)
    nx = int((x1 - x0) / grid) + 1; ny = int((y1 - y0) / grid) + 1
    if nx * ny > 30000: return False
    def cell(p):
        return (min(nx - 1, max(0, int(round((p[0] - x0) / grid)))),
                min(ny - 1, max(0, int(round((p[1] - y0) / grid)))))
    def pt(n): return (x0 + n[0] * grid, y0 + n[1] * grid)
    s = cell(a); g = cell(c)
    start = (s[0], s[1], 0); goal = (g[0], g[1], 0)
    dist = {start: 0.0}; prev = {}
    pq = [(0.0, 0, start)]; cnt = itertools.count(); exp = 0
    while pq and exp < maxexp:
        f, _, cur = heapq.heappop(pq); exp += 1
        if cur == goal:
            nodes = [goal]
            while nodes[-1] != start: nodes.append(prev[nodes[-1]])
            nodes.reverse()
            pts = [(pt(n), n[2]) for n in nodes]
            merged = [pts[0]]
            for p, lay in pts[1:]:
                if len(merged) >= 2 and merged[-1][1] == lay:
                    p0, l0 = merged[-2]; p1, _ = merged[-1]
                    if abs((p1[0] - p0[0]) * (p[1] - p0[1]) - (p1[1] - p0[1]) * (p[0] - p0[0])) < 1e-6:
                        merged[-1] = (p, lay); continue
                merged.append((p, lay))
            for i in range(len(merged) - 1):
                (p1, l1), (p2, l2) = merged[i], merged[i + 1]
                emit([p1, p2], w, nets[code]["net"], pcbnew.F_Cu if l1 == 0 else pcbnew.B_Cu)
                if l1 != l2: add_via(p2, nets[code]["net"])
            return True
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nb = (cur[0] + dx, cur[1] + dy, cur[2])
            if not (0 <= nb[0] < nx and 0 <= nb[1] < ny): continue
            lay = pcbnew.F_Cu if cur[2] == 0 else pcbnew.B_Cu
            p1, p2 = pt(cur), pt(nb)
            if not clear(p1, p2, w, code, clr, lay): continue
            ng = dist[cur] + grid
            if ng < dist.get(nb, 1e18):
                dist[nb] = ng; prev[nb] = cur
                heapq.heappush(pq, (ng + math.dist(pt(nb), pt(goal)), next(cnt), nb))
        nb = (cur[0], cur[1], 1 - cur[2]); ng = dist[cur] + 2.5
        if ng < dist.get(nb, 1e18):
            p = pt(cur)
            if clear(p, p, 0.6, code, clr, pcbnew.F_Cu) and clear(p, p, 0.6, code, clr, pcbnew.B_Cu):
                dist[nb] = ng; prev[nb] = cur
                heapq.heappush(pq, (ng + math.dist(pt(nb), pt(goal)), next(cnt), nb))
    return False

existing_nets = {t.GetNetCode() for t in b.GetTracks()}
def route_net(code):
    if code in existing_nets: return 0, 0
    n = nets[code]; pads = n["pads"]
    if len(pads) < 2: return 0, 0
    _, w, clr = cls_of(n["name"])
    ok_n = bad_n = 0
    for i, j in mst(pads):
        a, c = pads[i]["pos"], pads[j]["pos"]
        ok = False
        for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
            for path in cands(a, c):
                if path_clear(path, w, code, clr, layer):
                    emit(path, w, n["net"], layer); ok = True; break
            if ok: break
        if not ok:
            for t in (0.3, 0.5, 0.7):
                mid = (a[0] + (c[0] - a[0]) * t, a[1] + (c[1] - a[1]) * t)
                if path_clear([a, mid], w, code, clr, pcbnew.F_Cu) and path_clear([mid, c], w, code, clr, pcbnew.B_Cu) \
                   and clear(mid, mid, 0.6, code, clr, pcbnew.F_Cu) and clear(mid, mid, 0.6, code, clr, pcbnew.B_Cu):
                    emit([a, mid], w, n["net"], pcbnew.F_Cu); emit([mid, c], w, n["net"], pcbnew.B_Cu)
                    add_via(mid, n["net"]); ok = True; break
        if not ok:
            ok = astar(a, c, w, code, clr)
        ok_n += ok; bad_n += (not ok)
    return ok_n, bad_n

prio = {"HV30": 0, "POWER": 1, "SENSE": 2, "Default": 3}
WANT = _os.environ.get("NETS")
if WANT:
    want = {x.strip() for x in WANT.split(",") if x.strip()}
    codes = [c for c in nets if nets[c]["name"].lstrip("/") in want or nets[c]["name"] in want]
else:
    ONLY = tuple(_os.environ.get("ROUTE_ONLY", "HV30,POWER").split(","))
    codes = [c for c in nets if nets[c]["name"] != "/GND" and cls_of(nets[c]["name"])[0] in ONLY]
SELFTEST = _os.environ.get("SELFTEST", "0") == "1"
codes.sort(key=lambda c: prio[cls_of(nets[c]["name"])[0]])
tot_ok = tot_bad = 0
for code in codes:
    o, f = route_net(code)
    if o or f: print("%-14s ok=%d fail=%d" % (nets[code]["name"], o, f))
    tot_ok += o; tot_bad += f
print("routed", tot_ok, "failed", tot_bad)
pcbnew.SaveBoard(BOARD, b)
print("saved")

# ---------- final self-check (optional) ----------
if not SELFTEST:
    pcbnew.SaveBoard(BOARD, b)
    print("saved")
    raise SystemExit(0)
tr = [t for t in b.GetTracks() if t.Type() == pcbnew.PCB_TRACE_T]
n_before = int(_os.environ.get("N_BEFORE", "0"))
def P(t): return ((t.GetStart().x / MM, t.GetStart().y / MM), (t.GetEnd().x / MM, t.GetEnd().y / MM))
bad = set()
pads_all = []
for fp in b.GetFootprints():
    for pad in fp.Pads():
        bb = pad.GetBoundingBox()
        pads_all.append(((bb.GetX() / MM, bb.GetY() / MM, bb.GetRight() / MM, bb.GetBottom() / MM), pad.GetNetCode()))
for i in range(len(tr)):
    a, c = P(tr[i]); wi = tr[i].GetWidth() / MM; li = tr[i].GetLayer(); ni = tr[i].GetNetCode()
    for r, code in pads_all:
        if code == ni:
            continue
        if d_seg_rect(a, c, r) < wi / 2 + 0.25 and i >= n_before:
            bad.add(i)
    for j in range(i + 1, len(tr)):
        if tr[j].GetLayer() != li or tr[j].GetNetCode() == ni:
            continue
        p, q = P(tr[j]); wj = tr[j].GetWidth() / MM
        clr = 0.3 if cls_of(nets[ni]["name"])[0] == "HV30" else 0.25 if cls_of(nets[ni]["name"])[0] == "POWER" else 0.2
        if d_seg_seg(a, c, p, q) < (wi + wj) / 2 + clr:
            if i >= n_before: bad.add(i)
            if j >= n_before: bad.add(j)
removed = 0
for i, t in enumerate(tr):
    if i in bad:
        b.Remove(t); removed += 1
print("self-check removed", removed, "tracks")
pcbnew.SaveBoard(BOARD, b)
