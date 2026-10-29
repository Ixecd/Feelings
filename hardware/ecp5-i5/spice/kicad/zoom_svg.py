import pcbnew
MM = 1e6
b = pcbnew.LoadBoard("t1_frontend.kicad_pcb")

MARKS = {
 "u9": [(48.19,7.34,"1"),(49.96,7.34,"1b"),(48.19,6.69,"2"),(52.76,12.59,"1/2"),
        (49.96,7.99,"3"),(44.78,7.63,"3"),(58.02,7.80,"3"),
        (49.96,6.69,"4"),(41.98,7.63,"4")],
 "vref": [(33.57,52.99,"5"),(37.19,52.99,"5")],
}

def render(x0, y0, x1, y1, path, marks, scale=40):
    W=(x1-x0)*scale; H=(y1-y0)*scale
    def X(v): return (v-x0)*scale
    def Y(v): return (v-y0)*scale
    o=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{W:.0f}" height="{H:.0f}" viewBox="0 0 {W:.0f} {H:.0f}">',
       f'<rect width="{W:.0f}" height="{H:.0f}" fill="#0b1a10"/>']
    for t in b.GetTracks():
        if t.Type()!=pcbnew.PCB_TRACE_T: continue
        a=(t.GetStart().x/MM,t.GetStart().y/MM); c=(t.GetEnd().x/MM,t.GetEnd().y/MM)
        if max(a[0],c[0])<x0 or min(a[0],c[0])>x1 or max(a[1],c[1])<y0 or min(a[1],c[1])>y1: continue
        col="#d04a4a" if t.GetLayer()==pcbnew.F_Cu else "#4a7ad0"
        w=max(2.5,t.GetWidth()/MM*scale)
        o.append(f'<line x1="{X(a[0]):.1f}" y1="{Y(a[1]):.1f}" x2="{X(c[0]):.1f}" y2="{Y(c[1]):.1f}" stroke="{col}" stroke-width="{w:.1f}" stroke-linecap="round"/>')
    for t in b.GetTracks():
        if t.Type()==pcbnew.PCB_TRACE_T: continue
        p=(t.GetPosition().x/MM,t.GetPosition().y/MM)
        if not(x0<=p[0]<=x1 and y0<=p[1]<=y1): continue
        o.append(f'<circle cx="{X(p[0]):.1f}" cy="{Y(p[1]):.1f}" r="{0.3*scale:.1f}" fill="none" stroke="#d0d0d0" stroke-width="2"/>')
    for fp in b.GetFootprints():
        for pad in fp.Pads():
            bb=pad.GetBoundingBox(); r=(bb.GetX()/MM,bb.GetY()/MM,bb.GetRight()/MM,bb.GetBottom()/MM)
            if r[2]<x0 or r[0]>x1 or r[3]<y0 or r[1]>y1: continue
            o.append(f'<rect x="{X(r[0]):.1f}" y="{Y(r[1]):.1f}" width="{(r[2]-r[0])*scale:.1f}" height="{(r[3]-r[1])*scale:.1f}" fill="#c8b078" opacity="0.9"/>')
    for (mx,my,lab) in marks:
        o.append(f'<circle cx="{X(mx):.1f}" cy="{Y(my):.1f}" r="{0.55*scale:.1f}" fill="none" stroke="#ff3b3b" stroke-width="3"/>')
        o.append(f'<text x="{X(mx)+0.7*scale:.1f}" y="{Y(my)-0.5*scale:.1f}" font-family="Helvetica" font-size="{max(11,0.7*scale):.0f}" fill="#ff5555">{lab}</text>')
    o.append('</svg>')
    open(path,"w").write("\n".join(o))
    print("wrote",path)

render(43,4,59,14,"/tmp/zoom_u9.svg",MARKS["u9"])
render(31,49,40,56,"/tmp/zoom_vref.svg",MARKS["vref"],scale=45)
