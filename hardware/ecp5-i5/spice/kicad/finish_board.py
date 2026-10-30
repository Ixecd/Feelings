"""widen power nets + GND stitching + 3-layer GND pours + fill (run after SES import)."""
import pcbnew, math
MM=1e6
b=pcbnew.LoadBoard("t1_frontend.kicad_pcb")

pads=[]
for f in b.GetFootprints():
    for p in f.Pads():
        bb=p.GetBoundingBox(); pads.append(((bb.GetX()/MM,bb.GetY()/MM,bb.GetRight()/MM,bb.GetBottom()/MM), p.GetNetCode()))
def refresh_tracks():
    t=[]
    for x in b.GetTracks():
        if x.Type()==pcbnew.PCB_TRACE_T:
            t.append(((x.GetStart().x/MM,x.GetStart().y/MM),(x.GetEnd().x/MM,x.GetEnd().y/MM),
                      x.GetWidth()/MM,x.GetNetCode(),x.GetLayer()))
    return t
def refresh_vias():
    return [((x.GetPosition().x/MM,x.GetPosition().y/MM), x.GetWidth(pcbnew.F_Cu)/MM/2, x.GetNetCode())
            for x in b.GetTracks() if x.Type()!=pcbnew.PCB_TRACE_T]
tracks=refresh_tracks(); vias=refresh_vias()

def d_ps(p,a,c):
    ax,ay=a; dx,dy=c[0]-ax,c[1]-ay; L2=dx*dx+dy*dy
    if L2==0: return math.hypot(p[0]-ax,p[1]-ay)
    t=max(0.,min(1.,((p[0]-ax)*dx+(p[1]-ay)*dy)/L2))
    return math.hypot(p[0]-(ax+t*dx),p[1]-(ay+t*dy))
def d_ss(a,c,p,q):
    def o(P,Q,R): return (Q[0]-P[0])*(R[1]-P[1])-(Q[1]-P[1])*(R[0]-P[0])
    o1,o2,o3,o4=o(a,c,p),o(a,c,q),o(p,q,a),o(p,q,c)
    if ((o1>0)!=(o2>0)) and ((o3>0)!=(o4>0)): return 0.0
    return min(d_ps(a,p,q),d_ps(c,p,q),d_ps(p,a,c),d_ps(q,a,c))
def d_sr(a,c,r):
    x0,y0,x1,y1=r
    for p in (a,c):
        if x0<=p[0]<=x1 and y0<=p[1]<=y1: return 0.0
    def o(P,Q,R): return (Q[0]-P[0])*(R[1]-P[1])-(Q[1]-P[1])*(R[0]-P[0])
    for e in (((x0,y0),(x1,y0)),((x1,y0),(x1,y1)),((x1,y1),(x0,y1)),((x0,y1),(x0,y0))):
        p,q=e; o1,o2,o3,o4=o(a,c,p),o(a,c,q),o(p,q,a),o(p,q,c)
        if ((o1>0)!=(o2>0)) and ((o3>0)!=(o4>0)): return 0.0
    return min(d_ps((x0,y0),a,c),d_ps((x1,y1),a,c),d_ps((x0,y1),a,c),d_ps((x1,y0),a,c))

def clear_seg(a,c,w,net,layer,clr=0.25):
    r=w/2+clr
    for rect,code in pads:
        if code==net: continue
        if d_sr(a,c,(rect[0]-r,rect[1]-r,rect[2]+r,rect[3]+r))<1e-6: return False
    for p,q,w2,code,lay in tracks:
        if code==net or lay!=layer: continue
        if d_ss(a,c,p,q) < (w+w2)/2+clr: return False
    for pos,rad,code in vias:
        if code==net: continue
        if d_ps(pos,a,c) < rad+w/2+clr: return False
    if min(a[0],c[0])<1 or max(a[0],c[0])>109 or min(a[1],c[1])<1 or max(a[1],c[1])>84: return False
    return True

WIDE={"/VS":0.5,"/VS_IN":0.5,"/MID1":0.5,"/MID2":0.5,"/EL1":0.5,"/B":0.5,
      "/VBAT":0.4,"/VBAT_IN":0.4,"/+5V":0.4,"/VDDA":0.4,"/GND":0.4}
n=0
for t in b.GetTracks():
    if t.Type()!=pcbnew.PCB_TRACE_T: continue
    nm=t.GetNetname()
    if nm not in WIDE or t.GetWidth()/MM>=WIDE[nm]-1e-6: continue
    a=(t.GetStart().x/MM,t.GetStart().y/MM); c=(t.GetEnd().x/MM,t.GetEnd().y/MM)
    if clear_seg(a,c,WIDE[nm],t.GetNetCode(),t.GetLayer()):
        t.SetWidth(int(WIDE[nm]*MM)); n+=1
print("widened",n)
tracks=refresh_tracks()

gnd=b.FindNet("/GND"); gcode=gnd.GetNetCode()
def via_ok(p,r=0.3,clr=0.35):
    for rect,code in pads:
        if code==gcode: continue
        if d_sr(p,p,(rect[0]-r-clr,rect[1]-r-clr,rect[2]+r+clr,rect[3]+r+clr))<1e-6: return False
    for a,c,w,code,lay in tracks:
        if code==gcode: continue
        if d_ps(p,a,c) < w/2+r+clr: return False
    for pos,rad,code in vias:
        if code==gcode: continue
        if math.dist(p,pos) < rad+r+clr: return False
    for pos,rad,code in vias:
        if code==gcode and math.dist(p,pos) < 1.2: return False
    if p[0]<9 or p[0]>101 or p[1]<9 or p[1]>76: return False
    return True
added=0
for gx in [9+i*6 for i in range(16)]:
    for gy in [9+i*6 for i in range(12)]:
        if via_ok((gx,gy)):
            v=pcbnew.PCB_VIA(b); v.SetPosition(pcbnew.VECTOR2I(int(gx*MM),int(gy*MM)))
            v.SetWidth(int(0.6*MM)); v.SetDrill(int(0.3*MM)); v.SetLayerPair(pcbnew.F_Cu,pcbnew.B_Cu); v.SetNet(gnd)
            b.Add(v); vias.append(((gx,gy),0.3,gcode)); added+=1
print("stitch vias",added)

have={z.GetLayer() for z in b.Zones()}
for layer in (pcbnew.In1_Cu, pcbnew.F_Cu, pcbnew.B_Cu):
    if layer in have: continue
    z=pcbnew.ZONE(b); z.SetLayer(layer); z.SetNet(gnd)
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
    z.SetLocalClearance(int((0.25 if layer==pcbnew.In1_Cu else 0.3)*MM))
    z.SetMinThickness(int(0.25*MM))
    o=z.Outline(); o.NewOutline()
    for x,y in [(9,9),(101,9),(101,76),(9,76)]:
        o.Append(pcbnew.VECTOR2I(int(x*MM),int(y*MM)))
    b.Add(z)
for z in b.Zones():
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
pcbnew.SaveBoard("t1_frontend.kicad_pcb", b)
print("zones", len(b.Zones()), "fill done")
